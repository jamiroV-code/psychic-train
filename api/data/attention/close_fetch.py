"""Tier 3 close_archive fallback: spot-only public klines from Binance/Bybit (AC-6, AC-13, Pin 4)."""

from __future__ import annotations

import json
import math
from collections.abc import Iterable, Mapping
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from api.data import cache
from api.data.attention import close_archive, tradeable_markets as tm
from api.data.attention.ledger_pacer import LedgerPacer, LedgerRefused
from api.data.pair_trading import sources

BINANCE_URL = "https://api.binance.com/api/v3/klines"
BYBIT_URL = "https://api.bybit.com/v5/market/kline"
USER_AGENT = "my-site-close-archive/1.0 (+https://github.com/jamiroV-code/psychic-train)"


def _make_pacer(key: str, weight: int) -> LedgerPacer | None:
    return LedgerPacer(key, weight=weight, caller="close_archive", timeout_s=5.0)


def _gated_client(
    source_id: str,
    url: str,
    client: httpx.Client | None,
) -> tuple[httpx.Client | None, bool]:
    host = urlsplit(url).hostname
    row = sources.load().get(source_id)
    if row is None or host not in row.hosts:
        return None, False
    own = client is None
    factory = (lambda: httpx.Client(timeout=15.0)) if own else (lambda: client)
    gated = sources.gated_client(source_id, "collect", factory)
    if gated is None:
        return None, False
    return gated, own


def venue_spot_symbols(venue: str, today: date) -> frozenset[str]:
    """Return spot-only symbols from the newest fresh `ok` venue list dated <= `today`."""
    if venue.lower() == "hyperliquid":
        return frozenset()
    vdir = cache.cache_root().joinpath(*tm.MARKETS_DIR, venue)
    if not vdir.exists():
        return frozenset()
    candidates: list[tuple[date, Path]] = []
    for p in vdir.glob("*.json"):
        try:
            d = date.fromisoformat(p.stem)
        except ValueError:
            continue
        if d <= today:
            candidates.append((d, p))
    if not candidates:
        return frozenset()
    _, newest_path = max(candidates, key=lambda item: item[0])
    try:
        doc = json.loads(newest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return frozenset()
    if doc.get("status") != "ok":
        return frozenset()
    try:
        as_of = date.fromisoformat(str(doc.get("as_of", "")))
    except ValueError:
        return frozenset()
    age = (today - as_of).days
    if age < 0 or age > tm.STALE_AFTER_DAYS:
        return frozenset()
    out: set[str] = set()
    for row in doc.get("markets") or ():
        if isinstance(row, dict) and row.get("kind") == "spot":
            sym = str(row.get("symbol") or "").strip().upper()
            if sym:
                out.add(sym)
    return frozenset(out)


def _parse_binance_klines(payload: object, today: date) -> dict[date, float] | None:
    if not isinstance(payload, list):
        return None
    out: dict[date, float] = {}
    for row in payload:
        if not isinstance(row, (list, tuple)) or len(row) < 5:
            continue
        try:
            ts_ms = int(row[0])
            close = float(row[4])
        except (TypeError, ValueError):
            continue
        d = datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc).date()
        if d >= today or not math.isfinite(close) or close <= 0.0:
            continue
        out[d] = close
    return out


def _parse_bybit_klines(payload: object, today: date) -> tuple[dict[date, float] | None, bool]:
    if not isinstance(payload, dict):
        return None, False
    if payload.get("retCode") == 10006:
        return None, True
    if payload.get("retCode") not in (0, None):
        return None, False
    rows = (payload.get("result") or {}).get("list")
    if not isinstance(rows, list):
        return None, False
    out: dict[date, float] = {}
    for row in rows:
        if not isinstance(row, (list, tuple)) or len(row) < 5:
            continue
        try:
            ts_ms = int(row[0])
            close = float(row[4])
        except (TypeError, ValueError):
            continue
        d = datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc).date()
        if d >= today or not math.isfinite(close) or close <= 0.0:
            continue
        out[d] = close
    return out, False


