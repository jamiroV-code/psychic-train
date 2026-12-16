"""Binance Vision USD-M metrics archive backfill for `perp_oi_binance` (P1c, C-1..C-6).

One-time owner-run backfill filling chart history strictly before each coin's first
live point (at most 365 days back). Every committed row has `backfilled=True` so
`registry.clean_rows` excludes it from history gates (B5) and calibration (AC-7).
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

import httpx

from api.data import cache
from api.data.attention import (
    oi_archive_parse,
    perp_symbols,
    source_halt,
    store,
    tradeable_markets as tm,
    web_evidence,
    web_queries,
)
from api.data.pair_trading import budget, sources as pt_sources

SOURCE_ID = "binance-vision-archive"
BUDGET_HOST = "data.binance.vision"
HALT_SOURCE = "binance_vision_archive"
STORE_NAME = "perp_oi_binance"
METHOD = "binance-metrics-archive"
PROVIDER = "binance-vision"
BASE_URL = "https://data.binance.vision/data/futures/um"
MAX_DAYS = 365
REQUEST_TIMEOUT_S = 30.0
BUDGET_WAIT_TIMEOUT_S = 65.0


@dataclass(frozen=True)
class CoinBackfillResult:
    symbol: str
    status: str
    market: str = ""
    planned: int = 0
    fetched: int = 0
    written: int = 0
    skipped_404: int = 0
    errors: int = 0


@dataclass(frozen=True)
class BackfillResult:
    coins: tuple[CoinBackfillResult, ...]
    total_written: int
    total_planned: int
    stopped: str = "none"


def archive_url(market: str, day: date, *, monthly: bool) -> tuple[str, str]:
    """Return `(zip_url, csv_member_name)` matching `binance_bulk._url` for `metrics`."""
    suffix = day.strftime("%Y-%m" if monthly else "%Y-%m-%d")
    filename = f"{market}-metrics-{suffix}.csv"
    cadence = "monthly" if monthly else "daily"
    return f"{BASE_URL}/{cadence}/metrics/{market}/{filename[:-4]}.zip", filename


def archive_key(day: date, *, monthly: bool) -> str:
    return day.strftime("%Y-%m" if monthly else "%Y-%m-%d")


def _known_404_path():
    return cache.cache_root() / "attention" / STORE_NAME / "_meta" / "_oi_archive_404.json"


def _read_known_404() -> dict[str, set[str]]:
    path = _known_404_path()
    if not path.is_file():
        return {}
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(doc, dict):
        return {}
    out: dict[str, set[str]] = {}
    for market, keys in doc.items():
        if isinstance(market, str) and isinstance(keys, list):
            out[market] = {str(k) for k in keys if isinstance(k, str) and k}
    return out


def _write_known_404(mapping: Mapping[str, set[str]]) -> None:
    path = _known_404_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {m: sorted(keys) for m, keys in sorted(mapping.items()) if keys}
    cache._atomic_write_json(payload, path)


def plan_archives(
    start_day: date,
    end_day: date,
    today: date,
    *,
    existing_days: frozenset[date] = frozenset(),
    known_404: frozenset[str] = frozenset(),
) -> list[tuple[date, bool]]:
    """Return ordered `(day, is_monthly)` archive targets covering `[start_day, end_day]`.

    Skips any archive whose covered days are already in `existing_days` or whose key is in
    `known_404`. Full past months strictly before `today`'s month use monthly archives; days
    in `today`'s month use daily archives.
    """
    if start_day > end_day:
        return []
    current_month_start = today.replace(day=1)
    targets: list[tuple[date, bool]] = []

    cursor = start_day.replace(day=1)
    while cursor < current_month_start and cursor <= end_day:
        next_month = (cursor.replace(day=28) + timedelta(days=4)).replace(day=1)
        month_end = next_month - timedelta(days=1)
        cov_start = max(start_day, cursor)
        cov_end = min(end_day, month_end)
        key = archive_key(cursor, monthly=True)
        if key not in known_404:
            d_check = cov_start
            needs_month = False
            while d_check <= cov_end:
                if d_check not in existing_days:
                    needs_month = True
                    break
                d_check += timedelta(days=1)
            if needs_month:
                targets.append((cursor, True))
        cursor = next_month

    daily_start = max(start_day, current_month_start)
    d = daily_start
    while d <= end_day:
        if d not in existing_days and archive_key(d, monthly=False) not in known_404:
            targets.append((d, False))
        d += timedelta(days=1)
    return targets


def first_live_day(symbol: str) -> date | None:
    """Return the earliest non-backfilled day stored for `symbol` in `perp_oi_binance`."""
    rows = web_evidence.read_rows(STORE_NAME, symbol)
    live_days = {d for d, r in rows.items() if not r.backfilled}
    for d, _ in store.read_points(STORE_NAME, symbol):
        if d not in rows:
            live_days.add(d)
    return min(live_days) if live_days else None


def load_binance_perp_markets(today: date) -> list[str] | None:
    """Read raw Binance perp market symbols from the newest fresh `ok` venue list."""
    vdir = cache.cache_root().joinpath(*tm.MARKETS_DIR, "binance")
    if not vdir.is_dir():
        return None
    candidates: list[tuple[date, object]] = []
    for p in vdir.glob("*.json"):
        try:
            d = date.fromisoformat(p.stem)
        except ValueError:
            continue
        if d <= today:
            candidates.append((d, p))
    if not candidates:
        return None
    _, newest_path = max(candidates, key=lambda item: item[0])
    try:
        doc = json.loads(newest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(doc, dict) or doc.get("status") != "ok":
        return None
    try:
        as_of = date.fromisoformat(str(doc.get("as_of", "")))
    except ValueError:
        return None
    age = (today - as_of).days
    if age < 0 or age > tm.STALE_AFTER_DAYS:
        return None
    out: list[str] = []
    for row in doc.get("markets") or ():
        if isinstance(row, dict) and row.get("kind") == "perp":
            sym = str(row.get("symbol") or "").strip().upper()
            if sym:
                out.append(sym)
    return out


def _window_for_symbol(symbol: str, today: date, days: int) -> tuple[date, date] | None:
    clamped = max(1, min(int(days), MAX_DAYS))
    start_day = today - timedelta(days=clamped)
    cutoff = today - timedelta(days=2)  # always leave yesterday to the live collector
    first_live = first_live_day(symbol)
    end_day = min(cutoff, first_live - timedelta(days=1)) if first_live is not None else cutoff
    if start_day > end_day:
        return None
    return start_day, end_day


def backfill(
    symbols: Iterable[str],
    *,
    today: date,
    now: datetime | None = None,
    days: int = MAX_DAYS,
    client: httpx.Client | None = None,
    universe_counts: Mapping[str, int] | None = None,
    listed_markets: Iterable[str] | None = None,
    dry_run: bool = False,
    clock: Callable[[], float] | None = None,
    sleep: Callable[[float], None] | None = None,
) -> BackfillResult:
    """Backfill `perp_oi_binance` history from `data.binance.vision` for `symbols`."""
    now_utc = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    clk = clock or time.time
    slp = sleep or time.sleep

    cleaned = list(dict.fromkeys(str(s).strip().upper() for s in symbols if str(s).strip()))
    if universe_counts is None or len(universe_counts) == 0:
        return BackfillResult(
            coins=tuple(CoinBackfillResult(sym, "refused-no-universe") for sym in cleaned),
            total_written=0,
            total_planned=0,
            stopped="no-universe",
        )

    if not dry_run and not pt_sources.permits(SOURCE_ID, "collect"):
        return BackfillResult(
            coins=tuple(CoinBackfillResult(sym, "unapproved") for sym in cleaned),
            total_written=0,
            total_planned=0,
            stopped="unapproved",
        )

    listed = list(listed_markets) if listed_markets is not None else load_binance_perp_markets(today)
    if listed is None:
        return BackfillResult(
            coins=tuple(CoinBackfillResult(sym, "no-venue-list") for sym in cleaned),
            total_written=0,
            total_planned=0,
            stopped="no-venue-list",
        )

    own_client = False
    active_client = client
    if not dry_run and active_client is None:
        active_client = httpx.Client(follow_redirects=True, timeout=REQUEST_TIMEOUT_S)
        own_client = True

    coin_results: list[CoinBackfillResult] = []
    total_written = 0
    total_planned = 0
    stopped = "none"
    known_404_map = _read_known_404()
    known_404_dirty = False

    try:
        for sym in cleaned:
            if universe_counts.get(sym, 0) > 1:
                coin_results.append(CoinBackfillResult(sym, "shared-ticker"))
                continue
            resolved, rstatus = perp_symbols.resolve_status(sym, "binance", listed)
            if resolved is None:
                coin_results.append(CoinBackfillResult(sym, rstatus))
                continue

            market = resolved.native if resolved.native.endswith("USDT") else f"{resolved.native}USDT"
            window = _window_for_symbol(sym, today, days)
            if window is None:
                coin_results.append(CoinBackfillResult(sym, "up-to-date", market=market))
                continue

            start_day, end_day = window
            existing_days = frozenset(d for d, _ in store.read_points(STORE_NAME, sym))
            market_404 = frozenset(known_404_map.get(market, ()))
            targets = plan_archives(
                start_day,
                end_day,
                today,
                existing_days=existing_days,
                known_404=market_404,
            )
            if not targets:
                coin_results.append(CoinBackfillResult(sym, "up-to-date", market=market))
                continue
            total_planned += len(targets)
            if dry_run:
                coin_results.append(CoinBackfillResult(sym, "dry-run", market=market, planned=len(targets)))
                continue

            fetched = 0
            written = 0
            skipped_404 = 0
            errors = 0
            coin_stopped = False

            for target_day, is_monthly in targets:
                halted, hreason = source_halt.is_halted(HALT_SOURCE, now_utc)
                if halted:
                    stopped = hreason or "halted"
                    coin_stopped = True
                    break

                grant = budget.acquire(
                    BUDGET_HOST,
                    1,
                    caller="oi_archive",
                    timeout_s=BUDGET_WAIT_TIMEOUT_S,
                    clock=clk,
                    sleep=slp,
                )
                if isinstance(grant, budget.Refused):
                    stopped = "budget"
                    coin_stopped = True
                    break

                url, member = archive_url(market, target_day, monthly=is_monthly)
                try:
                    resp = active_client.get(
                        url,
                        headers={"User-Agent": web_queries.HONEST_USER_AGENT},
                        timeout=REQUEST_TIMEOUT_S,
                    )
                except httpx.HTTPError:
                    errors += 1
                    continue

                budget.report(BUDGET_HOST, used_weight_header=None, status=resp.status_code, clock=clk)
                if resp.status_code in (418, 429):
                    reason = f"http-{resp.status_code}"
                    source_halt.halt(HALT_SOURCE, now_utc, reason=reason)
                    stopped = reason
                    coin_stopped = True
                    break
                if resp.status_code == 404:
                    skipped_404 += 1
                    known_404_map.setdefault(market, set()).add(archive_key(target_day, monthly=is_monthly))
                    known_404_dirty = True
                    continue
                if resp.status_code != 200:
                    errors += 1
                    continue

                fetched += 1
                try:
                    parsed_days = oi_archive_parse.parse_archive_zip(
                        resp.content, member, market, scale=resolved.scale,
                    )
                except ValueError:
                    errors += 1
                    continue

                commit_rows = [
                    (
                        d.day,
                        d.oi_usd,
                        True,
                        PROVIDER,
                        {"base_oi": d.base_oi, "scale": d.scale},
                    )
                    for d in parsed_days
                    if start_day <= d.day <= end_day
                ]
                if commit_rows:
                    written += web_evidence.commit_points(
                        STORE_NAME, sym, commit_rows, now=now_utc, method=METHOD, positive=True,
                    )

            total_written += written
            status = f"stopped-{stopped}" if coin_stopped else "ok"
            coin_results.append(
                CoinBackfillResult(
                    symbol=sym,
                    status=status,
                    market=market,
                    planned=len(targets),
                    fetched=fetched,
                    written=written,
                    skipped_404=skipped_404,
                    errors=errors,
                )
            )
            if coin_stopped:
                break
    finally:
        if known_404_dirty:
            _write_known_404(known_404_map)
        if own_client and active_client is not None:
            active_client.close()

    return BackfillResult(
        coins=tuple(coin_results),
        total_written=total_written,
        total_planned=total_planned,
        stopped=stopped,
    )
