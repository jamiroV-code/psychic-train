"""Adapter & job bindings for `FreshnessSupervisor`.

Binds every dataset in `api.data.dataset_registry.REGISTRY` (including
`direction_workbench`), syncs `route_source.json` into `supervisor_heartbeat`,
bridges `collect_perp` on worker threads (never FastAPI's event loop), and
provides read-only `gh_snapshot_sync` via `httpx(follow_redirects=False)`.
"""
from __future__ import annotations

import json
import logging
import os
import re
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import httpx
import pandas as pd

from api.data import (
    cache,
    ccxt_adapter,
    defillama_adapter,
    equities_refresh,
    equities_store,
    etf_flows_adapter,
    fred_adapter,
    htf_store,
    liqtide_adapter,
    refresh_worker,
    spot_volume_refresh,
    staging_quarantine,
)
from api.data.freshness import as_utc, iso_z as legacy_iso_z
from api.data.freshness_supervisor import DatasetRunResult, JobContext
from api.data.perp import paths as perp_paths
from api.data.supervisor_store import SupervisorStore, iso_z, parse_utc, utc_now
from api.data.telegram_notifier import TelegramNotifier

logger = logging.getLogger(__name__)

ENV_GH_SNAPSHOT_URL = "SCREENER_GH_SNAPSHOT_URL"
GH_SNAPSHOT_MAX_BYTES = 2 * 1024 * 1024
_SAFE_KEY_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _subsource_row(subsource_id: str, status: str, reason: str | None = None, last_bar: str | None = None) -> dict[str, Any]:
    return {"subsource_id": subsource_id, "status": status, "reason": reason, "last_bar_utc": last_bar}


def _fetch_pair(sym: str, tf: str) -> tuple[bool, pd.Timestamp | None, dict[str, Any]]:
    """One planned pair: (counts as ok, newest bar, its sub-source row). A result with note `audit:<check>` counts as
    failed (Step R, P14): its batch was refused, or rows were refused and the newest bar left is too old."""
    sid = f"{sym}/{tf}"
    res = refresh_worker._default_fetch(sym, tf)
    st = str(getattr(res, "status", "unavailable"))
    note = getattr(res, "note", None)
    audit_failed = isinstance(note, str) and note.startswith("audit:")
    df = getattr(res, "df", None)
    ts = None
    if df is not None and not df.empty and "timestamp" in df.columns:
        ts = as_utc(df["timestamp"].iloc[-1])
    last = legacy_iso_z(ts) if ts is not None else None
    if st in ("ok", "stale") and not audit_failed:
        if tf == "1d":
            refresh_worker._default_fetch(sym, "1w")
        return True, ts, _subsource_row(sid, "current" if st == "ok" else "warning", None if st == "ok" else "stale", last)
    has_data = ts is not None
    reason = note if audit_failed else st
    return False, ts, _subsource_row(sid, "warning" if has_data else "unavailable", reason, last)


def _ohlcv_run_symbols(
    ctx: JobContext,
    *,
    symbols: list[str],
    timeframes: tuple[str, ...],
    fixed_timeframe: str | None = None,
) -> DatasetRunResult:
    ccxt_adapter.retry_markets_if_latched()
    if fixed_timeframe is not None:
        if ctx.symbols:
            plan = sorted({(sym, fixed_timeframe) for sym, _ in ctx.symbols})
        else:
            plan = [(sym, fixed_timeframe) for sym in symbols]
    elif ctx.symbols:
        plan = [(sym, tf or "1d") for sym, tf in ctx.symbols]
    else:
        plan = [(sym, tf) for sym in symbols for tf in timeframes]

    ok = failed = skipped = 0
    latest_ts: pd.Timestamp | None = None
    rows: list[dict[str, Any]] = []
    for sym, tf in plan:
        now_pd = ccxt_adapter._now()
        if not ctx.force and refresh_worker.pair_is_fresh(sym, tf, now_pd):
            skipped += 1
            try:
                _, cached_ts = cache.ohlcv_footer_stats(sym, tf)
                if cached_ts is not None and (latest_ts is None or cached_ts > latest_ts):
                    latest_ts = cached_ts
            except Exception:
                pass
            continue
        try:
            pair_ok, ts, row = _fetch_pair(sym, tf)
            rows.append(row)
            if pair_ok:
                ok += 1
                if ts is not None and (latest_ts is None or ts > latest_ts):
                    latest_ts = ts
            else:
                failed += 1
        except Exception as exc:
            logger.warning("ohlcv job %s %s failed: %s", sym, tf, type(exc).__name__)
            failed += 1
            rows.append(_subsource_row(f"{sym}/{tf}", "unavailable", "error"))
    known = None if ctx.symbols else tuple(f"{sym}/{tf}" for sym, tf in plan)

    if latest_ts is None:
        for sym, tf in plan:
            try:
                _, cached_ts = cache.ohlcv_footer_stats(sym, tf)
                if cached_ts is not None and (latest_ts is None or cached_ts > latest_ts):
                    latest_ts = cached_ts
            except Exception:
                pass
    last_bar = legacy_iso_z(latest_ts) if latest_ts is not None else None
    if failed == 0:
        return DatasetRunResult(
            status="current", last_bar_utc=last_bar, updated=(ok > 0 or ctx.force),
            subsources=rows, known_subsource_ids=known,
        )
    if ok > 0 or skipped > 0:
        return DatasetRunResult(
            status="warning",
            reason="partial_symbol_failure",
            last_bar_utc=last_bar,
            updated=(ok > 0),
            subsources=rows,
            known_subsource_ids=known,
        )
    return DatasetRunResult(
        status="unavailable",
        reason="network_error",
        error_code="network_error",
        last_bar_utc=last_bar,
        updated=True,
        subsources=rows,
        known_subsource_ids=known,
    )


def run_screener_ohlcv(ctx: JobContext) -> DatasetRunResult:
    if ctx.symbols:
        coins = sorted({s for s, _ in ctx.symbols})
        return _ohlcv_run_symbols(ctx, symbols=coins, timeframes=refresh_worker.TICK_TIMEFRAMES)

    try:
        wl = list(refresh_worker._default_symbols())
    except Exception:
        wl = []
    coins = sorted({s.upper() for s in wl} | set(refresh_worker.BENCHMARK_SYMBOLS))
    try:
        extra = sorted({c.upper() for c in refresh_worker._default_universe()} - set(coins))
    except Exception:
        extra = []

    ccxt_adapter.retry_markets_if_latched()
    plan = [(s, tf) for s in coins for tf in refresh_worker.TICK_TIMEFRAMES]
    plan.extend((s, "1d") for s in extra)

    ok = failed = skipped = 0
    latest_ts: pd.Timestamp | None = None
    rows: list[dict[str, Any]] = []
    for sym, tf in plan:
        now_pd = ccxt_adapter._now()
        check_pd = now_pd if ctx.force else (now_pd + pd.Timedelta(seconds=150))
        if not ctx.force and refresh_worker.pair_is_fresh(sym, tf, check_pd):
            skipped += 1
            try:
                _, cached_ts = cache.ohlcv_footer_stats(sym, tf)
                if cached_ts is not None and (latest_ts is None or cached_ts > latest_ts):
                    latest_ts = cached_ts
            except Exception:
                pass
            continue
        try:
            pair_ok, ts, row = _fetch_pair(sym, tf)
            rows.append(row)
            if pair_ok:
                ok += 1
                if ts is not None and (latest_ts is None or ts > latest_ts):
                    latest_ts = ts
            else:
                failed += 1
        except Exception as exc:
            logger.warning("screener_ohlcv %s %s failed: %s", sym, tf, type(exc).__name__)
            failed += 1
            rows.append(_subsource_row(f"{sym}/{tf}", "unavailable", "error"))
    known = tuple(f"{sym}/{tf}" for sym, tf in plan)

    if latest_ts is None:
        for sym, tf in plan:
            try:
                _, cached_ts = cache.ohlcv_footer_stats(sym, tf)
                if cached_ts is not None and (latest_ts is None or cached_ts > latest_ts):
                    latest_ts = cached_ts
            except Exception:
                pass
    last_bar = legacy_iso_z(latest_ts) if latest_ts is not None else None

    # Update bridged legacy worker stats if installed.
    bridge = refresh_worker.current_worker()
    if bridge is not None and hasattr(bridge, "_record_supervisor_tick"):
        bridge._record_supervisor_tick(ctx.now_utc, ok=ok, failed=failed)

    if failed == 0:
        return DatasetRunResult(
            status="current", last_bar_utc=last_bar, updated=(ok > 0 or ctx.force),
            subsources=rows, known_subsource_ids=known,
        )
    if ok > 0 or skipped > 0:
        return DatasetRunResult(
            status="warning",
            reason="partial_symbol_failure",
            last_bar_utc=last_bar,
            updated=(ok > 0),
            subsources=rows,
            known_subsource_ids=known,
        )
    return DatasetRunResult(
        status="unavailable",
        reason="network_error",
        error_code="network_error",
        last_bar_utc=last_bar,
        updated=True,
        subsources=rows,
        known_subsource_ids=known,
    )


def run_btc_1d(ctx: JobContext) -> DatasetRunResult:
    return _ohlcv_run_symbols(ctx, symbols=["BTC"], timeframes=("1d",), fixed_timeframe="1d")


def run_eth_1d(ctx: JobContext) -> DatasetRunResult:
    return _ohlcv_run_symbols(ctx, symbols=["ETH"], timeframes=("1d",), fixed_timeframe="1d")


