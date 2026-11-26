"""Trailing-only arithmetic with hand-computed goldens; no real price data."""
import datetime as dt
import math

import pytest

from api.analytics.perp import volatility as vol

FIRST = dt.date(2026, 1, 1)
STEP = dt.timedelta(days=1)


def bars(n=60):
    return {FIRST + STEP * i: vol.Bar(120, 90, 100 if i % 2 == 0 else 110) for i in range(n)}


def test_hand_computed_units_and_sample_deviation():
    # +/-ln(1.1) has sample variance ln(1.1)^2 * 10/9 for ten returns.
    closes = [100 if i % 2 == 0 else 110 for i in range(11)]
    expected = math.log(1.1) * math.sqrt(10 / 9) * math.sqrt(365)
    assert vol.realised_volatility(closes) == pytest.approx(expected)
    assert vol.realised_volatility(closes) != pytest.approx(vol.realised_volatility(closes, ddof=0))
    assert vol.true_range(105, 100, 90) == 15
    assert vol.derive({FIRST: vol.Bar(105, 95, 100)})["day_range"][FIRST].value == 10
    flat = {FIRST + STEP * i: vol.Bar(205, 195, 200) for i in range(15)}
    assert vol.derive(flat)["atr14"][FIRST + STEP * 14].value == 5
    high = {FIRST + STEP * i: vol.Bar(120, 80, 90) for i in range(30)}
    assert vol.derive(high)["dist_30d_high"][FIRST + STEP * 29].value == -25


def test_impact_price_spread_uses_exact_two_positive_finite_prices():
    assert vol.impact_price_spread(["99.95", "100.05"]) == pytest.approx(10.0)
    assert vol.impact_price_spread(["100.05", "99.95"]) == pytest.approx(10.0)
    for invalid in (None, [], ["100"], ["100", "101", "102"], ["0", "100"], ["NaN", "100"], ["bad", "100"]):
        assert vol.impact_price_spread(invalid) is None

@pytest.mark.parametrize("series,size", vol.WINDOW_DAYS.items())
def test_first_computable_gap_and_truncation(series, size):
    source = bars()
    output = vol.derive(source)[series]
    assert min(output) == FIRST + STEP * (size - 1)
    cut = FIRST + STEP * 45
    truncated = vol.derive({day: bar for day, bar in source.items() if day <= cut})[series]
    assert truncated == {day: point for day, point in output.items() if day <= cut}
    del source[FIRST + STEP * 40]
    assert vol.derive(source)[series][FIRST + STEP * 40].reason == "input-gap"


def test_forming_cutoff_uses_utc_not_local_midnight():
    rows = [(dt.datetime.fromisoformat("2026-01-03T00:30:00+01:00"), 105, 95, 100), (dt.datetime.fromisoformat("2026-01-03T00:00:00+00:00"), 200, 100, 150)]
    assert list(vol.closed_bars(rows, dt.date(2026, 1, 3))) == [dt.date(2026, 1, 2)]
