"""`distribution()` (PT-UI-2b1 step 1; UI-12, P2b1-2): every case equals the pandas reference bit for bit, every point
is a plain `float`, `-0.0` reads `0.0`, and `n = 0` gives `None`, never 0."""
from __future__ import annotations

import math

import pandas as pd
import pytest

from api.analytics.pair_trading.distribution import distribution

CASES = {
    "one": [0.25],
    "two": [1.0, -3.5],
    "four": [0.1, 0.4, -0.2, 0.3],
    "odd": [5.0, 1.0, 3.0, 2.0, 4.0],
    "even": [0.011, -0.07, 0.3, 0.02, 0.5, -0.9],
    "ties": [2.0, 2.0, 2.0, 1.0, 3.0, 3.0],
    "negative": [-0.5, -0.1, -0.25, -0.75],
    "dropped": [None, 0.2, float("nan"), 0.6, float("inf"), -float("inf"), 0.4, None],
    "awkward": [0.1, 0.2, 0.30000000000000004, 1e-12, 123456.789, -7.25e-5, 0.7],
}


def reference(values):
    s = pd.Series([v for v in values if v is not None], dtype="float64")
    s = s.replace([math.inf, -math.inf], math.nan).dropna()
    q = s.quantile([0.25, 0.5, 0.75], interpolation="linear")
    return dict(min=float(s.min()), q25=float(q.iloc[0]), median=float(q.iloc[1]), q75=float(q.iloc[2]),
                max=float(s.max()), n=int(s.count()))


@pytest.mark.parametrize("name", sorted(CASES))
def test_equals_pandas_bit_for_bit(name):
    d = distribution(CASES[name])
    assert d.model_dump() == reference(CASES[name])
    for k in ("min", "q25", "median", "q75", "max"):
        assert type(getattr(d, k)) is float


def test_n_one_gives_five_equal_points():
    d = distribution([0.25])
    assert (d.min, d.q25, d.median, d.q75, d.max, d.n) == (0.25, 0.25, 0.25, 0.25, 0.25, 1)


@pytest.mark.parametrize("values", [[], [None, None], [float("nan")], [float("inf"), -float("inf")]])
def test_no_value_gives_none_never_zero(values):
    assert distribution(values).model_dump() == dict(min=None, q25=None, median=None, q75=None, max=None, n=0)


def test_negative_zero_is_written_as_zero():
    d = distribution([-0.0, -0.0])
    assert all(math.copysign(1, getattr(d, k)) == 1 for k in ("min", "q25", "median", "q75", "max"))
    assert d.model_dump_json().count("-0.0") == 0