def _passes_overlap(
    parsed: Mapping[date, float],
    overlap_ref: Mapping[date, float],
    notes: list[str] | None,
    sym: str,
) -> bool:
    for d, ref in overlap_ref.items():
        if d in parsed and ref > 0.0:
            diff = abs(parsed[d] - ref) / ref
            if diff > 0.02:
                if notes is not None:
                    notes.append(f"{sym}: overlap disagreement > 2% on {d.isoformat()}")
                return False
    return True


def fetch_missing_closes(
    sym: str,
    today: date,
    missing_days: Iterable[date],
    overlap_ref: Mapping[date, float],
    *,
    client: httpx.Client | None = None,
    sleep=None,
    universe_counts: Mapping[str, int] | None = None,
    spot_symbols: Mapping[str, frozenset[str]] | None = None,
    notes: list[str] | None = None,
) -> dict[date, tuple[float, str]]:
    """Fetch spot-only 1d closes for `sym` from Binance then Bybit for `missing_days`."""
    if not close_archive.FETCH_ENABLED:
        return {}
    sym_u = sym.strip().upper()
    wanted = {d for d in missing_days if d < today}
    if not wanted:
        return {}
    if universe_counts is None:
        if notes is not None:
            notes.append(f"{sym_u}: universe_counts required for tier 3 fetch")
        return {}
    if universe_counts.get(sym_u, 1) > 1:
        if notes is not None:
            notes.append(f"{sym_u}: symbol not unique in universe")
        return {}

    sleep_fn = sleep or (lambda _: None)
    yesterday = today - timedelta(days=1)
    req_limit = 2 if wanted == {yesterday} else close_archive.SEED_DAYS

    for venue, source_id, host, weight, tag, url in (
        ("binance", "binance-spot", "api.binance.com", 2, "binance-spot:USDT", BINANCE_URL),
        ("bybit", "bybit-spot", "api.bybit.com", 1, "bybit-spot:USDT", BYBIT_URL),
    ):
        listed = spot_symbols[venue] if (spot_symbols is not None and venue in spot_symbols) else venue_spot_symbols(venue, today)
        if sym_u not in listed:
            continue
        cli, own_client = _gated_client(source_id, url, client)
        if cli is None:
            if notes is not None:
                notes.append(f"{sym_u}: host gate refused {source_id}")
            continue
        try:
            pacer = _make_pacer(host, weight)
            if pacer is not None:
                try:
                    pacer.wait(sleep_fn)
                except LedgerRefused as exc:
                    if notes is not None:
                        notes.append(f"{sym_u}: ledger refused {host} ({exc.reason})")
                    return {}
            params = (
                {"symbol": f"{sym_u}USDT", "interval": "1d", "limit": req_limit}
                if venue == "binance"
                else {"category": "spot", "symbol": f"{sym_u}USDT", "interval": "D", "limit": req_limit}
            )
            try:
                resp = cli.get(url, params=params, headers={"User-Agent": USER_AGENT})
            except httpx.HTTPError as exc:
                if notes is not None:
                    notes.append(f"{sym_u}: {host} {type(exc).__name__}")
                continue
            if pacer is not None:
                pacer.report(resp)
            if resp.status_code in (403, 418, 429):
                if notes is not None:
                    notes.append(f"{sym_u}: {host} HTTP {resp.status_code}")
                return {}
            if resp.status_code >= 400:
                if notes is not None:
                    notes.append(f"{sym_u}: {host} HTTP {resp.status_code}")
                continue
            try:
                payload = resp.json()
            except ValueError:
                if notes is not None:
                    notes.append(f"{sym_u}: {host} invalid JSON")
                continue
            if venue == "binance":
                parsed = _parse_binance_klines(payload, today)
            else:
                parsed, rate_limited = _parse_bybit_klines(payload, today)
                if rate_limited:
                    return {}
            if not parsed:
                continue
            if not _passes_overlap(parsed, overlap_ref, notes, sym_u):
                return {}
            return {d: (parsed[d], tag) for d in sorted(wanted) if d in parsed}
        finally:
            if own_client:
                cli.close()
    return {}
