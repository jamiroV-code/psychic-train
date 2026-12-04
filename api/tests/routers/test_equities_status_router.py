"""Actual application lifespan: keyless native acquisition, schedule disable,
manual refresh and joined shutdown. All acquisitions use synthetic native bars."""
from __future__ import annotations

import time

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.data import equities_refresh, equities_store, lse_adapter, refresh_worker
from api.data import watchlist as watchlist_store
from api.main import app
from api.tests import equities_fixtures as fx

NOW = pd.Timestamp("2026-10-13T12:00:00Z")


def _no_crypto_fetch(symbol, timeframe, exchange=None):
    raise AssertionError("the equities status tests must not refresh crypto")


@pytest.fixture(autouse=True)
def _isolate(isolated_cache, tmp_path, monkeypatch):
    monkeypatch.setenv("SCREENER_EQUITIES_PATH", str(tmp_path / "equities.json"))
    monkeypatch.setenv("SCREENER_LAYOUT_PATH", str(tmp_path / "layout.json"))
    monkeypatch.setattr(watchlist_store, "DEFAULT_WATCHLIST_PATH", tmp_path / "watchlist.json")
    monkeypatch.delenv("LSE_API_KEY", raising=False)
    monkeypatch.setenv("SCREENER_REFRESH_WORKER", "0")
    monkeypatch.setattr(lse_adapter, "_now", lambda: NOW)
    monkeypatch.setattr(refresh_worker, "_default_fetch", _no_crypto_fetch)
    yield
    equities_refresh.stop_worker()
    assert equities_refresh.wait_until_idle(5.0)


def test_lifespan_keyless_manual_pass_publishes_native_prices(monkeypatch):
    from api.data import equities_hyperliquid as native
    from api.tests.data.test_equities_hyperliquid import FixtureExchange
    monkeypatch.setenv("SCREENER_REFRESH_WORKER", "1")
    monkeypatch.setattr(native, "_exchange", lambda: FixtureExchange())
    monkeypatch.setattr(lse_adapter, "_now", lambda: pd.Timestamp("2026-11-30T12:00Z"))
    equities_store.add_ticker("ACME")
    with TestClient(app) as client:
        worker = equities_refresh.current_worker()
        assert worker is not None and worker.running
        response = client.post("/api/equities/refresh")
        assert response.status_code == 202 and response.json()["accepted"]
        deadline = time.monotonic() + 5.0
        while worker.last_tick_finished is None and time.monotonic() < deadline:
            time.sleep(0.01)
        assert worker.last_tick_finished is not None
        assert native.capture("ACME")[1]["4h"].close.tolist() == [12, 13]
        body = client.get("/api/equities/board?timeframe=4h").json()
        assert [bar["close"] for bar in body["coins"][0]["chart"]["price"]] == [12, 13]
    assert not worker.running


def test_lifespan_off_with_env_zero(monkeypatch):
    monkeypatch.setenv("SCREENER_REFRESH_WORKER", "0")
    monkeypatch.setenv("LSE_API_KEY", fx.SYNTHETIC_CREDENTIAL)
    with TestClient(app) as client:
        assert equities_refresh.current_worker() is None
        body = client.get("/api/equities/status").json()
        assert body["running"] is False
        assert body["disabled_reason"] == "SCREENER_REFRESH_WORKER=0"
        assert body["next_tick_at"] is None


def test_lifespan_without_key_still_starts_continuous_worker(monkeypatch):
    monkeypatch.setenv("SCREENER_REFRESH_WORKER", "1")
    with TestClient(app) as client:
        assert equities_refresh.current_worker().running
        body = client.get("/api/equities/status").json()
        assert body["running"] and body["disabled_reason"] is None
        assert body["interval_seconds"] == 900
