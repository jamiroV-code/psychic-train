"""System operations status endpoint (`GET /api/system/status`).

Exposes supervisor/collector/route-feeder heartbeats, all registered dataset
states, active circuit breakers, rolling budget unlock times, relative
quarantine entries, 24h auto-healed count, and bounded retention counts.
Never exposes secrets, tokens, URLs, raw exception strings, absolute OS paths,
or banned stance/verdict tokens.
"""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter

from api.data import cache, freshness_supervisor, supervisor_adapters
from api.data.circuit_breaker import CircuitBreaker
from api.data.dataset_registry import DEFAULT_WORKERS, REGISTRY, resolve_system_states
from api.data.supervisor_store import SupervisorStore, default_store_path, parse_utc
from api.data.telegram_notifier import redact_secrets
from api.models.freshness import (
    CircuitBreakerStatus,
    QuarantineLogEntry,
    RetentionStats,
    RollingBudgetStatus,
    SystemDatasetStatus,
    SystemEventEntry,
    SystemHeartbeatEntry,
    SystemStatusResponse,
    SystemWorkerStatus,
)
from api.routers.freshness import (
    HEARTBEAT_THRESHOLD_SECONDS,
    _heartbeat_age,
    _now_utc,
    build_supervisor_summary,
    maybe_sync_pair_trading_telemetry,
)

router = APIRouter(prefix="/api/system", tags=["system"])


def _safe_relative_quarantine_path(raw: str, dataset_id: str) -> str:
    """Guarantee a strictly relative POSIX path under `quarantine/` with no OS prefixes."""
    cleaned = str(raw or "").replace("\\", "/").strip()
    if (
        not cleaned
        or os.path.isabs(cleaned)
        or cleaned.startswith("/")
        or ":" in cleaned
        or ".." in Path(cleaned).parts
    ):
        name = Path(cleaned).name or "payload.bin"
        return f"quarantine/{dataset_id}/{name}"
    return cleaned


def _dir_stats(directory: Path) -> tuple[int, int]:
    if not directory.is_dir():
        return 0, 0
    count = 0
    total_bytes = 0
    for item in directory.rglob("*"):
        if item.is_file():
            count += 1
            try:
                total_bytes += item.stat().st_size
            except OSError:
                pass
    return count, total_bytes


def _extract_data_day(last_bar_utc: str | None) -> str | None:
    if not last_bar_utc or len(last_bar_utc) < 10:
        return None
    return str(last_bar_utc)[:10]