def run_equities_bars(ctx: JobContext) -> DatasetRunResult:
    if ctx.symbols:
        tickers = sorted({s for s, _ in ctx.symbols})
    else:
        try:
            tickers = list(equities_store.load_tickers())
        except Exception:
            tickers = []

    started = ctx.now_utc
    ok = failed = 0
    rows: list[dict[str, Any]] = []
    for ticker in tickers:
        result = equities_refresh.refresh_ticker(ticker)
        st = result.get("status") if isinstance(result, dict) else getattr(result, "status", None)
        if st in ("ok", "stale"):
            ok += 1
            rows.append(_subsource_row(ticker, "current" if st == "ok" else "warning", None if st == "ok" else "stale"))
        else:
            failed += 1
            reason = result.get("reason") if isinstance(result, dict) else getattr(result, "reason", None)
            # Plan status table: a failed fetch is `warning` while bars are stored, `unavailable` only without any.
            status = "warning" if _ticker_has_bars(ticker, ctx.now_utc) else "unavailable"
            rows.append(_subsource_row(ticker, status, str(reason or st or "error")))
    known = None if ctx.symbols else tuple(tickers)

    finished = utc_now()
    bridge = equities_refresh.current_worker()
    if bridge is not None and hasattr(bridge, "_record_supervisor_tick"):
        bridge._record_supervisor_tick(started, finished, ok=ok, failed=failed)

    last_bar: str | None = None
    if tickers:
        try:
            from api.data import equities_prices

            latest_dates = []
            for ticker in tickers:
                snap = equities_prices.read_ticker(ticker, ctx.now_utc)
                df = snap.frames.get("1d")
                if df is not None and not df.empty and "timestamp" in df.columns:
                    ts = as_utc(df["timestamp"].iloc[-1])
                    if ts is not None:
                        latest_dates.append(ts)
            if latest_dates:
                last_bar = legacy_iso_z(max(latest_dates))
        except Exception:
            last_bar = None

    if not tickers or failed == 0:
        return DatasetRunResult(
            status="current", last_bar_utc=last_bar, updated=(ok > 0 or ctx.force), skip_breaker=(not tickers),
            subsources=rows, known_subsource_ids=known,
        )
    if ok > 0:
        return DatasetRunResult(
            status="warning", reason="partial_ticker_failure", last_bar_utc=last_bar, updated=(ok > 0),
            subsources=rows, known_subsource_ids=known,
        )
    return DatasetRunResult(
        status="unavailable",
        reason="network_error",
        error_code="network_error",
        last_bar_utc=last_bar,
        updated=True,
        subsources=rows,
        known_subsource_ids=known,
    )


def _ticker_has_bars(ticker: str, now: datetime) -> bool:
    """Any stored bar of any source for this ticker (the frames the equities page would serve)."""
    try:
        from api.data import equities_prices

        snapshot = equities_prices.read_ticker(ticker, now=pd.Timestamp(now))
        return any(df is not None and not df.empty for df in snapshot.frames.values())
    except Exception:
        return False


def run_fred_liquidity(ctx: JobContext) -> DatasetRunResult:
    series_ids = (
        fred_adapter.WALCL,
        fred_adapter.TGA_WEDNESDAY,
        fred_adapter.TGA,
        fred_adapter.RRP,
        fred_adapter.BROAD_DOLLAR,
    )
    results = [fred_adapter.fetch_series(sid, store=ctx.store, now_utc=ctx.now_utc) for sid in series_ids]
    statuses = [r.status for r in results]
    rows = [
        _subsource_row(
            r.series_id,
            {"ok": "current", "stale": "warning"}.get(r.status, "unavailable"),
            None if r.status == "ok" else r.status,
            legacy_iso_z(pd.Timestamp(r.df["date"].max())) if r.df is not None and not r.df.empty and "date" in r.df.columns else None,
        )
        for r in results
    ]
    known = tuple(series_ids)
    last_dates = [
        pd.Timestamp(r.df["date"].max())
        for r in results
        if r.df is not None and not r.df.empty and "date" in r.df.columns
    ]
    last_bar = legacy_iso_z(max(last_dates)) if last_dates else None
    if all(s == "ok" for s in statuses):
        return DatasetRunResult(
            status="current", last_bar_utc=last_bar, updated=True, subsources=rows, known_subsource_ids=known
        )
    if any(s in ("ok", "stale") for s in statuses):
        return DatasetRunResult(
            status="warning", reason="fred_partial_stale", last_bar_utc=last_bar, updated=True,
            subsources=rows, known_subsource_ids=known,
        )
    return DatasetRunResult(
        status="unavailable",
        reason="network_error",
        error_code="network_error",
        last_bar_utc=last_bar,
        subsources=rows,
        known_subsource_ids=known,
    )


def run_defillama_stablecoins(ctx: JobContext) -> DatasetRunResult:
    res = defillama_adapter.fetch_stablecoin_supply()
    last_bar = None
    if res.df is not None and not res.df.empty:
        last_bar = legacy_iso_z(pd.Timestamp(res.df["date"].max()))
    if res.status == "ok":
        return DatasetRunResult(status="current", last_bar_utc=last_bar, updated=True)
    if res.status == "stale":
        return DatasetRunResult(status="warning", reason="stale_cache", last_bar_utc=last_bar, updated=True)
    return DatasetRunResult(status="unavailable", reason="network_error", error_code="network_error")


def run_liqtide(ctx: JobContext) -> DatasetRunResult:
    payload = liqtide_adapter.fetch_latest()
    etf_res = etf_flows_adapter.fetch_btc_spot_flows()
    history = cache.read_liqtide_history()
    observed = [str(d) for d in history["date"].tolist()] if history is not None and not history.empty else []
    window_start = min(observed) if observed else None
    window_end = (ctx.now_utc.date() - timedelta(days=1)).isoformat()
    last_bar = (
        f"{payload.date}T00:00:00Z"
        if payload.date
        else (f"{max(observed)}T00:00:00Z" if observed else None)
    )

    # The arithmetic verifier formerly run by liqtide-snapshot.yml: a fresh payload whose published index does
    # not match its own components/weights is archived but flagged (warning, so the digest and /system show it).
    if payload.status == "ok" and payload.raw is not None:
        from api.scripts.snapshot_liqtide import check_arithmetic

        if check_arithmetic(payload.raw):
            return DatasetRunResult(
                status="warning",
                reason="liqtide_arithmetic_mismatch",
                last_bar_utc=last_bar,
                observed_dates=observed,
                gap_window_start=window_start,
                gap_window_end=window_end,
                updated=True,
            )
    if payload.status == "ok" and etf_res.status in ("ok", "stale"):
        return DatasetRunResult(
            status="current",
            last_bar_utc=last_bar,
            observed_dates=observed,
            gap_window_start=window_start,
            gap_window_end=window_end,
            updated=True,
        )
    if payload.status in ("ok", "stale"):
        return DatasetRunResult(
            status="warning",
            reason="stale_archive" if payload.status == "stale" else "etf_flows_unavailable",
            last_bar_utc=last_bar,
            observed_dates=observed,
            gap_window_start=window_start,
            gap_window_end=window_end,
            updated=True,
        )
    return DatasetRunResult(
        status="unavailable",
        reason="network_error",
        error_code="network_error",
        last_bar_utc=last_bar,
        observed_dates=observed,
        gap_window_start=window_start,
        gap_window_end=window_end,
    )


def run_regime_composite(ctx: JobContext) -> DatasetRunResult:
    from api.analytics.regime import components

    with fred_adapter.cached_reads_only(), defillama_adapter.cached_reads_only(), etf_flows_adapter.cached_reads_only():
        result = components.build_regime_components()

    if result.reproduced is not None and not result.reproduced.empty:
        last_bar = legacy_iso_z(pd.Timestamp(result.reproduced["date"].max()))
        degraded = [c.spec.id for c in result.components if c.status in ("stale", "unavailable")]
        if degraded:
            return DatasetRunResult(status="warning", reason="component_degraded", last_bar_utc=last_bar, updated=True)
        return DatasetRunResult(status="current", last_bar_utc=last_bar, updated=True)
    return DatasetRunResult(status="unavailable", reason="insufficient_components", skip_breaker=True)


def _cached_htf_last_bar() -> str | None:
    try:
        ev = htf_store.read_evidence()
    except Exception:
        return None
    if ev and ev.get("data_day"):
        return f"{ev['data_day']}T00:00:00Z"
    return None


def run_htf_evidence(ctx: JobContext) -> DatasetRunResult:
    from api.scripts import refresh_htf

    try:
        out = refresh_htf.refresh(resume_providers=True, store=ctx.store)
        data_day = out.get("data_day")
        last_bar = f"{data_day}T00:00:00Z" if data_day else _cached_htf_last_bar()
        status = "current" if out.get("status") == "ok" else "warning"
        return DatasetRunResult(status=status, last_bar_utc=last_bar, updated=True)
    except htf_store.StoreError as exc:
        msg = str(exc).lower()
        action = "inspect-schema-drift" if "method changed" in msg or "reconciliation" in msg else None
        cached_last = _cached_htf_last_bar()
        return DatasetRunResult(
            status="warning" if cached_last is not None else "unavailable",
            reason="schema_drift" if action else "store_error",
            last_bar_utc=cached_last,
            action_required=action,
            error_code="schema_drift" if action else "malformed_payload",
            skip_breaker=True,
        )
    except Exception as exc:
        msg = str(exc).lower()
        budget = ctx.store.get_budget("bg-etf")
        cached_last = _cached_htf_last_bar()
        if "budget" in msg or "throttled" in msg or "429" in msg:
            unlock = budget["unlock_at_utc"] if budget else None
            return DatasetRunResult(
                status="warning" if cached_last is not None else "unavailable",
                reason="budget_locked",
                last_bar_utc=cached_last,
                budget_unlock_utc=unlock,
                next_attempt_utc=unlock,
                skip_breaker=True,
            )
        return DatasetRunResult(
            status="unavailable",
            reason="network_error",
            error_code="network_error",
            last_bar_utc=cached_last,
        )


