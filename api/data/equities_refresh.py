"""Continuous native acquisition; secondary/reference work has its own due policy."""
from __future__ import annotations

import logging
import os
import threading
import pandas as pd

from api.data import equities_calendar, equities_prices, equities_hyperliquid, equities_store, lse_adapter, refresh_worker
from api.data.freshness import as_utc, iso_z

logger = logging.getLogger(__name__)
INTERVAL_SECONDS = 900
FIRST_TICK_DELAY_SECONDS = 20.0
RETRY_SECONDS = 1800.0
MAX_RETRIES = 3
MAX_BACKOFF_SECONDS = 3600.0
KEY_ENV = "LSE_API_KEY"
PASS_LOCK = threading.Lock()
_state_lock = threading.Lock()
_running = False
_pending = False
_idle = threading.Event()
_idle.set()
_manual_thread = None
_source_due = {}


def source_outcome(ticker, source):
    """Copy the existing acquisition/schedule evidence without exposing its state."""
    return dict(_source_due.get((ticker, source), {}))


def _secondary_due(ticker, source, now):
    state = _source_due.get((ticker, source))
    if state is not None and now < state["next"]:
        return False
    if source == "lse":
        if not os.environ.get(KEY_ENV):
            return False
        fetched = lse_adapter.cached_fetched_at(ticker)
        if equities_prices.source_info(ticker, "lse").cash_calendar != "XNYS":
            return fetched is None or now - as_utc(fetched) >= pd.Timedelta(seconds=lse_adapter.FRESH_TTL_SECONDS)
        session = equities_calendar.last_due_session(now)
        return fetched is None or as_utc(fetched) < equities_calendar.bar_due_at(session)
    if ticker not in equities_prices.SYNTHETIC:
        return False
    fetched = lse_adapter._fetched_at(ticker, "1d", equities_prices.SYNTHETIC_ROOT)
    fixing = equities_prices.reference_fixing_at(now)
    return fetched is None or as_utc(fetched) < fixing


def _secondary_refresh(ticker, source, now):
    result = None
    try:
        if not _secondary_due(ticker, source, now):
            return None
        result = lse_adapter.refresh_equity(ticker, now=now) if source == "lse" else equities_prices.refresh_synthetic(ticker, now=now)
        previous = _source_due.get((ticker, source), {})
        failures = 0 if result.status == "ok" else previous.get("failures", 0) + 1
        if source == "lse":
            allowance = equities_calendar.next_refresh_at(now) if equities_prices.source_info(ticker, "lse").cash_calendar == "XNYS" else now + pd.Timedelta(seconds=lse_adapter.FRESH_TTL_SECONDS)
            next_due = allowance if not failures or failures > MAX_RETRIES else now + pd.Timedelta(seconds=min(RETRY_SECONDS * 2 ** (failures - 1), MAX_BACKOFF_SECONDS))
        else:
            next_due = equities_prices.next_reference_refresh(now) if not failures or failures > MAX_RETRIES else now + pd.Timedelta(seconds=MAX_BACKOFF_SECONDS)
        _source_due[(ticker, source)] = dict(next=next_due, last_attempt=iso_z(now), last_success=iso_z(now) if not failures else previous.get("last_success"), error=None if not failures else result.reason, failures=failures)
        return result
    except Exception:
        previous = _source_due.get((ticker, source), {})
        error = result.reason if result is not None and result.status != "ok" else "source-schedule-unavailable"
        _source_due[(ticker, source)] = dict(next=now + pd.Timedelta(seconds=MAX_BACKOFF_SECONDS), last_attempt=iso_z(now), last_success=previous.get("last_success"), error=error, failures=previous.get("failures", 0) + 1)
        return None


def _default_fetch(ticker, now=None):
    now = as_utc(lse_adapter._now() if now is None else now)
    primary = equities_hyperliquid.refresh_ticker(ticker, now=now)
    secondary = _secondary_refresh(ticker, "lse", now)
    reference = _secondary_refresh(ticker, "ecb", now)
    fresh_synthetic = (
        ticker in equities_prices.SYNTHETIC
        and reference is None
        and lse_adapter._fetched_at(ticker, "1d", equities_prices.SYNTHETIC_ROOT) is not None
        and _source_due.get((ticker, "ecb"), {}).get("failures", 0) == 0
    )
    ok = (
        primary["status"] == "ok"
        or any(result is not None and result.status == "ok" for result in (secondary, reference))
        or fresh_synthetic
    )
    return {
        "status": "ok" if ok else "unavailable",
        "primary": primary,
        "secondary": secondary,
        "reference": reference,
    }


