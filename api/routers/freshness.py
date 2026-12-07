"""Unified freshness summary, guarded retry control, and mutation header helpers."""
from __future__ import annotations

from datetime import datetime, timezone
import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from api.data import cache, freshness_supervisor, supervisor_adapters
from api.data.circuit_breaker import CircuitBreaker
from api.data.dataset_registry import REGISTRY, VALID_DOMAINS, DatasetSpec, get_system_state, resolve_system_states
from api.data.supervisor_store import SupervisorStore, default_store_path, iso_z, parse_utc, utc_now
from api.data.telegram_notifier import redact_secrets
from api.models.freshness import (
    DomainFreshnessSummary,
    FreshnessRetryRequest,
    FreshnessRetryResponse,
    FreshnessSummaryResponse,
    SupervisorSummary,
    SystemEventEntry,
    SystemEventsResponse,
)

router = APIRouter(prefix="/api/freshness", tags=["freshness"])

HEARTBEAT_THRESHOLD_SECONDS = 90.0

_BLOCKING_ACTIONS = frozenset({
    "set-api-key",
    "refresh-credentials",
    "check-proxy",
    "takeover-guard-left",
    "inspect-schema-drift",
})
_BLOCKING_REASONS = frozenset({
    "auth_error",
    "geo_blocked",
    "credential_missing",
    "lock-guard-left",
    "schema_drift",
    "unit_mismatch",
})
_RETRY_PREFIX = "retry:"


def _now_utc(sup: freshness_supervisor.FreshnessSupervisor | None = None) -> datetime:
    if sup is not None:
        try:
            return utc_now(sup._utc_clock())
        except Exception:
            pass
    return datetime.now(timezone.utc)


def _store_if_present(sup: freshness_supervisor.FreshnessSupervisor | None) -> SupervisorStore | None:
    if sup is not None:
        return sup.store
    if default_store_path().exists():
        return SupervisorStore()
    return None


def _heartbeat_age(hb: dict[str, Any] | None, now: datetime) -> float | None:
    if hb is None or not hb.get("last_tick_utc"):
        return None
    try:
        return max(0.0, (now - parse_utc(str(hb["last_tick_utc"]))).total_seconds())
    except Exception:
        return None


def build_supervisor_summary(
    store: SupervisorStore | None,
    sup: freshness_supervisor.FreshnessSupervisor | None,
    now: datetime,
    *,
    states_by_id: dict[str, dict[str, Any]] | None = None,
) -> tuple[SupervisorSummary, bool, int, bool, list[str]]:
    """Build `SupervisorSummary` + `(alive, freshness_revision, bootstrapping, in_flight_datasets)`."""
    running = sup is not None and sup.running
    disabled_reason = None if running else freshness_supervisor.supervisor_disabled_reason()

    hb = store.get_heartbeat(freshness_supervisor.WORKER_NAME) if store is not None else None
    collector_hb = store.get_heartbeat("attention-collector") if store is not None else None
    feeder_hb = store.get_heartbeat("route-feeder") if store is not None else None

    hb_utc = str(hb["last_tick_utc"]) if hb and hb.get("last_tick_utc") else None
    hb_age = _heartbeat_age(hb, now)
    hb_fresh = hb_age is None or hb_age <= HEARTBEAT_THRESHOLD_SECONDS

    alive = bool(running and hb_fresh)
    bootstrapping = bool(sup.bootstrapping) if running else bool(hb and hb.get("bootstrapping"))

    if not running:
        state = "stopped"
    elif not hb_fresh:
        state = "heartbeat_expired"
    elif bootstrapping:
        state = "bootstrapping"
    else:
        state = "ok"

    rev = int(hb["revision"]) if hb and hb.get("revision") is not None else 1
    in_flight_datasets = list(sup.in_flight_datasets) if running else []

    collector_age = _heartbeat_age(collector_hb, now)
    collector_running = collector_age is not None and collector_age <= HEARTBEAT_THRESHOLD_SECONDS

    states = list((states_by_id or {}).values())
    last_refresh_candidates = [str(s["last_success_utc"]) for s in states if s.get("last_success_utc")]
    next_refresh_candidates = [str(s["next_refresh_utc"]) for s in states if s.get("next_refresh_utc")]

    summary = SupervisorSummary(
        running=running,
        state=state,
        disabled_reason=disabled_reason,
        last_heartbeat_utc=hb_utc,
        heartbeat_age_seconds=round(hb_age, 3) if hb_age is not None else None,
        heartbeat_threshold_seconds=HEARTBEAT_THRESHOLD_SECONDS,
        last_refresh_utc=max(last_refresh_candidates) if last_refresh_candidates else None,
        next_refresh_utc=min(next_refresh_candidates) if next_refresh_candidates else None,
        collector_running=collector_running,
        collector_last_heartbeat_utc=str(collector_hb["last_tick_utc"]) if collector_hb and collector_hb.get("last_tick_utc") else None,
        route_feeder_last_heartbeat_utc=str(feeder_hb["last_tick_utc"]) if feeder_hb and feeder_hb.get("last_tick_utc") else None,
    )
    return summary, alive, rev, bootstrapping, in_flight_datasets