def run_pairs_cointegration(ctx: JobContext) -> DatasetRunResult:
    from api.analytics.cointegration import pairs_response

    summary = pairs_response.recompute_if_needed()
    table = pairs_response.read_table()
    if table.computation_status == "fresh":
        return DatasetRunResult(status="current", last_bar_utc=table.computed_at, updated=(summary is not None))
    if table.computation_status == "stale":
        return DatasetRunResult(status="warning", reason="pairs_stale", last_bar_utc=table.computed_at, updated=(summary is not None))
    return DatasetRunResult(status="unavailable", reason="results_unavailable", skip_breaker=True)


def _latest_narrative_bar_utc() -> str | None:
    root = cache.cache_root() / "narrative"
    if not root.is_dir():
        return None
    dates: list[str] = []
    for src in ("pytrends", "pytrends-blended", "reddit", "coingecko-narrative"):
        src_dir = root / src
        if not src_dir.is_dir():
            continue
        for p in src_dir.glob("*.parquet"):
            try:
                df = cache.read_narrative_series(src, p.stem)
                if not df.empty and "date" in df.columns:
                    val = str(df["date"].dropna().astype(str).max())[:10]
                    if _DATE_RE.fullmatch(val):
                        dates.append(val)
            except Exception:
                continue
    ex_dir = root / "exchange"
    if ex_dir.is_dir():
        for p in ex_dir.glob("*.parquet"):
            try:
                df = cache.read_exchange_series(p.stem)
                if not df.empty and "date" in df.columns:
                    val = str(df["date"].dropna().astype(str).max())[:10]
                    if _DATE_RE.fullmatch(val):
                        dates.append(val)
            except Exception:
                continue
    if not dates:
        return None
    return f"{max(dates)}T00:00:00Z"


def run_narrative_proxies(ctx: JobContext) -> DatasetRunResult:
    from api.scripts import snapshot_narrative

    today = ctx.now_utc.date().isoformat()
    summaries = snapshot_narrative.run_snapshot(today=today)
    last_bar = _latest_narrative_bar_utc()
    rows = narrative_subsource_rows(summaries)
    known = tuple(r["subsource_id"] for r in rows)
    if any(s.available for s in summaries):
        all_ok = all(s.failed == 0 for s in summaries)
        return DatasetRunResult(
            status="current" if all_ok else "warning",
            reason=None if all_ok else "partial_narrative_source",
            last_bar_utc=last_bar,
            updated=True,
            subsources=rows,
            known_subsource_ids=known,
        )
    return DatasetRunResult(
        status="unavailable",
        reason="network_error",
        error_code="network_error",
        last_bar_utc=last_bar,
        subsources=rows,
        known_subsource_ids=known,
    )


def narrative_subsource_rows(summaries) -> list[dict[str, Any]]:
    """One row per narrative source (Step R, F5): which source is partial, not only that the dataset is."""
    rows = []
    for s in summaries:
        if s.failed == 0 and s.available:
            rows.append(_subsource_row(s.source, "current"))
        elif s.available:
            rows.append(_subsource_row(s.source, "warning", s.reason or f"failed {s.failed} of {s.total}"))
        else:
            rows.append(_subsource_row(s.source, "unavailable", s.reason or "unavailable"))
    return rows


def onchain_subsource_rows(summaries) -> list[dict[str, Any]]:
    """One row per on-chain series (Step R, F5: the L2BEAT partial case)."""
    rows = []
    for s in summaries:
        last = f"{s.last}T00:00:00Z" if s.last else None
        if s.ok:
            rows.append(_subsource_row(s.key, "current", None, last))
        else:
            rows.append(_subsource_row(s.key, "unavailable", s.reason or "unavailable", last))
    return rows


def _latest_attention_bar_utc() -> str | None:
    att_root = cache.cache_root() / "attention"
    if not att_root.is_dir():
        return None
    dates: list[str] = []
    seen_stores: set[str] = set()
    for _, store_name, _ in spot_volume_refresh.SOURCES.values():
        if store_name in seen_stores:
            continue
        seen_stores.add(store_name)
        sdir = att_root / store_name
        if not sdir.is_dir():
            continue
        for p in sdir.glob("*.parquet"):
            try:
                pts = spot_volume_refresh.store.read_points(store_name, p.stem)
                if pts:
                    dates.append(pts[-1][0].isoformat())
            except Exception:
                continue
    if not dates:
        return None
    return f"{max(dates)}T00:00:00Z"


def run_attention_discovery(ctx: JobContext) -> DatasetRunResult:
    from api.data.attention import venue_client, venue_status

    symbols = spot_volume_refresh._default_symbols()
    today = ctx.now_utc.date()
    report = venue_status.VenueReport()
    with venue_client.make_client() as client:
        res = spot_volume_refresh.refresh_once(
            symbols,
            today=today,
            client=client,
            sleep=lambda pace: time.sleep(float(pace)) if pace and pace > 0 else None,
            report=report,
        )
    bridge = spot_volume_refresh.current_worker()
    if bridge is not None and hasattr(bridge, "_record_supervisor_pass"):
        bridge._record_supervisor_pass(res, ctx.now_utc)

    merged = report.merge_counts(res)
    try:
        venue_status.write_status(merged, now=ctx.now_utc)
    except Exception as exc:  # noqa: BLE001 - status write failure never changes job result
        logger.warning("attention_discovery status write failed: %s", type(exc).__name__)

    total_ok = sum(int(c.get("ok", 0)) + int(c.get("skipped", 0)) for c in merged.values())
    something_failed = any(int(c.get("failed", 0)) > 0 or bool(c.get("stopped")) for c in merged.values())
    any_venue_wide = any(venue_status.is_venue_wide(c) for c in merged.values())
    last_bar = _latest_attention_bar_utc()

    # Fixed five-branch order (E1, F1, F6, F7; first match wins)
    if total_ok == 0 and something_failed:
        return DatasetRunResult(
            status="unavailable",
            reason=venue_status.build_reason(merged, prefix="network_error", include_cause_for_wide=False),
            error_code="network_error",
            last_bar_utc=last_bar,
        )
    if any_venue_wide:
        return DatasetRunResult(
            status="unavailable",
            reason=venue_status.build_reason(merged, include_cause_for_wide=True),
            error_code="network_error",
            skip_breaker=True,
            next_attempt_utc=None,
            last_bar_utc=last_bar,
        )
    if something_failed:
        return DatasetRunResult(
            status="warning",
            reason=venue_status.build_reason(merged, include_cause_for_wide=False),
            next_attempt_utc=spot_volume_refresh.next_run_after(ctx.now_utc, retry=False),
            last_bar_utc=last_bar,
            updated=True,
        )
    if symbols and total_ok == 0:
        return DatasetRunResult(
            status="warning",
            reason="no_venue_data",
            last_bar_utc=last_bar,
            updated=True,
        )
    return DatasetRunResult(status="current", last_bar_utc=last_bar, updated=True)


def run_onchain_growth(ctx: JobContext) -> DatasetRunResult:
    from api.data.chain_growth_config import CROSS_CHECK_SOURCES
    from api.scripts import snapshot_chain_growth

    summaries, _ = snapshot_chain_growth.run_snapshot(now=ctx.now_utc)
    rows = onchain_subsource_rows(summaries)
    known = tuple(r["subsource_id"] for r in rows)
    # A cross-check is only shown next to the series. When it fails, its own row says so; the series are still current.
    primary = [s for s in summaries if s.source not in CROSS_CHECK_SOURCES]
    ok_rows = [s for s in primary if s.ok]
    if ok_rows:
        last_dates = [s.last for s in ok_rows if s.last]
        last_bar = f"{max(last_dates)}T00:00:00Z" if last_dates else None
        all_ok = len(ok_rows) == len(primary)
        return DatasetRunResult(
            status="current" if all_ok else "warning",
            reason=None if all_ok else "partial_chain_failure",
            last_bar_utc=last_bar,
            updated=True,
            subsources=rows,
            known_subsource_ids=known,
        )
    return DatasetRunResult(
        status="unavailable", reason="network_error", error_code="network_error",
        subsources=rows, known_subsource_ids=known,
    )


def run_onchain_bnb(ctx: JobContext) -> DatasetRunResult:
    from api.scripts import snapshot_bnb_activity

    summaries = snapshot_bnb_activity.refresh_recent(ctx.now_utc)
    rows = onchain_subsource_rows(summaries)
    last = max((s.last for s in summaries if s.last), default=None)
    reason = next((s.reason for s in summaries if not s.ok), None)
    return DatasetRunResult(
        status="current" if reason is None else "warning" if last else "unavailable",
        reason=reason, error_code=None if reason is None else "network_error" if reason.startswith("read-failed") else None,
        last_bar_utc=f"{last}T00:00:00Z" if last else None,
        updated=reason is None,
        subsources=rows, known_subsource_ids=tuple(r["subsource_id"] for r in rows),
    )


def run_onchain_solana(ctx: JobContext) -> DatasetRunResult:
    """Reads files only: `mysite-solana.timer` counts at night."""
    from api.scripts import snapshot_solana_activity

    summaries, reason = snapshot_solana_activity.summaries(ctx.now_utc)
    rows = onchain_subsource_rows(summaries)
    last = max((s.last for s in summaries if s.last), default=None)
    return DatasetRunResult(
        status="current" if reason is None else "warning" if last else "unavailable", reason=reason,
        last_bar_utc=f"{last}T00:00:00Z" if last else None, updated=reason is None,
        subsources=rows, known_subsource_ids=tuple(r["subsource_id"] for r in rows),
    )