def refresh_ticker(ticker, fetch=None):
    try:
        return (fetch or _default_fetch)(ticker)
    except Exception as exc:
        logger.warning("equities refresh failed for %s: %s", ticker, type(exc).__name__)
        return None


def refresh_all(tickers=None, fetch=None, stopping=None):
    ok = failed = 0
    with PASS_LOCK:
        try:
            todo = list(equities_store.load_tickers() if tickers is None else tickers)
        except Exception:
            todo = []
        for ticker in todo:
            if stopping is not None and stopping.is_set():
                break
            result = refresh_ticker(ticker, fetch)
            status = result.get("status") if isinstance(result, dict) else getattr(result, "status", None)
            if status in {"ok", "stale"}:
                ok += 1
            else:
                failed += 1
    return {"ok": ok, "failed": failed}


def _run(fetch):
    global _running, _pending
    while True:
        try:
            refresh_all(fetch=fetch)
        except Exception as exc:
            logger.warning("equities refresh pass failed: %s", type(exc).__name__)
        with _state_lock:
            if not _pending:
                _running = False
                _idle.set()
                return
            _pending = False


def request_refresh_now(fetch=None):
    global _running, _pending, _manual_thread
    with _state_lock:
        if _running:
            _pending = True
            return {"accepted": True, "already_running": True}
        _running = True
        _idle.clear()
        _manual_thread = threading.Thread(target=_run, args=(fetch,), name="equities-refresh", daemon=True)
        _manual_thread.start()
    return {"accepted": True, "already_running": False}


def wait_until_idle(timeout=5.0):
    return _idle.wait(timeout)


class EquitiesRefreshWorker:
    def __init__(self, *, clock=None, wake=None, fetch=None, tickers=None, first_delay_seconds=FIRST_TICK_DELAY_SECONDS):
        self._clock = clock or lse_adapter._now
        self._wake = wake if wake is not None else threading.Event()
        self._fetch = fetch or (lambda ticker: _default_fetch(ticker, self._clock()))
        self._tickers = tickers or equities_store.load_tickers
        self.first_delay_seconds = float(first_delay_seconds)
        self.interval_seconds = INTERVAL_SECONDS
        self._state_lock = threading.Lock()
        self._now_requested = False
        self._thread = None
        self._stopping = threading.Event()
        self.ticks = 0
        self.last_tick_started = self.last_tick_finished = None
        self.last_tick_ok = self.last_tick_failed = None
        self.next_tick_at = None
        self.backoff_seconds = 0.0

    @property
    def running(self):
        return self._thread is not None and self._thread.is_alive() and not self._stopping.is_set()

    def start(self):
        with self._state_lock:
            if self._thread is not None:
                return
            self._thread = threading.Thread(target=self._loop, name="equities-refresh-worker", daemon=True)
            self._thread.start()

    def stop(self, timeout=None):
        self._stopping.set()
        self._wake.set()
        if self._thread is not None and self._thread is not threading.current_thread():
            self._thread.join(timeout)

    def request_now(self):
        with self._state_lock:
            already = self._now_requested
            self._now_requested = True
        self._wake.set()
        return not already

    def schedule_first(self):
        self.next_tick_at = as_utc(self._clock()) + pd.Timedelta(seconds=self.first_delay_seconds)
        return self.next_tick_at

    def _schedule_next(self):
        self.next_tick_at = as_utc(self._clock()).floor("15min") + pd.Timedelta(seconds=INTERVAL_SECONDS)

    def _pass(self):
        self.last_tick_started = self._clock()
        counts = refresh_all(tickers=self._tickers(), fetch=self._fetch, stopping=self._stopping)
        self.last_tick_finished = self._clock()
        self.last_tick_ok, self.last_tick_failed = counts["ok"], counts["failed"]
        self._schedule_next()
        return counts

    def run_tick(self):
        counts = self._pass()
        self.ticks += 1
        return counts

    def run_requested(self):
        return self._pass()

    def _remaining(self):
        return (self.next_tick_at - as_utc(self._clock())).total_seconds()

    def _loop(self):
        self.schedule_first()
        while not self._stopping.is_set():
            try:
                self._wake.wait(max(self._remaining(), 0))
                if self._stopping.is_set():
                    break
                self._wake.clear()
                with self._state_lock:
                    requested, self._now_requested = self._now_requested, False
                if self._remaining() <= 0:
                    self.run_tick()
                elif requested:
                    self.run_requested()
            except Exception as exc:
                logger.warning("equities refresh loop failed: %s", type(exc).__name__)
                self._schedule_next()


