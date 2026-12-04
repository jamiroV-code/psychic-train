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
from datetime import datetime, timedelta, timezone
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
from api.data.supervisor_store import SupervisorStore, iso_z, utc_now

logger = logging.getLogger(__name__)

ENV_GH_SNAPSHOT_URL = "SCREENER_GH_SNAPSHOT_URL"
GH_SNAPSHOT_MAX_BYTES = 2 * 1024 * 1024
_SAFE_KEY_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _ohlcv_run_symbols(
    ctx: JobContext,
    *,
    symbols: list[str],
    timeframes: tuple[str, ...],
) -> DatasetRunResult:
    ccxt_adapter.retry_markets_if_latched()
    now_pd = pd.Timestamp(ctx.now_utc)
    if ctx.symbols:
        plan = [(sym, tf or "1d") for sym, tf in ctx.symbols]
    else:
        plan = [(sym, tf) for sym in symbols for tf in timeframes]

    ok = failed = skipped = 0
    latest_ts: pd.Timestamp | None = None
    for sym, tf in plan:
        if not ctx.force and refresh_worker.pair_is_fresh(sym, tf, now_pd):
            skipped += 1
            continue
        try:
            res = refresh_worker._default_fetch(sym, tf)
            st = str(getattr(res, "status", "unavailable"))
            if st in ("ok", "stale"):
                ok += 1
                df = getattr(res, "df", None)
                if df is not None and not df.empty and "timestamp" in df.columns:
                    ts = as_utc(df["timestamp"].iloc[-1])
                    if ts is not None and (latest_ts is None or ts > latest_ts):
                        latest_ts = ts
                if tf == "1d":
                    refresh_worker._default_fetch(sym, "1w")
            else:
                failed += 1
        except Exception as exc:
            logger.warning("ohlcv job %s %s failed: %s", sym, tf, type(exc).__name__)
            failed += 1

    if latest_ts is None and symbols:
        _, latest_ts = cache.ohlcv_footer_stats(symbols[0], "1d")
    last_bar = legacy_iso_z(latest_ts) if latest_ts is not None else None
    if failed == 0:
        return DatasetRunResult(status="current", last_bar_utc=last_bar, updated=(ok > 0 or ctx.force))
    if ok > 0 or skipped > 0:
        return DatasetRunResult(
            status="warning",
            reason="partial_symbol_failure",
            last_bar_utc=last_bar,
            updated=(ok > 0),
        )
    return DatasetRunResult(
        status="unavailable",
        reason="network_error",
        error_code="network_error",
        last_bar_utc=last_bar,
        updated=True,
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
    now_pd = pd.Timestamp(ctx.now_utc)
    try:
        extra = sorted({c.upper() for c in refresh_worker._default_universe()} - set(coins))
    except Exception:
        extra = []

    ccxt_adapter.retry_markets_if_latched()
    plan = [(s, tf) for s in coins for tf in refresh_worker.TICK_TIMEFRAMES]
    plan.extend((s, "1d") for s in extra)

    ok = failed = skipped = 0
    for sym, tf in plan:
        if not ctx.force and refresh_worker.pair_is_fresh(sym, tf, now_pd):
            skipped += 1
            continue
        try:
            res = refresh_worker._default_fetch(sym, tf)
            st = str(getattr(res, "status", "unavailable"))
            if st in ("ok", "stale"):
                ok += 1
                if tf == "1d":
                    refresh_worker._default_fetch(sym, "1w")
            else:
                failed += 1
        except Exception as exc:
            logger.warning("screener_ohlcv %s %s failed: %s", sym, tf, type(exc).__name__)
            failed += 1

    # Update bridged legacy worker stats if installed.
    bridge = refresh_worker.current_worker()
    if bridge is not None and hasattr(bridge, "_record_supervisor_tick"):
        bridge._record_supervisor_tick(ctx.now_utc, ok=ok, failed=failed)

    if failed == 0:
        return DatasetRunResult(status="current", updated=(ok > 0 or ctx.force))
    if ok > 0 or skipped > 0:
        return DatasetRunResult(status="warning", reason="partial_symbol_failure", updated=(ok > 0))
    return DatasetRunResult(
        status="unavailable",
        reason="network_error",
        error_code="network_error",
        updated=True,
    )


def run_btc_1d(ctx: JobContext) -> DatasetRunResult:
    return _ohlcv_run_symbols(ctx, symbols=["BTC"], timeframes=("1d",))


def run_eth_1d(ctx: JobContext) -> DatasetRunResult:
    return _ohlcv_run_symbols(ctx, symbols=["ETH"], timeframes=("1d",))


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
    for ticker in tickers:
        result = equities_refresh.refresh_ticker(ticker)
        st = result.get("status") if isinstance(result, dict) else getattr(result, "status", None)
        if st in ("ok", "stale"):
            ok += 1
        else:
            failed += 1

    finished = utc_now()
    bridge = equities_refresh.current_worker()
    if bridge is not None and hasattr(bridge, "_record_supervisor_tick"):
        bridge._record_supervisor_tick(started, finished, ok=ok, failed=failed)

    if not tickers or failed == 0:
        return DatasetRunResult(status="current", updated=(ok > 0 or ctx.force), skip_breaker=(not tickers))
    if ok > 0:
        return DatasetRunResult(status="warning", reason="partial_ticker_failure", updated=(ok > 0))
    return DatasetRunResult(
        status="unavailable",
        reason="network_error",
        error_code="network_error",
        updated=True,
    )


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
    last_dates = [
        pd.Timestamp(r.df["date"].max())
        for r in results
        if r.df is not None and not r.df.empty and "date" in r.df.columns
    ]
    last_bar = legacy_iso_z(max(last_dates)) if last_dates else None
    if all(s == "ok" for s in statuses):
        return DatasetRunResult(status="current", last_bar_utc=last_bar, updated=True)
    if any(s in ("ok", "stale") for s in statuses):
        return DatasetRunResult(status="warning", reason="fred_partial_stale", last_bar_utc=last_bar, updated=True)
    return DatasetRunResult(
        status="unavailable",
        reason="network_error",
        error_code="network_error",
        last_bar_utc=last_bar,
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
    last_bar = f"{payload.date}T00:00:00Z" if payload.date else None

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
        observed_dates=observed,
        gap_window_start=window_start,
        gap_window_end=window_end,
    )


def run_regime_composite(ctx: JobContext) -> DatasetRunResult:
    from api.analytics.regime import components

    with fred_adapter.cached_reads_only(), defillama_adapter.cached_reads_only():
        result = components.build_regime_components()

    if result.reproduced is not None and not result.reproduced.empty:
        last_bar = legacy_iso_z(pd.Timestamp(result.reproduced["date"].max()))
        degraded = [c.spec.id for c in result.components if c.status in ("stale", "unavailable")]
        if degraded:
            return DatasetRunResult(status="warning", reason="component_degraded", last_bar_utc=last_bar, updated=True)
        return DatasetRunResult(status="current", last_bar_utc=last_bar, updated=True)
    return DatasetRunResult(status="unavailable", reason="insufficient_components", skip_breaker=True)


def run_htf_evidence(ctx: JobContext) -> DatasetRunResult:
    from api.scripts import refresh_htf

    try:
        out = refresh_htf.refresh(resume_providers=True, store=ctx.store)
        data_day = out.get("data_day")
        last_bar = f"{data_day}T00:00:00Z" if data_day else None
        status = "current" if out.get("status") == "ok" else "warning"
        return DatasetRunResult(status=status, last_bar_utc=last_bar, updated=True)
    except htf_store.StoreError as exc:
        msg = str(exc).lower()
        action = "inspect-schema-drift" if "method changed" in msg or "reconciliation" in msg else None
        return DatasetRunResult(
            status="warning" if htf_store.read_evidence() is not None else "unavailable",
            reason="schema_drift" if action else "store_error",
            action_required=action,
            error_code="schema_drift" if action else "malformed_payload",
            skip_breaker=True,
        )
    except Exception as exc:
        msg = str(exc).lower()
        budget = ctx.store.get_budget("bg-etf")
        if "budget" in msg or "throttled" in msg or "429" in msg:
            unlock = budget["unlock_at_utc"] if budget else None
            return DatasetRunResult(
                status="warning" if htf_store.read_evidence() is not None else "unavailable",
                reason="budget_locked",
                budget_unlock_utc=unlock,
                next_attempt_utc=unlock,
                skip_breaker=True,
            )
        return DatasetRunResult(
            status="unavailable",
            reason="network_error",
            error_code="network_error",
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


def run_narrative_proxies(ctx: JobContext) -> DatasetRunResult:
    from api.scripts import snapshot_narrative

    today = ctx.now_utc.date().isoformat()
    summaries = snapshot_narrative.run_snapshot(today=today)
    if any(s.available for s in summaries):
        all_ok = all(s.failed == 0 for s in summaries)
        return DatasetRunResult(
            status="current" if all_ok else "warning",
            reason=None if all_ok else "partial_narrative_source",
            last_bar_utc=f"{today}T00:00:00Z",
            updated=True,
        )
    return DatasetRunResult(status="unavailable", reason="network_error", error_code="network_error")


def run_attention_discovery(ctx: JobContext) -> DatasetRunResult:
    symbols = spot_volume_refresh._default_symbols()
    today = ctx.now_utc.date()
    with httpx.Client(follow_redirects=False, timeout=15.0) as client:
        res = spot_volume_refresh.refresh_once(
            symbols,
            today=today,
            client=client,
            sleep=lambda _s: None,
        )
    bridge = spot_volume_refresh.current_worker()
    if bridge is not None and hasattr(bridge, "_record_supervisor_pass"):
        bridge._record_supervisor_pass(res, ctx.now_utc)

    total_failed = sum(int(c.get("failed", 0)) for c in res.values())
    total_ok = sum(int(c.get("ok", 0)) + int(c.get("skipped", 0)) for c in res.values())
    if total_failed == 0:
        return DatasetRunResult(status="current", last_bar_utc=f"{today.isoformat()}T00:00:00Z", updated=True)
    if total_ok > 0:
        return DatasetRunResult(status="warning", reason="partial_venue_failure", updated=True)
    return DatasetRunResult(status="unavailable", reason="network_error", error_code="network_error")


def run_onchain_growth(ctx: JobContext) -> DatasetRunResult:
    from api.scripts import snapshot_chain_growth

    summaries, _ = snapshot_chain_growth.run_snapshot(now=ctx.now_utc, sleep=lambda _s: None)
    ok_rows = [s for s in summaries if s.ok]
    if ok_rows:
        last_dates = [s.last for s in ok_rows if s.last]
        last_bar = f"{max(last_dates)}T00:00:00Z" if last_dates else None
        all_ok = len(ok_rows) == len(summaries)
        return DatasetRunResult(
            status="current" if all_ok else "warning",
            reason=None if all_ok else "partial_chain_failure",
            last_bar_utc=last_bar,
            updated=True,
        )
    return DatasetRunResult(status="unavailable", reason="network_error", error_code="network_error")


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


def run_perp_positioning(ctx: JobContext) -> DatasetRunResult:
    """Execute `collect_perp` on the supervisor's worker thread (never FastAPI's event loop)."""
    from api.scripts import collect_perp

    codes: list[int] = []
    problems: list[str] = []
    for job in ("daily", "hl-snapshot"):
        code = collect_perp.run(["--job", job], now=ctx.now_utc)
        codes.append(int(code))
        problems.extend(_read_perp_sidecar_problems(job))

    now_day = f"{ctx.now_utc.date().isoformat()}T00:00:00Z"
    if all(c == collect_perp.EXIT_OK for c in codes):
        return DatasetRunResult(status="current", last_bar_utc=now_day, updated=True)
    if any(c == collect_perp.EXIT_FLAGGED for c in codes) or any(c == collect_perp.EXIT_OK for c in codes):
        has_guard = collect_perp.PROBLEM_GUARD_LEFT in problems
        return DatasetRunResult(
            status="warning",
            reason=collect_perp.PROBLEM_GUARD_LEFT if has_guard else "perp_flagged",
            action_required=collect_perp.PROBLEM_GUARD_LEFT if has_guard else None,
            last_bar_utc=now_day,
            updated=True,
            skip_breaker=has_guard,
        )
    return DatasetRunResult(
        status="unavailable",
        reason="collection_failed",
        error_code="network_error",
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
        "perp_positioning": run_perp_positioning,
        "direction_workbench": run_direction_workbench,
    }