@router.get("/status", response_model=SystemStatusResponse)
def get_system_status() -> SystemStatusResponse:
    sup = freshness_supervisor.current_supervisor()
    now = _now_utc(sup)
    pt_dir = cache.cache_root() / "pair_trading"
    pt_has_telemetry = any(
        (pt_dir / sub).exists()
        for sub in ("_collector/heartbeat.json", "_collector/job_runs.json", "_status", "_budget", "supply/archive")
    )
    store = SupervisorStore() if (sup is not None or default_store_path().exists() or pt_has_telemetry) else None
    if store is not None:
        maybe_sync_pair_trading_telemetry(store, sup, now)

    states_by_id = {
        row["dataset_id"]: row
        for row in (store.list_dataset_states() if store is not None else ())
    }
    sup_summary, _alive, rev, bootstrapping, _ = build_supervisor_summary(
        store, sup, now, states_by_id=states_by_id
    )

    heartbeats: list[SystemHeartbeatEntry] = []
    if store is not None:
        for hb in store.list_heartbeats():
            heartbeats.append(
                SystemHeartbeatEntry(
                    worker_name=str(hb["worker_name"]),
                    pid=int(hb["pid"]),
                    started_at_utc=str(hb["started_at_utc"]),
                    last_tick_utc=str(hb["last_tick_utc"]),
                    bootstrapping=bool(hb["bootstrapping"]),
                    active_jobs=[str(j) for j in (hb.get("active_jobs") or [])],
                    revision=int(hb["revision"]),
                    last_digest_date_brussels=hb.get("last_digest_date_brussels"),
                )
            )

    breaker_rows = CircuitBreaker(store).list_states() if store is not None else []
    breakers_by_provider = {str(b["provider"]): b for b in breaker_rows}
    circuit_breakers = [
        CircuitBreakerStatus(
            provider=str(b["provider"]),
            state=b["state"],
            consecutive_failures=int(b["consecutive_failures"]),
            failure_threshold=int(b["failure_threshold"]),
            cooldown_seconds=float(b["cooldown_seconds"]),
            opened_at_utc=b.get("opened_at_utc"),
            cooldown_until_utc=b.get("cooldown_until_utc"),
            last_error_code=redact_secrets(str(b["last_error_code"])) if b.get("last_error_code") else None,
            probe_in_flight=bool(b.get("probe_in_flight")),
            updated_at_utc=b.get("updated_at_utc"),
        )
        for b in breaker_rows
    ]

    datasets: list[SystemDatasetStatus] = []
    sys_states = resolve_system_states()
    total_auto_healed = 0
    for spec in REGISTRY.topological_order():
        row = states_by_id.get(spec.dataset_id)
        sys_st = sys_states.get(spec.dataset_id)
        br = breakers_by_provider.get(spec.provider)
        breaker_state = str(br["state"]) if br is not None else "closed"
        healed = int(row.get("auto_healed_count_24h") or 0) if row else 0
        total_auto_healed += healed
        last_bar_utc = row.get("last_bar_utc") if row else None
        if sys_st is not None and not sys_st.enabled:
            effective_status = sys_st.state
            clean_reason = redact_secrets(sys_st.reason or sys_st.state)
            turned_off_state = sys_st.state
            turned_off_root_id = sys_st.root_system_id
            turned_off_root_name = sys_st.root_display_name
        else:
            effective_status = row["status"] if row else "bootstrapping"
            raw_reason = row.get("reason") if row else None
            if raw_reason and spec.domain == "pair_trading":
                clean_reason = supervisor_adapters.sanitize_pair_trading_reason(str(raw_reason))
            elif raw_reason:
                clean_reason = redact_secrets(str(raw_reason))
            else:
                clean_reason = None
            turned_off_state = "active"
            turned_off_root_id = None
            turned_off_root_name = None
        datasets.append(
            SystemDatasetStatus(
                dataset_id=spec.dataset_id,
                domain=spec.domain,
                provider=spec.provider,
                display_name=spec.display_name or spec.dataset_id,
                report_group=spec.report_group or spec.domain,
                serves_sections=list(spec.serves_sections),
                turned_off_state=turned_off_state,
                turned_off_root_id=turned_off_root_id,
                turned_off_root_name=turned_off_root_name,
                data_day=_extract_data_day(last_bar_utc),
                status=effective_status,
                reason=clean_reason,
                recovery_mode=spec.recovery_mode,
                calendar_profile=spec.calendar_profile,
                breaker_state=breaker_state,
                upstream_dataset_id=row.get("upstream_dataset_id") if row else None,
                last_success_utc=row.get("last_success_utc") if row else None,
                last_attempt_utc=row.get("last_attempt_utc") if row else None,
                last_bar_utc=last_bar_utc,
                next_refresh_utc=row.get("next_refresh_utc") if row else None,
                next_attempt_utc=row.get("next_attempt_utc") if row else None,
                budget_unlock_utc=row.get("budget_unlock_utc") if row else None,
                action_required=None if (sys_st is not None and not sys_st.enabled) else (row.get("action_required") if row else None),
                consecutive_failures=int(row.get("consecutive_failures") or 0) if row else 0,
                auto_healed_count_24h=healed,
                internal_gaps=[str(g) for g in (row.get("internal_gaps") or [])] if row else [],
                permanent_gaps=[str(g) for g in (row.get("permanent_gaps") or [])] if row else [],
                schema_version=row.get("schema_version") if row else None,
            )
        )

    hb_by_name = {hb.worker_name: hb for hb in heartbeats}
    workers: list[SystemWorkerStatus] = []
    for worker in DEFAULT_WORKERS:
        wst = sys_states.get(worker.worker_id)
        hb_entry = hb_by_name.get(worker.heartbeat_worker_name) if worker.heartbeat_worker_name else None
        hb_age = _heartbeat_age({"last_tick_utc": hb_entry.last_tick_utc} if hb_entry else None, now)
        is_running = bool(
            (wst is None or wst.enabled)
            and hb_age is not None
            and hb_age <= HEARTBEAT_THRESHOLD_SECONDS
        )
        workers.append(
            SystemWorkerStatus(
                worker_id=worker.worker_id,
                display_name=worker.display_name,
                report_group=worker.report_group,
                serves_sections=list(worker.serves_sections),
                depends_on=list(wst.depends_on if wst is not None else worker.depends_on_systems),
                state=wst.state if wst is not None else "active",
                enabled=wst.enabled if wst is not None else worker.enabled,
                reason=redact_secrets(wst.reason) if (wst is not None and wst.reason) else None,
                root_system_id=wst.root_system_id if wst is not None else None,
                root_display_name=wst.root_display_name if wst is not None else None,
                root_reason=redact_secrets(wst.root_reason) if (wst is not None and wst.root_reason) else None,
                heartbeat_worker_name=worker.heartbeat_worker_name,
                last_tick_utc=hb_entry.last_tick_utc if hb_entry else None,
                running=is_running,
            )
        )

    rolling_budgets: list[RollingBudgetStatus] = []
    if store is not None:
        for b in store.list_budgets():
            key = str(b["budget_key"])
            if key.startswith("retry:"):
                continue
            max_u = int(b["max_units"])
            used_u = int(b["used_units"])
            win_secs = int(b["window_seconds"])
            try:
                in_window = (now - parse_utc(str(b["window_started_utc"]))).total_seconds() < win_secs
            except Exception:
                in_window = False
            locked = in_window and used_u >= max_u
            rolling_budgets.append(
                RollingBudgetStatus(
                    budget_key=key,
                    window_seconds=win_secs,
                    max_units=max_u,
                    used_units=used_u,
                    remaining_units=max(0, max_u - used_u) if in_window else max_u,
                    window_started_utc=str(b["window_started_utc"]),
                    unlock_at_utc=str(b["unlock_at_utc"]),
                    last_attempt_utc=str(b["last_attempt_utc"]),
                    locked=locked,
                )
            )

    quarantine_log: list[QuarantineLogEntry] = []
    if store is not None:
        for entry in store.list_quarantine_entries():
            ds_id = str(entry["dataset_id"])
            quarantine_log.append(
                QuarantineLogEntry(
                    id=int(entry["id"]),
                    dataset_id=ds_id,
                    provider=str(entry["provider"]),
                    reason=redact_secrets(str(entry["reason"])),
                    quarantine_path=_safe_relative_quarantine_path(str(entry["quarantine_path"]), ds_id),
                    payload_sha256=str(entry["payload_sha256"]),
                    created_at_utc=str(entry["created_at_utc"]),
                )
            )

    root = cache.data_root()
    q_count, q_bytes = _dir_stats(root / "quarantine")
    l_count, l_bytes = _dir_stats(root / "logs")

    recent_events: list[SystemEventEntry] = []
    if store is not None:
        for ev in store.list_events(limit=50):
            recent_events.append(
                SystemEventEntry(
                    id=int(ev["id"]),
                    ts_utc=str(ev["ts_utc"]),
                    event_type=str(ev["event_type"]),
                    dataset_id=ev.get("dataset_id"),
                    status=ev.get("status"),
                    reason=redact_secrets(str(ev["reason"])) if ev.get("reason") else None,
                    duration_ms=int(ev["duration_ms"]) if ev.get("duration_ms") is not None else None,
                    detail=redact_secrets(str(ev["detail"])) if ev.get("detail") else None,
                )
            )

    return SystemStatusResponse(
        server_time=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        freshness_revision=rev,
        bootstrapping=bootstrapping,
        supervisor=sup_summary,
        heartbeats=heartbeats,
        datasets=datasets,
        workers=workers,
        circuit_breakers=circuit_breakers,
        rolling_budgets=rolling_budgets,
        quarantine_log=quarantine_log,
        auto_healed_count_24h=total_auto_healed,
        retention=RetentionStats(
            quarantine_count=q_count,
            quarantine_bytes=q_bytes,
            log_files=l_count,
            log_bytes=l_bytes,
        ),
        recent_events=recent_events,
    )
