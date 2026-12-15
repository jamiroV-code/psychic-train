"""`/api/pair-trading/conditions` through the real app (Phase 08 Step B4): shapes, 422, dated numbers with windows
and counts, the same structure for every `tf`."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from api.analytics.pair_trading import screen
from api.data.pair_trading import universe as universe_data
from api.main import app
from api.routers.pair_trading import conditions as conditions_router
from api.tests.pair_trading import test_conditions_states as fx

client = TestClient(app)
TFS = ("1m", "5m", "15m", "1h", "4h", "1d")


@pytest.fixture(autouse=True)
def _store(tmp_path, monkeypatch, isolated_cache):
    screen.clear_cache()
    fx.install(tmp_path, monkeypatch, registry=fx._reg())
    fx._write()
    monkeypatch.setattr(conditions_router, "_now", lambda: fx.NOW)
    monkeypatch.setattr(universe_data, "load", lambda today: fx._universe())
    yield
    screen.clear_cache()


def _shape(node):
    """Keys only (values dropped), so two responses can be compared by structure."""
    if isinstance(node, dict):
        return {k: _shape(v) for k, v in node.items() if k not in ("value", "state", "reason", "prov",
                                                                   "unavailable_since", "left_out_states",
                                                                   "bar_time")}
    if isinstance(node, list):
        return [_shape(v) for v in node[:1]]
    if node is None or isinstance(node, float):     # a per-coin value or quartile is a number or null (PT-UI-2b1)
        return "float|null"
    return type(node).__name__


def test_default_tf_is_1h_and_every_number_is_dated_with_window_and_counts():
    r = client.get("/api/pair-trading/conditions")
    assert r.status_code == 200
    body = r.json()
    assert body["tf"] == "1h" and body["parameters"] == {"length": 200, "window": 30, "lookback": 20,
                                                        "min_bars": 30, "btc_intervals": ["1h", "4h", "1d"]}
    assert {"generated_at", "sources", "chart_health", "universe_as_of"} <= set(body)
    one_h = next(b for b in body["btc_vs_average"] if b["interval"] == "1h")
    assert one_h["distance_pct"]["state"] == "ok" and one_h["bar_time"] == "2026-12-10T12:00:00Z"
    assert one_h["window"] == {"interval": "1h", "bars": 200, "start": "2026-12-02T04:00:00Z",
                               "end": "2026-12-10T12:00:00Z"}
    for key in ("return_dispersion", "co_movement"):
        n = body[key]
        assert n["value"]["state"] == "ok" and n["value"]["prov"]["observed_at"] == n["window"]["end"]
        assert n["window"]["bars"] == 30 and n["coins"]["used"] + n["coins"]["left_out"] == n["coins"]["total"]
    for key in ("relative_volume", "relative_trade_count", "volatility"):
        n = body[key]
        assert n["universe_median"]["prov"]["observed_at"] == n["window"]["end"]
        assert n["coins"]["total"] == 10
    s = body["share_above_average"]
    assert s["share"]["prov"]["observed_at"] == s["window"]["end"] and s["computable"] + s["left_out"] == 10


def test_bad_tf_is_422_with_a_plain_message():
    r = client.get("/api/pair-trading/conditions", params={"tf": "2h"})
    assert r.status_code == 422 and "is not one of" in r.json()["detail"]
    assert client.get("/api/pair-trading/conditions", params={"tf": "12345"}).status_code == 422


def test_structure_is_identical_for_every_tf_and_no_tf_is_marked():
    shapes = {}
    for tf in TFS:
        r = client.get("/api/pair-trading/conditions", params={"tf": tf})
        assert r.status_code == 200 and r.json()["tf"] == tf
        shapes[tf] = _shape(r.json())
    first = shapes["1h"]
    assert all(s == first for s in shapes.values())
    assert [b["interval"] for b in client.get("/api/pair-trading/conditions").json()["btc_vs_average"]] == [
        "1h", "4h", "1d"]
