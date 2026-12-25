"""Unified FreshnessSupervisor scheduler (`threading` + `Event` + `heapq`).

Drives priority-staggered cold boot, pre-expiry proactive refreshes, bounded
backfillable gap healing, forward-only permanent-gap honesty, persistent circuit
breaker enforcement, DAG downstream propagation & recomputation, 15s heartbeats,
bounded quarantine/retention sweeps, and Telegram escalation + Brussels digest.
"""
from __future__ import annotations

import dataclasses
import heapq
import inspect
import logging
import os
import threading
import time
from collections import defaultdict
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, time as dtime, timedelta, timezone
from typing import Any, Callable, Iterable, Literal, Mapping

from api.data.circuit_breaker import CircuitBreaker, normalize_error_code
from api.data.dataset_registry import DatasetRegistry, DatasetSpec, REGISTRY, SystemState, resolve_system_states
from api.data.freshness_calendars import detect_series_gaps
from api.data.logging_config import attach_redacting_filter
from api.data.reliability import audit as reliability_audit
from api.data.staging_quarantine import prune_bounded_artifacts
from api.data.supervisor_store import SupervisorStore, iso_z, parse_utc, utc_now
from api.data.telegram_notifier import DEFAULT_DIGEST_TIME, TelegramNotifier

logger = logging.getLogger(__name__)
attach_redacting_filter(logger)

WORKER_NAME = "freshness-supervisor"
DEFAULT_MAX_WORKERS = 4
DEFAULT_HEARTBEAT_INTERVAL_SECONDS = 15.0
ATTENTION_OBSERVED_SYNC_SECONDS = 300.0  # PC attention sources write once a day; a 5-minute look is plenty
DEFAULT_RETENTION_INTERVAL_SECONDS = 3600.0
DEFAULT_PRIORITY_STAGGER_SECONDS = 2.0
DEFAULT_BASE_BACKOFF_SECONDS = 60.0
DEFAULT_MAX_BACKOFF_SECONDS = 3600.0
STOP_JOIN_TIMEOUT_SECONDS = 10.0

NormalizedStatus = Literal["current", "warning", "unavailable"]


@dataclass(frozen=True)
class DatasetRunResult:
    status: str = "current"
    reason: str | None = None
    last_bar_utc: datetime | str | None = None
    expiry_utc: datetime | str | None = None
    next_attempt_utc: datetime | str | None = None
    budget_unlock_utc: datetime | str | None = None
    action_required: str | None = None
    internal_gaps: list[str] | None = None
    permanent_gaps: list[str] | None = None
    observed_dates: list[str] | None = None
    gap_window_start: str | None = None
    gap_window_end: str | None = None
    auto_healed_count: int = 0
    schema_version: str | None = None
    error_code: str | None = None
    updated: bool = True
    skip_breaker: bool = False
    # Step R (R1): one row per sub-source (`subsource_id`, `status`, `reason`, `last_bar_utc`, `audited`), written to
    # `dataset_subsources`. `known_subsource_ids` (full runs only) lists every planned id, the skipped ones too, so
    # only ids that left the list are deleted. None leaves the stored rows alone.
    subsources: list[dict[str, Any]] | None = None
    known_subsource_ids: tuple[str, ...] | None = None


@dataclass(frozen=True)
class JobContext:
    dataset_id: str
    spec: DatasetSpec
    store: SupervisorStore
    now_utc: datetime
    force: bool = False
    symbols: tuple[tuple[str, str | None], ...] = ()
    gaps_to_backfill: tuple[str, ...] = ()
    reason: str = "scheduled"


def _normalize_status(raw: str | None) -> NormalizedStatus:
    val = str(raw or "unavailable").strip().lower()
    if val in ("current", "ok"):
        return "current"
    if val in ("warning", "stale"):
        return "warning"
    return "unavailable"


def _opt_iso_z(value: datetime | str | None) -> str | None:
    if value is None:
        return None
    return iso_z(value)


def _coerce_result(raw: Any) -> DatasetRunResult:
    if isinstance(raw, DatasetRunResult):
        return raw
    if raw is None:
        return DatasetRunResult(status="current")
    if isinstance(raw, Mapping):
        return DatasetRunResult(
            status=str(raw.get("status", "current")),
            reason=raw.get("reason"),
            last_bar_utc=raw.get("last_bar_utc"),
            expiry_utc=raw.get("expiry_utc"),
            next_attempt_utc=raw.get("next_attempt_utc"),
            budget_unlock_utc=raw.get("budget_unlock_utc"),
            action_required=raw.get("action_required"),
            internal_gaps=list(raw["internal_gaps"]) if raw.get("internal_gaps") is not None else None,
            permanent_gaps=list(raw["permanent_gaps"]) if raw.get("permanent_gaps") is not None else None,
            observed_dates=list(raw["observed_dates"]) if raw.get("observed_dates") is not None else None,
            gap_window_start=raw.get("gap_window_start"),
            gap_window_end=raw.get("gap_window_end"),
            auto_healed_count=int(raw.get("auto_healed_count") or 0),
            schema_version=raw.get("schema_version"),
            error_code=raw.get("error_code"),
            updated=bool(raw.get("updated", True)),
            skip_breaker=bool(raw.get("skip_breaker", False)),
            subsources=list(raw["subsources"]) if raw.get("subsources") is not None else None,
            known_subsource_ids=(
                tuple(raw["known_subsource_ids"]) if raw.get("known_subsource_ids") is not None else None
            ),
        )
    status = getattr(raw, "status", "current")
    reason = getattr(raw, "reason", None)
    return DatasetRunResult(status=str(status), reason=reason)


def _call_handler(handler: Callable[..., Any], ctx: JobContext) -> DatasetRunResult:
    """Run one handler inside the audit run scope (Step R, P12): the direct and the pool path both pass here.

    The run's verdicts are merged into `subsources`; an exception of the handler itself is passed on unchanged.
    """
    try:
        sig = inspect.signature(handler)
        accepts_positional = any(
            p.kind in (
                inspect.Parameter.POSITIONAL_ONLY,
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                inspect.Parameter.VAR_POSITIONAL,
            )
            for p in sig.parameters.values()
        )
    except (ValueError, TypeError):
        accepts_positional = True
    with reliability_audit.audit_run(ctx.store, ctx.dataset_id, ctx.now_utc) as run:
        raw = handler(ctx) if accepts_positional else handler()
    res = _coerce_result(raw)
    try:
        merged = reliability_audit.merge_subsources(res.subsources, run.subsource_rows(), res.known_subsource_ids)
    except Exception:
        logger.exception("merging audited sub-sources failed for %s", ctx.dataset_id)
        return res
    return dataclasses.replace(res, subsources=merged) if merged is not None else res