def _active_budget_lock(store: SupervisorStore, budget_key: str, now: datetime) -> str | None:
    row = store.get_budget(budget_key)
    if row is None:
        return None
    try:
        win_start = parse_utc(str(row["window_started_utc"]))
        win_secs = int(row["window_seconds"])
        if (now - win_start).total_seconds() < win_secs and int(row["used_units"]) >= int(row["max_units"]):
            return str(row["unlock_at_utc"])
    except Exception:
        return None
    return None


def evaluate_spec_retry_block(
    store: SupervisorStore | None,
    spec: DatasetSpec,
    now: datetime,
    *,
    dataset_state: dict[str, Any] | None = None,
    system_states: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any]] | None:
    """Return `(status_code, detail)` if `spec` is hard-blocked (`409`) or breaker-blocked (`429`)."""
    sys_st = get_system_state(spec.dataset_id, system_states) if system_states is not None else get_system_state(spec.dataset_id)
    if sys_st is not None and not sys_st.enabled:
        return (
            409,
            {
                "reason": redact_secrets(sys_st.reason) if sys_st.reason else sys_st.state,
                "state": sys_st.state,
                "dataset_id": spec.dataset_id,
                "root_system_id": sys_st.root_system_id,
                "action_required": None,
                "budget_unlock_utc": None,
            },
        )
    if spec.recovery_mode == "observe_only":
        return (
            409,
            {
                "reason": "observe-only",
                "dataset_id": spec.dataset_id,
                "action_required": None,
                "budget_unlock_utc": None,
            },
        )
    if not spec.retryable_manually:
        return (
            409,
            {
                "reason": "forward_only_non_retryable",
                "dataset_id": spec.dataset_id,
                "action_required": None,
                "budget_unlock_utc": None,
            },
        )
    if store is None:
        return None

    ds = dataset_state if dataset_state is not None else store.get_dataset_state(spec.dataset_id)
    if ds is not None:
        action_req = ds.get("action_required")
        ds_reason = ds.get("reason")
        unlock_utc = ds.get("budget_unlock_utc")
        if action_req in _BLOCKING_ACTIONS:
            return (
                409,
                {
                    "reason": redact_secrets(str(ds_reason)) if ds_reason else action_req,
                    "dataset_id": spec.dataset_id,
                    "action_required": action_req,
                    "budget_unlock_utc": unlock_utc,
                },
            )
        if ds_reason in _BLOCKING_REASONS:
            return (
                409,
                {
                    "reason": redact_secrets(str(ds_reason)),
                    "dataset_id": spec.dataset_id,
                    "action_required": action_req,
                    "budget_unlock_utc": unlock_utc,
                },
            )
        if unlock_utc:
            try:
                if now < parse_utc(str(unlock_utc)):
                    return (
                        409,
                        {
                            "reason": "budget_locked",
                            "dataset_id": spec.dataset_id,
                            "action_required": action_req,
                            "budget_unlock_utc": str(unlock_utc),
                        },
                    )
            except Exception:
                pass

    if spec.budget_key:
        unlock = _active_budget_lock(store, spec.budget_key, now)
        if unlock is not None:
            return (
                409,
                {
                    "reason": "budget_locked",
                    "dataset_id": spec.dataset_id,
                    "budget_key": spec.budget_key,
                    "action_required": None,
                    "budget_unlock_utc": unlock,
                },
            )
    return None


def _open_breaker_cooldown(
    breaker: CircuitBreaker | None,
    provider: str,
    now: datetime,
) -> tuple[int, str] | None:
    if breaker is None:
        return None
    row = breaker.get_state(provider)
    if row is None or row.get("state") != "open":
        return None
    until = row.get("cooldown_until_utc")
    if not until:
        return None
    try:
        remaining = int((parse_utc(str(until)) - now).total_seconds())
    except Exception:
        return None
    if remaining > 0:
        return (remaining, str(until))
    return None


