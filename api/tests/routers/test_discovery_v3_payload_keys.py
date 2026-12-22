"""WP3 Step 32: pin v3 /discovery response key sets and optional P0 key serialization (FR-4, AC-3, X-9)."""
from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient

import api.routers.discovery as router_mod
from api.main import app
from api.models.discovery import DiscoveryCategory, DiscoveryCoin, DiscoveryResponse, DiscoverySource
from api.tests.routers.test_discovery import TODAY, gain, world
from api.tests.network_guard import deny_network

SOURCE_KEYS = {"source", "change", "as_of", "members", "coverage_only"}
COIN_KEYS = {
    "symbol", "change", "raw_change", "covered_weight", "rising_weight", "trigger",
    "sources", "primary", "volume_24h", "thin_volume", "tradeability", "listed_on",  # A-VEN-1
}


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_v3_discovery_response_has_exactly_todays_key_set(isolated_cache, tmp_path, monkeypatch):
    monkeypatch.setattr(router_mod, "utc_today", lambda: TODAY)
    world(tmp_path, monkeypatch, {"A": 5e7, "B": 5e7}, cats={"ai": ["A", "B"]})
    gain("A")
    gain("B", factor=3.0)
    body = TestClient(app).get("/api/narrative/discovery", params={"window": 30}).json()
    assert body["status"] == "ok"
    for cat in body["categories"]:
        for coin in cat["coins"]:
            assert set(coin) == COIN_KEYS
            for src in coin["sources"]:
                assert set(src) == SOURCE_KEYS


def test_optional_keys_appear_only_when_set(monkeypatch):
    resp = DiscoveryResponse(
        window=30,
        as_of=date(2026, 12, 13).isoformat(),
        categories_as_of=date(2026, 12, 13).isoformat(),
        status="ok",
        reason="",
        universe_size=1,
        eligible_size=1,
        categories=[
            DiscoveryCategory(
                id="ai",
                name="AI",
                score=10.0,
                median=10.0,
                coins_used=1,
                gaining_count=0,
                coins=[
                    DiscoveryCoin(
                        symbol="BTC",
                        change=10.0,
                        raw_change=10.0,
                        covered_weight=50.0,
                        rising_weight=0.0,
                        trigger=False,
                        sources=[
                            DiscoverySource(source="reddit", change=5.0, as_of="2026-12-13", state="low-breadth"),
                            DiscoverySource(source="wikipedia", change=10.0, as_of="2026-12-13"),
                        ],
                        not_applicable=["dex_activity"],
                        applicable_weight=60.0,
                    )
                ],
            )
        ],
    )
    monkeypatch.setattr(router_mod, "build_discovery", lambda *a, **kw: resp)
    body = TestClient(app).get("/api/narrative/discovery", params={"window": 30}).json()
    coin = body["categories"][0]["coins"][0]
    assert coin["not_applicable"] == ["dex_activity"] and coin["applicable_weight"] == 60.0
    assert coin["sources"][0]["state"] == "low-breadth"
    assert "state" not in coin["sources"][1]