def _read_perp_sidecar_problems(job: str) -> list[str]:
    try:
        sidecar = perp_paths.perp_root() / f"_last_run_{job}.json"
        if not sidecar.is_file():
            return []
        doc = json.loads(sidecar.read_text(encoding="utf-8"))
        probs = doc.get("problems")
        return list(probs) if isinstance(probs, list) else []
    except Exception:
        return []


def _latest_perp_bar_utc(now: datetime) -> str | None:
    from api.data.perp import daily_store

    candidates: list[str] = []
    for sym in perp_paths.SYMBOLS:
        for venue, series_id in perp_paths.DAILY_SERIES:
            try:
                day = daily_store.last_date(venue, sym, series_id, now)
                if day is not None:
                    candidates.append(f"{day.isoformat()}T00:00:00Z")
            except Exception:
                continue
        snap_dir = perp_paths.perp_root() / "hl_snapshot" / sym
        if snap_dir.is_dir():
            for jsonl in sorted(snap_dir.glob("*.jsonl"), reverse=True):
                try:
                    lines = [ln.strip() for ln in jsonl.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip()]
                    for ln in reversed(lines):
                        try:
                            row = json.loads(ln)
                        except ValueError:
                            continue
                        ts = row.get("collected_at_utc") if isinstance(row, dict) else None
                        if isinstance(ts, str) and ts:
                            candidates.append(iso_z(ts))
                            break
                    if candidates:
                        break
                except Exception:
                    continue
    return max(candidates) if candidates else None


def run_perp_positioning(ctx: JobContext) -> DatasetRunResult:
    """Execute `collect_perp` on the supervisor's worker thread (never FastAPI's event loop)."""
    from api.scripts import collect_perp

    codes: list[int] = []
    problems: list[str] = []
    for job in ("daily", "hl-snapshot"):
        code = collect_perp.run(["--job", job], now=ctx.now_utc)
        codes.append(int(code))
        problems.extend(_read_perp_sidecar_problems(job))

    last_bar = _latest_perp_bar_utc(ctx.now_utc)
    if all(c == collect_perp.EXIT_OK for c in codes):
        return DatasetRunResult(status="current", last_bar_utc=last_bar, updated=True)
    if any(c == collect_perp.EXIT_FLAGGED for c in codes) or any(c == collect_perp.EXIT_OK for c in codes):
        has_guard = collect_perp.PROBLEM_GUARD_LEFT in problems
        return DatasetRunResult(
            status="warning",
            reason=collect_perp.PROBLEM_GUARD_LEFT if has_guard else "perp_flagged",
            action_required=collect_perp.PROBLEM_GUARD_LEFT if has_guard else None,
            last_bar_utc=last_bar,
            updated=True,
            skip_breaker=has_guard,
        )
    return DatasetRunResult(
        status="unavailable",
        reason="collection_failed",
        error_code="network_error",
        last_bar_utc=last_bar,
        updated=True,
    )


def run_direction_workbench(ctx: JobContext) -> DatasetRunResult:
    from api.analytics import direction

    try:
        snap = direction.snapshot()
        lanes = snap.get("lanes") or {}
        if snap.get("config") is None:
            return DatasetRunResult(status="current", last_bar_utc=snap.get("generated_utc"), updated=True)
        degraded = any(
            lane.get("status") in ("stale", "insufficient", "cycle-unavailable")
            for lane in lanes.values()
        )
        return DatasetRunResult(
            status="warning" if degraded else "current",
            reason="direction_lane_degraded" if degraded else None,
            last_bar_utc=snap.get("generated_utc"),
            updated=True,
        )
    except Exception:
        return DatasetRunResult(status="unavailable", reason="direction_unavailable", skip_breaker=True)


def run_direction_state(ctx: JobContext) -> DatasetRunResult:
    from api.analytics import direction_computed

    try:
        done = direction_computed.run(ctx.now_utc)
    except Exception as exc:  # noqa: BLE001 - class only: the message may hold private rules
        logger.warning("direction_state failed: %s", type(exc).__name__)
        return DatasetRunResult(status="unavailable", reason="direction_not_calculated", skip_breaker=True)
    if done.status == "waiting":
        return DatasetRunResult(status="warning", reason="waits_for_daily_bar", next_attempt_utc=done.next_utc, updated=False, skip_breaker=True)
    return DatasetRunResult(status="current", reason=done.reason, last_bar_utc=done.about, expiry_utc=done.next_utc)


def run_direction_sources(ctx: JobContext) -> DatasetRunResult:
    """The listed sources of the direction model. Apart from `direction_state`: the owner may have confirmed one of them."""
    from api.analytics import direction_listed
    from api.data import catalog_store

    asked = _safe_parse_utc((ctx.store.get_dataset_state("lake_fred_alfred") or {}).get("last_success_utc"))
    try:
        complete, again = direction_listed.refresh(ctx.now_utc, asked)
    except (catalog_store.LakeUnavailable, catalog_store.LakeBusy) as exc:
        return DatasetRunResult(status="unavailable", reason="research_store_not_readable", updated=False, skip_breaker=True,
                                error_code=type(exc).__name__, next_attempt_utc=ctx.now_utc + direction_listed.RETRY)
    if not complete:
        return DatasetRunResult(status="warning", reason="waits_for_fred", next_attempt_utc=again, updated=False, skip_breaker=True)
    return DatasetRunResult(status="current", last_bar_utc=ctx.now_utc, expiry_utc=again)


def sync_route_feeder_heartbeat(store: SupervisorStore, now_mono: float | None = None) -> bool:
    """Sync `<cache>/attention/_reports/route_source.json` -> `supervisor_heartbeat` row `route-feeder`."""
    status_file = cache.cache_root() / "attention" / "_reports" / "route_source.json"
    if not status_file.is_file():
        return False
    try:
        doc = json.loads(status_file.read_text(encoding="utf-8"))
        if not isinstance(doc, dict):
            return False
        checked_at = doc.get("checked_at")
        if not isinstance(checked_at, str) or not checked_at:
            return False
        checked_iso = iso_z(checked_at)
        state = str(doc.get("state") or "unknown")
        reason = str(doc.get("reason") or "none")
        mono = time.monotonic() if now_mono is None else float(now_mono)
        store.upsert_heartbeat(
            worker_name="route-feeder",
            pid=int(doc.get("pid") or 0),
            started_at_utc=checked_iso,
            last_tick_utc=checked_iso,
            last_tick_mono=mono,
            bootstrapping=False,
            active_jobs=[f"{state}:{reason}"],
        )
        return True
    except Exception:
        return False


def sync_narrative_bot_heartbeat(store: SupervisorStore, now_mono: float | None = None) -> bool:
    """Sync `<data_root>/llm_onboarding/state/bot_heartbeat.json` -> `supervisor_heartbeat` row `narrative-bot`."""
    from api.data.attention import llm_onboarding_bot

    status_file = llm_onboarding_bot.heartbeat_path()
    if not status_file.is_file():
        return False
    try:
        doc = json.loads(status_file.read_text(encoding="utf-8"))
        if not isinstance(doc, dict) or doc.get("stopped"):
            return False
        last_beat, started = doc.get("last_beat"), doc.get("started_at")
        if not isinstance(last_beat, str) or not last_beat or not isinstance(started, str) or not started:
            return False
        mono = time.monotonic() if now_mono is None else float(now_mono)
        store.upsert_heartbeat(
            worker_name=llm_onboarding_bot.WORKER_NAME,
            pid=int(doc.get("pid") or 0),
            started_at_utc=iso_z(started),
            last_tick_utc=iso_z(last_beat),
            last_tick_mono=mono,
            bootstrapping=False,
            active_jobs=[str(doc.get("state") or "running")],
        )
        return True
    except Exception:
        return False



# Attention sources run by the PC refresh task (observe-only, no supervisor handler): dataset -> stores it writes.
ATTENTION_OBSERVED_STORES: dict[str, tuple[str, ...]] = {
    "attention_perp_oi": ("perp_oi_binance", "perp_oi_hyperliquid", "perp_oi_cex"),
    "attention_dex_activity": ("dex_activity",),
    "attention_telegram_channels": ("telegram_channels",),
    "attention_news_gov": ("news_gov",),
    "attention_dex_volume_ctx": ("dex_volume_ctx",),
    "attention_github_dev": ("github_dev_ev",),
    "attention_youtube_channels": ("youtube_channels",),
    "attention_farcaster": ("farcaster",),
    "attention_tiktok_rotated": ("tiktok_rotated", "reddit_monid"),
}


def _newest_store_day(store_name: str) -> tuple[date | None, datetime | None]:
    """(newest stored day, newest file write) of one attention store. Reads only the most recently written file."""
    from api.data.attention import store as att_store

    sdir = att_store.store_path(store_name, "_").parent
    if not sdir.is_dir():
        return None, None
    files = [p for p in sdir.glob("*.parquet") if p.is_file()]
    if not files:
        return None, None
    newest = max(files, key=lambda p: p.stat().st_mtime)
    wrote = datetime.fromtimestamp(newest.stat().st_mtime, tz=timezone.utc)
    try:
        pts = att_store.read_points(store_name, newest.stem)
    except Exception:  # noqa: BLE001 - an unreadable file reads as no data
        return None, wrote
    return (max(d for d, _ in pts) if pts else None), wrote


