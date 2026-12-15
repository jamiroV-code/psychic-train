"""Cross-sectional distributions (PT-UI-2b1 D-P2b-2; UI spec 6.4, 8.2; UI-12).

One pure function: the values a column shows, one per coin, become `{min, q25, median, q75, max, n}`. `None`, NaN and
±inf are dropped; `n` counts the values used. Quartiles by linear interpolation (NumPy's default, the same as pandas'
`Series.quantile`). `n = 0` gives every point `None`. Every point is a plain `float`, `-0.0` written as `0.0`, with no
rounding. Callers choose which rows enter (the D-P2b-2 rules live with each column's builder).
"""
from __future__ import annotations

import math
from collections.abc import Iterable

import numpy as np

from api.models.pair_trading.common import Distribution


def _f(x) -> float:
    v = float(x)
    return 0.0 if v == 0 else v                      # -0.0 -> 0.0


def distribution(values: Iterable[float | None]) -> Distribution:
    xs = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    if not xs:
        return Distribution(min=None, q25=None, median=None, q75=None, max=None, n=0)
    a = np.asarray(xs, dtype="float64")
    q25, med, q75 = np.percentile(a, [25, 50, 75], method="linear")
    return Distribution(min=_f(a.min()), q25=_f(q25), median=_f(med), q75=_f(q75), max=_f(a.max()), n=len(xs))
