"""Phase 1 (RFC-001) tests for persistent CircuitBreaker state machine."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from api.data.circuit_breaker import CircuitBreaker
from api.data.supervisor_store import SupervisorStore


def test_hysteresis_and_restart_persistence(isolated_cache):
    store = SupervisorStore()
    t0 = datetime(2026, 12, 4, 10, 0, tzinfo=timezone.utc)
    cb1 = CircuitBreaker(store, failure_threshold=3, cooldown_seconds=900.0)

    assert cb1.allow_request("fred", now_utc=t0, now_mono=100.0) is True
    cb1.record_failure("fred", "timeout", now_utc=t0, now_mono=100.0)
    cb1.record_failure("fred", "timeout", now_utc=t0 + timedelta(seconds=1), now_mono=101.0)
    assert cb1.get_state("fred")["state"] == "closed"
    assert cb1.allow_request("fred", now_utc=t0 + timedelta(seconds=2), now_mono=102.0) is True

    # 3rd failure trips to open
    cb1.record_failure("fred", "http_5xx", now_utc=t0 + timedelta(seconds=3), now_mono=103.0)
    snap = cb1.get_state("fred")
    assert snap["state"] == "open"
    assert snap["cooldown_until_utc"] is not None

    # Simulate restart while still inside cooldown
    cb2 = CircuitBreaker(store, failure_threshold=3, cooldown_seconds=900.0)
    assert cb2.allow_request("fred", now_utc=t0 + timedelta(seconds=300), now_mono=10.0) is False
    assert cb2.get_state("fred")["state"] == "open"

    # Simulate restart after persisted cooldown_until_utc elapsed (even with reset monotonic clock)
    cb3 = CircuitBreaker(store, failure_threshold=3, cooldown_seconds=900.0)
    assert cb3.allow_request("fred", now_utc=t0 + timedelta(seconds=905), now_mono=1.0) is True
    assert cb3.get_state("fred")["state"] == "half_open"
    assert cb3.get_state("fred")["probe_in_flight"] == 1


def test_monotonic_cooldown_immune_to_wall_clock_jumps(isolated_cache):
    store = SupervisorStore()
    t0 = datetime(2026, 12, 4, 10, 0, tzinfo=timezone.utc)
    cb = CircuitBreaker(store, failure_threshold=2, cooldown_seconds=900.0)

    cb.record_failure("ccxt", "rate_limited", now_utc=t0, now_mono=1000.0)
    cb.record_failure("ccxt", "rate_limited", now_utc=t0 + timedelta(seconds=1), now_mono=1001.0)
    assert cb.get_state("ccxt")["state"] == "open"

    # Wall clock jumps +2 hours (DST/NTP), but monotonic only moved +10s -> MUST stay open
    assert cb.allow_request("ccxt", now_utc=t0 + timedelta(hours=2), now_mono=1011.0) is False
    assert cb.get_state("ccxt")["state"] == "open"

    # Wall clock jumps backward -1 hour, monotonic moved +901s -> transitions to half_open
    assert cb.allow_request("ccxt", now_utc=t0 - timedelta(hours=1), now_mono=1902.0) is True
    assert cb.get_state("ccxt")["state"] == "half_open"


def test_single_half_open_probe_and_reopen_or_close(isolated_cache):
    store = SupervisorStore()
    t0 = datetime(2026, 12, 4, 10, 0, tzinfo=timezone.utc)
    cb = CircuitBreaker(store, failure_threshold=1, cooldown_seconds=60.0)
    cb.record_failure("lse", "network_error", now_utc=t0, now_mono=10.0)

    # First caller acquires probe; second caller is blocked
    assert cb.allow_request("lse", now_utc=t0 + timedelta(seconds=61), now_mono=71.0) is True
    assert cb.allow_request("lse", now_utc=t0 + timedelta(seconds=62), now_mono=72.0) is False

    # Failed probe immediately re-opens
    cb.record_failure("lse", "http_5xx", now_utc=t0 + timedelta(seconds=63), now_mono=73.0)
    assert cb.get_state("lse")["state"] == "open"
    assert cb.get_state("lse")["probe_in_flight"] == 0

    # After second cooldown, probe succeeds -> closes cleanly
    assert cb.allow_request("lse", now_utc=t0 + timedelta(seconds=125), now_mono=135.0) is True
    cb.record_success("lse", now_utc=t0 + timedelta(seconds=126))
    closed = cb.get_state("lse")
    assert closed["state"] == "closed"
    assert closed["consecutive_failures"] == 0
    assert closed["probe_in_flight"] == 0
    assert closed["last_error_code"] is None


def test_closed_error_codes_never_persist_secrets_or_raw_exceptions(isolated_cache):
    store = SupervisorStore()
    cb = CircuitBreaker(store, failure_threshold=1, cooldown_seconds=60.0)
    cb.record_failure(
        "telegram",
        "https://api.telegram.org/bot123456:SECRET_TOKEN/sendMessage failed",
        now_utc=datetime(2026, 12, 4, 10, 0, tzinfo=timezone.utc),
        now_mono=5.0,
    )
    snap = cb.get_state("telegram")
    assert snap["last_error_code"] == "unknown_error"
    assert "SECRET_TOKEN" not in str(snap)
    assert "api.telegram.org" not in str(snap)