def sync_attention_observed(store: SupervisorStore, now_utc: datetime | None = None) -> bool:
    """Mirror the PC-run attention sources into `supervisor_store` (observe-only): status from the newest stored day.

    These datasets have no handler, so without this they stay `bootstrapping` for good once switched on. A source
    whose newest closed day is at most `stale_after_seconds` old is `current`; an older one is `warning`
    (`source_stale`); one with nothing stored yet stays `bootstrapping`. Switched-off datasets are left alone.
    """
    now = utc_now(now_utc)
    from api.data import dataset_registry

    registry = dataset_registry.REGISTRY
    sys_states = dataset_registry.resolve_system_states(registry=registry)
    changed = False
    for dataset_id, stores in ATTENTION_OBSERVED_STORES.items():
        if dataset_id not in registry:
            continue
        spec = registry.get(dataset_id)
        sys_st = sys_states.get(dataset_id)
        if sys_st is not None and not sys_st.enabled:
            continue
        newest_day: date | None = None
        last_write: datetime | None = None
        for st in stores:
            d, w = _newest_store_day(st)
            if d is not None and (newest_day is None or d > newest_day):
                newest_day = d
            if w is not None and (last_write is None or w > last_write):
                last_write = w
        if newest_day is None:
            status, reason, bar = "bootstrapping", None, None
        else:
            closed = datetime.combine(newest_day + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)
            stale = (now - closed).total_seconds() > spec.stale_after_seconds
            status, reason = ("warning", "source_stale") if stale else ("current", None)
            bar = iso_z(datetime.combine(newest_day, datetime.min.time(), tzinfo=timezone.utc))
        existing = store.get_dataset_state(dataset_id) or {}
        if (existing.get("status"), existing.get("reason"), existing.get("last_bar_utc")) == (status, reason, bar):
            continue
        store.upsert_dataset_state(
            dataset_id=dataset_id,
            domain=spec.domain,
            recovery_mode=spec.recovery_mode,
            status=status,
            reason=reason,
            last_success_utc=iso_z(last_write) if (last_write and newest_day) else None,
            last_attempt_utc=iso_z(last_write) if last_write else None,
            last_bar_utc=bar,
            next_refresh_utc=None,
            now_utc=now,
        )
        changed = True
    return changed


PAIR_TRADING_CLOSED_CODES: frozenset[str] = frozenset({
    "ok",
    "not_started",
    "collector_stopped",
    "heartbeat_stale",
    "missing_api_key",
    "rate_limited",
    "monthly_budget_reached",
    "budget_exhausted",
    "halted",
    "source_unavailable",
    "source_stale",
    "source_not_approved",
    "archive_gap",
    "archive_flagged",
    "unreadable_store",
    "timeout",
    "network_error",
    "http_4xx",
    "http_5xx",
    "unexpected_format",
    "corrupt_telemetry",
    "unknown_error",
    # Timetable v2 Slice 2 (frozen 7.4, PLAN D2-12): the context codes the `/timeline/context` series emit
    "context_short_history",
    "context_leg_unpriced",
    "context_conversion_gap",
    "context_not_collected",
    "window_coverage_below_80pct",
    "bars_not_retained",
    "legs_not_chosen",
    "zero_variance",
    # PT-UI-3 (UI spec 7.2, Bundle B D-B-7): the pair scan's `share_below`, phrase in `pair_scan.PHRASES`
    "distribution_short_history",
    # Timetable v2 Slice 6 (frozen 7.4, Bundle D): footprint, study and export codes; phrases in
    # `timeline_footprint.PHRASES`
    "horizon_not_reached",
    "date_not_precise_enough",
    "instant_not_stated",
    "known_after_alignment",
    "day_precision_in_hourly_view",
    "event_on_both_legs",
    "event_market_wide",
    "event_not_on_a_leg",
    "cohort_too_large",
    "fewer_than_min_paths",
    "export_too_large",
})

_PAIR_TRADING_COLLECTOR_SOURCES: tuple[str, ...] = (
    "binance-spot",
    "bybit-spot",
    "kraken-spot",
    "coingecko-supply",
    "coingecko-coin-profile",
    "coingecko-tickers",
    "coingecko-derivatives",
)
# Families the collector fetches beside prices (news, official notices, protocol and exchange announcements, service
# status): their own dataset row, so a refused news source never reads as a price-collector fault (owner 20-12-26).
_PAIR_TRADING_FEED_FAMILIES: frozenset[str] = frozenset({
    "publisher", "official", "protocol", "governance", "announcements", "service-status", "voices",
})
# An archive day missed within this many days is a fault; an older one is history (kept in `permanent_gaps`, shown
# on the views), never a warning for ever (owner 20-12-26: 29 Nov-6 Dec, before the daily task ran).
_PAIR_TRADING_ARCHIVE_GAP_RECENT_DAYS = 7
_PAIR_TRADING_ARCHIVE_SOURCES: tuple[str, ...] = (
    "curated-unlock-schedules",
    "coingecko-supply",
    "xrpl-escrow",
    "unlock-page-watch",
    "bybit-margin",                                 # Phase 06 Stage 2b: written by the archive task (PVL-2B-1)
)


def sanitize_pair_trading_reason(raw: str | None) -> str:
    """Map arbitrary Pair Trading error/reason text strictly onto `PAIR_TRADING_CLOSED_CODES`.

    Never echoes raw `str(exc)`, OS paths, URLs, secrets, or `no_verdict` banned words.
    """
    if not raw or not isinstance(raw, str):
        return "unknown_error"
    low = raw.strip().lower()
    if not low:
        return "unknown_error"
    if low in PAIR_TRADING_CLOSED_CODES:
        return low
    if "review needed" in low:            # unlock-page watcher (CR-P06-REASON); counts stay in status file and log
        return "archive_flagged"
    if "corrupt" in low or "jsondecode" in low or "malformed" in low:
        return "corrupt_telemetry"
    if "monthly-budget-reached" in low or "monthly_budget" in low or "monthly budget" in low:
        return "monthly_budget_reached"
    if "429" in low or "rate limit" in low or "rate-limit" in low or "rate_limit" in low or "throttl" in low:
        return "rate_limited"
    if "halt" in low or "403" in low or "418" in low:
        return "halted"
    if "share-exhausted" in low or "budget" in low:
        return "budget_exhausted"
    if "demo key" in low or "api key" in low or "api_key" in low or "key_required" in low or "missing key" in low or "not set" in low:
        return "missing_api_key"
    if "unreadable" in low or "cryptunprotect" in low or "dpapi" in low:
        return "unreadable_store"
    if "not-approved" in low or "not approved" in low or "rejected" in low:
        return "source_not_approved"
    if "timeout" in low or "timed out" in low:
        return "timeout"
    if any(tok in low for tok in ("http 5", "http_5", "500", "502", "503", "504")):
        return "http_5xx"
    if any(tok in low for tok in ("http 4", "http_4", "400", "401", "404")):
        return "http_4xx"
    if any(tok in low for tok in ("network", "connect", "httperror", "socket", "dns", "ssl")):
        return "network_error"
    if "stale" in low:
        return "source_stale"
    if "unavailable" in low:
        return "source_unavailable"
    if "gap" in low:
        return "archive_gap"
    if "flag" in low:
        return "archive_flagged"
    if "stop" in low:
        return "collector_stopped"
    return "unknown_error"


def _safe_parse_utc(raw: Any) -> datetime | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        return parse_utc(raw.strip())
    except (ValueError, TypeError):
        return None


def _read_json_dict(path: Path) -> tuple[dict[str, Any] | None, bool]:
    """Return `(parsed_dict, is_corrupt)`. Missing files return `(None, False)`."""
    if not path.is_file():
        return None, False
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None, True
    if not isinstance(doc, dict):
        return None, True
    return doc, False


def _sync_pair_trading_budgets(
    store: SupervisorStore,
    pt_root: Path,
    now: datetime,
) -> tuple[bool, str | None]:
    """Mirror `pair_trading/_budget/<host>.json` into `supervisor_store.rolling_budgets`."""
    budget_dir = pt_root / "_budget"
    if not budget_dir.is_dir():
        return False, None

    from api.data.pair_trading import budget as pt_budget

    try:
        shares = pt_budget.load_shares()
    except Exception:
        shares = {}

    any_synced = False
    fault_reason: str | None = None
    now_ts = now.timestamp()
    now_iso = iso_z(now)

    for json_file in sorted(budget_dir.glob("*.json")):
        host = json_file.stem
        doc, corrupt = _read_json_dict(json_file)
        if corrupt or doc is None:
            fault_reason = fault_reason or "corrupt_telemetry"
            continue

        row = shares.get(host)
        if row is None:
            continue

        main = row.windows[0]
        win_secs = int(main.window_seconds or 60)
        raw_events = doc.get("events")
        events: list[tuple[float, int]] = []
        if isinstance(raw_events, list):
            for entry in raw_events:
                if (
                    isinstance(entry, (list, tuple))
                    and len(entry) == 2
                    and isinstance(entry[0], (int, float))
                    and isinstance(entry[1], (int, float))
                    and not isinstance(entry[0], bool)
                    and not isinstance(entry[1], bool)
                ):
                    ts_e, wt_e = float(entry[0]), int(entry[1])
                    if ts_e > now_ts - win_secs and wt_e > 0:
                        events.append((ts_e, wt_e))

        used = sum(w for _, w in events)
        header = doc.get("header")
        if isinstance(header, dict):
            h_at = header.get("at")
            h_val = header.get("value")
            if isinstance(h_at, (int, float)) and isinstance(h_val, (int, float)) and now_ts - float(h_at) < win_secs:
                since = sum(w for ts_e, w in events if ts_e > float(h_at))
                used = max(used, int(h_val) + since)

        halted_until = doc.get("halt_until")
        halted = isinstance(halted_until, (int, float)) and not isinstance(halted_until, bool) and float(halted_until) > now_ts
        monthly = next((w for w in row.windows if w.calendar == "utc-month"), None)
        month_key = now.strftime("%Y-%m")
        month_used = int(doc.get("month_used") or 0) if doc.get("month") == month_key else 0
        monthly_exhausted = monthly is not None and month_used >= monthly.share

        if halted:
            unlock_iso = iso_z(datetime.fromtimestamp(float(halted_until), tz=timezone.utc))
            used_val = max(used, main.share)
            fault_reason = fault_reason or "halted"
        elif monthly_exhausted:
            next_m = (now.replace(day=1, hour=0, minute=0, second=0, microsecond=0) + timedelta(days=32)).replace(day=1)
            unlock_iso = iso_z(next_m)
            used_val = max(used, main.share)
            fault_reason = fault_reason or "monthly_budget_reached"
        else:
            unlock_iso = iso_z(now + timedelta(seconds=win_secs))
            used_val = used

        win_start_ts = min((ts_e for ts_e, _ in events), default=now_ts)
        win_start_iso = iso_z(datetime.fromtimestamp(win_start_ts, tz=timezone.utc))
        last_ts = max((ts_e for ts_e, _ in events), default=None)
        last_iso = iso_z(datetime.fromtimestamp(last_ts, tz=timezone.utc)) if last_ts is not None else now_iso

        store.upsert_budget_snapshot(
            budget_key=f"pt:{host}",
            window_seconds=win_secs,
            max_units=main.share,
            used_units=used_val,
            window_started_utc=win_start_iso,
            unlock_at_utc=unlock_iso,
            last_attempt_utc=last_iso,
        )
        any_synced = True

    return any_synced, fault_reason