def _active_retry_cooldown(
    store: SupervisorStore | None,
    target_key: str,
    now: datetime,
) -> tuple[int, str] | None:
    if store is None:
        return None
    unlock = _active_budget_lock(store, f"{_RETRY_PREFIX}{target_key}", now)
    if unlock is None:
        return None
    try:
        remaining = max(1, int((parse_utc(unlock) - now).total_seconds()))
        return (remaining, unlock)
    except Exception:
        return None


def enforce_legacy_retry_guards(dataset_id: str, *, consume_cooldown: bool = True) -> None:
    """Enforce `409`/`429` supervisor guards on bridged legacy refresh endpoints."""
    sup = freshness_supervisor.current_supervisor()
    store = _store_if_present(sup)
    if store is None:
        return
    now = _now_utc(sup)
    spec = REGISTRY.get(dataset_id)

    blocked = evaluate_spec_retry_block(store, spec, now)
    if blocked is not None:
        code, detail = blocked
        raise HTTPException(status_code=code, detail=detail)

    breaker = CircuitBreaker(store)
    br_wait = _open_breaker_cooldown(breaker, spec.provider, now)
    if br_wait is not None:
        secs, until = br_wait
        raise HTTPException(
            status_code=429,
            detail={"reason": "circuit_open", "provider": spec.provider, "cooldown_until_utc": until, "retry_after_seconds": secs},
            headers={"Retry-After": str(secs)},
        )

    if consume_cooldown:
        res = store.reserve_budget(
            f"{_RETRY_PREFIX}{spec.dataset_id}",
            max(1, int(spec.retry_cooldown_seconds)),
            1,
            now_utc=now,
        )
        if not res.allowed:
            secs = max(1, int((parse_utc(res.unlock_at_utc) - now).total_seconds()))
            raise HTTPException(
                status_code=429,
                detail={"reason": "retry_cooldown", "unlock_at_utc": res.unlock_at_utc, "retry_after_seconds": secs},
                headers={"Retry-After": str(secs)},
            )
    else:
        existing_cd = _active_retry_cooldown(store, spec.dataset_id, now)
        if existing_cd is not None:
            secs, unlock = existing_cd
            raise HTTPException(
                status_code=429,
                detail={"reason": "retry_cooldown", "unlock_at_utc": unlock, "retry_after_seconds": secs},
                headers={"Retry-After": str(secs)},
            )


def attach_freshness_headers(
    response: Response,
    *,
    domain: str | None = None,
    symbol: str | None = None,
    dataset_id: str | None = None,
    reason: str = "mutation",
    enqueue: bool = True,
) -> None:
    """Enqueue targeted supervisor refresh work (if running) and attach `X-Freshness-*` headers."""
    sup = freshness_supervisor.current_supervisor()
    if sup is not None and sup.running:
        enqueued: list[str] = []
        if enqueue:
            if symbol is not None and domain is not None:
                enqueued = sup.enqueue_symbol(domain, symbol, force=True)
            elif dataset_id is not None:
                if sup.enqueue_dataset(dataset_id, force=True, reason=reason, priority_override=1):
                    enqueued = [dataset_id]
            elif domain is not None:
                enqueued = sup.enqueue_domain(domain, force=True, reason=reason)
        rev = sup.freshness_revision
        in_flight = sup.in_flight or bool(enqueued)
    else:
        store = _store_if_present(None)
        hb = store.get_heartbeat(freshness_supervisor.WORKER_NAME) if store is not None else None
        rev = int(hb["revision"]) if hb and hb.get("revision") is not None else 1
        in_flight = False

    response.headers["X-Freshness-Revision"] = str(rev)
    response.headers["X-Freshness-In-Flight"] = "true" if in_flight else "false"


def _worst_status(statuses: list[str]) -> str:
    if not statuses:
        return "bootstrapping"
    active_statuses = [s for s in statuses if s not in ("turned_off_manual", "turned_off_cascade")]
    if not active_statuses:
        return "turned_off_manual" if "turned_off_manual" in statuses else "turned_off_cascade"
    if "unavailable" in active_statuses:
        return "unavailable"
    if "warning" in active_statuses:
        return "warning"
    if "bootstrapping" in active_statuses:
        return "bootstrapping"
    return "current"


