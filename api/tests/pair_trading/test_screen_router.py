"""`/api/pair-trading/screen` through the real app (Phase 03 Step C4)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from api.analytics.pair_trading import screen as screen_analytics
from api.data.pair_trading import sources
from api.main import app
from api.routers.pair_trading import screen as screen_router
from api.tests.pair_trading.fixtures.bars.helpers import install
from api.tests.pair_trading.test_screen_golden import NOW, registry, universe, write_fixture

client = TestClient(app)
URL = "/api/pair-trading/screen"


@pytest.fixture(autouse=True)
def _clean(isolated_cache, monkeypatch):
    screen_analytics.clear_cache()
    monkeypatch.setattr(screen_router, "_now", lambda: NOW)
    yield
    screen_analytics.clear_cache()


@pytest.fixture
def golden(tmp_path, monkeypatch):
    install(tmp_path, monkeypatch, registry=registry())
    write_fixture()
    monkeypatch.setattr(screen_analytics.universe_data, "load", lambda _today: universe())


def test_shape_and_defaults(golden):
    r = client.get(URL)
    assert r.status_code == 200
    b = r.json()
    assert b["anchor_resolved"] == {"instant": "2026-11-01T00:00:00Z", "kind": "month", "requested": "month",
                                    "rounded": False, "tf": "1h"}
    assert b["mode"] == "usd" and b["tf"] == "1h" and b["generated_at"].endswith("Z") and b["sources"]
    assert len(b["times"]) == 17 * 24 + 12 + 1 and b["times"][0] == "2026-11-01T00:00:00Z"
    assert [x["symbol"] for x in b["lines"]] == ["BTC", "AAA", "BBB", "CCC"]
    assert set(b) >= {"list", "own_start_list", "coverage", "unavailable_by_state", "universe_as_of"}
    line = b["lines"][2]
    assert set(line) == {"coin_id", "symbol", "values", "state", "reason", "quote", "source_id", "market",
                         "fx_source_id", "own_start", "first_bar", "unavailable_since", "observed_at",
                         "is_btc_reference"}
    assert b["lines"][0]["is_btc_reference"] and not line["is_btc_reference"]
    c = b["coverage"]
    assert c["shown"] + c["hidden"] + c["unavailable"] == c["total"] == 4


@pytest.mark.parametrize("params,needle", [
    ({"anchor": "yesterday"}, "is not day, week, month"),
    ({"tf": "2h"}, "Interval"),
    ({"mode": "eur"}, "Mode"),
    ({"anchor": "2026-12-01T00:00Z"}, "in the future"),
    ({"anchor": "bars:2001"}, "At most 2,000 bars"),
    ({"anchor": "month", "tf": "1m"}, "At most 2,000 bars"),
    ({"anchor": "day", "tf": "1d"}, "no completed 1d bar since the anchor yet"),
    ({"anchor": "2026-10-17T00:00Z", "tf": "1m"}, "1m bars are kept 31 days"),       # retention before span
])
def test_422_order_and_zero_span(golden, params, needle):
    r = client.get(URL, params=params)
    assert r.status_code == 422 and needle in r.json()["detail"]


def test_bad_value_comes_before_the_span_refusal(seeded):
    """L2 (review): bars:N above MAX_POINTS is a span refusal, checked after the narrative id."""
    r = client.get(URL, params={"anchor": "bars:3000", "narr": "nope"})
    assert r.status_code == 422 and "Unknown narrative id: nope" in r.json()["detail"]


def test_bad_value_comes_before_retention(seeded):
    r = client.get(URL, params={"anchor": "2026-10-01T00:00Z", "tf": "1m", "narr": "nope"})
    assert r.status_code == 422 and "Unknown narrative id: nope" in r.json()["detail"]


def test_narrative_filter_changes_hidden_and_the_drawn_set(seeded):
    all_ = client.get(URL, params={"anchor": "week"}).json()
    meme = client.get(URL, params={"anchor": "week", "narr": "memecoins"}).json()
    un = client.get(URL, params={"anchor": "week", "narr": "unassigned"}).json()
    for b in (all_, meme, un):
        c = b["coverage"]
        assert c["shown"] + c["hidden"] + c["unavailable"] == c["total"] == all_["coverage"]["total"]
    assert all_["coverage"]["hidden"] == 0 and meme["coverage"]["hidden"] > 0
    assert len(meme["lines"]) == meme["coverage"]["total"] - meme["coverage"]["hidden"]
    # A-VEN-1: the zero-volume IDLX stays in (tagged not_listed) and has no narrative either.
    assert sorted(x["symbol"] for x in un["lines"]) == ["IDLX", "QZX"]
    assert sum(un["unavailable_by_state"].values()) == un["coverage"]["unavailable"]


def test_no_price_or_dollar_field_in_the_schema():
    comps = app.openapi()["components"]["schemas"]
    names = {"ScreenResponse", "ScreenLine", "ScreenListRow", "OwnStartRow", "OwnStart", "AnchorOut"}
    for n in names:
        for field in comps[n]["properties"]:
            assert not any(w in field.lower() for w in ("price", "open", "close", "usd", "dollar", "amount")), field


def test_failed_source_marks_only_its_coins(golden):
    sources.record_status("binance-spot", ok=True, at="2026-11-18T12:00:00Z")
    sources.record_status("bybit-spot", ok=True, at="2026-11-18T12:00:00Z")
    sources.record_status("binance-spot", ok=False, at="2026-11-18T12:20:00Z", reason="HTTP 500")
    b = client.get(URL, params={"anchor": "day"}).json()
    lines = {x["symbol"]: x for x in b["lines"]}
    for s in ("BTC", "AAA", "BBB"):
        assert lines[s]["state"] == "source-unavailable" and lines[s]["unavailable_since"] == "2026-11-18T12:20:00Z"
        assert lines[s]["values"][-1] is not None
    assert lines["CCC"]["state"] == "ok"


def test_section_paths_are_the_earlier_ones_plus_screen():
    from api.tests.pair_trading.test_universe_router import PHASE_01_PATHS
    assert "/api/pair-trading/screen" in PHASE_01_PATHS
    paths = {p for p in app.openapi()["paths"] if p.startswith("/api/pair-trading")}
    assert paths == PHASE_01_PATHS