def sync_pair_trading_telemetry(
    store: SupervisorStore,
    now_utc: datetime | None = None,
    now_mono: float | None = None,
    *,
    notifier: TelegramNotifier | None = None,
) -> bool:
    """Passively mirror Pair Trading telemetry into `supervisor_store` (observe-only).

    Reads `<cache_root>/pair_trading/{_collector,_status,_budget,supply/archive}` with
    full missing/corrupt file tolerance and closed-code sanitization (`P14`, `P18`).
    """
    from api.data.pair_trading import collector_heartbeat, sources as pt_sources, supply_archive

    now = utc_now(now_utc)
    now_str = iso_z(now)
    mono = time.monotonic() if now_mono is None else float(now_mono)
    pt_root = cache.cache_root() / "pair_trading"

    hb_path = pt_root / "_collector" / "heartbeat.json"
    job_runs_path = pt_root / "_collector" / "job_runs.json"
    status_dir = pt_root / "_status"
    budget_dir = pt_root / "_budget"
    archive_dir = pt_root / "supply" / "archive"

    has_status = status_dir.is_dir() and any(status_dir.glob("*.json"))
    has_budget = budget_dir.is_dir() and any(budget_dir.glob("*.json"))
    has_archive = archive_dir.is_dir() and any(archive_dir.iterdir())
    if not hb_path.is_file() and not job_runs_path.is_file() and not has_status and not has_budget and not has_archive:
        return False

    try:
        source_rows = pt_sources.load()
    except Exception:
        source_rows = {}

    budget_synced, budget_fault = _sync_pair_trading_budgets(store, pt_root, now)
    any_updated = budget_synced

    # --- 1. Collector heartbeat & collector sources -> `pair-collector` + `pair_trading_collector`
    hb_doc, hb_corrupt = _read_json_dict(hb_path)
    _, job_runs_corrupt = _read_json_dict(job_runs_path)

    def _approved(sid: str) -> bool:                    # a source off by choice is no fault (unknown ids still count)
        row = source_rows.get(sid)
        return row is None or row.approval.get("status") == "approved"

    def _feed(sid: str) -> bool:
        row = source_rows.get(sid)
        return row is not None and row.family in _PAIR_TRADING_FEED_FAMILIES

    collector_status_files: list[Path] = []
    feed_status_files: list[Path] = []
    if status_dir.is_dir():
        for p in sorted(status_dir.glob("*.json")):
            if not _approved(p.stem) or (p.stem in _PAIR_TRADING_ARCHIVE_SOURCES and p.stem != "coingecko-supply"):
                continue
            (feed_status_files if _feed(p.stem) else collector_status_files).append(p)

    if hb_path.is_file() or job_runs_path.is_file() or collector_status_files or budget_synced or budget_fault:
        existing_col = store.get_dataset_state("pair_trading_collector")
        last_success_dt: datetime | None = _safe_parse_utc(existing_col.get("last_success_utc")) if existing_col else None
        last_attempt_dt: datetime | None = _safe_parse_utc(existing_col.get("last_attempt_utc")) if existing_col else None
        corrupt_found = hb_corrupt or job_runs_corrupt
        action_required: str | None = None
        fault_reasons: list[str] = []
        hb_ok = False
        hb_stale_or_stopped: str | None = None

        if hb_doc is not None:
            tick_dt = _safe_parse_utc(hb_doc.get("last_tick"))
            started_dt = _safe_parse_utc(hb_doc.get("started_at")) or tick_dt or now
            raw_pid = hb_doc.get("pid")
            pid = int(raw_pid) if isinstance(raw_pid, int) and not isinstance(raw_pid, bool) else 0
            stopped_dt = _safe_parse_utc(hb_doc.get("stopped_at"))
            last_sweep = hb_doc.get("last_sweep")
            sweep_jobs = [
                f"sweep:{re.sub(r'[^A-Za-z0-9_.-]+', '_', str(k))}"
                for k in sorted(last_sweep)
            ] if isinstance(last_sweep, dict) else []
            if stopped_dt is not None or hb_doc.get("stopped_at"):
                sweep_jobs.append("stopped")

            if tick_dt is not None:
                store.upsert_heartbeat(
                    worker_name="pair-collector",
                    pid=pid,
                    started_at_utc=iso_z(started_dt),
                    last_tick_utc=iso_z(tick_dt),
                    last_tick_mono=mono,
                    bootstrapping=False,
                    active_jobs=sweep_jobs,
                )
                if last_attempt_dt is None or tick_dt > last_attempt_dt:
                    last_attempt_dt = tick_dt
                age_s = (now - tick_dt).total_seconds()
                if stopped_dt is not None or hb_doc.get("stopped_at"):
                    hb_stale_or_stopped = "collector_stopped"
                elif age_s > collector_heartbeat.FRESH_S:
                    hb_stale_or_stopped = "heartbeat_stale"
                else:
                    hb_ok = True
                    if last_success_dt is None or tick_dt > last_success_dt:
                        last_success_dt = tick_dt
            else:
                corrupt_found = True

            raw_err = hb_doc.get("last_error")
            if isinstance(raw_err, dict) and raw_err.get("message"):
                err_msg = str(raw_err.get("message"))
                err_at = _safe_parse_utc(raw_err.get("at"))
                err_active = (
                    not re.search(r"\b0\s+errors?\b", err_msg, re.IGNORECASE)
                    and (
                        tick_dt is None
                        or err_at is None
                        or (tick_dt - err_at).total_seconds() <= collector_heartbeat.FRESH_S
                    )
                )
                if err_active:
                    code = sanitize_pair_trading_reason(err_msg)
                    fault_reasons.append(code)
                    if code == "missing_api_key":
                        action_required = "set-coingecko-key"

            raw_notice = hb_doc.get("last_notice")
            if isinstance(raw_notice, dict) and raw_notice.get("message"):
                notice_code = sanitize_pair_trading_reason(str(raw_notice.get("message")))
                if notice_code == "missing_api_key":
                    action_required = "set-coingecko-key"
                    fault_reasons.append("missing_api_key")

        for st_path in collector_status_files:
            sid = st_path.stem
            st_doc, st_corrupt = _read_json_dict(st_path)
            if st_corrupt or st_doc is None:
                corrupt_found = True
                continue
            succ_dt = _safe_parse_utc(st_doc.get("last_success_at"))
            att_dt = _safe_parse_utc(st_doc.get("last_attempt_at"))
            if succ_dt is not None and (last_success_dt is None or succ_dt > last_success_dt):
                last_success_dt = succ_dt
            if att_dt is not None and (last_attempt_dt is None or att_dt > last_attempt_dt):
                last_attempt_dt = att_dt
            if st_doc.get("unavailable_since"):
                code = sanitize_pair_trading_reason(str(st_doc.get("reason") or "source_unavailable"))
                fault_reasons.append(code)
                if code == "missing_api_key":
                    action_required = "set-coingecko-key"
            elif succ_dt is not None:
                src_row = source_rows.get(sid)
                if src_row is not None and src_row.stale_after_seconds is not None:
                    if (now - succ_dt).total_seconds() > src_row.stale_after_seconds:
                        fault_reasons.append("source_stale")

        if budget_fault:
            fault_reasons.append(budget_fault)
        if hb_stale_or_stopped:
            fault_reasons.append(hb_stale_or_stopped)
        if corrupt_found:
            fault_reasons.insert(0, "corrupt_telemetry")

        has_prior = last_success_dt is not None
        if corrupt_found or fault_reasons:
            reason_code = fault_reasons[0] if fault_reasons else "corrupt_telemetry"
            if reason_code in ("missing_api_key", "source_stale", "halted", "monthly_budget_reached", "budget_exhausted"):
                col_status = "warning" if (has_prior or hb_ok) else "unavailable"
            else:
                col_status = "warning" if has_prior else "unavailable"
        elif hb_ok or has_prior:
            col_status = "current"
            reason_code = None
        else:
            col_status = "bootstrapping"
            reason_code = None

        store.upsert_dataset_state(
            dataset_id="pair_trading_collector",
            domain="pair_trading",
            recovery_mode="observe_only",
            status=col_status,
            reason=reason_code,
            last_success_utc=iso_z(last_success_dt) if last_success_dt else None,
            last_attempt_utc=iso_z(last_attempt_dt) if last_attempt_dt else None,
            last_bar_utc=iso_z(last_success_dt) if last_success_dt else None,
            next_refresh_utc=None,
            action_required=action_required,
            now_utc=now,
        )
        any_updated = True
        if notifier is not None:
            if col_status == "current":
                notifier.resolve_alert("dataset:pair_trading_collector", now_utc=now)
            elif col_status == "unavailable" or action_required or reason_code in (
                "halted", "monthly_budget_reached", "corrupt_telemetry", "collector_stopped", "heartbeat_stale",
            ):
                notifier.record_fault(
                    "dataset:pair_trading_collector",
                    severity="urgent" if (col_status == "unavailable" or action_required) else "warning",
                    reason=reason_code or col_status,
                    dataset_id="pair_trading_collector",
                    action_required=action_required,
                    immediate=bool(action_required),
                    now_utc=now,
                )

    # --- 1b. News, notice and status feeds -> `pair_trading_feeds`
    if feed_status_files:
        existing_feed = store.get_dataset_state("pair_trading_feeds")
        feed_succ = _safe_parse_utc(existing_feed.get("last_success_utc")) if existing_feed else None
        feed_att = _safe_parse_utc(existing_feed.get("last_attempt_utc")) if existing_feed else None
        feed_corrupt = False
        feed_faults: list[str] = []
        for st_path in feed_status_files:
            st_doc, st_corrupt = _read_json_dict(st_path)
            if st_corrupt or st_doc is None:
                feed_corrupt = True
                continue
            succ_dt = _safe_parse_utc(st_doc.get("last_success_at"))
            att_dt = _safe_parse_utc(st_doc.get("last_attempt_at"))
            if succ_dt is not None and (feed_succ is None or succ_dt > feed_succ):
                feed_succ = succ_dt
            if att_dt is not None and (feed_att is None or att_dt > feed_att):
                feed_att = att_dt
            if st_doc.get("unavailable_since"):
                feed_faults.append(sanitize_pair_trading_reason(str(st_doc.get("reason") or "source_unavailable")))
            elif succ_dt is not None:
                src_row = source_rows.get(st_path.stem)
                if src_row is not None and src_row.stale_after_seconds is not None \
                        and (now - succ_dt).total_seconds() > src_row.stale_after_seconds:
                    feed_faults.append("source_stale")
        if feed_corrupt:
            feed_faults.insert(0, "corrupt_telemetry")
        if feed_faults:
            feed_status, feed_reason = ("warning" if feed_succ is not None else "unavailable"), feed_faults[0]
        elif feed_succ is not None:
            feed_status, feed_reason = "current", None
        else:
            feed_status, feed_reason = "bootstrapping", None
        store.upsert_dataset_state(
            dataset_id="pair_trading_feeds",
            domain="pair_trading",
            recovery_mode="observe_only",
            status=feed_status,
            reason=feed_reason,
            last_success_utc=iso_z(feed_succ) if feed_succ else None,
            last_attempt_utc=iso_z(feed_att) if feed_att else None,
            last_bar_utc=iso_z(feed_succ) if feed_succ else None,
            next_refresh_utc=None,
            now_utc=now,
        )
        any_updated = True
        if notifier is not None:
            if feed_status == "current":
                notifier.resolve_alert("dataset:pair_trading_feeds", now_utc=now)
            elif feed_status == "unavailable" or feed_reason == "corrupt_telemetry":
                notifier.record_fault(
                    "dataset:pair_trading_feeds",
                    severity="urgent" if feed_status == "unavailable" else "warning",
                    reason=feed_reason or feed_status,
                    dataset_id="pair_trading_feeds",
                    now_utc=now,
                )

    # --- 2. Supply archive telemetry -> `pair_trading_supply_archive`
    archive_status_files: list[Path] = []
    if status_dir.is_dir():
        archive_status_files = sorted(
            p for p in status_dir.glob("*.json") if p.stem in _PAIR_TRADING_ARCHIVE_SOURCES
        )
    if has_archive or archive_status_files:
        existing_arc = store.get_dataset_state("pair_trading_supply_archive")
        arc_last_succ: datetime | None = _safe_parse_utc(existing_arc.get("last_success_utc")) if existing_arc else None
        arc_last_att: datetime | None = _safe_parse_utc(existing_arc.get("last_attempt_utc")) if existing_arc else None
        arc_corrupt = False
        arc_faults: list[str] = []

        for st_path in archive_status_files:
            st_doc, st_corrupt = _read_json_dict(st_path)
            if st_corrupt or st_doc is None:
                arc_corrupt = True
                continue
            succ_dt = _safe_parse_utc(st_doc.get("last_success_at"))
            att_dt = _safe_parse_utc(st_doc.get("last_attempt_at"))
            if succ_dt is not None and (arc_last_succ is None or succ_dt > arc_last_succ):
                arc_last_succ = succ_dt
            if att_dt is not None and (arc_last_att is None or att_dt > arc_last_att):
                arc_last_att = att_dt
            if st_doc.get("unavailable_since"):
                arc_faults.append(sanitize_pair_trading_reason(str(st_doc.get("reason") or "source_unavailable")))

        today_d = now.date()
        yesterday_d = today_d - timedelta(days=1)
        latest_dates = []
        perm_gaps: set[str] = set()
        for src_id in _PAIR_TRADING_ARCHIVE_SOURCES:
            try:
                ds_list = supply_archive.dates(src_id)
                if ds_list:
                    latest_dates.append(ds_list[-1])
                    for g in supply_archive.gaps(src_id, yesterday_d):
                        perm_gaps.add(g.isoformat())
            except Exception:
                arc_corrupt = True

        newest_day = max(latest_dates) if latest_dates else None
        last_bar_iso = f"{newest_day.isoformat()}T00:00:00Z" if newest_day is not None else None
        if newest_day is not None and arc_last_succ is None:
            arc_last_succ = datetime.combine(newest_day, datetime.min.time(), tzinfo=timezone.utc)
        if newest_day is not None and newest_day < yesterday_d:
            arc_faults.append("source_stale")
        recent_from = (today_d - timedelta(days=_PAIR_TRADING_ARCHIVE_GAP_RECENT_DAYS)).isoformat()
        if any(g >= recent_from for g in perm_gaps):
            arc_faults.append("archive_gap")
        if arc_corrupt:
            arc_faults.insert(0, "corrupt_telemetry")

        has_prior_arc = newest_day is not None or arc_last_succ is not None
        if arc_corrupt or arc_faults:
            arc_reason = arc_faults[0]
            arc_status = "warning" if has_prior_arc else "unavailable"
        elif has_prior_arc:
            arc_status = "current"
            arc_reason = None
        else:
            arc_status = "bootstrapping"
            arc_reason = None

        store.upsert_dataset_state(
            dataset_id="pair_trading_supply_archive",
            domain="pair_trading",
            recovery_mode="observe_only",
            status=arc_status,
            reason=arc_reason,
            last_success_utc=iso_z(arc_last_succ) if arc_last_succ else None,
            last_attempt_utc=iso_z(arc_last_att) if arc_last_att else (iso_z(arc_last_succ) if arc_last_succ else None),
            last_bar_utc=last_bar_iso,
            next_refresh_utc=None,
            permanent_gaps=sorted(perm_gaps),
            now_utc=now,
        )
        any_updated = True
        if notifier is not None:
            if arc_status == "current":
                notifier.resolve_alert("dataset:pair_trading_supply_archive", now_utc=now)
            elif arc_status == "unavailable" or arc_reason in ("corrupt_telemetry", "source_stale"):
                notifier.record_fault(
                    "dataset:pair_trading_supply_archive",
                    severity="urgent" if arc_status == "unavailable" else "warning",
                    reason=arc_reason or arc_status,
                    dataset_id="pair_trading_supply_archive",
                    now_utc=now,
                )

    return any_updated