def maybe_sync_pair_trading_telemetry(
    store: SupervisorStore,
    sup: freshness_supervisor.FreshnessSupervisor | None,
    now: datetime,
) -> bool:
    """Sync Pair Trading telemetry, throttled to <= 10s when a live supervisor is running."""
    if sup is not None and sup.running:
        try:
            now_mono = float(sup._mono_clock())
        except Exception:
            now_mono = time.monotonic()
        last_mono = getattr(sup, "_last_pt_sync_mono", None)
        if last_mono is not None and (now_mono - float(last_mono)) <= 10.0:
            return False
        synced = supervisor_adapters.sync_pair_trading_telemetry(
            store, now_utc=now, now_mono=now_mono, notifier=sup.notifier
        )
        sup._last_pt_sync_mono = now_mono
        return synced
    return supervisor_adapters.sync_pair_trading_telemetry(store, now_utc=now)


@router.get("/summary", response_model=FreshnessSummaryResponse)
def get_summary() -> FreshnessSummaryResponse:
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
    sys_states = resolve_system_states()
    breaker = CircuitBreaker(store) if store is not None else None

    sup_summary, alive, rev, bootstrapping, in_flight_datasets = build_supervisor_summary(
        store, sup, now, states_by_id=states_by_id
    )

    domains: dict[str, DomainFreshnessSummary] = {}
    degraded_count = 0
    unavailable_count = 0
    turned_off_count = 0

    for spec in REGISTRY.all():
        sys_st = sys_states.get(spec.dataset_id)
        if sys_st is not None and not sys_st.enabled:
            turned_off_count += 1
            continue
        st = (states_by_id.get(spec.dataset_id) or {}).get("status", "bootstrapping")
        if st == "warning":
            degraded_count += 1
        elif st == "unavailable":
            unavailable_count += 1

    for domain in sorted(VALID_DOMAINS):
        specs = REGISTRY.by_domain(domain)
        ds_ids = [s.dataset_id for s in specs]
        ds_rows = [states_by_id.get(s.dataset_id) for s in specs]
        statuses: list[str] = []
        domain_turned_off = 0
        domain_turned_off_reasons: list[str] = []
        domain_sections: list[str] = []
        seen_sections: set[str] = set()
        for s, r in zip(specs, ds_rows):
            for sec in s.serves_sections:
                if sec not in seen_sections:
                    seen_sections.add(sec)
                    domain_sections.append(sec)
            sys_st = sys_states.get(s.dataset_id)
            if sys_st is not None and not sys_st.enabled:
                statuses.append(sys_st.state)
                domain_turned_off += 1
                if sys_st.reason:
                    domain_turned_off_reasons.append(sys_st.reason)
            else:
                statuses.append(str(r["status"]) if r else "bootstrapping")
        domain_status = _worst_status(statuses)

        last_candidates = [str(r["last_success_utc"]) for r in ds_rows if r and r.get("last_success_utc")]
        if domain == "pair_trading":
            pt_col = states_by_id.get("pair_trading_collector")
            domain_last_refresh_utc: str | None = (
                str(pt_col["last_success_utc"])
                if pt_col and pt_col.get("last_success_utc")
                else (max(last_candidates) if last_candidates else None)
            )
        else:
            domain_last_refresh_utc = max(last_candidates) if last_candidates else None
        next_candidates = [str(r["next_refresh_utc"]) for r in ds_rows if r and r.get("next_refresh_utc")]
        all_observe_only = bool(specs) and all(s.recovery_mode == "observe_only" for s in specs)
        alerts: list[str] = []
        action_required: str | None = None
        budget_unlock_utc: str | None = None
        blocked_reason: str | None = None
        cooldown_seconds = 0
        retry_allowed = True

        hard_blocks = []
        for s in specs:
            sys_st = sys_states.get(s.dataset_id)
            row = states_by_id.get(s.dataset_id)
            if (sys_st is None or sys_st.enabled) and row and row.get("reason") and row.get("status") in ("warning", "unavailable"):
                reason_val = (
                    supervisor_adapters.sanitize_pair_trading_reason(str(row["reason"]))
                    if s.domain == "pair_trading"
                    else redact_secrets(str(row["reason"]))
                )
                alerts.append(f"{s.dataset_id}:{redact_secrets(reason_val)}")
            if (sys_st is None or sys_st.enabled) and row and row.get("action_required") and action_required is None:
                action_required = str(row["action_required"])
            blk = evaluate_spec_retry_block(store, s, now, dataset_state=row, system_states=sys_states)
            if blk is not None:
                hard_blocks.append(blk[1])

        if len(hard_blocks) == len(specs) and hard_blocks:
            retry_allowed = False
            blocked_reason = str(hard_blocks[0].get("reason") or "blocked")
            budget_unlock_utc = hard_blocks[0].get("budget_unlock_utc")
            if hard_blocks[0].get("action_required") and action_required is None:
                action_required = str(hard_blocks[0]["action_required"])
        elif not alive:
            retry_allowed = False
            blocked_reason = "supervisor_stopped"
        else:
            cd_key = specs[0].dataset_id if len(specs) == 1 else f"domain:{domain}"
            cd = _active_retry_cooldown(store, cd_key, now)
            if cd is not None:
                retry_allowed = False
                cooldown_seconds = cd[0]
                blocked_reason = "retry_cooldown"
            else:
                br_waits = [
                    w for w in (_open_breaker_cooldown(breaker, s.provider, now) for s in specs if s.recovery_mode != "derived")
                    if w is not None
                ]
                if br_waits and len(br_waits) == len([s for s in specs if s.recovery_mode != "derived"]):
                    retry_allowed = False
                    cooldown_seconds = max(w[0] for w in br_waits)
                    blocked_reason = "circuit_open"

        domains[domain] = DomainFreshnessSummary(
            status=domain_status,  # type: ignore[arg-type]
            last_refresh_utc=domain_last_refresh_utc,
            next_refresh_utc=None if all_observe_only else (min(next_candidates) if next_candidates else None),
            budget_unlock_utc=budget_unlock_utc,
            retry_allowed=retry_allowed,
            retry_cooldown_seconds=cooldown_seconds,
            retry_blocked_reason=blocked_reason,
            action_required=action_required,
            alerts=alerts,
            datasets=ds_ids,
            display_name=specs[0].report_group if specs else domain,
            report_group=specs[0].report_group if specs else domain,
            serves_sections=domain_sections,
            turned_off_count=domain_turned_off,
            turned_off_reason=redact_secrets(domain_turned_off_reasons[0]) if domain_turned_off_reasons else None,
        )

    in_flight = bool(in_flight_datasets)
    if not alive:
        global_banner = "supervisor_stopped"
    elif bootstrapping:
        global_banner = "bootstrapping"
    elif in_flight:
        global_banner = "refreshing"
    elif unavailable_count > 0 or degraded_count > 0:
        global_banner = "upstream_degraded"
    else:
        global_banner = "ok"

    if not alive or unavailable_count > 0:
        overall_status = "fail"
    elif degraded_count > 0 or bootstrapping:
        overall_status = "warn"
    else:
        overall_status = "pass"

    return FreshnessSummaryResponse(
        status=overall_status,  # type: ignore[arg-type]
        server_time=iso_z(now),
        supervisor_alive=alive,
        supervisor_heartbeat_at=sup_summary.last_heartbeat_utc,
        freshness_revision=rev,
        in_flight=in_flight,
        in_flight_datasets=in_flight_datasets,
        bootstrapping=bootstrapping,
        supervisor=sup_summary,
        global_banner=global_banner,  # type: ignore[arg-type]
        degraded_count=degraded_count,
        unavailable_count=unavailable_count,
        turned_off_count=turned_off_count,
        domains=domains,
    )


