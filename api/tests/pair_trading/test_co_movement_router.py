"""`/screen/co-movement` and `/screen/co-movement/grid` through the real app (Phase 03 Step CM6)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from api.analytics.pair_trading import co_movement as cm
from api.analytics.pair_trading import screen
from api.data.pair_trading import sources
from api.main import app
from api.routers.pair_trading import screen as screen_router
from api.tests.pair_trading.fixtures.bars.helpers import install
from api.tests.pair_trading.test_co_movement_coverage import NOW, registry, universe, write_store

client = TestClient(app)
URL = "/api/pair-trading/screen/co-movement"


@pytest.fixture(autouse=True)
def _clean(isolated_cache, monkeypatch):
    screen.clear_cache()
    monkeypatch.setattr(screen_router, "_now", lambda: NOW)
    yield
    screen.clear_cache()


@pytest.fixture
def store(tmp_path, monkeypatch):
    install(tmp_path, monkeypatch, registry=registry())
    write_store()
    monkeypatch.setattr(cm.universe_data, "load", lambda _today: universe())


def test_shape_btc_row_and_reference(store):
    r = client.get(URL)
    assert r.status_code == 200
    b = r.json()
    assert (b["tf"], b["window"], b["coverage_rule"]) == ("1h", "30d", "80% of expected returns")
    assert len(b["history_times"]) == 90 and b["history_times"][-1] == "2026-11-18T12:00:00Z"
    refs = [x for x in b["rows"] if x["is_btc_reference"]]
    assert [x["coin_id"] for x in refs] == ["bitcoin"]
    btc = refs[0]
    assert btc["corr_btc"]["value"]["r"] == pytest.approx(1.0) and btc["beta_btc"]["value"] == pytest.approx(1.0)
    assert btc["residual_vol_per_day"]["value"] == pytest.approx(0.0, abs=1e-12)
    assert btc["ratio_vol_per_day"]["value"] == pytest.approx(0.0, abs=1e-12)
    vol = b["reference"]["btc_vol_per_day"]
    assert set(vol) == {"7d", "90d"} and vol["7d"]["value"] > 0 and vol["90d"]["value"] > 0
    assert b["reference"]["span"]["value"]["bars_expected"] == 720
    row = next(x for x in b["rows"] if x["symbol"] == "UTX")
    assert (row["source_id"], row["market"], row["quote"], row["fx_source_id"]) == (
        "binance-spot", "UTXUSDT", "USDT", "bitstamp-spot")
    assert row["corr_with_leg"] is None
    c = b["coverage"]
    assert c["shown"] + c["hidden"] + c["unavailable"] == c["total"] == len(b["rows"])


@pytest.mark.parametrize("params,code", [({"tf": "15m"}, 422), ({"window": "60d"}, 422),
                                         ({"tf": "1d", "window": "7d"}, 422), ({"with": "bad sym"}, 422),
                                         ({"with": "NOPE"}, 404)])
def test_validation(store, params, code):
    assert client.get(URL, params=params).status_code == code


def test_grid_404_and_shape(store):
    assert client.get(f"{URL}/grid", params={"symbol": "NOPE"}).status_code == 404
    g = client.get(f"{URL}/grid", params={"symbol": "FUL"}).json()
    assert [(c["tf"], c["window"]) for c in g["cells"]] == [(t, w) for t in ("1h", "4h", "1d")
                                                            for w in ("7d", "30d", "90d")]
    one_d_7 = g["cells"][6]
    assert one_d_7["corr"]["state"] == "not-covered" and "daily returns over 7 days" in one_d_7["corr"]["reason"]
    assert g["cells"][1]["corr"]["state"] == "ok" and len(g["corr_btc_history"]) == 90
    assert g["corr_btc_change_vs_90d"]["state"] == "ok" and set(g["btc_vol_per_day"]) == {"7d", "90d"}


def test_with_leg_adds_corr_with_leg(store):
    b = client.get(URL, params={"with": "FUL"}).json()
    assert b["with_leg"] == "FUL"
    ful = next(x for x in b["rows"] if x["symbol"] == "FUL")
    assert ful["corr_with_leg"]["value"]["r"] == pytest.approx(1.0)
    assert next(x for x in b["rows"] if x["symbol"] == "UTX")["corr_with_leg"]["state"] == "ok"


def test_narrative_filter_changes_coverage(seeded):
    a = client.get(URL).json()["coverage"]
    m = client.get(URL, params={"narr": "memecoins"}).json()["coverage"]
    assert a["hidden"] == 0 and m["hidden"] > 0 and m["total"] == a["total"]
    assert client.get(URL, params={"narr": "nope"}).status_code == 422


def test_a_failed_source_marks_only_its_coins(store):
    sources.record_status("binance-spot", ok=True, at="2026-11-18T12:00:00Z")
    sources.record_status("bybit-spot", ok=True, at="2026-11-18T12:00:00Z")
    sources.record_status("bybit-spot", ok=False, at="2026-11-18T12:15:00Z", reason="HTTP 500")
    rows = {x["symbol"]: x for x in client.get(URL).json()["rows"]}
    assert rows["UCX"]["corr_btc"]["state"] == "source-unavailable"
    assert rows["UCX"]["corr_btc"]["unavailable_since"] == "2026-11-18T12:15:00Z"
    assert rows["UCX"]["corr_btc"]["value"] is not None
    assert rows["FUL"]["corr_btc"]["state"] == "ok"


def test_paths_are_the_earlier_ones_plus_these_two():
    from api.tests.pair_trading.test_universe_router import PHASE_01_PATHS
    assert {URL, f"{URL}/grid"} <= PHASE_01_PATHS
    assert {p for p in app.openapi()["paths"] if p.startswith("/api/pair-trading")} == PHASE_01_PATHS