def gh_snapshot_sync(
    url: str | None = None,
    *,
    client: httpx.Client | None = None,
    transport: httpx.BaseTransport | None = None,
    max_bytes: int = GH_SNAPSHOT_MAX_BYTES,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Read-only bounded `httpx` snapshot sync (merge-only into `SCREENER_DATA_ROOT`).

    Never calls `git pull`, `subprocess`, or `shell=True`, and refuses redirects.
    """
    target_url = url if url is not None else os.environ.get(ENV_GH_SNAPSHOT_URL)
    if not target_url or not str(target_url).strip():
        return {"synced": False, "reason": "not_configured", "merged": 0}
    target_url = str(target_url).strip()

    own_client = client is None
    if own_client:
        kwargs: dict[str, Any] = {"follow_redirects": False, "timeout": 15.0}
        if transport is not None:
            kwargs["transport"] = transport
        client = httpx.Client(**kwargs)

    try:
        resp = client.get(target_url)
    except httpx.HTTPError:
        return {"synced": False, "reason": "network_error", "merged": 0}
    finally:
        if own_client:
            client.close()

    if 300 <= resp.status_code < 400:
        return {"synced": False, "reason": "redirect_refused", "merged": 0}
    if resp.status_code != 200:
        return {"synced": False, "reason": f"http_{resp.status_code}", "merged": 0}

    raw_bytes = resp.content
    if len(raw_bytes) > max_bytes:
        return {"synced": False, "reason": "payload_too_large", "merged": 0}

    try:
        doc = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return {"synced": False, "reason": "malformed_payload", "merged": 0}
    if not isinstance(doc, dict):
        return {"synced": False, "reason": "malformed_payload", "merged": 0}

    now = utc_now(now_utc)
    today = now.date().isoformat()
    now_iso = iso_z(now)
    merged_count = 0

    for item in doc.get("onchain") or []:
        if not isinstance(item, dict):
            return {"synced": False, "reason": "malformed_payload", "merged": merged_count}
        source = str(item.get("source") or "")
        chain_id = str(item.get("chain_id") or "")
        metric = str(item.get("metric") or "")
        raw_pts = item.get("points")
        if not (_SAFE_KEY_RE.fullmatch(source) and _SAFE_KEY_RE.fullmatch(chain_id) and _SAFE_KEY_RE.fullmatch(metric)):
            return {"synced": False, "reason": "invalid_identifier", "merged": merged_count}
        if not isinstance(raw_pts, list):
            return {"synced": False, "reason": "malformed_payload", "merged": merged_count}
        pts: list[tuple[str, float]] = []
        for row in raw_pts:
            if not isinstance(row, (list, tuple)) or len(row) != 2:
                return {"synced": False, "reason": "malformed_payload", "merged": merged_count}
            d_str, v_val = str(row[0]), row[1]
            if not _DATE_RE.fullmatch(d_str):
                return {"synced": False, "reason": "malformed_payload", "merged": merged_count}
            pts.append((d_str, float(v_val)))
        df = pd.DataFrame(pts, columns=["date", "value"])
        staging_quarantine.validate_staging_frame(df, numeric_columns=("value",))
        cache.merge_onchain_series(source, chain_id, metric, pts, today=today, now_utc=now_iso)
        merged_count += 1

    for item in doc.get("narrative") or []:
        if not isinstance(item, dict):
            return {"synced": False, "reason": "malformed_payload", "merged": merged_count}
        source = str(item.get("source") or "")
        category = str(item.get("category_id") or "")
        d_str = str(item.get("date") or "")
        if not (_SAFE_KEY_RE.fullmatch(source) and _SAFE_KEY_RE.fullmatch(category) and _DATE_RE.fullmatch(d_str)):
            return {"synced": False, "reason": "invalid_identifier", "merged": merged_count}
        val = float(item["raw_value"])
        df = pd.DataFrame([{"date": d_str, "value": val}])
        staging_quarantine.validate_staging_frame(df, numeric_columns=("value",))
        existing = cache.read_narrative_series(source, category)
        if existing.empty or not (existing["date"].astype(str) == d_str).any():
            cache.write_narrative_point(source, category, d_str, val, source_status="fresh")
            merged_count += 1

    return {"synced": True, "reason": None, "merged": merged_count}


def _hl_archive_result(summary: Any) -> DatasetRunResult:
    """Map an MF-1a archive run (`hl_archive.RunSummary`) to the supervisor's result."""
    logger.info(
        "hl_archive run: status=%s reason=%s requests=%s weight=%s records=%s more_pending=%s",
        summary.status, summary.reason, summary.requests, summary.weight, summary.records, summary.more_pending,
    )
    if summary.failures or summary.rejected:
        logger.warning(
            "hl_archive run: status=%s reason=%s failures=%s rejected=%s",
            summary.status, summary.reason, summary.failures[:10], summary.rejected[:10],
        )
    return DatasetRunResult(
        status=summary.status,
        reason=summary.reason,
        last_bar_utc=summary.last_bar_utc,
        expiry_utc=summary.expiry_utc,
        next_attempt_utc=summary.next_attempt_utc,
        error_code="network_error" if summary.status == "unavailable" else None,
        updated=bool(summary.records),
        # A 429 pause or a memory/lock deferral is our own pacing, not a provider fault.
        skip_breaker=summary.reason in ("rate_limited", "low-memory-deferred", "heavy_job_busy"),
    )


def run_lake_hl_perp_bars(ctx: JobContext) -> DatasetRunResult:
    from api.data import hl_perp_bars_adapter

    return _hl_archive_result(hl_perp_bars_adapter.run(ctx.now_utc))


def run_lake_hl_funding_all(ctx: JobContext) -> DatasetRunResult:
    from api.data import hl_funding_all_adapter

    return _hl_archive_result(hl_funding_all_adapter.run(ctx.now_utc))


def run_lake_hl_ctx_hourly(ctx: JobContext) -> DatasetRunResult:
    from api.data import hl_ctx_hourly_adapter

    return _hl_archive_result(hl_ctx_hourly_adapter.run(ctx.now_utc))


def direction_option_marks_result(outcome: Any) -> DatasetRunResult:
    """Map a V-0a run (`binance_option_marks_adapter.Outcome`) to the supervisor's result. Its own retry times and
    lost-slot alerts decide the schedule, never the breaker."""
    logger.info(
        "binance_option_marks run: status=%s reason=%s requests=%s records=%s used_weight_1m=%s lost_7d=%s",
        outcome.status, outcome.reason, outcome.requests, outcome.records, outcome.used_weight,
        len(outcome.permanent_gaps),
    )
    return DatasetRunResult(
        status=outcome.status,
        reason=outcome.reason,
        last_bar_utc=outcome.last_bar_utc,
        expiry_utc=outcome.expiry_utc,
        next_attempt_utc=outcome.next_attempt_utc,
        action_required=outcome.action_required,
        permanent_gaps=list(outcome.permanent_gaps),
        updated=outcome.updated,
        skip_breaker=True,
    )


def run_direction_option_marks(ctx: JobContext) -> DatasetRunResult:
    """Step V V-0a: one bounded run of the Binance option-mark capture."""
    from api.data import binance_option_marks_adapter

    return direction_option_marks_result(binance_option_marks_adapter.run(ctx.now_utc))


def run_portfolio_hl(ctx: JobContext) -> DatasetRunResult:
    """Step 12A: one bounded run of the owner's Hyperliquid account archive (public info API, address only)."""
    from api.data.portfolio import hl_account

    return hl_account.collect()


def _lake_job(name: str) -> Callable[[JobContext], DatasetRunResult]:
    """A research-store job by name, imported on its first run: with the store off nothing of it is loaded."""

    def run(ctx: JobContext) -> DatasetRunResult:
        from api.data import fred_alfred_adapter, hl_universe_adapter, kraken_history_adapter, lake_ingest, treasury_bills_adapter

        own = {
            "lake_hl_universe": hl_universe_adapter.run,
            "lake_fred_alfred": fred_alfred_adapter.run,
            "lake_treasury_bills": treasury_bills_adapter.run,
            "lake_kraken_history": kraken_history_adapter.run,
        }
        work = own.get(name) or getattr(lake_ingest, name)
        return lake_ingest.guarded(ctx, work)

    return run


def run_lake_archive_ingest(ctx: JobContext) -> DatasetRunResult:
    from api.data import lake_archive_ingest

    return lake_archive_ingest.run(ctx)


def run_lake_hl_funding_backfill(ctx: JobContext) -> DatasetRunResult:
    from api.data import hl_funding_backfill_adapter

    return _hl_archive_result(hl_funding_backfill_adapter.run(ctx.now_utc))


def run_lake_xv_binance_usdm(ctx: JobContext) -> DatasetRunResult:
    from api.data import binance_usdm_xv_adapter

    return binance_usdm_xv_adapter.run(ctx)


def run_lake_xv_binance_hourly(ctx: JobContext) -> DatasetRunResult:
    from api.data import binance_hourly_adapter

    return binance_hourly_adapter.run(ctx)


def build_default_handlers() -> dict[str, Callable[[JobContext], DatasetRunResult]]:
    """Return handlers for every `DatasetSpec` in `api.data.dataset_registry.REGISTRY`."""
    return {
        "screener_ohlcv": run_screener_ohlcv,
        "btc_1d": run_btc_1d,
        "eth_1d": run_eth_1d,
        "equities_bars": run_equities_bars,
        "fred_liquidity": run_fred_liquidity,
        "defillama_stablecoins": run_defillama_stablecoins,
        "liqtide": run_liqtide,
        "regime_composite": run_regime_composite,
        "htf_evidence": run_htf_evidence,
        "pairs_cointegration": run_pairs_cointegration,
        "narrative_proxies": run_narrative_proxies,
        "attention_discovery": run_attention_discovery,
        "onchain_growth": run_onchain_growth,
        "onchain_bnb": run_onchain_bnb,
        "onchain_solana": run_onchain_solana,
        "perp_positioning": run_perp_positioning,
        "direction_workbench": run_direction_workbench,
        "direction_state": run_direction_state,
        "direction_sources": run_direction_sources,
        "lake_hl_perp_bars": run_lake_hl_perp_bars,
        "lake_hl_funding_all": run_lake_hl_funding_all,
        "lake_hl_ctx_hourly": run_lake_hl_ctx_hourly,
        "direction_option_marks": run_direction_option_marks,
        "portfolio_hl": run_portfolio_hl,
        "lake_ohlcv_mirror": _lake_job("mirror_ohlcv"),
        "lake_snapshot_archive": _lake_job("archive_snapshots"),
        "lake_hl_universe": _lake_job("lake_hl_universe"),
        "lake_fred_alfred": _lake_job("lake_fred_alfred"),
        "lake_treasury_bills": _lake_job("lake_treasury_bills"),
        "lake_kraken_history": _lake_job("lake_kraken_history"),
        "lake_perp_mirror": _lake_job("mirror_perp"),
        "lake_maintenance": _lake_job("maintenance"),
        "lake_archive_ingest": run_lake_archive_ingest,
        "lake_hl_funding_backfill": run_lake_hl_funding_backfill,
        "lake_xv_binance_usdm": run_lake_xv_binance_usdm,
        "lake_xv_binance_hourly": run_lake_xv_binance_hourly,
    }
