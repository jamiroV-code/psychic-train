"""Purged walk-forward folds, embargo, and fold-local transforms (D5-4, V-16, T-20). Pure stdlib."""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Fold:
    index: int
    train_days: tuple[date, ...]
    test_days: tuple[date, ...]
    purged_days: tuple[date, ...]
    embargoed_days: tuple[date, ...]


def purge_days(horizon: int) -> int:
    """Number of label-overlapping days purged before each test fold (H - 1)."""
    return max(int(horizon) - 1, 0)


def embargo_days(total_days: int) -> int:
    """V-16: embargo = max(7, ceil(0.01 * T)). 7 for every T <= 700; 10 at T = 1000."""
    return max(7, math.ceil(0.01 * max(int(total_days), 0)))


def purged_walk_forward_folds(
    days: list[date],
    horizon: int,
    *,
    n_folds: int = 5,
    min_train_days: int = 10,
) -> list[Fold]:
    """Build chronological purged walk-forward folds over unique sorted `days`.

    For each test fold `[test_start, test_end]`:
    - `purge = H - 1` days immediately preceding `test_start` are purged from training.
    - `embargo = max(7, ceil(0.01 * T))` days immediately following `test_end` are embargoed.
    In walk-forward mode, training uses only days strictly before `test_start - purge`, so no future
    or overlapping label can ever enter a training fold.
    """
    ordered = sorted(set(days))
    t = len(ordered)
    if t < min_train_days + n_folds:
        return []
    p = purge_days(horizon)
    emb = embargo_days(t)
    test_block = max((t - min_train_days) // n_folds, 1)

    folds: list[Fold] = []
    for k in range(n_folds):
        test_start = min_train_days + k * test_block
        if test_start >= t:
            break
        test_end = t if k == n_folds - 1 else min(test_start + test_block, t)
        train_end = max(test_start - p, 0)
        if train_end < min_train_days - p or train_end <= 0:
            continue
        purged = tuple(ordered[train_end:test_start])
        embargoed = tuple(ordered[test_end : min(test_end + emb, t)])
        folds.append(
            Fold(
                index=len(folds),
                train_days=tuple(ordered[:train_end]),
                test_days=tuple(ordered[test_start:test_end]),
                purged_days=purged,
                embargoed_days=embargoed,
            )
        )
    return folds


def fit_winsor_bounds(train_values: list[float], pct: float = 95.0) -> tuple[float, float]:
    """Fit symmetric winsorisation caps strictly on training-fold values (T-20)."""
    if not train_values:
        return -math.inf, math.inf
    s = sorted(train_values)
    lo_pos = (len(s) - 1) * ((100.0 - pct) / 100.0)
    hi_pos = (len(s) - 1) * (pct / 100.0)

    def _at(pos: float) -> float:
        lo = int(pos)
        hi = min(lo + 1, len(s) - 1)
        return s[lo] + (s[hi] - s[lo]) * (pos - lo)

    return _at(lo_pos), _at(hi_pos)


def apply_winsor_bounds(values: list[float], lo: float, hi: float) -> list[float]:
    return [min(max(v, lo), hi) for v in values]
