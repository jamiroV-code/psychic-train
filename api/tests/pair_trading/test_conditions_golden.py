"""Market-condition golden values (Phase 08 Step A2; AC-18, REF 8.6). Every expected value is worked by hand in its
comment from the fixture numbers, never taken from the code under test. Parameters are passed explicitly."""
from __future__ import annotations

import math

import pandas as pd
import pytest

from api.analytics.pair_trading import conditions as cd
from api.data.pair_trading import usd_conversion


@pytest.fixture(autouse=True)
def _isolated(isolated_cache):
    yield


T0 = pd.Timestamp("2026-12-01T00:00", tz="UTC")
H = pd.Timedelta(hours=1)


def _usdt_frame(closes, fx_closes, volumes=None):
    """USDT-quoted bars, one per hour, with the USDT/USD conversion bars of the same `ts_open`."""
    ts = pd.date_range(T0, periods=len(closes), freq="1h")
    native = pd.DataFrame({"ts_open": ts, "open": closes, "close": closes,
                           "volume_quote": volumes if volumes is not None else [1.0] * len(closes)})
    fx = pd.DataFrame({"ts_open": ts, "open": fx_closes, "close": fx_closes})
    return usd_conversion.convert(native, "USDT", fx)


def test_btc_against_its_average_length_5():
    # closes 100, 102, 104, 106, 108: average = 520 / 5 = 104; close 108; 108 / 104 - 1 = 0.038462 -> +3.846%
    r = cd.average_distance([100.0, 102.0, 104.0, 106.0, 108.0], 5)
    assert r.state == "ok" and r.length == 5 and r.bars == 5
    assert r.average == pytest.approx(104.0) and r.close == pytest.approx(108.0)
    assert round(r.distance_pct, 3) == 3.846


def test_btc_against_its_average_usdt_quoted_uses_the_moving_conversion():
    # native closes 100 each; USDT/USD closes 1.000, 0.999, 1.001, 1.000, 1.002
    # close_usd: 100.0, 99.9, 100.1, 100.0, 100.2; sum 500.2; average 100.04; close 100.20
    # 100.20 / 100.04 - 1 = 0.0015994 -> +0.160%; the unconverted result is 100 / 100 - 1 = 0.000%
    f = _usdt_frame([100.0] * 5, [1.000, 0.999, 1.001, 1.000, 1.002])
    r = cd.average_distance(f["close_usd"].tolist(), 5)
    assert r.average == pytest.approx(100.04) and r.close == pytest.approx(100.20)
    assert round(r.distance_pct, 3) == 0.160
    unconverted = cd.average_distance(f["close"].tolist(), 5)
    assert unconverted.distance_pct == pytest.approx(0.0) and r.distance_pct != pytest.approx(0.0, abs=1e-6)


def test_share_of_the_universe_above_its_own_average():
    # A: close 110 > average 100; B: 105 > 100; C: 90 < 100; D: a missing bar in its window -> left out
    # above 2, computable 3, left out 1; share 2 / 3 = 66.667%
    a = cd.average_distance([100.0, 100.0, 90.0, 110.0], 4)           # average 100, close 110
    b = cd.average_distance([95.0, 100.0, 100.0, 105.0], 4)           # average 100, close 105
    c = cd.average_distance([110.0, 100.0, 100.0, 90.0], 4)           # average 100, close 90
    d = cd.average_distance([100.0, None, 100.0, 100.0], 4)
    assert d.state == "unavailable-input"
    s = cd.share_above([a, b, c, d])
    assert (s.above, s.computable, s.left_out) == (2, 3, 1)
    assert round(s.share_pct, 3) == 66.667


def test_a_close_equal_to_its_average_is_not_above():
    # closes 100, 100, 100, 100: average 100, close 100 -> computable, not above; share 0 / 1 = 0%
    s = cd.share_above([cd.average_distance([100.0] * 4, 4)])
    assert (s.above, s.computable, s.left_out, s.share_pct) == (0, 1, 0, 0.0)


def test_one_bar_short_of_the_length_is_not_enough_history():
    # 4 of 5 closes stored, none missing: never a 4-bar average and never a gap state
    r = cd.average_distance([100.0, 101.0, 102.0, 103.0], 5)
    assert (r.state, r.average, r.distance_pct) == ("not-enough-history", None, None)


