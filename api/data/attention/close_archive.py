"""Daily close archive (`close_1d` store) for label calibration (AC-13, FR-21, PL-7, PL-17)."""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Iterable, Mapping
from datetime import date, datetime, timedelta, timezone

import pandas as pd

from api.data import cache
from api.data.attention import store, universe_pit, web_evidence
from api.data.pair_trading import bar_store, identity

CLOSE_TIERS = ("ohlcv", "pair_bars", "fetch")
FETCH_ENABLED = True
SEED_DAYS = 120
COVERAGE_LOOKBACK_DAYS = 120

TIER1_VENUES: dict[str, tuple[str, str, str]] = {
    "binance": ("binance", "spot", "USDT"),
    "binance_spot": ("binance", "spot", "USDT"),
    "binance-spot": ("binance", "spot", "USDT"),
    "binance_futures": ("binance", "perp", "USDT"),
    "binance-usdm": ("binance", "perp", "USDT"),
    "bybit": ("bybit", "spot", "USDT"),
    "bybit_spot": ("bybit", "spot", "USDT"),
    "bybit-spot": ("bybit", "spot", "USDT"),
    "bybit-linear": ("bybit", "perp", "USDT"),
    "hyperliquid": ("hyperliquid", "perp", "USDC"),
    "hyperliquid-perp": ("hyperliquid", "perp", "USDC"),
    "bitstamp": ("bitstamp", "spot", "USD"),
    "bitstamp-spot": ("bitstamp", "spot", "USD"),
    "kraken": ("kraken", "spot", "USD"),
    "kraken-spot": ("kraken", "spot", "USD"),
    "coinbase": ("coinbase", "spot", "USD"),
    "okx": ("okx", "spot", "USDT"),
}

TIER2_VENUES: dict[str, tuple[str, str]] = {
    "binance-spot": ("binance", "spot"),
    "binance-usdm": ("binance", "perp"),
    "bybit-spot": ("bybit", "spot"),
    "bybit-linear": ("bybit", "perp"),
    "hyperliquid-perp": ("hyperliquid", "perp"),
    "bitstamp-spot": ("bitstamp", "spot"),
    "kraken-spot": ("kraken", "spot"),
}


def provider_tag(venue: str, kind: str, quote: str) -> str:
    """Canonical `<venue>-<kind>:<quote>` identity across all three archive tiers."""
    return f"{venue}-{kind}:{quote}"


def tier1_tag(source: str | None, notes: list[str] | None = None) -> str | None:
    """Map an OHLCV `source` column string to its canonical provider tag, or None."""
    key = str(source or "").strip().lower()
    entry = TIER1_VENUES.get(key)
    if entry is None:
        if notes is not None:
            notes.append(f"unmapped tier1 source: {source!r}")
        return None
    return provider_tag(*entry)


def tier2_tag(source_id: str | None, quote: str | None, notes: list[str] | None = None) -> str | None:
    """Map a pair-trading `source_id` and verified `Market.quote` to a canonical provider tag."""
    key = str(source_id or "").strip()
    entry = TIER2_VENUES.get(key)
    if entry is None or not quote:
        if notes is not None:
            notes.append(f"unmapped tier2 source_id: {source_id!r}")
        return None
    return provider_tag(entry[0], entry[1], str(quote))


def same_provider_pair(
    ev_rows: Mapping[date, web_evidence.EvidenceRow],
    t: date,
    horizon: int,
) -> bool:
    """True iff both `t` and `t + horizon` have rows from the same non-empty provider tag."""
    r0 = ev_rows.get(t)
    r1 = ev_rows.get(t + timedelta(days=horizon))
    if r0 is None or r1 is None or not r0.source or not r1.source:
        return False
    return r0.source == r1.source


def scored_symbols(
    today: date,
    *,
    eligible_symbols: Iterable[str] | None = None,
) -> list[str]:
    """Return sorted unique uppercase scored symbols, always including BTC."""
    syms = {str(s).strip().upper() for s in (eligible_symbols or ()) if str(s).strip()}
    syms.add("BTC")
    return sorted(syms)


def from_ohlcv(
    sym: str,
    today: date,
    *,
    notes: list[str] | None = None,
) -> dict[date, tuple[float, str]]:
    """Tier 1: read plain-symbol 1d OHLCV cache rows strictly before `today`."""
    df = cache.read_ohlcv(sym.upper(), "1d")
    if df.empty:
        return {}
    cutoff = today - timedelta(days=SEED_DAYS)
    out: dict[date, tuple[float, str]] = {}
    for _, row in df.iterrows():
        ts = row["timestamp"]
        d = ts.date() if hasattr(ts, "date") else date.fromisoformat(str(ts)[:10])
        if d >= today or d < cutoff:
            continue
        close = float(row["close"])
        if not math.isfinite(close) or close <= 0.0:
            continue
        tag = tier1_tag(row.get("source"), notes)
        if tag is None:
            continue
        out[d] = (close, tag)
    return out


