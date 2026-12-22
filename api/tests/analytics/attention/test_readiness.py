"""WP1 Step 4: v4 readiness report golden test V-17 and route contract (FR-8, AC-8, D3-5)."""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.analytics.attention import discovery, readiness
from api.main import app
from api.tests.network_guard import deny_network

V4_PATH = Path(discovery.__file__).resolve().parents[2] / "data" / "discovery_v4.json"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_v17_golden_day_one_coverable_weights_and_zero_share():
    """V-17: only exchange_activity(10), defillama(8), trends(5), wikipedia(4) passing -> 27 / 19 / 14 and 0%."""
    cfg = discovery.load_config(V4_PATH)
    coin_states = {
        "ETH": {"exchange_activity": "ok", "defillama": "ok", "trends": "ok", "wikipedia": "ok"},
        "DOGE": {"exchange_activity": "ok", "trends": "ok", "wikipedia": "ok"},
        "OBSCURE": {"exchange_activity": "ok", "wikipedia": "ok"},
    }
    coin_types = {
        "ETH": "defi_l1_l2_with_trends",
        "DOGE": "other_with_trends",
        "OBSCURE": "without_trends",
    }
    res = readiness.compute_readiness(cfg, coin_states, coin_types=coin_types, as_of="2026-12-16")
    by_type = {r.coin_type: r for r in res.by_coin_type}

    assert by_type["defi_l1_l2_with_trends"].max_coverable_weight == pytest.approx(27.0)
    assert by_type["other_with_trends"].max_coverable_weight == pytest.approx(19.0)
    assert by_type["without_trends"].max_coverable_weight == pytest.approx(14.0)
    assert res.coins_reaching_floor == 0
    assert res.share_reaching_floor == pytest.approx(0.0)
    assert res.min_covered_weight == pytest.approx(30.0)


def test_v17_adding_perp_oi_crosses_floor_30_to_31():
    """V-17: adding perp_oi(12) lifts other-with-Trends from 19 to 31 (>= 30)."""
    cfg = discovery.load_config(V4_PATH)
    coin_states = {
        "ETH": {"exchange_activity": "ok", "defillama": "ok", "trends": "ok", "wikipedia": "ok", "perp_oi": "ok"},
        "DOGE": {"exchange_activity": "ok", "trends": "ok", "wikipedia": "ok", "perp_oi": "ok"},
        "OBSCURE": {"exchange_activity": "ok", "wikipedia": "ok"},
    }
    coin_types = {
        "ETH": "defi_l1_l2_with_trends",
        "DOGE": "other_with_trends",
        "OBSCURE": "without_trends",
    }
    res = readiness.compute_readiness(cfg, coin_states, coin_types=coin_types, as_of="2026-12-16")
    by_type = {r.coin_type: r for r in res.by_coin_type}

    assert by_type["defi_l1_l2_with_trends"].max_coverable_weight == pytest.approx(39.0)
    assert by_type["other_with_trends"].max_coverable_weight == pytest.approx(31.0)
    assert by_type["without_trends"].max_coverable_weight == pytest.approx(14.0)
    assert res.coins_reaching_floor == 2
    assert res.share_reaching_floor == pytest.approx(2 / 3, abs=1e-5)


def test_readiness_route_through_fastapi_app_with_chart_health(isolated_cache, monkeypatch):
    from api.routers import discovery as discovery_router

    monkeypatch.setattr(discovery_router, "utc_today", lambda: date(2026, 12, 17))
    client = TestClient(app)
    resp = client.get("/api/attention/discovery/readiness", params={"window": 30})
    assert resp.status_code == 200
    body = resp.json()
    assert body["weights_version"] == 4
    assert body["min_covered_weight"] == 30.0
    assert body["chart_health"] is not None
    assert body["chart_health"]["source"] == "attention_discovery_readiness"
    assert len(body["by_coin_type"]) == 3

    bad = client.get("/api/attention/discovery/readiness", params={"window": 15})
    assert bad.status_code == 422


def test_coverage_cell_states(monkeypatch):
    """Coverage table (filler part 3): ok beats filling beats waiting; no-market only for perp OI with no perp."""
    from api.data.attention import perp_symbols, registry
    from api.data.attention.types import SourceSeries

    d0 = date(2026, 12, 1)
    series = {
        ("a_ok", "AAA"): SourceSeries("a_ok", "AAA", [(d0, 1.0)] * 30, "ok"),
        ("b_few", "AAA"): SourceSeries("b_few", "AAA", [(d0, 1.0)] * 3, "insufficient-history",
                                       counts_from=date(2026, 12, 28)),
        ("c_more", "AAA"): SourceSeries("c_more", "AAA", [(d0, 1.0)] * 9, "insufficient-history"),
    }

    def fake_read(name, sym, today, probe_path, *, min_days=None, known_at_time=False):
        return series.get((name, sym), SourceSeries(name, sym, [], "unavailable"))

    monkeypatch.setattr(registry, "read_series", fake_read)
    monkeypatch.setattr(perp_symbols, "not_applicable", lambda sym, today: sym == "NOPERP")
    today = date(2026, 12, 22)

    c = readiness._coverage_cell("x", "AAA", ("b_few", "a_ok"), today, None, 30)
    assert (c.state, c.days) == ("ok", 30)
    c = readiness._coverage_cell("x", "AAA", ("b_few", "c_more"), today, None, 30)
    assert (c.state, c.days, c.counts_from) == ("filling", 9, None)
    c = readiness._coverage_cell("x", "AAA", ("b_few",), today, None, 30)
    assert (c.state, c.counts_from) == ("filling", "2026-12-28")
    assert readiness._coverage_cell("x", "AAA", ("none",), today, None, 30).state == "waiting"
    assert readiness._coverage_cell("perp_oi", "NOPERP", ("none",), today, None, 30).state == "no-market"
    assert readiness._coverage_cell("github_dev", "NOPERP", ("none",), today, None, 30).state == "waiting"


def test_readiness_route_carries_coverage_columns(isolated_cache, monkeypatch):
    from api.routers import discovery as discovery_router

    monkeypatch.setattr(discovery_router, "utc_today", lambda: date(2026, 12, 17))
    body = TestClient(app).get("/api/attention/discovery/readiness", params={"window": 30}).json()
    assert "coverage" in body and "coverage_sources" in body
    for row in body["coverage"]:
        assert [c["source"] for c in row["cells"]] == [s["source"] for s in body["coverage_sources"]]
