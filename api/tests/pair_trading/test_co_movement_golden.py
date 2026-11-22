"""Co-movement golden values (Phase 03 Step CM3; REF 17.1). Expected values are the hand fractions in the comments
(deviation sums of the six-return fixture), never the output of the code under test."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from api.analytics.pair_trading import co_movement as cm
from api.data.pair_trading.bar_store import UsdBarSeries


@pytest.fixture(autouse=True)
def _isolated(isolated_cache):
    yield


R_B = [0.010, -0.020, 0.030, 0.000, -0.010, 0.020]
R_C = [0.025, -0.035, 0.050, 0.010, -0.030, 0.040]
R_S = [0.005, -0.010, 0.020, -0.005, 0.000, 0.010]
S24 = math.sqrt(24)
# Hand sums: S_bb = 7/4000; C: S_xb = 13/4000, S_xx = 127/20000; S: S_xb = 19/20000, S_xx = 7/12000.
S_BB = 7 / 4000
CASES = {
    "C": dict(s_xb=13 / 4000, s_xx=127 / 20000, r=0.974939, low=0.782538, high=0.997364, beta=13 / 7,
              resid=0.038840, ratio=0.087636),
    "S": dict(s_xb=19 / 20000, s_xx=7 / 12000, r=0.940256, low=0.543175, high=0.993615, beta=19 / 35,
              resid=0.018016, ratio=0.045607),
}


def _series(returns, start="2026-11-18T00:00") -> UsdBarSeries:
    """Closes built from the log returns (first close 100): ln(c_t / c_{t-1}) is exactly the fixture return."""
    closes = 100 * np.exp(np.concatenate([[0.0], np.cumsum(returns)]))
    ts = pd.date_range(pd.Timestamp(start, tz="UTC"), periods=len(closes), freq="1h")
    f = pd.DataFrame({"ts_open": ts, "open": closes, "close": closes, "open_usd": closes, "close_usd": closes})
    return UsdBarSeries(frame=f, state="ok", interval="1h", first_bar=ts[0])


@pytest.mark.parametrize("name,rx", [("C", R_C), ("S", R_S)])
def test_co_movement_golden_six_returns(name, rx):
    e = CASES[name]
    a, b, n = cm.paired_log_returns(_series(rx), _series(R_B))
    assert n == 6
    st = cm.co_movement_stats(a.to_numpy(), b.to_numpy(), 24)
    r = e["s_xb"] / math.sqrt(e["s_xx"] * S_BB)                                   # S_xb / sqrt(S_xx S_bb)
    assert st.r == pytest.approx(r, abs=1e-9) and round(st.r, 6) == e["r"]
    half = 1.96 / math.sqrt(3)                                                    # n = 6: 1.96 / sqrt(n - 3)
    assert round(st.low, 6) == e["low"] and round(st.high, 6) == e["high"]
    assert st.low == pytest.approx(math.tanh(math.atanh(r) - half), abs=1e-12)
    assert st.beta == pytest.approx(e["beta"], abs=1e-12)                          # S_xb / S_bb
    resid = math.sqrt(e["s_xx"] * (1 - r * r) / 5) * S24                          # sqrt(SSR / (n-1)) * sqrt(24)
    assert st.residual_vol_per_day == pytest.approx(resid, abs=1e-12) and round(st.residual_vol_per_day, 6) == e["resid"]
    assert round(st.ratio_vol_per_day, 6) == e["ratio"]                           # std(r_x - r_b) * sqrt(24)
    assert st.btc_vol_per_day == pytest.approx(math.sqrt(S_BB / 5) * S24, abs=1e-12)   # 0.091652
    assert round(st.btc_vol_per_day, 6) == 0.091652
    assert st.residual_vol_per_day == pytest.approx(np.std(rx, ddof=1) * math.sqrt(1 - r * r) * S24, abs=1e-12)


def test_perfect_and_opposite_co_movement_and_zero_variance():
    up = cm.co_movement_stats(np.array(R_B) * 2, np.array(R_B), 24)
    assert up.r == 1.0 and (up.low, up.high) == (1.0, 1.0)
    down = cm.co_movement_stats(-np.array(R_B), np.array(R_B), 24)
    assert down.r == -1.0 and (down.low, down.high) == (-1.0, -1.0)
    flat = cm.co_movement_stats(np.zeros(6), np.array(R_B), 24)
    assert flat.state == "unavailable-input" and flat.r is None


def test_coverage_ok_is_integer_80_percent():
    assert cm.coverage_ok(576, 720) and not cm.coverage_ok(575, 720)
    assert cm.coverage_ok(135, 168) and not cm.coverage_ok(134, 168)
    assert cm.coverage_ok(1728, 2160) and not cm.coverage_ok(1727, 2160)