def from_pair_bars(
    coin_id: str | None,
    sym: str,
    today: date,
    *,
    notes: list[str] | None = None,
) -> dict[date, tuple[float, str]]:
    """Tier 2: read verified 1d bars from pair_trading bar_store."""
    if not coin_id:
        return {}
    primary = bar_store.primary_series(coin_id, "1d")
    if primary is None:
        return {}
    source_id, _ = primary
    mkt = identity.verified_market(coin_id, source_id)
    if mkt is None:
        return {}
    tag = tier2_tag(source_id, mkt.quote, notes)
    if tag is None:
        return {}
    cutoff = today - timedelta(days=SEED_DAYS)
    start_dt = datetime(cutoff.year, cutoff.month, cutoff.day, tzinfo=timezone.utc)
    end_dt = datetime(today.year, today.month, today.day, tzinfo=timezone.utc)
    bs = bar_store.read_bars(coin_id, "1d", start_dt, end_dt, source_id=source_id, now=end_dt)
    df = getattr(bs, "bars", None)
    if df is None or df.empty:
        return {}
    out: dict[date, tuple[float, str]] = {}
    for _, row in df.iterrows():
        ts = row["ts_open"]
        d = ts.date() if hasattr(ts, "date") else date.fromisoformat(str(ts)[:10])
        if d >= today or d < cutoff:
            continue
        close = float(row["close"])
        if not math.isfinite(close) or close <= 0.0:
            continue
        out[d] = (close, tag)
    return out


def archive_day(
    today: date,
    symbols: Iterable[str] | None = None,
    now: datetime | None = None,
    *,
    coin_ids: Mapping[str, str] | None = None,
    client=None,
    sleep=None,
    universe_counts: Mapping[str, int] | None = None,
) -> dict:
    """Archive completed UTC daily closes into `close_1d` (first write wins)."""
    now = now or datetime.now(timezone.utc)
    yesterday = today - timedelta(days=1)
    cutoff = today - timedelta(days=SEED_DAYS)
    target_syms = scored_symbols(today, eligible_symbols=symbols)
    cid_map = {k.upper(): v for k, v in (coin_ids or {}).items()}

    written_total = 0
    tier_counts = {"ohlcv": 0, "pair_bars": 0, "fetch": 0}
    missing: list[str] = []
    notes: list[str] = []

    fetch_mod = None
    spot_symbols: dict[str, frozenset[str]] | None = None
    if "fetch" in CLOSE_TIERS and FETCH_ENABLED:
        from api.data.attention import close_fetch as fetch_mod

        spot_symbols = {
            venue: fetch_mod.venue_spot_symbols(venue, today)
            for venue in ("binance", "bybit")
        }

    for sym in target_syms:
        existing_pts = {d for d, _ in store.read_points("close_1d", sym)}
        existing_rows = web_evidence.read_rows("close_1d", sym)
        live_days = [d for d, r in existing_rows.items() if not r.backfilled]
        first_live_day = min(live_days) if live_days else None
        preferred_provider = (
            existing_rows[max(existing_rows)].source if existing_rows else None
        )

        ohlcv_map = from_ohlcv(sym, today, notes=notes) if "ohlcv" in CLOSE_TIERS else {}
        pair_map = (
            from_pair_bars(cid_map.get(sym), sym, today, notes=notes)
            if "pair_bars" in CLOSE_TIERS
            else {}
        )

        chosen: dict[date, tuple[float, str, str]] = {}
        overlap_ref: dict[date, float] = {}
        for d in sorted(set(ohlcv_map) | set(pair_map)):
            if not (cutoff <= d < today):
                continue
            if d in existing_pts:
                continue
            if first_live_day is not None and d < yesterday and d >= first_live_day:
                continue
            o_hit = ohlcv_map.get(d)
            p_hit = pair_map.get(d)
            if preferred_provider:
                if o_hit and o_hit[1] == preferred_provider:
                    chosen[d] = (o_hit[0], o_hit[1], "ohlcv")
                    overlap_ref[d] = o_hit[0]
                    continue
                if p_hit and p_hit[1] == preferred_provider:
                    chosen[d] = (p_hit[0], p_hit[1], "pair_bars")
                    overlap_ref[d] = p_hit[0]
                    continue
            if o_hit:
                chosen[d] = (o_hit[0], o_hit[1], "ohlcv")
                overlap_ref[d] = o_hit[0]
            elif p_hit:
                chosen[d] = (p_hit[0], p_hit[1], "pair_bars")
                overlap_ref[d] = p_hit[0]

        for d, row in existing_rows.items():
            if cutoff <= d < today:
                overlap_ref[d] = row.value

        needed_for_fetch = [
            yesterday - timedelta(days=i)
            for i in range(SEED_DAYS)
            if (yesterday - timedelta(days=i)) not in existing_pts
            and (yesterday - timedelta(days=i)) not in chosen
            and not (
                first_live_day is not None
                and (yesterday - timedelta(days=i)) < yesterday
                and (yesterday - timedelta(days=i)) >= first_live_day
            )
        ]
        if fetch_mod is not None and needed_for_fetch:
            fetched = fetch_mod.fetch_missing_closes(
                sym,
                today,
                needed_for_fetch,
                overlap_ref,
                client=client,
                sleep=sleep,
                universe_counts=universe_counts,
                spot_symbols=spot_symbols,
                notes=notes,
            )
            for d, (close, tag) in fetched.items():
                if d not in existing_pts and d not in chosen and cutoff <= d < today:
                    chosen[d] = (close, tag, "fetch")

        tier_methods = {"ohlcv": "ohlcv-cache", "pair_bars": "pair-bars", "fetch": "spot-fetch"}
        by_tier: dict[str, list[tuple[date, float, bool, str, None]]] = {}
        for d in sorted(chosen):
            close, tag, tier_name = chosen[d]
            backfilled = d < yesterday
            by_tier.setdefault(tier_name, []).append((d, close, backfilled, tag, None))

        for tier_name, group_rows in by_tier.items():
            n = web_evidence.commit_points(
                "close_1d",
                sym,
                group_rows,
                now=now,
                method=tier_methods[tier_name],
                positive=True,
            )
            written_total += n
            tier_counts[tier_name] += n

        if yesterday not in existing_pts and yesterday not in chosen:
            missing.append(sym)

    return {
        "written": written_total,
        "tiers": tier_counts,
        "missing": missing,
        "notes": notes,
    }


