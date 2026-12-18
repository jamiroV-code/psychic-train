"""F-12 calibration objective, 24-cell grid (V-12), simplex-box projection, and quarterly move cap (D5-4)."""
from __future__ import annotations

import itertools
import math
from collections.abc import Mapping
from dataclasses import dataclass

from api.analytics.attention.calibration import MAX_QUARTERLY_MOVE_PTS, MAX_SOURCE_WEIGHT


@dataclass(frozen=True)
class GridCell:
    cell_id: str
    b_min: int
    k: int
    rising_pct: int
    trigger_pct: int


def grid_cells() -> tuple[GridCell, ...]:
    """V-12: exact 24 cells: B_min {5, 8, 12} x k {3, 5} x rising {25, 35} x trigger {50, 60}."""
    cells: list[GridCell] = []
    for b_min, k, rising, trig in itertools.product((5, 8, 12), (3, 5), (25, 35), (50, 60)):
        cells.append(
            GridCell(
                cell_id=f"b{b_min}_k{k}_r{rising}_t{trig}",
                b_min=b_min,
                k=k,
                rising_pct=rising,
                trigger_pct=trig,
            )
        )
    return tuple(cells)


GRID_CELLS: tuple[GridCell, ...] = grid_cells()


def normalise_prior(weights: Mapping[str, float]) -> dict[str, float]:
    """Normalise positive v4 source weights to sum to 1.0."""
    pos = {k: float(v) for k, v in weights.items() if float(v) > 0.0}
    total = sum(pos.values())
    if total <= 0:
        return {}
    return {k: v / total for k, v in pos.items()}


def project_simplex_box(
    values: list[float],
    *,
    lo: list[float] | float = 0.0,
    hi: list[float] | float = MAX_SOURCE_WEIGHT,
    target_sum: float = 1.0,
) -> list[float]:
    """Euclidean projection onto `{w: lo_i <= w_i <= hi_i, sum(w) = target_sum}` via bisection."""
    n = len(values)
    if n == 0:
        return []
    los = [lo] * n if isinstance(lo, (int, float)) else list(lo)
    his = [hi] * n if isinstance(hi, (int, float)) else list(hi)
    if sum(los) > target_sum + 1e-9:
        raise ValueError("box lower bounds exceed target_sum")
    if sum(his) < target_sum - 1e-9:
        raise ValueError("box upper bounds below target_sum")

    tau_lo = min(v - h for v, h in zip(values, his)) - 1.0
    tau_hi = max(v - l for v, l in zip(values, los)) + 1.0
    for _ in range(80):
        mid = 0.5 * (tau_lo + tau_hi)
        s = sum(min(max(v - mid, l), h) for v, l, h in zip(values, los, his))
        if s > target_sum:
            tau_lo = mid
        else:
            tau_hi = mid
    tau = 0.5 * (tau_lo + tau_hi)
    return [min(max(v - tau, l), h) for v, l, h in zip(values, los, his)]


def optimize_f12_weights(
    source_ids: list[str],
    mean_source_ics: Mapping[str, float],
    prior_w0: Mapping[str, float],
    lam: float,
    *,
    max_weight: float = MAX_SOURCE_WEIGHT,
    max_quarterly_move_pts: float = MAX_QUARTERLY_MOVE_PTS,
) -> dict[str, float]:
    """Solve F-12 closed-form + box/simplex projection:

    `max_w sum_i w_i * mean_ic_i - (lam / 2) * ||w - w0||^2`
    subject to `0 <= w_i <= max_weight`, `|w_i - w0_i| <= max_quarterly_move_pts / 100`, `sum(w) = 1`.
    """
    if not source_ids:
        return {}
    w0 = [float(prior_w0.get(s, 0.0)) for s in source_ids]
    s0 = sum(w0)
    if s0 > 0:
        w0 = [x / s0 for x in w0]
    else:
        w0 = [1.0 / len(source_ids)] * len(source_ids)

    max_delta = max_quarterly_move_pts / 100.0
    los = [max(0.0, base - max_delta) for base in w0]
    his = [min(max_weight, base + max_delta) for base in w0]

    if not math.isfinite(lam) or lam <= 0:
        unconstrained = list(w0)
    else:
        unconstrained = [base + float(mean_source_ics.get(s, 0.0)) / lam for s, base in zip(source_ids, w0)]

    projected = project_simplex_box(unconstrained, lo=los, hi=his, target_sum=1.0)
    return {s: round(w, 6) for s, w in zip(source_ids, projected)}
