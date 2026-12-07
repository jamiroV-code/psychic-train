"""Phase 2 (RFC-002) tests for DAG downstream propagation and recomputation (AC11)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from api.data.circuit_breaker import CircuitBreaker
from api.data.dataset_registry import DatasetRegistry, DatasetSpec
from api.data.freshness_supervisor import DatasetRunResult, FreshnessSupervisor
from api.data.supervisor_store import SupervisorStore


class FakeClock:
    def __init__(self, start_utc: datetime, start_mono: float = 100.0) -> None:
        self.now_utc = start_utc
        self.now_mono = start_mono

    def utc(self) -> datetime:
        return self.now_utc

    def mono(self) -> float:
        return self.now_mono

    def advance(self, seconds: float) -> None:
        self.now_utc = self.now_utc + timedelta(seconds=seconds)
        self.now_mono += seconds


def test_dag_upstream_update_recomputes_downstream_and_breaker_propagates_exact_reason(isolated_cache):
    store = SupervisorStore()
    clock = FakeClock(datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc))
    breaker = CircuitBreaker(store, failure_threshold=2, cooldown_seconds=900.0)

    specs = (
        DatasetSpec(
            dataset_id="btc_1d",
            domain="screener",
            provider="ccxt",
            recovery_mode="backfillable",
            calendar_profile="crypto_24x7",
            freshness_ttl_seconds=900,
            stale_after_seconds=173700,
            proactive_lead_seconds=120,
            priority=1,
        ),
        DatasetSpec(
            dataset_id="htf_evidence",
            domain="bitcoin_context",
            provider="htf",
            recovery_mode="backfillable",
            calendar_profile="macro_lag_2bd",
            freshness_ttl_seconds=86400,
            stale_after_seconds=259200,
            proactive_lead_seconds=900,
            priority=2,
            upstream_ids=("btc_1d",),
        ),
        DatasetSpec(
            dataset_id="direction_workbench",
            domain="direction",
            provider="internal",
            recovery_mode="derived",
            calendar_profile="daily_utc_window",
            freshness_ttl_seconds=900,
            stale_after_seconds=172800,
            proactive_lead_seconds=60,
            priority=3,
            upstream_ids=("btc_1d", "htf_evidence"),
        ),
    )

    fail_btc = {"flag": False}
    dir_runs: list[datetime] = []

    def handle_btc(ctx):
        if fail_btc["flag"]:
            return DatasetRunResult(status="unavailable", reason="rate_limited", error_code="rate_limited")
        return DatasetRunResult(status="current", updated=True)

    def handle_htf(ctx):
        return DatasetRunResult(status="current", updated=True)

    def handle_dir(ctx):
        dir_runs.append(ctx.now_utc)
        return DatasetRunResult(status="current", updated=True)

    sup = FreshnessSupervisor(
        store=store,
        registry=DatasetRegistry(specs),
        breaker=breaker,
        utc_clock=clock.utc,
        mono_clock=clock.mono,
        priority_stagger_seconds=1.0,
        base_retry_backoff_seconds=30.0,
        handlers={
            "btc_1d": handle_btc,
            "htf_evidence": handle_htf,
            "direction_workbench": handle_dir,
        },
    )

    # Cold boot -> btc_1d succeeds -> htf_evidence & direction_workbench run and succeed.
    sup.step(wait=True)
    clock.advance(2.5)
    sup.step(wait=True)
    assert len(dir_runs) >= 1
    assert store.get_dataset_state("direction_workbench")["status"] == "current"

    # Now btc_1d trips its circuit breaker (2 failures).
    fail_btc["flag"] = True
    sup.enqueue_dataset("btc_1d", force=True)
    sup.step(wait=True)
    clock.advance(31.0)
    sup.step(wait=True)

    btc_state = store.get_dataset_state("btc_1d")
    htf_state = store.get_dataset_state("htf_evidence")
    dir_state = store.get_dataset_state("direction_workbench")

    assert breaker.get_state("ccxt")["state"] == "open"
    assert btc_state["reason"] == "rate_limited"
    expected_next = btc_state["next_attempt_utc"]
    assert expected_next is not None

    # Transitive dependents inherit exact upstream_dataset_id, reason, and next_attempt_utc!
    assert htf_state["upstream_dataset_id"] == "btc_1d"
    assert htf_state["reason"] == "rate_limited"
    assert htf_state["next_attempt_utc"] == expected_next
    assert dir_state["upstream_dataset_id"] == "btc_1d"
    assert dir_state["reason"] == "rate_limited"
    assert dir_state["next_attempt_utc"] == expected_next
    assert dir_state["status"] != "current"

    # After cooldown elapses and btc_1d recovers -> dependents clear and recompute!
    fail_btc["flag"] = False
    runs_before_recovery = len(dir_runs)
    clock.advance(901.0)
    sup.step(wait=True)
    clock.advance(2.0)
    sup.step(wait=True)

    dir_after = store.get_dataset_state("direction_workbench")
    assert dir_after["status"] == "current"
    assert dir_after["upstream_dataset_id"] is None
    assert dir_after["reason"] is None
    assert len(dir_runs) > runs_before_recovery
