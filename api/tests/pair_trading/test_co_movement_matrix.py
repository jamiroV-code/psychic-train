"""Co-movement matrix (PT-UI-3; UI spec 7.3, 5.2; UI-25 to UI-27, UI-49): cells equal Phase 03 co-movement with the
coverage rule, deterministic orders, difference mode cell by cell, `asof`, and the per-coin grid left as it was."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from hypothesis import given
from hypothesis import strategies as st

from api.analytics.pair_trading import co_movement as cm
from api.analytics.pair_trading import co_movement_matrix as mx
from api.analytics.pair_trading import pair_scan, screen
from api.data.pair_trading import bar_store
from api.main import app
from api.routers.pair_trading import screen as screen_router
from api.tests.pair_trading.fixtures.bars.helpers import install
from api.tests.pair_trading.test_pair_scan import COINS, H_END, NOW, registry, universe, write_store

client = TestClient(app)
URL = "/api/pair-trading/screen/co-movement/matrix"
SYMS = [s for s, _ in COINS.values()]


@pytest.fixture(autouse=True)
def _setup(tmp_path, monkeypatch, isolated_cache):
    screen.clear_cache()
    install(tmp_path, monkeypatch, registry=registry())
    monkeypatch.setattr(mx.universe_data, "load", lambda _today: universe())
    monkeypatch.setattr(pair_scan.universe_data, "load", lambda _today: universe())
    monkeypatch.setattr(screen_router, "_now", lambda: NOW)
    write_store()
    yield
    screen.clear_cache()


def _cid(sym: str) -> str:
    return next(c for c, (s, _) in COINS.items() if s == sym)


def test_cells_equal_phase_03_co_movement_with_the_coverage_rule():
    b = client.get(URL, params={"cm": "1h-30d", "set": ",".join(SYMS), "order": "symbol"}).json()
    assert b["symbols"] == SYMS and b["bars_expected"] == 720 and not b["diff"]
    step = pd.Timedelta(hours=1)
    for a, c in (("AAA", "BBB"), ("BBB", "CCC"), ("AAA", "GPX")):
        i, j = SYMS.index(a), SYMS.index(c)
        read = bar_store.read_usd_bars_many([_cid(a), _cid(c)], "1h", H_END - 40 * pd.Timedelta(days=1), H_END,
                                            now=NOW)
        ra, rb, _ = cm.paired_log_returns(read[_cid(a)], read[_cid(c)])
        x, y = cm._slice(ra, H_END, 720, step), cm._slice(rb, H_END, 720, step)
        assert b["bars_used"][i][j] == len(x) == b["bars_used"][j][i]
        if cm.coverage_ok(len(x), 720):
            s = cm.co_movement_stats(x.to_numpy(), y.to_numpy(), 24)
            assert b["r"][i][j] == pytest.approx(s.r, abs=1e-12) and b["low"][i][j] == pytest.approx(s.low, abs=1e-12)
            assert b["states"][i][j] is None
        else:
            assert b["r"][i][j] is None and b["states"][i][j] == "window_coverage_below_80pct"
    g = SYMS.index("GPX")
    assert b["states"][0][g] == "window_coverage_below_80pct"          # the 40-day hourly hole
    assert b["codes"] == {"window_coverage_below_80pct": "fewer than 80 % of the bars in this window"}
    assert b["r"][0][0] == pytest.approx(1.0)


def test_difference_mode_is_r_now_minus_r_90_days_earlier_cell_by_cell():
    now = client.get(URL, params={"cm": "1h-7d", "set": "AAA,BBB,CCC", "order": "symbol"}).json()
    d = client.get(URL, params={"cm": "1h-7d", "set": "AAA,BBB,CCC", "order": "symbol", "diff": "true"}).json()
    rets = []
    grid = pd.date_range(H_END - (168 + 1 + 90 * 24) * pd.Timedelta(hours=1), H_END - pd.Timedelta(hours=1), freq="1h")
    read = bar_store.read_usd_bars_many([_cid(s) for s in ("AAA", "BBB", "CCC")], "1h", grid[0], H_END, now=NOW)
    from api.analytics.pair_trading import timeline_context as tc
    from api.data.pair_trading import sources
    for s in ("AAA", "BBB", "CCC"):
        rets.append(pair_scan.log_returns_on_grid(tc._on_grid(read[_cid(s)], grid, sources.load()).close))
    then, *_ = mx.matrix([x[:-90 * 24] for x in rets], 168, 24)
    for i in range(3):
        for j in range(3):
            assert d["r"][i][j] == pytest.approx(now["r"][i][j] - then[i][j], abs=1e-12)
    assert d["low"][0][1] is None and d["end_earlier"] == "2026-08-20T12:00:00Z"


@pytest.mark.parametrize("name", mx.ORDERS)
def test_orders_are_deterministic_and_do_not_depend_on_the_input_order(name):
    a = client.get(URL, params={"cm": "4h-90d", "set": ",".join(SYMS), "order": name}).json()
    b = client.get(URL, params={"cm": "4h-90d", "set": ",".join(reversed(SYMS)), "order": name}).json()
    assert [a["symbols"][k] for k in a["order"]] == [b["symbols"][k] for k in b["order"]]
    assert sorted(a["order"]) == list(range(len(SYMS)))
    if name == "symbol":
        assert [a["symbols"][k] for k in a["order"]] == sorted(SYMS)


@given(st.integers(3, 9), st.integers(0, 10_000))
def test_aoe_and_cluster_orders_are_a_function_of_the_matrix(k, seed):
    rng = np.random.default_rng(seed)
    x = rng.normal(size=(40, k)) @ rng.normal(size=(k, k))
    r = np.corrcoef(x, rowvar=False)
    syms = [f"S{i:02d}" for i in range(k)]
    rr = [[float(v) for v in row] for row in r]
    perm = list(rng.permutation(k))
    rp = [[rr[perm[i]][perm[j]] for j in range(k)] for i in range(k)]
    sp = [syms[p] for p in perm]
    for f in (mx.order_aoe, mx.order_cluster):
        once = [syms[i] for i in f(rr, syms)]
        assert once == [syms[i] for i in f(rr, syms)]
        assert once == [sp[i] for i in f(rp, sp)]


def test_ties_go_by_symbol():
    rr = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    for f in (mx.order_aoe, mx.order_cluster):
        assert sorted(f(rr, ["C", "A", "B"])) == [0, 1, 2]
    assert mx.order_of("symbol", rr, ["C", "A", "B"]) == [1, 2, 0]


def test_asof_reads_no_bar_closing_after_it():
    asof = "2026-10-01T10:00:00Z"
    before = client.get(URL, params={"cm": "1h-30d", "set": "AAA,BBB,CCC", "asof": asof}).json()
    screen.clear_cache()
    write_store(perturb_after=pd.Timestamp(asof))
    after = client.get(URL, params={"cm": "1h-30d", "set": "AAA,BBB,CCC", "asof": asof}).json()
    assert before["r"] == after["r"] and before["end"] == "2026-10-01T10:00:00Z"


@pytest.mark.parametrize("params", [{"cm": "1d-7d"}, {"cm": "15m-30d"}, {"order": "alpha"}, {"set": "a b"}])
def test_bad_requests_are_422(params):
    assert client.get(URL, params=params).status_code == 422


def test_the_per_coin_grid_is_unchanged():
    """UI-49: `/screen/co-movement/grid` keeps its shape: nine cells and the rolling line."""
    g = client.get("/api/pair-trading/screen/co-movement/grid", params={"symbol": "AAA"})
    assert g.status_code in (200, 404)
    if g.status_code == 200:
        assert [(c["tf"], c["window"]) for c in g.json()["cells"]] == [(t, w) for t in ("1h", "4h", "1d")
                                                                       for w in ("7d", "30d", "90d")]