def _default_close_reader(sym: str) -> tuple[set[date], dict[date, web_evidence.EvidenceRow]]:
    pts = {d for d, _ in store.read_points("close_1d", sym)}
    rows = web_evidence.read_rows("close_1d", sym)
    return pts, rows


def _scored_symbols_for_day(day: date) -> list[str]:
    p = universe_pit.pit_path(day.isoformat())
    if p.exists():
        try:
            df = pd.read_parquet(p)
            if not df.empty and "state" in df.columns and "symbol" in df.columns:
                return sorted({str(s).upper() for s in df.loc[df["state"] == "member", "symbol"]})
        except (OSError, ValueError):
            pass
    sig_dir = cache.cache_root() / "attention" / "signals"
    for p in sorted(sig_dir.glob(f"{day.isoformat()}_w*.json")):
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
            rows = rec.get("rows") or []
            return sorted({str(r["symbol"]).upper() for r in rows if r.get("symbol")})
        except (OSError, ValueError, KeyError):
            continue
    return []


def coverage_report(
    day: date,
    horizons: Iterable[int] = (3, 7, 14, 30),
    *,
    reader: Callable[[str], tuple[set[date], dict[date, web_evidence.EvidenceRow]]] | None = None,
    tier_counts: Mapping[str, int] | None = None,
) -> dict:
    """Compute per-horizon close coverage over scored coin-days inside the 120-day lookback."""
    yesterday = day - timedelta(days=1)
    read_fn = reader or _default_close_reader
    h_list = [int(h) for h in horizons]

    day_syms: list[tuple[date, list[str]]] = []
    all_syms: set[str] = set()
    for offset in range(COVERAGE_LOOKBACK_DAYS):
        d = yesterday - timedelta(days=offset)
        syms = _scored_symbols_for_day(d)
        if syms:
            day_syms.append((d, syms))
            all_syms.update(syms)

    cache_by_sym = {sym: read_fn(sym) for sym in sorted(all_syms)}

    total_pts = 0
    live_pts = 0
    for pts, rows in cache_by_sym.values():
        for d in pts:
            r = rows.get(d)
            if r is not None:
                total_pts += 1
                if not r.backfilled:
                    live_pts += 1
    live_share = (live_pts / total_pts) if total_pts > 0 else 0.0

    horizons_out: dict[int, dict[str, int]] = {}
    missing_symbols: set[str] = set()
    for h in h_list:
        total = 0
        covered = 0
        for d, syms in day_syms:
            target = d + timedelta(days=h)
            if target > yesterday:
                continue
            for sym in syms:
                total += 1
                pts, rows = cache_by_sym[sym]
                if d in pts and target in pts and same_provider_pair(rows, d, h):
                    covered += 1
                else:
                    missing_symbols.add(sym)
        horizons_out[h] = {"covered": covered, "total": total}

    return {
        "as_of": yesterday.isoformat(),
        "horizons": horizons_out,
        "live_share": live_share,
        "missing_symbols": sorted(missing_symbols),
        "tiers": dict(tier_counts or {}),
    }


def calibration_allowed(report: Mapping) -> dict[int, bool]:
    """Per-horizon 95% coverage gate using exact integer arithmetic (`covered * 20 >= total * 19` and `total > 0`)."""
    out: dict[int, bool] = {}
    for h, stats in (report.get("horizons") or {}).items():
        total = int(stats.get("total", 0))
        covered = int(stats.get("covered", 0))
        out[int(h)] = total > 0 and covered * 20 >= total * 19
    return out