class FreshnessSupervisor:
    """Single-scheduler, bounded-pool supervisor for all registered datasets."""

    def __init__(
        self,
        *,
        store: SupervisorStore | None = None,
        registry: DatasetRegistry = REGISTRY,
        breaker: CircuitBreaker | None = None,
        notifier: TelegramNotifier | None = None,
        handlers: Mapping[str, Callable[..., Any]] | None = None,
        utc_clock: Callable[[], datetime] | None = None,
        mono_clock: Callable[[], float] | None = None,
        wake: threading.Event | None = None,
        max_workers: int = DEFAULT_MAX_WORKERS,
        heartbeat_interval_seconds: float = DEFAULT_HEARTBEAT_INTERVAL_SECONDS,
        retention_interval_seconds: float = DEFAULT_RETENTION_INTERVAL_SECONDS,
        priority_stagger_seconds: float = DEFAULT_PRIORITY_STAGGER_SECONDS,
        initial_delay_seconds: float = 0.0,
        base_retry_backoff_seconds: float = DEFAULT_BASE_BACKOFF_SECONDS,
        max_retry_backoff_seconds: float = DEFAULT_MAX_BACKOFF_SECONDS,
        route_feeder_sync: Callable[[SupervisorStore, float], None] | None = None,
        narrative_bot_sync: Callable[[SupervisorStore, float], None] | None = None,
        attention_observed_sync: Callable[[SupervisorStore, datetime], Any] | None = None,
        pair_trading_sync: Callable[..., Any] | None = None,
        digest_time_brussels: dtime = DEFAULT_DIGEST_TIME,
        bootstrap_timeout_seconds: float = 120.0,
    ) -> None:
        self.store = store if store is not None else SupervisorStore()
        self.registry = registry
        self.breaker = breaker if breaker is not None else CircuitBreaker(self.store)
        self.notifier = notifier if notifier is not None else TelegramNotifier(self.store)
        self._handlers: dict[str, Callable[..., Any]] = dict(handlers or {})
        self._utc_clock = utc_clock or (lambda: datetime.now(timezone.utc))
        self._mono_clock = mono_clock or time.monotonic
        self._wake = wake if wake is not None else threading.Event()
        self.max_workers = max(1, int(max_workers))
        self.heartbeat_interval_seconds = float(heartbeat_interval_seconds)
        self.retention_interval_seconds = float(retention_interval_seconds)
        self.priority_stagger_seconds = float(priority_stagger_seconds)
        self.initial_delay_seconds = max(0.0, float(initial_delay_seconds))
        self.base_retry_backoff_seconds = float(base_retry_backoff_seconds)
        self.max_retry_backoff_seconds = float(max_retry_backoff_seconds)
        self._route_feeder_sync = route_feeder_sync
        self._narrative_bot_sync = narrative_bot_sync
        self._attention_observed_sync = attention_observed_sync
        self._last_attention_sync_mono: float | None = None
        self._pair_trading_sync = pair_trading_sync
        self.digest_time_brussels = digest_time_brussels
        self.bootstrap_timeout_seconds = max(0.0, float(bootstrap_timeout_seconds))

        self._lock = threading.RLock()
        self._heap: list[tuple[int, float, str]] = []
        self._scheduled: dict[str, tuple[int, float]] = {}
        self._in_flight: set[str] = set()
        self._futures: dict[Future[DatasetRunResult], tuple[str, JobContext]] = {}
        self._queued_symbols: dict[str, set[tuple[str, str | None]]] = defaultdict(set)
        self._queued_gaps: dict[str, set[str]] = defaultdict(set)
        self._forced: set[str] = set()
        self._pending_reasons: dict[str, str] = {}
        self._p1_passed: set[str] = set()
        self._full_refresh_due_mono: dict[str, float] = {}
        self._job_started_mono: dict[str, float] = {}
        self._last_reconcile_nudge_mono: dict[str, float] = {}

        self._initialized = False
        self._bootstrapping = True
        self._started_at_utc: str | None = None
        self._started_mono: float | None = None
        self._last_heartbeat_mono: float | None = None
        self._last_retention_mono: float | None = None
        self._last_pt_sync_mono: float | None = None

        self._stopping = threading.Event()
        self._thread: threading.Thread | None = None
        self._pool: ThreadPoolExecutor | None = None

    # ------------------------------------------------------------- registration

    def register_handler(self, dataset_id: str, handler: Callable[..., Any]) -> None:
        if dataset_id not in self.registry:
            raise KeyError(f"Unknown dataset_id {dataset_id!r}")
        with self._lock:
            self._handlers[dataset_id] = handler

    def register_handlers(self, handlers: Mapping[str, Callable[..., Any]]) -> None:
        for ds_id, handler in handlers.items():
            self.register_handler(ds_id, handler)

    # --------------------------------------------------------------- properties

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive() and not self._stopping.is_set()

    @property
    def bootstrapping(self) -> bool:
        with self._lock:
            return self._bootstrapping

    @property
    def in_flight_datasets(self) -> list[str]:
        with self._lock:
            return sorted(self._in_flight)

    @property
    def in_flight(self) -> bool:
        with self._lock:
            return bool(self._in_flight)

    @property
    def freshness_revision(self) -> int:
        hb = self.store.get_heartbeat(WORKER_NAME)
        return int(hb["revision"]) if hb is not None else 1

    # ---------------------------------------------------------------- lifecycle

    def _system_states(self) -> dict[str, SystemState]:
        return resolve_system_states(registry=self.registry)

    def _safe_record_event(
        self,
        event_type: str,
        *,
        dataset_id: str | None = None,
        status: str | None = None,
        reason: str | None = None,
        duration_ms: int | None = None,
        detail: str | None = None,
        now_utc: datetime | None = None,
    ) -> None:
        if not hasattr(self.store, "record_event"):
            return
        try:
            self.store.record_event(
                event_type,
                dataset_id=dataset_id,
                status=status,
                reason=reason,
                duration_ms=duration_ms,
                detail=detail,
                now_utc=now_utc,
            )
        except Exception:
            logger.exception("failed to record supervisor event %s", event_type)

    def _record_turned_off_locked(self, spec: DatasetSpec, sys_state: SystemState, now: datetime) -> None:
        existing = self.store.get_dataset_state(spec.dataset_id)
        self.store.upsert_dataset_state(
            dataset_id=spec.dataset_id,
            domain=spec.domain,
            recovery_mode=spec.recovery_mode,
            status=sys_state.state,
            reason=sys_state.reason,
            upstream_dataset_id=sys_state.root_system_id if sys_state.state == "turned_off_cascade" else None,
            last_success_utc=existing.get("last_success_utc") if existing else None,
            last_attempt_utc=existing.get("last_attempt_utc") if existing else None,
            last_bar_utc=existing.get("last_bar_utc") if existing else None,
            next_refresh_utc=None,
            next_attempt_utc=None,
            budget_unlock_utc=existing.get("budget_unlock_utc") if existing else None,
            action_required=None,
            auto_healed_count_24h=int(existing.get("auto_healed_count_24h") or 0) if existing else 0,
            consecutive_failures=0,
            internal_gaps=existing.get("internal_gaps") if existing else [],
            permanent_gaps=existing.get("permanent_gaps") if existing else [],
            schema_version=existing.get("schema_version") if existing else None,
            now_utc=now,
        )
        self._refresh_bootstrapping_locked(now=now, now_mono=float(self._mono_clock()))

    def initialize(self) -> None:
        """Initialize SQLite dataset rows, cold-boot schedule, and initial heartbeat."""
        with self._lock:
            if self._initialized:
                return
            now = utc_now(self._utc_clock())
            now_mono = float(self._mono_clock())
            now_str = iso_z(now)
            self._started_at_utc = now_str
            self._started_mono = now_mono
            try:
                self.store.migrate_legacy_etf_budget()
            except Exception:
                logger.exception("legacy ETF budget migration failed")
            self.breaker.release_orphaned_probes(now_utc=now)
            sys_states = self._system_states()

            p1_ids = [
                s.dataset_id
                for s in self.registry.all()
                if s.priority == 1
                and s.recovery_mode != "observe_only"
                and (sys_states.get(s.dataset_id) is None or sys_states[s.dataset_id].enabled)
            ]
            self._p1_passed.clear()

            for spec in self.registry.topological_order():
                sys_st = sys_states.get(spec.dataset_id)
                if sys_st is not None and not sys_st.enabled:
                    self._record_turned_off_locked(spec, sys_st, now)
                    continue

                existing = self.store.get_dataset_state(spec.dataset_id)
                if existing is None or existing.get("status") in ("turned_off_manual", "turned_off_cascade"):
                    self.store.upsert_dataset_state(
                        dataset_id=spec.dataset_id,
                        domain=spec.domain,
                        recovery_mode=spec.recovery_mode,
                        status="bootstrapping",
                        next_refresh_utc=None if spec.recovery_mode == "observe_only" else now_str,
                        now_utc=now,
                    )
                elif (
                    (
                        existing["status"] == "current"
                        or (
                            existing["status"] == "warning"
                            and (existing.get("last_success_utc") or existing.get("last_bar_utc"))
                        )
                    )
                    and spec.priority == 1
                    and spec.recovery_mode != "observe_only"
                ):
                    self._p1_passed.add(spec.dataset_id)

                if spec.recovery_mode == "observe_only":
                    continue
                stagger = self.initial_delay_seconds + max(0.0, (spec.priority - 1) * self.priority_stagger_seconds)
                due_mono = now_mono + stagger
                self._full_refresh_due_mono[spec.dataset_id] = due_mono
                self._push_schedule_locked(spec.dataset_id, spec.priority, due_mono)

            self._bootstrapping = bool(p1_ids) and not set(p1_ids).issubset(self._p1_passed)
            self._initialized = True
            self._write_heartbeat_locked(now, now_mono)
            self._last_heartbeat_mono = now_mono
            self._last_retention_mono = now_mono

        if self._pair_trading_sync is not None:
            try:
                self._pair_trading_sync(self.store, now, now_mono, notifier=self.notifier)
                with self._lock:
                    self._last_pt_sync_mono = now_mono
            except Exception:
                logger.exception("pair_trading initial telemetry sync failed")

    def start(self) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stopping.clear()
            self.initialize()
            self._pool = ThreadPoolExecutor(max_workers=self.max_workers, thread_name_prefix="freshness-job")
            self._thread = threading.Thread(target=self._loop, name="freshness-supervisor", daemon=True)
            self._thread.start()

    def stop(self, timeout: float = STOP_JOIN_TIMEOUT_SECONDS) -> None:
        self._stopping.set()
        self._wake.set()
        with self._lock:
            thread = self._thread
            pool = self._pool
            self._pool = None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout)
        if pool is not None:
            pool.shutdown(wait=False, cancel_futures=True)

    # ----------------------------------------------------------------- enqueue

    def enqueue_dataset(
        self,
        dataset_id: str,
        *,
        force: bool = False,
        reason: str = "manual",
        priority_override: int | None = None,
    ) -> bool:
        """Schedule `dataset_id` to run immediately and wake the scheduler."""
        if dataset_id not in self.registry:
            raise KeyError(f"Unknown dataset_id {dataset_id!r}")
        with self._lock:
            if not self._initialized:
                self.initialize()
            spec = self.registry.get(dataset_id)
            if spec.recovery_mode == "observe_only":
                return False
            sys_st = self._system_states().get(dataset_id)
            if sys_st is not None and not sys_st.enabled:
                return False
            now_mono = float(self._mono_clock())
            if force:
                self._forced.add(dataset_id)
            self._pending_reasons[dataset_id] = reason
            prio = spec.priority if priority_override is None else int(priority_override)
            already_in_flight = dataset_id in self._in_flight
            self._push_schedule_locked(dataset_id, prio, now_mono)
        self._wake.set()
        return not already_in_flight

    def enqueue_domain(self, domain: str, *, force: bool = False, reason: str = "manual") -> list[str]:
        specs = self.registry.by_domain(domain)
        if not specs:
            raise KeyError(f"Unknown domain {domain!r}")
        enqueued: list[str] = []
        for spec in specs:
            if spec.recovery_mode == "observe_only":
                continue
            if self.enqueue_dataset(spec.dataset_id, force=force, reason=reason):
                enqueued.append(spec.dataset_id)
        return enqueued

    def enqueue_symbol(
        self,
        domain: str,
        symbol: str,
        *,
        timeframe: str | None = None,
        force: bool = True,
    ) -> list[str]:
        """Target a specific symbol/ticker inside `domain` without blocking."""
        norm = symbol.strip().upper()
        specs = self.registry.by_domain(domain)
        if not specs:
            raise KeyError(f"Unknown domain {domain!r}")
        targeted: list[str] = []
        with self._lock:
            if not self._initialized:
                self.initialize()
            sys_states = self._system_states()
            for spec in specs:
                if spec.recovery_mode in ("derived", "observe_only"):
                    continue
                sys_st = sys_states.get(spec.dataset_id)
                if sys_st is not None and not sys_st.enabled:
                    continue
                if spec.dataset_id == "btc_1d" and (norm != "BTC" or timeframe not in (None, "1d")):
                    continue
                if spec.dataset_id == "eth_1d" and (norm != "ETH" or timeframe not in (None, "1d")):
                    continue
                self._queued_symbols[spec.dataset_id].add((norm, timeframe))
                if force:
                    self._forced.add(spec.dataset_id)
                self._pending_reasons[spec.dataset_id] = "symbol_enqueue"
                delay_mono = 0.0 if force else 0.75
                self._push_schedule_locked(spec.dataset_id, 1, float(self._mono_clock()) + delay_mono)
                targeted.append(spec.dataset_id)
        self._wake.set()
        return targeted

    # --------------------------------------------------------- internal helpers

    def _push_schedule_locked(
        self,
        dataset_id: str,
        priority: int,
        due_mono: float,
        *,
        force: bool = False,
    ) -> None:
        current = self._scheduled.get(dataset_id)
        if not force and current is not None and current[1] <= due_mono and current[0] <= priority:
            return
        self._scheduled[dataset_id] = (priority, due_mono)
        heapq.heappush(self._heap, (due_mono, priority, dataset_id))

    def _write_heartbeat_locked(self, now_utc: datetime, now_mono: float) -> int:
        now_str = iso_z(now_utc)
        started = self._started_at_utc or now_str
        return self.store.upsert_heartbeat(
            worker_name=WORKER_NAME,
            pid=os.getpid(),
            started_at_utc=started,
            last_tick_utc=now_str,
            last_tick_mono=now_mono,
            bootstrapping=self._bootstrapping,
            active_jobs=sorted(self._in_flight),
        )

    def _refresh_bootstrapping_locked(
        self,
        *,
        now: datetime | None = None,
        now_mono: float | None = None,
    ) -> None:
        prev_boot = self._bootstrapping
        sys_states = self._system_states()
        p1_ids = {
            s.dataset_id
            for s in self.registry.all()
            if s.priority == 1
            and s.recovery_mode != "observe_only"
            and (sys_states.get(s.dataset_id) is None or sys_states[s.dataset_id].enabled)
        }
        if not p1_ids or p1_ids.issubset(self._p1_passed):
            new_boot = False
        elif self._started_mono is not None:
            cur_mono = float(self._mono_clock()) if now_mono is None else float(now_mono)
            new_boot = (cur_mono - self._started_mono) < self.bootstrap_timeout_seconds
        else:
            new_boot = True
        self._bootstrapping = new_boot
        if self._initialized and prev_boot != new_boot:
            self._safe_record_event(
                "bootstrapping_change",
                status="bootstrapping" if new_boot else "ready",
                detail=f"bootstrapping={new_boot}",
                now_utc=now,
            )

    def _next_wakeup_delay(self) -> float:
        with self._lock:
            now_mono = float(self._mono_clock())
            delays: list[float] = [self.heartbeat_interval_seconds]
            if self._last_heartbeat_mono is not None:
                delays.append(max(0.0, self._last_heartbeat_mono + self.heartbeat_interval_seconds - now_mono))
            while self._heap:
                due_mono, prio, ds_id = self._heap[0]
                sched = self._scheduled.get(ds_id)
                if sched != (prio, due_mono):
                    heapq.heappop(self._heap)
                    continue
                delays.append(max(0.0, due_mono - now_mono))
                break
            return max(0.01, min(delays))

    def _loop(self) -> None:
        while not self._stopping.is_set():
            try:
                self.run_pending()
                delay = self._next_wakeup_delay()
                self._wake.wait(delay)
                self._wake.clear()
            except Exception as exc:  # pragma: no cover - defensive loop boundary
                logger.exception("freshness supervisor iteration failed")
                self._safe_record_event(
                    "loop_error",
                    status="error",
                    reason=type(exc).__name__,
                    detail=f"loop:{type(exc).__name__}:{exc}",
                )
                self._wake.wait(1.0)

    # -------------------------------------------------------- step / execution

    def run_pending(self, *, wait: bool = False) -> int:
        """Process completed jobs, periodic housekeeping, and dispatch due jobs."""
        with self._lock:
            if not self._initialized:
                self.initialize()

        dispatched = 0
        self._collect_completed()
        self._run_periodic_housekeeping()

        while not self._stopping.is_set():
            batch = self._pop_due_batch()
            if not batch:
                break
            for ctx in batch:
                self._dispatch_one(ctx)
                dispatched += 1
            if wait:
                self._wait_for_futures()
                self._collect_completed()
            else:
                break

        if wait:
            while self._futures:
                self._wait_for_futures()
                self._collect_completed()
                more = self._pop_due_batch()
                if not more:
                    break
                for ctx in more:
                    self._dispatch_one(ctx)
                    dispatched += 1

        return dispatched

    def step(self, *, wait: bool = True) -> int:
        """Deterministic single-cycle step for unit tests (fake-clock safe)."""
        return self.run_pending(wait=wait)

    def _wait_for_futures(self) -> None:
        with self._lock:
            pending = list(self._futures.keys())
        for fut in pending:
            try:
                fut.result(timeout=30.0)
            except Exception:
                pass

    def _reconcile_schedule_locked(self, now: datetime, now_mono: float) -> None:
        sys_states = self._system_states()
        try:
            states_by_id = {
                row["dataset_id"]: row
                for row in self.store.list_dataset_states()
            }
        except Exception:
            logger.exception("heap reconcile failed reading dataset states")
            return

        for spec in self.registry.topological_order():
            if spec.recovery_mode == "observe_only":
                continue
            ds_id = spec.dataset_id
            sys_st = sys_states.get(ds_id)
            if sys_st is not None and not sys_st.enabled:
                continue

            if ds_id not in self._scheduled and ds_id not in self._in_flight:
                self._push_schedule_locked(ds_id, spec.priority, now_mono, force=True)
                self._safe_record_event(
                    "heap_reconcile",
                    dataset_id=ds_id,
                    status="requeued",
                    reason="missing_from_schedule",
                    now_utc=now,
                )
                continue

            if ds_id in self._scheduled and ds_id not in self._in_flight:
                row = states_by_id.get(ds_id)
                next_raw = row.get("next_refresh_utc") if row else None
                if not next_raw:
                    continue
                try:
                    overdue_s = (now - parse_utc(str(next_raw))).total_seconds()
                except Exception:
                    continue
                if overdue_s <= 60.0:
                    continue
                last_nudge = self._last_reconcile_nudge_mono.get(ds_id)
                if last_nudge is not None and (now_mono - last_nudge) < 30.0:
                    continue
                self._last_reconcile_nudge_mono[ds_id] = now_mono
                self._push_schedule_locked(ds_id, spec.priority, now_mono, force=True)
                self._safe_record_event(
                    "heap_reconcile",
                    dataset_id=ds_id,
                    status="nudged",
                    reason="schedule_overdue",
                    detail=f"overdue_seconds={int(overdue_s)}",
                    now_utc=now,
                )
                fault_threshold = max(float(spec.stale_after_seconds), 2.0 * float(spec.freshness_ttl_seconds))
                if overdue_s > fault_threshold:
                    try:
                        self.notifier.record_fault(
                            f"dataset:{ds_id}",
                            severity="warning",
                            reason="schedule_overdue",
                            dataset_id=ds_id,
                            now_utc=now,
                        )
                    except Exception:
                        logger.exception("heap reconcile overdue fault notification failed for %s", ds_id)

    def _run_periodic_housekeeping(self) -> None:
        now = utc_now(self._utc_clock())
        now_mono = float(self._mono_clock())
        run_heartbeat = False
        run_retention = False

        with self._lock:
            self._reconcile_schedule_locked(now, now_mono)
            self._refresh_bootstrapping_locked(now=now, now_mono=now_mono)
            if self._last_heartbeat_mono is None or (now_mono - self._last_heartbeat_mono) >= self.heartbeat_interval_seconds:
                self._last_heartbeat_mono = now_mono
                self._write_heartbeat_locked(now, now_mono)
                run_heartbeat = True
            if self._last_retention_mono is None or (now_mono - self._last_retention_mono) >= self.retention_interval_seconds:
                self._last_retention_mono = now_mono
                run_retention = True

        if run_heartbeat and self._route_feeder_sync is not None:
            try:
                self._route_feeder_sync(self.store, now_mono)
            except Exception:
                logger.exception("route_feeder heartbeat sync failed")

        if run_heartbeat and self._narrative_bot_sync is not None:
            try:
                self._narrative_bot_sync(self.store, now_mono)
            except Exception:
                logger.exception("narrative_bot heartbeat sync failed")

        if (
            run_heartbeat
            and self._attention_observed_sync is not None
            and (
                self._last_attention_sync_mono is None
                or now_mono - self._last_attention_sync_mono >= ATTENTION_OBSERVED_SYNC_SECONDS
            )
        ):
            self._last_attention_sync_mono = now_mono
            try:
                self._attention_observed_sync(self.store, now)
            except Exception:
                logger.exception("attention observed sync failed")

        if run_heartbeat and self._pair_trading_sync is not None:
            try:
                self._pair_trading_sync(self.store, now, now_mono, notifier=self.notifier)
                with self._lock:
                    self._last_pt_sync_mono = now_mono
            except Exception:
                logger.exception("pair_trading telemetry sync failed")

        if run_retention:
            try:
                prune_bounded_artifacts(self.store, now_utc=now)
            except Exception:
                logger.exception("retention prune failed")

        if run_heartbeat:
            try:
                self.notifier.flush_quiet_hours(now_utc=now)
            except Exception:
                logger.exception("quiet-hours alert flush failed")
            try:
                self.notifier.maybe_send_daily_digest(
                    now_utc=now,
                    digest_time_brussels=self.digest_time_brussels,
                    worker_name=WORKER_NAME,
                )
            except Exception:
                logger.exception("daily digest check failed")

    def _pop_due_batch(self) -> list[JobContext]:
        batch: list[JobContext] = []
        with self._lock:
            now = utc_now(self._utc_clock())
            now_mono = float(self._mono_clock())
            capacity = max(0, self.max_workers - len(self._in_flight))
            repush: list[tuple[int, float, str]] = []

            due_candidates: list[tuple[int, float, str]] = []
            while self._heap:
                due_mono, prio, ds_id = heapq.heappop(self._heap)
                sched = self._scheduled.get(ds_id)
                if sched != (prio, due_mono):
                    continue
                if due_mono > now_mono:
                    heapq.heappush(self._heap, (due_mono, prio, ds_id))
                    break
                due_candidates.append((prio, due_mono, ds_id))

            due_candidates.sort()
            sys_states = self._system_states()
            for idx, (prio, due_mono, ds_id) in enumerate(due_candidates):
                if len(batch) >= capacity:
                    for rem_prio, rem_due, rem_id in due_candidates[idx:]:
                        heapq.heappush(self._heap, (rem_due, rem_prio, rem_id))
                    break
                if ds_id in self._in_flight:
                    repush.append((prio, now_mono + 0.5, ds_id))
                    continue

                self._scheduled.pop(ds_id, None)
                spec = self.registry.get(ds_id)
                if spec.recovery_mode == "observe_only":
                    continue
                sys_st = sys_states.get(ds_id)
                if sys_st is not None and not sys_st.enabled:
                    try:
                        self._record_turned_off_locked(spec, sys_st, now)
                        self._safe_record_event(
                            "skip",
                            dataset_id=ds_id,
                            status=sys_st.state,
                            reason=sys_st.state,
                            now_utc=now,
                        )
                    except Exception as exc:
                        logger.exception("failed recording turned-off state for %s", ds_id)
                        self._safe_record_event(
                            "loop_error",
                            dataset_id=ds_id,
                            status="error",
                            reason=type(exc).__name__,
                            detail=f"turned_off:{type(exc).__name__}:{exc}",
                            now_utc=now,
                        )
                        self._push_schedule_locked(ds_id, spec.priority, now_mono + 60.0, force=True)
                    continue

                # Check upstream availability for derived datasets before running.
                try:
                    if spec.upstream_ids and self._has_blocking_upstream_locked(spec):
                        changed = self._apply_upstream_inheritance_locked(spec, now, now_mono)
                        if changed:
                            self._safe_record_event(
                                "skip",
                                dataset_id=ds_id,
                                status="upstream_blocked",
                                reason="upstream_blocked",
                                now_utc=now,
                            )
                        continue
                except Exception as exc:
                    logger.exception("upstream inheritance check failed for %s", ds_id)
                    self._safe_record_event(
                        "loop_error",
                        dataset_id=ds_id,
                        status="error",
                        reason=type(exc).__name__,
                        detail=f"inheritance:{type(exc).__name__}:{exc}",
                        now_utc=now,
                    )
                    self._push_schedule_locked(ds_id, spec.priority, now_mono + 60.0, force=True)
                    continue

                # Enforce persistent circuit breaker for external providers.
                try:
                    if spec.recovery_mode != "derived" and not self.breaker.allow_request(
                        spec.provider, now_utc=now, now_mono=now_mono
                    ):
                        self._record_breaker_blocked_locked(spec, now, now_mono)
                        self._safe_record_event(
                            "skip",
                            dataset_id=ds_id,
                            status="breaker_open",
                            reason="circuit_open",
                            now_utc=now,
                        )
                        continue
                except Exception as exc:
                    logger.exception("circuit breaker check failed for %s", ds_id)
                    self._safe_record_event(
                        "loop_error",
                        dataset_id=ds_id,
                        status="error",
                        reason=type(exc).__name__,
                        detail=f"breaker:{type(exc).__name__}:{exc}",
                        now_utc=now,
                    )
                    self._push_schedule_locked(ds_id, spec.priority, now_mono + 60.0, force=True)
                    continue

                symbols = tuple(sorted(self._queued_symbols.pop(ds_id, set())))
                gaps = tuple(sorted(self._queued_gaps.pop(ds_id, set())))
                force = ds_id in self._forced
                self._forced.discard(ds_id)
                reason = self._pending_reasons.pop(ds_id, "scheduled")
                self._in_flight.add(ds_id)
                batch.append(
                    JobContext(
                        dataset_id=ds_id,
                        spec=spec,
                        store=self.store,
                        now_utc=now,
                        force=force,
                        symbols=symbols,
                        gaps_to_backfill=gaps,
                        reason=reason,
                    )
                )

            for prio, d_mono, ds_id in repush:
                self._push_schedule_locked(ds_id, prio, d_mono, force=True)

            if batch:
                self._write_heartbeat_locked(now, now_mono)
        return batch

    def _dispatch_one(self, ctx: JobContext) -> None:
        with self._lock:
            self._job_started_mono[ctx.dataset_id] = float(self._mono_clock())
        self._safe_record_event(
            "dispatch",
            dataset_id=ctx.dataset_id,
            status="dispatched",
            reason=ctx.reason,
            detail=f"symbols={len(ctx.symbols)} force={ctx.force}",
            now_utc=ctx.now_utc,
        )
        handler = self._handlers.get(ctx.dataset_id)
        if handler is None:
            result = DatasetRunResult(status="current", updated=False, skip_breaker=True)
            self._finish_job(ctx, result)
            return

        pool = self._pool
        if pool is None:
            # Synchronous execution path (for deterministic step() without background thread).
            try:
                res = _call_handler(handler, ctx)
            except Exception as exc:
                logger.exception("dataset job %s failed", ctx.dataset_id)
                code = normalize_error_code(getattr(exc, "error_code", None))
                res = DatasetRunResult(status="unavailable", reason=code, error_code=code, updated=True)
            self._finish_job(ctx, res)
            return

        def _run() -> DatasetRunResult:
            try:
                return _call_handler(handler, ctx)
            except Exception as exc:
                logger.exception("dataset job %s failed", ctx.dataset_id)
                code = normalize_error_code(getattr(exc, "error_code", None))
                return DatasetRunResult(status="unavailable", reason=code, error_code=code, updated=True)

        fut = pool.submit(_run)
        with self._lock:
            self._futures[fut] = (ctx.dataset_id, ctx)
        fut.add_done_callback(lambda _f: self._wake.set())

    def _collect_completed(self) -> None:
        with self._lock:
            done_futs = [f for f in self._futures if f.done()]
        for fut in done_futs:
            with self._lock:
                entry = self._futures.pop(fut, None)
            if entry is None:
                continue
            _, ctx = entry
            try:
                res = fut.result()
            except Exception as exc:
                logger.exception("collecting future for %s failed", ctx.dataset_id)
                code = normalize_error_code(getattr(exc, "error_code", None))
                res = DatasetRunResult(status="unavailable", reason=code, error_code=code, updated=True)
            self._finish_job(ctx, res)

    def _record_breaker_blocked_locked(self, spec: DatasetSpec, now: datetime, now_mono: float) -> None:
        b_state = self.breaker.get_state(spec.provider) or {}
        existing = self.store.get_dataset_state(spec.dataset_id)
        err_code = b_state.get("last_error_code") or "circuit_open"
        cooldown_until = b_state.get("cooldown_until_utc")
        has_prior = bool(existing and existing.get("last_success_utc"))
        status = "warning" if has_prior else "unavailable"
        now_str = iso_z(now)

        cooldown_secs = float(b_state.get("cooldown_seconds") or self.breaker.default_cooldown_seconds)
        if cooldown_until:
            rem = max(1.0, (parse_utc(cooldown_until) - now).total_seconds())
        else:
            rem = max(1.0, cooldown_secs)
            cooldown_until = iso_z(now + timedelta(seconds=rem))

        self.store.upsert_dataset_state(
            dataset_id=spec.dataset_id,
            domain=spec.domain,
            recovery_mode=spec.recovery_mode,
            status=status,
            reason=err_code,
            upstream_dataset_id=None,
            last_success_utc=existing.get("last_success_utc") if existing else None,
            last_attempt_utc=now_str,
            last_bar_utc=existing.get("last_bar_utc") if existing else None,
            next_refresh_utc=cooldown_until,
            next_attempt_utc=cooldown_until,
            budget_unlock_utc=existing.get("budget_unlock_utc") if existing else None,
            action_required=existing.get("action_required") if existing else None,
            auto_healed_count_24h=int(existing.get("auto_healed_count_24h") or 0) if existing else 0,
            consecutive_failures=int(existing.get("consecutive_failures") or 0) if existing else 0,
            internal_gaps=existing.get("internal_gaps") if existing else [],
            permanent_gaps=existing.get("permanent_gaps") if existing else [],
            schema_version=existing.get("schema_version") if existing else None,
            now_utc=now,
        )
        self.store.bump_revision(WORKER_NAME, now_utc=now)
        self._push_schedule_locked(spec.dataset_id, spec.priority, now_mono + rem)
        self._propagate_dependents_locked(spec.dataset_id, now, now_mono)

    def _finish_job(self, ctx: JobContext, res: DatasetRunResult) -> None:
        spec = ctx.spec
        if spec.recovery_mode == "observe_only":
            with self._lock:
                self._in_flight.discard(spec.dataset_id)
                self._job_started_mono.pop(spec.dataset_id, None)
            return
        now = utc_now(self._utc_clock())
        now_mono = float(self._mono_clock())
        now_str = iso_z(now)
        norm_status = _normalize_status(res.status)
        fallback_due = now_mono + min(
            max(1.0, float(spec.freshness_ttl_seconds)),
            self.base_retry_backoff_seconds,
        )
        scheduled_in_try = False

        try:
            with self._lock:
                self._in_flight.discard(spec.dataset_id)
                started_mono = self._job_started_mono.pop(spec.dataset_id, None)
                duration_ms = max(0, int(round((now_mono - started_mono) * 1000))) if started_mono is not None else None
                existing = self.store.get_dataset_state(spec.dataset_id)
                prev_failures = int(existing.get("consecutive_failures") or 0) if existing else 0
                prev_healed = int(existing.get("auto_healed_count_24h") or 0) if existing else 0
                prev_status = existing.get("status") if existing else None

                # Gap detection if observed_dates are supplied.
                internal_gaps = list(res.internal_gaps) if res.internal_gaps is not None else (
                    list(existing.get("internal_gaps") or []) if existing else []
                )
                permanent_gaps = list(res.permanent_gaps) if res.permanent_gaps is not None else (
                    list(existing.get("permanent_gaps") or []) if existing else []
                )
                if res.observed_dates is not None and res.gap_window_start and res.gap_window_end:
                    gap_report = detect_series_gaps(
                        res.observed_dates,
                        start_date=res.gap_window_start,
                        end_date=res.gap_window_end,
                        calendar_profile=spec.calendar_profile,
                        recovery_mode=spec.recovery_mode,
                    )
                    if spec.recovery_mode == "forward_only":
                        internal_gaps = []
                        merged_perm = sorted(set(permanent_gaps) | set(gap_report.permanent_gaps))
                        permanent_gaps = merged_perm
                    else:
                        internal_gaps = gap_report.internal_gaps
                        permanent_gaps = gap_report.permanent_gaps

                # For forward_only, never retain backfillable retry loops on historical gaps.
                if spec.recovery_mode == "forward_only":
                    internal_gaps = []

                healed_delta = int(res.auto_healed_count or 0)
                if norm_status == "current":
                    if prev_failures > 0:
                        healed_delta += 1
                    consecutive_failures = 0
                    if spec.recovery_mode != "derived" and not res.skip_breaker:
                        self.breaker.record_success(spec.provider, now_utc=now)
                    if spec.priority == 1:
                        self._p1_passed.add(spec.dataset_id)
                    last_success_utc = now_str
                    reason = None if not permanent_gaps else (res.reason or "forward_only_gap")
                    next_attempt_utc = None
                    action_required = res.action_required

                    # Pre-expiry proactive schedule: expiry_utc - proactive_lead_seconds.
                    if res.expiry_utc is not None:
                        expiry_dt = parse_utc(iso_z(res.expiry_utc))
                        total_left = max(1.0, (expiry_dt - now).total_seconds())
                        lead = min(float(spec.proactive_lead_seconds), max(0.0, total_left - 1.0))
                        delay_secs = max(1.0, total_left - lead)
                    else:
                        delay_secs = max(
                            1.0,
                            float(spec.freshness_ttl_seconds) - min(float(spec.proactive_lead_seconds), max(0.0, float(spec.freshness_ttl_seconds) - 1.0)),
                        )
                    next_refresh_utc = iso_z(now + timedelta(seconds=delay_secs))
                    self.notifier.resolve_alert(f"dataset:{spec.dataset_id}", now_utc=now)
                    if internal_gaps and spec.recovery_mode == "backfillable":
                        self._queued_gaps[spec.dataset_id].update(internal_gaps)
                        delay_secs = min(delay_secs, 1.0)

                elif norm_status == "warning":
                    if spec.priority == 1:
                        self._p1_passed.add(spec.dataset_id)
                    consecutive_failures = prev_failures + (0 if res.skip_breaker else 1)
                    last_success_utc = existing.get("last_success_utc") if existing else None
                    reason = res.reason or "degraded"
                    action_required = res.action_required
                    if res.next_attempt_utc is not None:
                        next_attempt_utc = _opt_iso_z(res.next_attempt_utc)
                        delay_secs = max(1.0, (parse_utc(next_attempt_utc) - now).total_seconds())
                    else:
                        delay_secs = min(
                            float(spec.freshness_ttl_seconds),
                            self.base_retry_backoff_seconds * (2 ** max(0, consecutive_failures - 1)),
                        )
                        delay_secs = max(1.0, min(delay_secs, self.max_retry_backoff_seconds))
                        next_attempt_utc = iso_z(now + timedelta(seconds=delay_secs))
                    next_refresh_utc = next_attempt_utc
                    self.notifier.record_fault(
                        f"dataset:{spec.dataset_id}",
                        severity="warning",
                        reason=reason,
                        dataset_id=spec.dataset_id,
                        action_required=action_required,
                        immediate=bool(action_required),
                        now_utc=now,
                    )

                else:  # unavailable
                    if spec.priority == 1:
                        self._p1_passed.add(spec.dataset_id)
                    consecutive_failures = prev_failures + 1
                    last_success_utc = existing.get("last_success_utc") if existing else None
                    reason = res.reason or res.error_code or "unavailable"
                    action_required = res.action_required
                    if spec.recovery_mode != "derived" and not res.skip_breaker:
                        err_code = normalize_error_code(res.error_code or res.reason)
                        b_state = self.breaker.record_failure(
                            spec.provider,
                            err_code,
                            now_utc=now,
                            now_mono=now_mono,
                        )
                        if b_state["state"] == "open" and b_state.get("cooldown_until_utc"):
                            next_attempt_utc = str(b_state["cooldown_until_utc"])
                            delay_secs = max(1.0, (parse_utc(next_attempt_utc) - now).total_seconds())
                        else:
                            delay_secs = min(
                                self.base_retry_backoff_seconds * (2 ** max(0, consecutive_failures - 1)),
                                self.max_retry_backoff_seconds,
                            )
                            next_attempt_utc = iso_z(now + timedelta(seconds=delay_secs))
                    else:
                        if res.next_attempt_utc is not None:
                            next_attempt_utc = _opt_iso_z(res.next_attempt_utc)
                            delay_secs = max(1.0, (parse_utc(next_attempt_utc) - now).total_seconds())
                        else:
                            delay_secs = min(
                                self.base_retry_backoff_seconds * (2 ** max(0, consecutive_failures - 1)),
                                self.max_retry_backoff_seconds,
                            )
                            next_attempt_utc = iso_z(now + timedelta(seconds=delay_secs))
                    next_refresh_utc = next_attempt_utc
                    self.notifier.record_fault(
                        f"dataset:{spec.dataset_id}",
                        severity="urgent" if action_required else "warning",
                        reason=reason,
                        dataset_id=spec.dataset_id,
                        action_required=action_required,
                        immediate=bool(action_required),
                        now_utc=now,
                    )

                effective_status = norm_status
                if ctx.symbols:
                    existing_full_due = self._full_refresh_due_mono.get(spec.dataset_id)
                    if (
                        spec.dataset_id not in ("btc_1d", "eth_1d")
                        and existing_full_due is not None
                        and existing_full_due > now_mono
                    ):
                        effective_due = min(existing_full_due, now_mono + delay_secs)
                        effective_next_refresh_utc = iso_z(now + timedelta(seconds=max(0.0, effective_due - now_mono)))
                    else:
                        effective_due = now_mono + delay_secs
                        self._full_refresh_due_mono[spec.dataset_id] = effective_due
                        effective_next_refresh_utc = next_refresh_utc
                else:
                    effective_due = now_mono + delay_secs
                    self._full_refresh_due_mono[spec.dataset_id] = effective_due
                    effective_next_refresh_utc = next_refresh_utc

                self.store.upsert_dataset_state(
                    dataset_id=spec.dataset_id,
                    domain=spec.domain,
                    recovery_mode=spec.recovery_mode,
                    status=effective_status,
                    reason=reason,
                    upstream_dataset_id=None,
                    last_success_utc=last_success_utc,
                    last_attempt_utc=now_str,
                    last_bar_utc=_opt_iso_z(res.last_bar_utc) or (existing.get("last_bar_utc") if existing else None),
                    next_refresh_utc=effective_next_refresh_utc,
                    next_attempt_utc=next_attempt_utc,
                    budget_unlock_utc=_opt_iso_z(res.budget_unlock_utc),
                    action_required=action_required,
                    auto_healed_count_24h=prev_healed + healed_delta,
                    consecutive_failures=consecutive_failures,
                    internal_gaps=internal_gaps,
                    permanent_gaps=permanent_gaps,
                    schema_version=res.schema_version or (existing.get("schema_version") if existing else None),
                    now_utc=now,
                )

                self._write_subsources(spec.dataset_id, res, now)
                self._refresh_bootstrapping_locked(now=now, now_mono=now_mono)
                has_pending_work = bool(
                    self._queued_symbols.get(spec.dataset_id)
                    or self._queued_gaps.get(spec.dataset_id)
                    or (spec.dataset_id in self._forced)
                )
                schedule_due = min(effective_due, now_mono + 0.5) if has_pending_work else effective_due
                self._push_schedule_locked(spec.dataset_id, spec.priority, schedule_due, force=True)
                scheduled_in_try = True
                if res.updated or prev_status != effective_status:
                    self.store.bump_revision(WORKER_NAME, now_utc=now)
                self._propagate_dependents_locked(spec.dataset_id, now, now_mono, trigger_recompute=res.updated)
                self._write_heartbeat_locked(now, now_mono)
                self._safe_record_event(
                    "finish",
                    dataset_id=spec.dataset_id,
                    status=effective_status,
                    reason=reason,
                    duration_ms=duration_ms,
                    detail=f"next_refresh_utc={effective_next_refresh_utc or 'none'}",
                    now_utc=now,
                )
        except Exception as exc:
            logger.exception("finish_job failed for %s", spec.dataset_id)
            self._safe_record_event(
                "loop_error",
                dataset_id=spec.dataset_id,
                status="error",
                reason=type(exc).__name__,
                detail=f"finish_job:{type(exc).__name__}:{exc}",
                now_utc=now,
            )
        finally:
            with self._lock:
                self._in_flight.discard(spec.dataset_id)
                self._job_started_mono.pop(spec.dataset_id, None)
                if not scheduled_in_try:
                    self._push_schedule_locked(spec.dataset_id, spec.priority, fallback_due, force=True)

    def _write_subsources(self, dataset_id: str, res: DatasetRunResult, now: datetime) -> None:
        """Step R (P12): never raises; a locked store only loses this run's sub-source rows."""
        if res.subsources is None:
            return
        try:
            self.store.write_subsources(
                dataset_id, res.subsources, known_ids=res.known_subsource_ids, now_utc=now
            )
        except Exception:
            logger.exception("writing sub-sources failed for %s", dataset_id)

    # -------------------------------------------------------------- DAG engine

    def _find_blocking_upstream_locked(self, spec: DatasetSpec) -> dict[str, Any] | None:
        worst: dict[str, Any] | None = None
        for up_id in spec.upstream_ids:
            up_state = self.store.get_dataset_state(up_id)
            if up_state is None:
                continue
            st = up_state["status"]
            if st == "unavailable":
                return up_state
            if st == "warning" and worst is None:
                worst = up_state
        return worst

    def _has_blocking_upstream_locked(self, spec: DatasetSpec) -> bool:
        return self._find_blocking_upstream_locked(spec) is not None

    def _apply_upstream_inheritance_locked(self, spec: DatasetSpec, now: datetime, now_mono: float) -> bool:
        blocker = self._find_blocking_upstream_locked(spec)
        if blocker is None:
            return False
        root_up = blocker.get("upstream_dataset_id") or blocker["dataset_id"]
        reason = blocker.get("reason") or blocker["status"]
        next_att = blocker.get("next_attempt_utc") or blocker.get("next_refresh_utc")
        existing = self.store.get_dataset_state(spec.dataset_id)

        if blocker["status"] == "warning":
            dep_status = "warning"
        else:
            dep_status = "warning" if (existing and existing.get("last_success_utc")) else "unavailable"

        changed = (
            existing is None
            or existing["status"] != dep_status
            or existing.get("upstream_dataset_id") != root_up
            or existing.get("reason") != reason
            or existing.get("next_attempt_utc") != next_att
        )
        self.store.upsert_dataset_state(
            dataset_id=spec.dataset_id,
            domain=spec.domain,
            recovery_mode=spec.recovery_mode,
            status=dep_status,
            reason=reason,
            upstream_dataset_id=root_up,
            last_success_utc=existing.get("last_success_utc") if existing else None,
            last_attempt_utc=existing.get("last_attempt_utc") if existing else None,
            last_bar_utc=existing.get("last_bar_utc") if existing else None,
            next_refresh_utc=next_att,
            next_attempt_utc=next_att,
            budget_unlock_utc=blocker.get("budget_unlock_utc"),
            action_required=blocker.get("action_required"),
            auto_healed_count_24h=int(existing.get("auto_healed_count_24h") or 0) if existing else 0,
            consecutive_failures=int(existing.get("consecutive_failures") or 0) if existing else 0,
            internal_gaps=existing.get("internal_gaps") if existing else [],
            permanent_gaps=existing.get("permanent_gaps") if existing else [],
            schema_version=existing.get("schema_version") if existing else None,
            now_utc=now,
        )
        if next_att:
            delay = max(1.0, (parse_utc(next_att) - now).total_seconds())
            self._push_schedule_locked(spec.dataset_id, spec.priority, now_mono + delay)
        else:
            self._push_schedule_locked(spec.dataset_id, spec.priority, now_mono + min(300.0, max(15.0, float(spec.freshness_ttl_seconds))))
        return changed

    def _propagate_dependents_locked(
        self,
        upstream_id: str,
        now: datetime,
        now_mono: float,
        *,
        trigger_recompute: bool = True,
    ) -> None:
        up_state = self.store.get_dataset_state(upstream_id)
        if up_state is None:
            return
        any_changed = False
        for dep_id in self.registry.dependents_of(upstream_id, transitive=True):
            dep_spec = self.registry.get(dep_id)
            blocker = self._find_blocking_upstream_locked(dep_spec)
            if blocker is not None:
                if self._apply_upstream_inheritance_locked(dep_spec, now, now_mono):
                    any_changed = True
                continue

            # All upstreams are healthy (`current` or not yet initialized in bootstrapping).
            # Check if every upstream has actually passed (`current`) before triggering derived recompute.
            all_current = True
            for uid in dep_spec.upstream_ids:
                ust = self.store.get_dataset_state(uid)
                if ust is None or ust["status"] != "current":
                    all_current = False
                    break

            existing = self.store.get_dataset_state(dep_id)
            was_inheriting = bool(existing and existing.get("upstream_dataset_id"))
            last_att = existing.get("last_attempt_utc") if existing else None
            dep_due = (
                existing is None
                or existing.get("status") == "bootstrapping"
                or last_att is None
            )
            if not dep_due:
                try:
                    dep_due = (now - parse_utc(str(last_att))).total_seconds() >= float(dep_spec.freshness_ttl_seconds)
                except Exception:
                    dep_due = True
            if not dep_due and existing and existing.get("next_refresh_utc"):
                try:
                    dep_due = parse_utc(str(existing["next_refresh_utc"])) <= now
                except Exception:
                    pass
            if all_current and (was_inheriting or (trigger_recompute and dep_due)):
                if dep_id in self._handlers:
                    self._pending_reasons[dep_id] = f"upstream:{upstream_id}"
                    self._push_schedule_locked(dep_id, dep_spec.priority, now_mono)
                elif was_inheriting:
                    self.store.upsert_dataset_state(
                        dataset_id=dep_spec.dataset_id,
                        domain=dep_spec.domain,
                        recovery_mode=dep_spec.recovery_mode,
                        status="current",
                        reason=None,
                        upstream_dataset_id=None,
                        last_success_utc=existing.get("last_success_utc") or iso_z(now),
                        last_attempt_utc=iso_z(now),
                        last_bar_utc=existing.get("last_bar_utc"),
                        next_refresh_utc=iso_z(now + timedelta(seconds=dep_spec.freshness_ttl_seconds)),
                        next_attempt_utc=None,
                        auto_healed_count_24h=int(existing.get("auto_healed_count_24h") or 0),
                        consecutive_failures=0,
                        now_utc=now,
                    )
                    any_changed = True

        if any_changed:
            self.store.bump_revision(WORKER_NAME, now_utc=now)


