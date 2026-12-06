"""`/pair`, `/pair/activity`, `/pair/context` through the real app (Phase 04 Step D4; P04-4, P04-11)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from api.analytics.pair_trading import pair as pair_analytics
from api.analytics.pair_trading import screen
from api.data.pair_trading import coingecko_store, sources
from api.main import app
from api.routers.pair_trading import pair as pair_router
from api.tests.pair_trading.cg_fakes import FakeCodec
from api.tests.pair_trading.fixtures.bars.helpers import install
from api.tests.pair_trading.test_pair_golden import NOW, path, registry, universe, write, write_fx

client = TestClient(app)
URL = "/api/pair-trading/pair"
PATHS = {URL, f"{URL}/activity", f"{URL}/context"}
Q = {"long": "LGT", "short": "SHC", "anchor": "2026-11-19T00:00Z"}


@pytest.fixture(autouse=True)
def _store(tmp_path, monkeypatch, isolated_cache):
    screen.clear_cache()
    monkeypatch.setattr(pair_router, "_now", lambda: NOW)
    monkeypatch.setattr(pair_analytics.universe_data, "load", lambda _today: universe())
    monkeypatch.setattr(coingecko_store, "DEFAULT_CODEC", FakeCodec())
    install(tmp_path, monkeypatch, registry=registry())
    write("long-usdt", path(100, 120))
    write("short-usdc", path(50, 45))
    write_fx("usdt-usd", {11: (1.0, 0.999)})
    write_fx("usdc-usd", {11: (1.0, 1.001)})
    yield
    screen.clear_cache()


def test_pair_shape_three_figures_and_label_key():
    r = client.get(URL, params={**Q, "wl": "0.5", "n": "1000"})
    assert r.status_code == 200
    b = r.json()
    figs = ("ratio_change", "fixed_amount_result_usd", "fixed_amount_result_fraction", "long_change", "short_change")
    assert all(b[f]["state"] == "ok" for f in figs)
    assert len({b["ratio_change"]["value"], b["fixed_amount_result_fraction"]["value"], b["long_change"]["value"]}) == 3
    assert b["fixed_amount_result_usd"]["value"] == pytest.approx(148.95)
    assert b["fixed_amount_label_key"] == "before-costs"
    assert b["ratio_change"]["prov"]["unit"] != b["fixed_amount_result_fraction"]["prov"]["unit"]
    assert len(b["ratio"]["times"]) == 13 and len(b["inset"]["times"]) == 192 and b["inset"]["tf"] == "15m"
    assert b["anchor_resolved"]["instant"] == "2026-11-19T00:00:00Z" and b["wl"] == 0.5 and b["n"] == 1000
    text = r.text.lower()
    assert "profit" not in text and "loss" not in text


def test_defaults_are_split_half_and_amount_1000():
    b = client.get(URL, params=Q).json()
    assert b["wl"] == 0.5 and b["n"] == 1000 and b["tf"] == "1h"


@pytest.mark.parametrize("params,code", [
    ({"long": "LGT", "short": "LGT"}, 422), ({"long": "lgt", "short": "SHC"}, 422), ({"short": "SHC"}, 422),
    ({"long": "LGT", "short": "NOPE"}, 404), ({**Q, "wl": "0"}, 422), ({**Q, "wl": "1"}, 422),
    ({**Q, "wl": "nan"}, 422), ({**Q, "wl": "inf"}, 422), ({**Q, "n": "0"}, 422), ({**Q, "n": "-3"}, 422),
    ({**Q, "n": "inf"}, 422), ({**Q, "n": "nan"}, 422), ({**Q, "tf": "2h"}, 422),
    ({**Q, "anchor": "2020-01-01T00:00Z", "tf": "1m"}, 422), ({**Q, "anchor": "bars:5000"}, 422),
    ({**Q, "anchor": "bars:0"}, 422), ({**Q, "anchor": "2026-11-19T12:30Z"}, 422)])
def test_pair_validation(params, code):
    assert client.get(URL, params=params).status_code == code


@pytest.mark.parametrize("params,code", [
    ({"long": "LGT", "short": "SHC"}, 200), ({"long": "LGT", "short": "SHC", "tf": "1d", "window": "7d"}, 422),
    ({"long": "LGT", "short": "SHC", "tf": "2h"}, 422), ({"long": "LGT", "short": "SHC", "window": "60d"}, 422),
    ({"long": "LGT", "short": "SHC", "wl": "1.5"}, 422), ({"long": "LGT", "short": "LGT"}, 422),
    ({"long": "LGT", "short": "NOPE"}, 404)])
def test_context_validation(params, code):
    assert client.get(f"{URL}/context", params=params).status_code == code


@pytest.mark.parametrize("params,code", [({"long": "LGT", "short": "SHC"}, 200), ({"long": "LGT", "short": "LGT"}, 422),
                                         ({"long": "LGT", "short": "NOPE"}, 404), ({"long": "LGT"}, 422)])
def test_activity_validation(params, code):
    assert client.get(f"{URL}/activity", params=params).status_code == code


def test_a_failed_bar_source_marks_the_figures_with_the_leg_named():
    sources.record_status("bybit-spot", ok=True, at="2026-11-19T12:00:00Z")
    sources.record_status("bybit-spot", ok=False, at="2026-11-19T12:10:00Z", reason="HTTP 500")
    b = client.get(URL, params=Q).json()
    assert b["ratio_change"]["state"] == "source-unavailable" and "short leg SHC" in b["ratio_change"]["reason"]
    assert b["ratio_change"]["unavailable_since"] == "2026-11-19T12:10:00Z" and b["ratio_change"]["value"] is not None
    assert b["long_change"]["state"] == "ok"
    assert b["legs"]["short"]["state"] == "source-unavailable"


def test_one_failed_coingecko_source_marks_only_its_rows():
    from api.tests.pair_trading import test_activity as ta
    ta.approve_cg()
    sources.record_status(ta.TICKERS, ok=False, at="2026-11-19T12:05:00Z", reason="Demo key rejected")
    b = client.get(f"{URL}/activity", params={"long": "LGT", "short": "SHC"}).json()
    rows = b["legs"]["long"]["rows"]
    assert rows[0]["row_kind"] == "venue-bars" and rows[0]["volume"]["state"] in ("ok", "unavailable-input")
    assert rows[1]["row_kind"] == "coingecko-ticker" and rows[1]["spread"]["state"] == "source-unavailable"
    assert rows[1]["spread"]["reason"] == "Demo key rejected"


def test_paths_are_the_earlier_ones_plus_these_three():
    from api.tests.pair_trading.test_universe_router import PHASE_01_PATHS
    assert PATHS <= PHASE_01_PATHS
    assert {p for p in app.openapi()["paths"] if p.startswith("/api/pair-trading")} == PHASE_01_PATHS
