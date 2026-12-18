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
