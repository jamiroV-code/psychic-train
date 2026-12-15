"""`distribution` blocks on `/screen` and `/screen/co-movement` (PT-UI-2b1 step 2; UI-12, P2b1-2; D-P2b-2, D-P2b-3).

Each block equals a pandas reference over exactly the D-P2b-2 rows of the served response: `ok` values only, never the
BTC reference row, on `/screen` never an own-start row, in `corr_with_leg` never the `with` coin's own row; a
`narr`-filtered response describes the filtered set.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.analytics.pair_trading import co_movement as cm
from api.analytics.pair_trading import screen as screen_analytics
from api.main import app
from api.models.pair_trading.common import Sourced
from api.routers.pair_trading import screen as screen_router
from api.tests.pair_trading import test_co_movement_coverage as cmc
from api.tests.pair_trading import test_screen_golden as sg
from api.tests.pair_trading.fixtures.bars.helpers import install

client = TestClient(app)
POINTS = ("min", "q25", "median", "q75", "max")


def reference(values) -> dict:
    s = pd.Series(list(values), dtype="float64").dropna()
    if s.empty:
        return dict(min=None, q25=None, median=None, q75=None, max=None, n=0)
    q = s.quantile([0.25, 0.5, 0.75], interpolation="linear")
    return dict(min=float(s.min()), q25=float(q.iloc[0]), median=float(q.iloc[1]), q75=float(q.iloc[2]),
                max=float(s.max()), n=int(s.count()))


def last_value(line: dict):
    return [v for v in line["values"] if v is not None][-1]


def screen_reference(body: dict) -> dict:
    return reference(last_value(x) for x in body["lines"]
                     if x["state"] == "ok" and not x["is_btc_reference"] and x["own_start"] is None)


@pytest.fixture(autouse=True)
def _clean(isolated_cache, monkeypatch):
    screen_analytics.clear_cache()
    yield
    screen_analytics.clear_cache()


@pytest.fixture
def screen_store(tmp_path, monkeypatch):
    monkeypatch.setattr(screen_router, "_now", lambda: sg.NOW)
    install(tmp_path, monkeypatch, registry=sg.registry())
    sg.write_fixture()
    pu = sg.universe()
    pu.memberships = SimpleNamespace(visible={"alts": {"AAA", "BBB"}}, unassigned={"CCC"}, as_of="2026-11-16")
    monkeypatch.setattr(screen_analytics.universe_data, "load", lambda _today: pu)


@pytest.fixture
def cm_store(tmp_path, monkeypatch):
    monkeypatch.setattr(screen_router, "_now", lambda: cmc.NOW)
    install(tmp_path, monkeypatch, registry=cmc.registry())
    cmc.write_store()
    monkeypatch.setattr(cm.universe_data, "load", lambda _today: cmc.universe())


@pytest.mark.parametrize("params", [{"anchor": "day"}, {"anchor": "day", "mode": "btc"}, {"anchor": "month"}])
def test_screen_change_equals_pandas_over_the_ok_rows(screen_store, params):
    b = client.get("/api/pair-trading/screen", params=params).json()
    assert set(b["distribution"]) == {"change"}
    assert b["distribution"]["change"] == screen_reference(b)
    btc = [x for x in b["lines"] if x["is_btc_reference"]]
    assert btc and btc[0]["state"] == "ok"                         # the BTC row is there and left out
    assert b["distribution"]["change"]["n"] == sum(
        1 for x in b["lines"] if x["state"] == "ok" and not x["is_btc_reference"] and x["own_start"] is None)


def test_screen_narr_filtered_response_describes_the_filtered_set(screen_store):
    full = client.get("/api/pair-trading/screen", params={"anchor": "day"}).json()
    alts = client.get("/api/pair-trading/screen", params={"anchor": "day", "narr": "alts"}).json()
    assert {x["symbol"] for x in alts["lines"]} == {"AAA", "BBB"}
    assert alts["distribution"]["change"] == screen_reference(alts)
    assert alts["distribution"]["change"]["n"] < full["distribution"]["change"]["n"]


def test_screen_own_start_rows_are_left_out(tmp_path, monkeypatch):
    from api.tests.pair_trading import test_screen_states as ss
    ss._setup(tmp_path, monkeypatch)
    b = screen_analytics.build_screen("week", "1h", "usd", [], sg.NOW, universe=ss._u()).model_dump(by_alias=True)
    late = [x for x in b["lines"] if x["own_start"] is not None and x["state"] == "ok"]
    assert len(late) >= 4                                           # ddd, eee, fff, iii: ok lines from their own start
    d = b["distribution"]["change"]
    assert d == screen_reference(b)
    assert d["n"] == len([r for r in b["list"] if r["change"]["state"] == "ok"]) - 1   # list holds BTC, not late


CM_KEYS = {"corr_btc", "corr_btc_7d", "corr_btc_90d", "corr_btc_change_vs_90d", "beta_btc", "residual_vol_per_day",
           "ratio_vol_per_day"}


def cm_reference(body: dict, key: str, skip: str | None = None) -> dict:
    out = []
    for x in body["rows"]:
        v = x[key]
        if x["is_btc_reference"] or v is None or v["state"] != "ok" or x["symbol"] == skip:
            continue
        out.append(v["value"]["r"] if isinstance(v["value"], dict) else v["value"])
    return reference(out)


def test_co_movement_blocks_equal_pandas_and_leave_out_btc(cm_store):
    b = client.get("/api/pair-trading/screen/co-movement").json()
    assert set(b["distribution"]) == CM_KEYS                        # no `corr_with_leg` without a leg
    for k in CM_KEYS:
        assert b["distribution"][k] == cm_reference(b, k), k
    btc = next(x for x in b["rows"] if x["is_btc_reference"])
    assert btc["corr_btc"]["value"]["r"] == pytest.approx(1.0)
    assert b["distribution"]["corr_btc"]["n"] == sum(
        1 for x in b["rows"] if x["corr_btc"]["state"] == "ok" and not x["is_btc_reference"])


def test_corr_with_leg_leaves_out_the_leg_s_own_row(cm_store):
    b = client.get("/api/pair-trading/screen/co-movement", params={"with": "FUL"}).json()
    assert set(b["distribution"]) == CM_KEYS | {"corr_with_leg"}
    own = next(x for x in b["rows"] if x["symbol"] == "FUL")["corr_with_leg"]
    assert own["state"] == "ok" and own["value"]["r"] == pytest.approx(1.0)
    d = b["distribution"]["corr_with_leg"]
    assert d == cm_reference(b, "corr_with_leg", skip="FUL")
    with_ok = [x for x in b["rows"] if x["corr_with_leg"]["state"] == "ok" and not x["is_btc_reference"]]
    assert d["n"] == len(with_ok) - 1 >= 1                          # every ok row but FUL's own


def test_negative_zero_is_served_as_zero(cm_store):
    rows = cm.build_co_movement("1h", "30d", [], None, cmc.NOW).rows
    ok = [r for r in rows if r.beta_btc.state == "ok" and not r.is_btc_reference]
    assert ok
    neg = [r.model_copy(update={"beta_btc": Sourced[float](value=-0.0, state="ok", prov=r.beta_btc.prov)})
           for r in ok]
    d = cm._distributions(neg, None)["beta_btc"]
    assert d.n == len(neg)
    for k in POINTS:
        assert getattr(d, k) == 0.0 and math.copysign(1, getattr(d, k)) == 1


def test_distribution_keys_pass_the_co_movement_word_lists(cm_store):
    from api.tests.pair_trading import no_verdict as nv
    b = client.get("/api/pair-trading/screen/co-movement", params={"with": "FUL"}).json()
    for k in [*b["distribution"], "change", *next(iter(b["distribution"].values()))]:
        assert not nv.hits(k, nv.FIELD_WORDS + nv.COMOVE_WORDS), k
