"""Calibration statistics: Spearman IC, Newey-West SE, block bootstrap, DSR, BH, PBO (D5-4, V-11..V-14).

Pure stdlib math/statistics/random; no network, no external solvers required.
"""
from __future__ import annotations

import math
import random
from itertools import combinations
from statistics import NormalDist, mean

EULER_GAMMA = 0.5772156649015329
_STD_NORMAL = NormalDist(0.0, 1.0)


def overlap_lag1_corr(horizon: int) -> float:
    """V-14: theoretical lag-1 autocorrelation of overlapping H-day sums = (H - 1) / H."""
    if horizon <= 0:
        raise ValueError("horizon must be positive")
    return (horizon - 1) / float(horizon)


def effective_sample_size(clean_days: int, horizon: int) -> float:
    """V-13: T_eff = T / H."""
    if horizon <= 0:
        raise ValueError("horizon must be positive")
    return float(clean_days) / float(horizon)


def lambda_ratio(clean_days: int, horizon: int, lambda0: float = 1.0) -> float:
    """V-13 / F-12: lambda = lambda0 / sqrt(T_eff / 12)."""
    t_eff = effective_sample_size(clean_days, horizon)
    if t_eff <= 0:
        return math.inf
    return lambda0 / math.sqrt(t_eff / 12.0)


def expected_max_normal(m_trials: int) -> float:
    """V-11: expected max of M independent N(0,1) statistics (Bailey & Lopez de Prado approximation).

    M=1 -> 0.0000; M=24 -> 1.9798; M=100 -> 2.5306.
    """
    if m_trials <= 1:
        return 0.0
    p1 = 1.0 - 1.0 / float(m_trials)
    p2 = 1.0 - 1.0 / (float(m_trials) * math.e)
    return (1.0 - EULER_GAMMA) * _STD_NORMAL.inv_cdf(p1) + EULER_GAMMA * _STD_NORMAL.inv_cdf(p2)


def _average_ranks(vals: list[float]) -> list[float]:
    n = len(vals)
    indexed = sorted(enumerate(vals), key=lambda kv: kv[1])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and indexed[j + 1][1] == indexed[i][1]:
            j += 1
        avg_rank = 0.5 * (i + j) + 1.0
        for k in range(i, j + 1):
            ranks[indexed[k][0]] = avg_rank
        i = j + 1
    return ranks


def spearman_ic(scores: list[float], labels: list[float]) -> float | None:
    """Cross-sectional Spearman rank correlation for one day. None when < 3 points or zero variance."""
    if len(scores) != len(labels) or len(scores) < 3:
        return None
    rx = _average_ranks(scores)
    ry = _average_ranks(labels)
    mx = mean(rx)
    my = mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    dy = math.sqrt(sum((b - my) ** 2 for b in ry))
    if dx <= 0 or dy <= 0:
        return None
    return num / (dx * dy)


def newey_west_se(series: list[float], lag: int) -> float | None:
    """Newey-West HAC standard error of the sample mean with Bartlett kernel and `lag = H - 1`."""
    n = len(series)
    if n < 2:
        return None
    mu = mean(series)
    centered = [x - mu for x in series]
    max_lag = min(max(int(lag), 0), n - 1)
    gamma0 = sum(c * c for c in centered) / n
    var = gamma0
    for k in range(1, max_lag + 1):
        w = 1.0 - k / (max_lag + 1.0)
        cov = sum(centered[t] * centered[t - k] for t in range(k, n)) / n
        var += 2.0 * w * cov
    if var <= 0:
        return 0.0
    return math.sqrt(var / n)


def newey_west_tstat(series: list[float], lag: int) -> tuple[float | None, float | None, float | None]:
    """Return `(mean_ic, nw_se, t_stat)` and two-sided/one-sided normal p-value via helper."""
    if len(series) < 2:
        return None, None, None
    mu = mean(series)
    se = newey_west_se(series, lag)
    if se is None or se <= 0:
        return mu, se, None
    return mu, se, mu / se