def _require_json_no_query(request: Request) -> None:
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise HTTPException(status_code=415, detail="Content-Type must be application/json")
    if request.query_params:
        raise HTTPException(status_code=422, detail="Query parameters are not allowed")


@router.post("/retry", status_code=202, response_model=FreshnessRetryResponse, dependencies=[Depends(_require_json_no_query)])
def post_retry(response: Response, body: FreshnessRetryRequest) -> FreshnessRetryResponse:

    if body.domain is None and body.dataset_id is None:
        raise HTTPException(status_code=422, detail="domain or dataset_id is required")

    if body.dataset_id is not None:
        if body.dataset_id not in REGISTRY:
            raise HTTPException(status_code=422, detail=f"Unknown dataset_id: {body.dataset_id}")
        spec = REGISTRY.get(body.dataset_id)
        if body.domain is not None and body.domain != spec.domain:
            raise HTTPException(status_code=422, detail=f"dataset_id {body.dataset_id} does not belong to domain {body.domain}")
        specs: tuple[DatasetSpec, ...] = (spec,)
        target_key = spec.dataset_id
        cooldown_seconds = spec.retry_cooldown_seconds
    else:
        assert body.domain is not None
        if body.domain not in VALID_DOMAINS:
            raise HTTPException(status_code=422, detail=f"Unknown domain: {body.domain}")
        specs = REGISTRY.by_domain(body.domain)
        target_key = specs[0].dataset_id if len(specs) == 1 else f"domain:{body.domain}"
        cooldown_seconds = max((s.retry_cooldown_seconds for s in specs), default=60)

    sup = freshness_supervisor.current_supervisor()
    now = _now_utc(sup)
    store = _store_if_present(sup)

    # Check non-retryable / locked budget / credential or geo blocks (409)
    unblocked: list[DatasetSpec] = []
    blocks: list[tuple[int, dict[str, Any]]] = []
    for spec in specs:
        blk = evaluate_spec_retry_block(store, spec, now)
        if blk is not None:
            blocks.append(blk)
        else:
            unblocked.append(spec)

    if not unblocked:
        code, detail = blocks[0]
        raise HTTPException(status_code=code, detail=detail)

    # Check supervisor liveness (503)
    if sup is None or not sup.running:
        raise HTTPException(
            status_code=503,
            detail={
                "reason": "supervisor_stopped",
                "disabled_reason": freshness_supervisor.supervisor_disabled_reason(),
            },
        )

    # Check open circuit breakers (429)
    breaker = CircuitBreaker(sup.store)
    breaker_waits: list[tuple[int, str, str]] = []
    ready_specs: list[DatasetSpec] = []
    for spec in unblocked:
        wait = _open_breaker_cooldown(breaker, spec.provider, now) if spec.recovery_mode != "derived" else None
        if wait is not None:
            breaker_waits.append((wait[0], wait[1], spec.provider))
        else:
            ready_specs.append(spec)

    if not ready_specs and breaker_waits:
        secs, until, prov = breaker_waits[0]
        raise HTTPException(
            status_code=429,
            detail={"reason": "circuit_open", "provider": prov, "cooldown_until_utc": until, "retry_after_seconds": secs},
            headers={"Retry-After": str(secs)},
        )

    # Atomic SQLite cooldown check-and-set (429)
    cooldown_res = sup.store.reserve_budget(
        f"{_RETRY_PREFIX}{target_key}",
        max(1, int(cooldown_seconds)),
        1,
        now_utc=now,
    )
    if not cooldown_res.allowed:
        secs = max(1, int((parse_utc(cooldown_res.unlock_at_utc) - now).total_seconds()))
        raise HTTPException(
            status_code=429,
            detail={"reason": "retry_cooldown", "unlock_at_utc": cooldown_res.unlock_at_utc, "retry_after_seconds": secs},
            headers={"Retry-After": str(secs)},
        )

    enqueued: list[str] = []
    for spec in ready_specs:
        sup.enqueue_dataset(spec.dataset_id, force=True, reason="manual_retry", priority_override=1)
        enqueued.append(spec.dataset_id)

    new_rev = sup.store.bump_revision(freshness_supervisor.WORKER_NAME, now_utc=now)
    response.headers["X-Freshness-Revision"] = str(new_rev)
    response.headers["X-Freshness-In-Flight"] = "true" if (sup.in_flight or enqueued) else "false"
    return FreshnessRetryResponse(
        accepted=True,
        freshness_revision=new_rev,
        in_flight=sup.in_flight or bool(enqueued),
        enqueued=enqueued,
    )


@router.get("/events", response_model=SystemEventsResponse)
def get_events(
    limit: int = Query(default=50, ge=1, le=200),
    dataset_id: str | None = Query(default=None),
    event_type: str | None = Query(default=None),
) -> SystemEventsResponse:
    sup = freshness_supervisor.current_supervisor()
    store = _store_if_present(sup)
    if store is None:
        return SystemEventsResponse(events=[])
    rows = store.list_events(limit=limit, dataset_id=dataset_id, event_type=event_type)
    entries = [
        SystemEventEntry(
            id=int(row["id"]),
            ts_utc=str(row["ts_utc"]),
            event_type=str(row["event_type"]),
            dataset_id=row.get("dataset_id"),
            status=row.get("status"),
            reason=redact_secrets(str(row["reason"])) if row.get("reason") else None,
            duration_ms=int(row["duration_ms"]) if row.get("duration_ms") is not None else None,
            detail=redact_secrets(str(row["detail"])) if row.get("detail") else None,
        )
        for row in rows
    ]
    return SystemEventsResponse(events=entries)
