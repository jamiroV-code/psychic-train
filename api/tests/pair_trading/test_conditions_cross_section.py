"""`/conditions` `cross_section` (PT-UI-2b1 step 3; D-P2b-4, P2b1-3).

The arrays are the exact per-coin inputs of the served numbers: every universe coin with a coin id (the BTC coin
included, as today's medians include it), in universe order, `null` where that coin's measure is not `ok`. Their
distributions' medians equal the served medians, and the dispersion recomputed from `return_pct` equals the served one.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.analytics.pair_trading import conditions as cd
from api.data.pair_trading import universe as universe_data
from api.main import app
from api.routers.pair_trading import conditions as conditions_router
from api.tests.pair_trading import test_conditions_states as fx

client = TestClient(app)
KEYS = ("return_pct", "relative_volume", "volatility")


@pytest.fixture
def body(tmp_path, monkeypatch):
    fx.install(tmp_path, monkeypatch, registry=fx._reg())
    fx._write()
    monkeypatch.setattr(conditions_router, "_now", lambda: fx.NOW)
    monkeypatch.setattr(universe_data, "load", lambda today: fx._universe())
    return client.get("/api/pair-trading/conditions").json()


def test_coin_set_is_every_universe_coin_with_an_id_in_universe_order(body):
    cs = body["cross_section"]
    assert cs["coin_ids"] == [c.coin_id for c in fx._universe().coins if c.coin_id]
    assert "bitcoin" in cs["coin_ids"]
    for k in KEYS:
        assert len(cs[k]) == len(cs["coin_ids"])
    assert cs["window"] == body["return_dispersion"]["window"]


def test_null_where_the_measure_is_not_ok_and_counts_agree(body):
    cs = body["cross_section"]
    at = dict(zip(cs["coin_ids"], range(len(cs["coin_ids"]))))
    for cid in ("unverified", "nomarket"):                           # no usable market: left out of every window
        assert all(cs[k][at[cid]] is None for k in KEYS)
    for cid in ("a1", "a2", "a3", "bitcoin"):
        assert isinstance(cs["return_pct"][at[cid]], float)
    assert sum(v is not None for v in cs["return_pct"]) == body["return_dispersion"]["coins"]["used"]
    assert sum(v is not None for v in cs["relative_volume"]) == body["relative_volume"]["coins"]["used"]


def test_medians_equal_the_served_medians_and_dispersion_recomputes(body):
    cs = body["cross_section"]
    d = cs["distribution"]
    assert set(d) == set(KEYS)
    assert d["volatility"]["median"] == body["volatility"]["universe_median"]["value"]
    assert d["relative_volume"]["median"] == body["relative_volume"]["universe_median"]["value"]
    rets = [v for v in cs["return_pct"] if v is not None]
    assert float(np.std(np.asarray(rets, dtype="float64"), ddof=0)) == body["return_dispersion"]["value"]["value"]
    for k in KEYS:
        s = pd.Series([v for v in cs[k] if v is not None], dtype="float64")
        q = s.quantile([0.25, 0.5, 0.75])
        assert d[k] == dict(min=float(s.min()), q25=float(q.iloc[0]), median=float(q.iloc[1]),
                            q75=float(q.iloc[2]), max=float(s.max()), n=int(s.count())), k


def test_btc_figures_stay_separate(body):
    assert {b["interval"] for b in body["btc_vs_average"]} and body["volatility"]["btc"]["state"] == "ok"
    assert "btc" not in body["cross_section"]


def test_no_coin_with_a_measure_gives_null_points_never_zero(tmp_path, monkeypatch):
    fx.install(tmp_path, monkeypatch, registry=fx._reg())
    r = cd.build_conditions("1h", fx.NOW, universe=fx._universe())        # no bars written
    cs = r.cross_section
    assert all(v is None for k in KEYS for v in getattr(cs, k))
    for k in KEYS:
        assert cs.distribution[k].model_dump() == dict(min=None, q25=None, median=None, q75=None, max=None, n=0)