def one_sided_p_value(t_stat: float | None) -> float:
    if t_stat is None or not math.isfinite(t_stat):
        return 1.0
    return max(0.0, min(1.0, 1.0 - _STD_NORMAL.cdf(t_stat)))


def circular_block_bootstrap_ci(
    series: list[float],
    block_length: int,
    *,
    n_resamples: int = 500,
    sig_level: float = 0.05,
    seed: int = 20261218,
) -> tuple[float | None, float | None]:
    """Circular block bootstrap confidence interval for the mean IC (fixed seed, deterministic)."""
    n = len(series)
    if n < 2:
        return None, None
    b = max(1, min(int(block_length), n))
    rng = random.Random(seed)
    n_blocks = math.ceil(n / b)
    means: list[float] = []
    for _ in range(n_resamples):
        sample: list[float] = []
        for _ in range(n_blocks):
            start = rng.randrange(n)
            for j in range(b):
                if len(sample) >= n:
                    break
                sample.append(series[(start + j) % n])
        means.append(mean(sample))
    means.sort()
    lo_idx = max(0, min(n_resamples - 1, int(math.floor((sig_level / 2.0) * n_resamples))))
    hi_idx = max(0, min(n_resamples - 1, int(math.ceil((1.0 - sig_level / 2.0) * n_resamples)) - 1))
    return means[lo_idx], means[hi_idx]


def deflated_sharpe_ratio(t_stat: float | None, m_trials: int) -> float:
    """Deflated Sharpe Ratio (Bailey & Lopez de Prado): Phi(t_stat - E[max_M])."""
    if t_stat is None or not math.isfinite(t_stat):
        return 0.0
    sr0 = expected_max_normal(max(int(m_trials), 1))
    return float(_STD_NORMAL.cdf(t_stat - sr0))


def benjamini_hochberg_qvalues(p_values: list[float], m_trials: int | None = None) -> list[float]:
    """Benjamini-Hochberg adjusted q-values using M = max(len(p_values), m_trials) (register count)."""
    n = len(p_values)
    if n == 0:
        return []
    m = max(n, int(m_trials or n))
    indexed = sorted(enumerate(p_values), key=lambda kv: kv[1])
    q = [1.0] * n
    running = 1.0
    for rank in range(n, 0, -1):
        idx, p = indexed[rank - 1]
        val = min(1.0, (p * m) / float(rank))
        running = min(running, val)
        q[idx] = running
    return q


def pbo_cscv(score_matrix: list[list[float]], *, max_splits: int = 70) -> float | None:
    """Probability of Backtest Overfitting via Combinatorially Symmetric Cross-Validation (CSCV).

    `score_matrix` has shape `[n_blocks][n_configs]` (even `n_blocks >= 4`).
    For each balanced split `(IS, OOS)`: pick best config on IS, compute its relative rank on OOS,
    and return the fraction of splits where OOS rank is below the median (`logit < 0`).
    """
    s = len(score_matrix)
    if s < 4:
        return None
    if s % 2 == 1:
        score_matrix = score_matrix[1:]
        s -= 1
    n_cfg = len(score_matrix[0]) if score_matrix else 0
    if n_cfg < 2:
        return 0.0
    half = s // 2
    all_idx = tuple(range(s))
    combos = list(combinations(all_idx, half))
    if len(combos) > max_splits:
        step = max(1, len(combos) // max_splits)
        combos = combos[::step][:max_splits]

    overfit = 0
    total = 0
    for is_idx in combos:
        is_set = set(is_idx)
        oos_idx = [i for i in all_idx if i not in is_set]
        is_means = [mean(score_matrix[b][c] for b in is_idx) for c in range(n_cfg)]
        oos_means = [mean(score_matrix[b][c] for b in oos_idx) for c in range(n_cfg)]
        best_c = max(range(n_cfg), key=lambda c: is_means[c])
        oos_ranks = _average_ranks(oos_means)
        rel_rank = oos_ranks[best_c] / float(n_cfg + 1)
        if rel_rank <= 0.5:
            overfit += 1
        total += 1
    return (overfit / float(total)) if total else None