# ------------------------------------------------------------------------------
# Process-wide supervisor registry (owned by FastAPI lifespan)
# ------------------------------------------------------------------------------
_supervisor_lock = threading.Lock()
_supervisor: FreshnessSupervisor | None = None
_disabled_reason: str | None = "not-started"


def current_supervisor() -> FreshnessSupervisor | None:
    return _supervisor


def supervisor_disabled_reason() -> str | None:
    sup = _supervisor
    if sup is not None and sup.running:
        return None
    return _disabled_reason or "not-running"


def set_supervisor(supervisor: FreshnessSupervisor | None, *, disabled_reason: str | None = None) -> None:
    global _supervisor, _disabled_reason
    with _supervisor_lock:
        _supervisor = supervisor
        _disabled_reason = disabled_reason


def start_from_env(
    env=None,
    *,
    initial_delay_seconds: float = 20.0,
    handlers: Mapping[str, Callable[..., Any]] | None = None,
) -> FreshnessSupervisor | None:
    """Start the process-wide `FreshnessSupervisor` unless `SCREENER_REFRESH_WORKER=0`."""
    raw = (os.environ if env is None else env).get("SCREENER_REFRESH_WORKER")
    if raw is not None and raw.strip() == "0":
        set_supervisor(None, disabled_reason="SCREENER_REFRESH_WORKER=0")
        return None
    from api.data import supervisor_adapters

    resolved_handlers = dict(supervisor_adapters.build_default_handlers())
    if handlers:
        resolved_handlers.update(handlers)
    sup = FreshnessSupervisor(
        handlers=resolved_handlers,
        initial_delay_seconds=initial_delay_seconds,
        route_feeder_sync=supervisor_adapters.sync_route_feeder_heartbeat,
        narrative_bot_sync=supervisor_adapters.sync_narrative_bot_heartbeat,
        attention_observed_sync=supervisor_adapters.sync_attention_observed,
        pair_trading_sync=supervisor_adapters.sync_pair_trading_telemetry,
    )
    set_supervisor(sup, disabled_reason=None)
    sup.start()
    return sup


def stop_supervisor(*, reason: str = "stopped") -> None:
    global _supervisor, _disabled_reason
    with _supervisor_lock:
        sup, _supervisor = _supervisor, None
        _disabled_reason = reason
    if sup is not None:
        sup.stop()
