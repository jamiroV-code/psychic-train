"""The yardstick looks at nothing later (Step 6 plan, U9)."""
from __future__ import annotations

import numpy as np
import pytest

from api.analytics.backtest.slow_mix import Positions

H, D = 3_600_000, 86_400_000
MOMENTS = [k * D + 10 * 60_000 for k in range(6)]


def held(usd, *, reference=1_000.0, account=lambda h: 1_000.0):
    got = Positions(0, 6, reference)
    for h, x in enumerate(usd):
        got(h * H, {"trend_legs/X": x, "strong_weak/X": x / 2} if x else {}, account(h))
    return got


def test_by_hand():
    """200 dollars of 1,000 on day 1, nothing on day 2, minus 100 on day 3; the second strategy always half of it."""
    got = held([200.0] * 24 + [0.0] * 24 + [-100.0] * 24)
    assert [round(w.get("X", 0.0), 12) for w in got.before(MOMENTS)] == [0.0, 0.3, 0.15, 0.05, 0.0375, 0.03]
    assert got.average() == {"X": pytest.approx(0.025)}


def test_what_comes_later_changes_nothing_before():
    rng = np.random.default_rng(1)
    usd = rng.normal(0, 300, 6 * 24)
    for day in range(1, 6):
        other = usd.copy()
        other[day * 24:] = rng.normal(0, 900, len(usd) - day * 24)
        a, b = (held(x).before(MOMENTS) for x in (usd, other))
        assert a[:day + 1] == b[:day + 1] and (day == 5 or a[day + 1] != b[day + 1])


def test_a_size_that_moves_along_counts_as_a_part():
    got = held([100.0] * 24, reference=None, account=lambda h: 1_000.0 if h < 12 else 500.0)
    assert got.before(MOMENTS)[1] == {"X": pytest.approx(0.15 * 1.5)}
    assert held([100.0], reference=None, account=lambda h: 0.0).before(MOMENTS)[1] == {}     # nothing is a part of nothing
