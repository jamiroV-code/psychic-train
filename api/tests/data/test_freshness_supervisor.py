"""Phase 2 (RFC-002) tests for FreshnessSupervisor, cold boot, proactive refresh,
gaps, HTF per-provider checkpoints, collect_perp thread bridge, cached_reads_only,
route_feeder heartbeat, and gh_snapshot_sync.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pandas as pd
import pytest

from api.data import (
    cache,
    defillama_adapter,
    fred_adapter,
    htf_store,
    supervisor_adapters,
)
from api.data.dataset_registry import DatasetRegistry, DatasetSpec
from api.data.freshness_supervisor import DatasetRunResult, FreshnessSupervisor
from api.data.perp import paths as perp_paths
from api.data.staging_quarantine import quarantine_payload
from api.data.supervisor_store import SupervisorStore
from api.models.htf import HtfDataset, HtfSeries
from api.scripts import refresh_htf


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


def test_staggered_cold_boot_and_bootstrapping_transition(isolated_cache):
    store = SupervisorStore()
    clock = FakeClock(datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc))
    specs = (
        DatasetSpec(
            dataset_id="p1_board",
            domain="screener",
            provider="ccxt",
            recovery_mode="backfillable",
            calendar_profile="crypto_24x7",
            freshness_ttl_seconds=180,
            stale_after_seconds=3600,
            proactive_lead_seconds=30,
            priority=1,
        ),
        DatasetSpec(
            dataset_id="p2_macro",
            domain="regime",
            provider="fred",
            recovery_mode="backfillable",
            calendar_profile="macro_lag_2bd",
            freshness_ttl_seconds=3600,
            stale_after_seconds=86400,
            proactive_lead_seconds=60,
            priority=2,
        ),
    )
    order: list[str] = []
    sup = FreshnessSupervisor(
        store=store,
        registry=DatasetRegistry(specs),
        utc_clock=clock.utc,
        mono_clock=clock.mono,
        priority_stagger_seconds=5.0,
        handlers={
            "p1_board": lambda ctx: order.append("p1_board") or DatasetRunResult(status="current"),
            "p2_macro": lambda ctx: order.append("p2_macro") or DatasetRunResult(status="current"),
        },
    )
    sup.initialize()
    hb0 = store.get_heartbeat("freshness-supervisor")
    assert hb0 is not None and hb0["bootstrapping"] == 1
    assert sup.bootstrapping is True

    # At t=0 only p1_board runs (p2_macro is staggered to t+5s).
    sup.step(wait=True)
    assert order == ["p1_board"]
    hb1 = store.get_heartbeat("freshness-supervisor")
    assert hb1["bootstrapping"] == 0
    assert sup.bootstrapping is False

    # Advance 5s -> p2_macro runs.
    clock.advance(5.0)
    sup.step(wait=True)
    assert order == ["p1_board", "p2_macro"]


def test_pre_expiry_proactive_refresh_and_targeted_enqueue(isolated_cache):
    store = SupervisorStore()
    clock = FakeClock(datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc))
    spec = DatasetSpec(
        dataset_id="screener_ohlcv",
        domain="screener",
        provider="ccxt",
        recovery_mode="backfillable",
        calendar_profile="crypto_24x7",
        freshness_ttl_seconds=180,
        stale_after_seconds=3600,
        proactive_lead_seconds=30,
        priority=1,
    )
    seen_contexts: list = []

    def handler(ctx):
        seen_contexts.append(ctx)
        return DatasetRunResult(
            status="current",
            expiry_utc=ctx.now_utc + timedelta(seconds=180),
        )

    sup = FreshnessSupervisor(
        store=store,
        registry=DatasetRegistry((spec,)),
        utc_clock=clock.utc,
        mono_clock=clock.mono,
        handlers={"screener_ohlcv": handler},
    )
    sup.step(wait=True)
    assert len(seen_contexts) == 1
    rev1 = sup.freshness_revision

    # At t+149s (1s before proactive lead 180-30=150s): does not run.
    clock.advance(149.0)
    sup.step(wait=True)
    assert len(seen_contexts) == 1

    # At t+150s: proactive refresh triggers BEFORE 180s expiry.
    clock.advance(1.0)
    sup.step(wait=True)
    assert len(seen_contexts) == 2
    assert sup.freshness_revision > rev1

    # Targeted symbol enqueue runs immediately with symbol payload.
    sup.enqueue_symbol("screener", "sol", timeframe="15m")
    sup.step(wait=True)
    assert len(seen_contexts) == 3
    assert seen_contexts[-1].symbols == (("SOL", "15m"),)


def test_gap_healing_backfillable_vs_forward_only_permanent_gaps(isolated_cache):
    store = SupervisorStore()
    clock = FakeClock(datetime(2026, 12, 5, 1, 0, tzinfo=timezone.utc))
    specs = (
        DatasetSpec(
            dataset_id="backfill_feed",
            domain="screener",
            provider="ccxt",
            recovery_mode="backfillable",
            calendar_profile="crypto_24x7",
            freshness_ttl_seconds=300,
            stale_after_seconds=3600,
            proactive_lead_seconds=30,
            priority=1,
        ),
        DatasetSpec(
            dataset_id="liqtide_fwd",
            domain="regime",
            provider="liqtide",
            recovery_mode="forward_only",
            calendar_profile="daily_utc_window",
            freshness_ttl_seconds=21600,
            stale_after_seconds=172800,
            proactive_lead_seconds=600,
            priority=1,
        ),
    )
    bf_calls = 0
    fwd_calls = 0

    def bf_handler(ctx):
        nonlocal bf_calls
        bf_calls += 1
        if bf_calls == 1:
            return DatasetRunResult(
                status="current",
                observed_dates=["2026-12-01", "2026-12-03"],
                gap_window_start="2026-12-01",
                gap_window_end="2026-12-03",
            )
        return DatasetRunResult(
            status="current",
            observed_dates=["2026-12-01", "2026-12-02", "2026-12-03"],
            gap_window_start="2026-12-01",
            gap_window_end="2026-12-03",
            auto_healed_count=1 if ctx.gaps_to_backfill else 0,
        )

    def fwd_handler(ctx):
        nonlocal fwd_calls
        fwd_calls += 1
        return DatasetRunResult(
            status="current",
            observed_dates=["2026-12-01", "2026-12-03"],
            gap_window_start="2026-12-01",
            gap_window_end="2026-12-03",
        )

    sup = FreshnessSupervisor(
        store=store,
        registry=DatasetRegistry(specs),
        utc_clock=clock.utc,
        mono_clock=clock.mono,
        handlers={"backfill_feed": bf_handler, "liqtide_fwd": fwd_handler},
    )
    sup.step(wait=True)
    assert store.get_dataset_state("backfill_feed")["internal_gaps"] == ["2026-12-02"]
    fwd_state = store.get_dataset_state("liqtide_fwd")
    assert fwd_state["internal_gaps"] == []
    assert fwd_state["permanent_gaps"] == ["2026-12-02"]

    # 1s later backfill_feed heals its gap, while forward_only does NOT loop on historical backfill.
    clock.advance(1.5)
    sup.step(wait=True)
    bf_state = store.get_dataset_state("backfill_feed")
    assert bf_state["internal_gaps"] == []
    assert bf_state["auto_healed_count_24h"] >= 1
    assert fwd_calls == 1


def test_heartbeat_route_feeder_sync_and_retention_sweep(isolated_cache, tmp_path):
    store = SupervisorStore()
    clock = FakeClock(datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc))

    # Seed route_source.json
    route_file = cache.cache_root() / "attention" / "_reports" / "route_source.json"
    route_file.parent.mkdir(parents=True, exist_ok=True)
    route_file.write_text(
        json.dumps({"version": 1, "state": "ok", "reason": "healthy", "checked_at": "2026-12-04T11:59:50Z"}),
        encoding="utf-8",
    )

    # Seed expired quarantine payload + forward-only archive
    old_q = quarantine_payload(
        store,
        dataset_id="fred_walcl",
        provider="fred",
        reason="malformed-payload",
        payload_bytes=b"old-bad",
        now_utc=clock.now_utc - timedelta(days=45),
    )
    fwd_file = cache.cache_root() / "liqtide" / "2026-10-01.parquet"
    fwd_file.parent.mkdir(parents=True, exist_ok=True)
    fwd_file.write_bytes(b"KEEP-FOREVER")

    sup = FreshnessSupervisor(
        store=store,
        registry=DatasetRegistry(
            (
                DatasetSpec(
                    dataset_id="p1",
                    domain="screener",
                    provider="ccxt",
                    recovery_mode="backfillable",
                    calendar_profile="crypto_24x7",
                    freshness_ttl_seconds=180,
                    stale_after_seconds=3600,
                    proactive_lead_seconds=30,
                    priority=1,
                ),
            )
        ),
        utc_clock=clock.utc,
        mono_clock=clock.mono,
        heartbeat_interval_seconds=15.0,
        retention_interval_seconds=60.0,
        route_feeder_sync=supervisor_adapters.sync_route_feeder_heartbeat,
        handlers={"p1": lambda ctx: DatasetRunResult(status="current")},
    )
    sup.step(wait=True)
    clock.advance(61.0)
    sup.step(wait=True)

    rf_hb = store.get_heartbeat("route-feeder")
    assert rf_hb is not None
    assert rf_hb["last_tick_utc"] == "2026-12-04T11:59:50Z"
    assert not (tmp_path / old_q["quarantine_path"]).exists()
    assert fwd_file.read_bytes() == b"KEEP-FOREVER"


def test_htf_per_provider_checkpoint_resumes_before_etf_budget(isolated_cache, monkeypatch):
    store = SupervisorStore()
    monkeypatch.setattr(refresh_htf.time, "sleep", lambda _s: None)
    monkeypatch.setattr(refresh_htf, "score_dataset", lambda _ds, cut, basis: {
        "source_id": "justowling_htf_bottom_evidence",
        "algorithm": "test",
        "method_hash": "0" * 64,
        "semantic_digest": "1" * 64,
        "data_day": "2026-11-25",
        "evaluated_at": "2026-11-26T17:00:00Z",
        "availability_basis": "first_seen",
        "profile": "full-16",
        "status": "ok",
        "reason": None,
        "score": 55.0,
        "expected_weight": 9.16,
        "available_weight": 9.16,
        "components": [],
        "provenance": [],
        "fresh_until": "2026-11-28T00:00:00Z",
    })
    monkeypatch.setattr(refresh_htf, "score_history", lambda _ds, _first, _last: [{
        "data_day": "2026-11-25",
        "score": 55.0,
        "status": "ok",
        "reason": None,
        "profile": "full-16",
        "expected_weight": 9.16,
        "available_weight": 9.16,
        "availability_basis": "first_seen",
    }])
    monkeypatch.setattr(refresh_htf, "build_comparison", lambda ds, rev, previous=None: None)

    cm_calls, bv_calls, ofr_calls, etf_calls, reserve_calls = [], [], [], [], []
    fail_etf = {"boom": True}

    def fake_cm(_client, begin, end):
        cm_calls.append((begin, end))
        return HtfSeries("CM", "1", "USD", {"2026-11-25": 100.0}, {"2026-11-25": "2026-11-26T01:00:00Z"}), {"provider": "CM", "body": b"{}"}

    def fake_bv(_client, begin, boundary_end):
        bv_calls.append((begin, boundary_end))
        return {"mvrv": HtfSeries("Bitview", "1", "ratio", {"2026-11-25": 1.2}, {"2026-11-25": "2026-11-26T01:00:00Z"}, metadata={"index": "day1"})}, "2026-11-25", {}, [{"provider": "Bitview", "body": b"{}"}], {"tip": 1}

    def fake_ofr(_client):
        if fail_etf["boom"]:
            pass
        ofr_calls.append(True)
        return HtfSeries("OFR", "1", "index", {"2026-11-25": 0.1}, {"2026-11-25": "2026-11-26T01:00:00Z"}), {"provider": "OFR", "body": b"{}"}

    def fake_reserve(now, path=None):
        reserve_calls.append(now)
        if fail_etf["boom"]:
            raise RuntimeError("simulated crash right before ETF budget reservation")
        return True

    def fake_etf(_client, begin, end):
        etf_calls.append((begin, end))
        return HtfSeries("BG", "1", "BTC", {"2026-11-25": 10.0}, {"2026-11-25": "2026-11-26T01:00:00Z"}), {"provider": "BG", "body": b"{}"}

    monkeypatch.setattr(refresh_htf.coinmetrics_adapter, "fetch", fake_cm)
    monkeypatch.setattr(refresh_htf.bitview_adapter, "fetch", fake_bv)
    monkeypatch.setattr(refresh_htf.ofr_adapter, "fetch", fake_ofr)
    monkeypatch.setattr(refresh_htf, "reserve_etf_request", fake_reserve)
    monkeypatch.setattr(refresh_htf.htf_etf_adapter, "fetch", fake_etf)

    # First run: CM, BV, OFR succeed and checkpoint; crash occurs BEFORE reserve_etf_request reserves budget.
    with pytest.raises(RuntimeError, match="simulated crash"):
        refresh_htf.refresh(resume_providers=True, client=object(), store=store)

    assert len(cm_calls) == 1 and len(bv_calls) == 1 and len(ofr_calls) == 1
    assert len(etf_calls) == 0
    cp = store.load_checkpoint("htf_evidence")
    assert cp is not None
    assert cp["status"] == "failed"
    assert cp["step_index"] == 3
    assert cp["cursor"]["completed_steps"] == ["coinmetrics", "bitview", "ofr"]

    # Resume run: CM/BV/OFR MUST NOT be re-fetched; resumes directly at ETF!
    fail_etf["boom"] = False
    out = refresh_htf.refresh(resume_providers=True, client=object(), store=store)
    assert out["status"] == "ok"
    assert len(cm_calls) == 1 and len(bv_calls) == 1 and len(ofr_calls) == 1
    assert len(etf_calls) == 1
    cp_done = store.load_checkpoint("htf_evidence")
    assert cp_done["status"] == "completed"
    assert cp_done["step_index"] == 4


def test_fred_and_defillama_cached_reads_only_never_touch_network(isolated_cache, monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("network fetch called inside cached_reads_only()")

    monkeypatch.setattr(fred_adapter, "_fetch_csv_with_backoff", boom)
    monkeypatch.setattr(defillama_adapter, "_fetch_with_backoff", boom)

    with fred_adapter.cached_reads_only(), defillama_adapter.cached_reads_only():
        f_res = fred_adapter.fetch_series(fred_adapter.WALCL)
        d_res = defillama_adapter.fetch_stablecoin_supply()

    assert f_res.status == "unavailable" and f_res.df.empty
    assert d_res.status == "unavailable" and d_res.df.empty

    # With cached data present, cached_reads_only returns ok/stale without calling network
    cache.write_liquidity_series(
        fred_adapter.WALCL,
        pd.DataFrame({"date": [pd.Timestamp("2026-12-01", tz="UTC")], "value": [7000.0]}),
    )
    cache.write_liquidity_series(
        defillama_adapter.SERIES_ID,
        pd.DataFrame({"date": [pd.Timestamp("2026-12-01", tz="UTC")], "value": [180e9]}),
    )
    with fred_adapter.cached_reads_only(), defillama_adapter.cached_reads_only():
        f_cached = fred_adapter.fetch_series(fred_adapter.WALCL)
        d_cached = defillama_adapter.fetch_stablecoin_supply()
    assert f_cached.status == "ok" and len(f_cached.df) == 1
    assert d_cached.status == "ok" and len(d_cached.df) == 1


def test_collect_perp_bridge_maps_exit_codes_and_takeover_guard(isolated_cache, monkeypatch):
    from api.data.freshness_supervisor import JobContext
    from api.data.dataset_registry import REGISTRY
    from api.scripts import collect_perp

    store = SupervisorStore()
    spec = REGISTRY.get("perp_positioning")
    ctx = JobContext(dataset_id="perp_positioning", spec=spec, store=store, now_utc=datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc))

    # Exit 2 with takeover-guard-left -> warning + action_required
    perp_dir = perp_paths.perp_root()
    perp_dir.mkdir(parents=True, exist_ok=True)
    (perp_dir / "_last_run_daily.json").write_text(
        json.dumps({"problems": ["takeover-guard-left"]}),
        encoding="utf-8",
    )
    monkeypatch.setattr(collect_perp, "run", lambda argv, now=None: 2 if "--job" in argv else 0)
    res_guard = supervisor_adapters.run_perp_positioning(ctx)
    assert res_guard.status == "warning"
    assert res_guard.action_required == "takeover-guard-left"

    # Exit 1 -> unavailable
    monkeypatch.setattr(collect_perp, "run", lambda argv, now=None: 1)
    res_fail = supervisor_adapters.run_perp_positioning(ctx)
    assert res_fail.status == "unavailable"


def test_liqtide_adapter_flags_arithmetic_mismatch(isolated_cache, monkeypatch):
    """The liqtide-snapshot.yml arithmetic verifier now runs in the PC supervisor: mismatch -> warning."""
    from types import SimpleNamespace

    from api.data import etf_flows_adapter, liqtide_adapter
    from api.data.dataset_registry import REGISTRY
    from api.data.freshness_supervisor import JobContext
    from api.scripts.snapshot_liqtide import WEIGHTS

    def raw(value):
        return {"data_quality": "live",
                "tide_index": {"value": value, "components": {k: 0.0 for k in WEIGHTS}, "weights": dict(WEIGHTS)}}

    monkeypatch.setattr(etf_flows_adapter, "fetch_btc_spot_flows", lambda *a, **k: SimpleNamespace(status="ok"))
    ctx = JobContext(dataset_id="liqtide", spec=REGISTRY.get("liqtide"), store=SupervisorStore(),
                     now_utc=datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc))
    for value, want in ((50, ("current", None)), (80, ("warning", "liqtide_arithmetic_mismatch"))):
        monkeypatch.setattr(liqtide_adapter, "fetch_latest",
                            lambda *a, v=value, **k: SimpleNamespace(status="ok", raw=raw(v), date="2026-12-07"))
        res = supervisor_adapters.run_liqtide(ctx)
        assert (res.status, res.reason) == want


def test_gh_snapshot_sync_rejects_redirects_oversize_and_merges_valid(isolated_cache):
    # Redirect refused
    redirect_transport = httpx.MockTransport(lambda req: httpx.Response(302, headers={"Location": "https://evil.example"}))
    r_redir = supervisor_adapters.gh_snapshot_sync("https://example.test/snap.json", transport=redirect_transport)
    assert r_redir["synced"] is False and r_redir["reason"] == "redirect_refused"

    # Oversize refused
    big_transport = httpx.MockTransport(lambda req: httpx.Response(200, content=b"x" * 2048))
    r_big = supervisor_adapters.gh_snapshot_sync("https://example.test/snap.json", transport=big_transport, max_bytes=100)
    assert r_big["synced"] is False and r_big["reason"] == "payload_too_large"

    # Valid merge-only into isolated SCREENER_DATA_ROOT
    payload = {
        "onchain": [
            {"source": "growthepie", "chain_id": "arbitrum", "metric": "transactions", "points": [["2026-12-01", 100.0], ["2026-12-02", 120.0]]}
        ],
        "narrative": [
            {"source": "coingecko-narrative", "category_id": "ai", "date": "2026-12-02", "raw_value": 5.0}
        ],
    }
    ok_transport = httpx.MockTransport(lambda req: httpx.Response(200, json=payload))
    r_ok = supervisor_adapters.gh_snapshot_sync(
        "https://example.test/snap.json",
        transport=ok_transport,
        now_utc=datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc),
    )
    assert r_ok == {"synced": True, "reason": None, "merged": 2}
    assert len(cache.read_onchain_series("growthepie", "arbitrum", "transactions")) == 2
    assert len(cache.read_narrative_series("coingecko-narrative", "ai")) == 1


def test_venue_wide_unavailable_takes_the_backoff_path_not_the_breaker(isolated_cache):
    from api.data.dataset_registry import REGISTRY

    clock = FakeClock(datetime(2026, 12, 8, 8, 0, tzinfo=timezone.utc))
    store = SupervisorStore()
    spec = REGISTRY.get("attention_discovery")
    sup = FreshnessSupervisor(
        store=store,
        registry=DatasetRegistry((spec,)),
        utc_clock=clock.utc,
        mono_clock=clock.mono,
        priority_stagger_seconds=0.0,
        handlers={
            "attention_discovery": lambda ctx: DatasetRunResult(
                status="unavailable",
                reason="kraken: 1 coin, rate limited",
                error_code="network_error",
                skip_breaker=True,
            ),
        },
    )
    sup.initialize()
    sup.step(wait=True)
    row = store.get_dataset_state("attention_discovery")
    assert row is not None and row["status"] == "unavailable"
    assert "kraken: 1 coin, rate limited" in (row.get("reason") or "")
    assert row.get("next_attempt_utc") is not None
    # Circuit breaker must NOT have recorded a failure when skip_breaker=True
    with store.read_conn() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM circuit_breakers WHERE provider = ?", (spec.provider,)).fetchall()]
    for breaker in rows:
        assert int(breaker.get("consecutive_failures") or 0) == 0