def test_return_dispersion_is_the_population_standard_deviation():
    # window returns +10%, 0%, -10%: mean 0; squares 100 + 0 + 100 = 200; 200 / 3 = 66.667; sqrt = 8.165 pp
    m = cd.dispersion([10.0, 0.0, -10.0])
    assert m.state == "ok" and m.count == 3 and round(m.value, 3) == 8.165


def test_window_return_from_open_at_start_to_close_at_end():
    # open_usd 50 at the first window bar, close_usd 55 at the last: 55 / 50 - 1 = +10%
    assert cd.window_return_pct(50.0, 55.0) == pytest.approx(10.0)


def test_co_movement_is_the_mean_pair_correlation():
    # A = (+1, -1, +1, -1)%, B = A, C = -A: corr(A,B) = +1, corr(A,C) = -1, corr(B,C) = -1
    # mean (1 - 1 - 1) / 3 = -0.3333; 3 coins, 3 pairs
    a = [1.0, -1.0, 1.0, -1.0]
    m = cd.mean_pair_correlation([a, list(a), [-x for x in a]])
    assert m.state == "ok" and (m.count, m.pairs) == (3, 3)
    assert round(m.value, 4) == -0.3333


def test_relative_volume_lookback_4_and_median():
    # A: 300 / mean(100, 100, 100, 100) = 3.00; B: 50 / 100 = 0.50; C: 100 / 100 = 1.00; median 1.00, 3 coins
    a = cd.relative_to_lookback([100.0, 100.0, 100.0, 100.0, 300.0], 4)
    b = cd.relative_to_lookback([100.0, 100.0, 100.0, 100.0, 50.0], 4)
    c = cd.relative_to_lookback([100.0, 100.0, 100.0, 100.0, 100.0], 4)
    assert [round(x.value, 2) for x in (a, b, c)] == [3.00, 0.50, 1.00]
    med = cd.median_of([a, b, c])
    assert med.state == "ok" and med.count == 3 and med.value == pytest.approx(1.00)


def test_relative_volume_cross_quote_uses_converted_volumes():
    # volume_quote 100 each, USDT/USD closes 1.00, 1.00, 1.00, 1.00, 0.50 -> volume_usd 100, 100, 100, 100, 50
    # converted ratio 50 / 100 = 0.50; the unconverted ratio is 100 / 100 = 1.00 and is not returned
    f = _usdt_frame([10.0] * 5, [1.0, 1.0, 1.0, 1.0, 0.5], volumes=[100.0] * 5)
    conv = cd.relative_to_lookback(f["volume_usd"].tolist(), 4)
    raw = cd.relative_to_lookback(f["volume_quote"].tolist(), 4)
    assert conv.value == pytest.approx(0.50) and raw.value == pytest.approx(1.00)
    assert conv.value != pytest.approx(raw.value)


def test_relative_trade_count_median_and_a_source_without_trade_count():
    # X: 200 / 100 = 2.00; Y: 100 / 100 = 1.00; Z: no trade count at its source -> missing
    # median of (2.00, 1.00) = 1.50; coin count 2, without trade count 1
    x = cd.relative_to_lookback([100.0, 100.0, 100.0, 100.0, 200.0], 4)
    y = cd.relative_to_lookback([100.0, 100.0, 100.0, 100.0, 100.0], 4)
    z = cd.relative_trade_count([None, None, None, None, None], 4)
    assert z.state == "missing" and z.value is None
    med = cd.median_of([x, y, z])
    assert med.value == pytest.approx(1.50) and med.count == 2
    assert sum(1 for m in (x, y, z) if m.state == "missing") == 1


def test_volatility_is_the_sample_standard_deviation_per_bar():
    # returns +1, -1, +1, -1 %: mean 0; squares sum 4; 4 / (4 - 1) = 1.3333; sqrt = 1.155% per bar, not annualised
    m = cd.volatility([1.0, -1.0, 1.0, -1.0])
    assert m.state == "ok" and round(m.value, 3) == 1.155
    assert m.value == pytest.approx(math.sqrt(4 / 3))


def test_bar_returns_are_simple_close_to_close_returns():
    # closes 100, 101, 99.99: +1%, -1%
    r = cd.bar_returns_pct([100.0, 101.0, 99.99])
    assert r == pytest.approx([1.0, -1.0])


def test_parameters_are_module_constants():
    assert (cd.LENGTH, cd.WINDOW, cd.LOOKBACK, cd.MIN_BARS) == (200, 30, 20, 30)