_registry_lock = threading.Lock()
_worker = None
_disabled_reason = "not-started"


def start_from_env(env=None, **worker_kwargs):
    global _worker, _disabled_reason
    enabled, reason = refresh_worker.enabled_from_env(os.environ if env is None else env)
    if not enabled:
        _disabled_reason = reason
        return None
    with _registry_lock:
        if _worker is not None:
            return _worker
        _worker = EquitiesRefreshWorker(**worker_kwargs)
        _worker.start()
        _disabled_reason = None
        return _worker


def stop_worker():
    global _worker, _disabled_reason, _pending
    with _registry_lock:
        worker, _worker = _worker, None
        _disabled_reason = "not-started"
    if worker is not None:
        worker.stop()
    with _state_lock:
        _pending = False
        thread = _manual_thread
    if thread is not None and thread is not threading.current_thread():
        thread.join()


class SupervisorEquitiesBridge:
    """Compatibility bridge exposing `EquitiesRefreshWorker` status/control via `FreshnessSupervisor`."""

    def __init__(self, supervisor) -> None:
        self._supervisor = supervisor
        self.interval_seconds = INTERVAL_SECONDS
        self.last_tick_started = None
        self.last_tick_finished = None
        self.last_tick_ok = None
        self.last_tick_failed = None
        self.backoff_seconds = 0.0
        self._now_requested = False

    @property
    def running(self) -> bool:
        return self._supervisor.running

    @property
    def _clock(self):
        return lambda: as_utc(self._supervisor._utc_clock())

    @property
    def next_tick_at(self):
        state = self._supervisor.store.get_dataset_state("equities_bars")
        if state and state.get("next_refresh_utc"):
            return as_utc(state["next_refresh_utc"])
        return None

    def request_now(self) -> bool:
        if not self.running:
            return False
        self._now_requested = True
        return self._supervisor.enqueue_dataset("equities_bars", force=True, reason="manual", priority_override=1)

    def _record_supervisor_tick(self, started, finished, *, ok: int, failed: int) -> None:
        self.last_tick_started = as_utc(started)
        self.last_tick_finished = as_utc(finished)
        self.last_tick_ok = ok
        self.last_tick_failed = failed
        self._now_requested = False

    def stop(self, timeout=None) -> None:
        return None


def install_supervisor_bridge(supervisor) -> SupervisorEquitiesBridge:
    global _worker, _disabled_reason
    bridge = SupervisorEquitiesBridge(supervisor)
    with _registry_lock:
        _worker = bridge
        _disabled_reason = None
    return bridge


def mark_disabled_from_env(env=None) -> str | None:
    global _disabled_reason
    enabled, reason = refresh_worker.enabled_from_env(os.environ if env is None else env)
    with _registry_lock:
        _disabled_reason = None if enabled else reason
    return _disabled_reason


def current_worker():
    return _worker


def request_now():
    worker = _worker
    if worker is not None and worker.running:
        return {"accepted": True, "already_running": not worker.request_now()}
    return request_refresh_now()


def status(now=None):
    worker = _worker
    running = worker is not None and worker.running
    now = as_utc((worker._clock() if running else lse_adapter._now()) if now is None else now)
    dates = []
    for ticker in equities_store.load_tickers():
        snapshot = equities_prices.read_ticker(ticker, now)
        df = snapshot.frames.get("1d")
        if df is not None and not df.empty:
            dates.append(df["timestamp"].iloc[-1].date())
    shown = worker if running else None
    return dict(running=running, disabled_reason=None if running else _disabled_reason, interval_seconds=INTERVAL_SECONDS,
        last_tick_started=iso_z(shown.last_tick_started) if shown else None, last_tick_finished=iso_z(shown.last_tick_finished) if shown else None,
        last_tick_ok=shown.last_tick_ok if shown else None, last_tick_failed=shown.last_tick_failed if shown else None,
        next_tick_at=iso_z(shown.next_tick_at) if shown else None, queue_depth=int(shown._now_requested) if shown else int(_pending), backoff_seconds=0.0,
        server_time=iso_z(now), last_bar_date=max(dates).isoformat() if dates else None,
        source_schedule={f"{ticker}:{source}": {key: iso_z(value) if key == "next" else value for key, value in state.items()} for (ticker, source), state in list(_source_due.items())})

