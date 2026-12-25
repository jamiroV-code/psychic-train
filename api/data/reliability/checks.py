"""Stateful b3 checks that need no second source (plan P4 to P9). Pure functions, numpy only.

Each takes the stored series (`history`) and the new batch already parsed to UTC times, and returns a small result.
None of them refuses a row on its own; the audit decides by each check's mode (`audit.CHECK_MODES`).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from api.data import freshness

CHALLENGE_MARKERS: tuple[str, ...] = ("just a moment", "attention required", "verify you are human", "cf-chl")

UNIT_SHIFT_KS: tuple[int, ...] = (2, -2, 3, -3, 6, -6, 9, -9)
UNIT_SHIFT_TOLERANCE = 0.08
UNIT_SHIFT_WINDOW = 24
UNIT_SHIFT_MIN_OVERLAP = 3

JUMP_MADS = 8.0
JUMP_WINDOW_HOURS = 168
JUMP_MIN_TRADED_HOURS = 48
JUMP_MAD_FLOOR = 0.001

SHRUNK_RATIO = 0.90

WEEKLY_TOO_OLD_SECONDS = 7 * 24 * 3600 + 900

# Series judged by the overlap test only (P5).
OVERLAP_ONLY_SERIES: frozenset[str] = frozenset({"RRPONTSYD"})


def soft_403(payload_head: str | None, anchor_keys: tuple[str, ...] = ()) -> bool:
    """An HTTP 200 body that is a challenge page, or that lacks every declared anchor key."""
    if not payload_head:
        return False
    lowered = payload_head.lower()
    if any(marker in lowered for marker in CHALLENGE_MARKERS):
        return True
    return bool(anchor_keys) and not any(key in payload_head for key in anchor_keys)


def _shift_k(ratio: float) -> int | None:
    if not math.isfinite(ratio) or ratio <= 0:
        return None
    lg = math.log10(ratio)
    for k in UNIT_SHIFT_KS:
        if abs(lg - k) <= UNIT_SHIFT_TOLERANCE:
            return k
    return None


@dataclass(frozen=True)
class UnitShift:
    judged: bool
    hit: bool
    k: int | None = None
    test: str | None = None  # "overlap" or "newest"


def _last_per_time(t: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Sorted by time, one value per time (the last one, as the writers' `keep="last"`)."""
    order = np.argsort(t, kind="stable")
    t, v = t[order], v[order]
    if len(t) > 1:
        last = np.empty(len(t), dtype=bool)
        last[:-1] = t[1:] != t[:-1]
        last[-1] = True
        t, v = t[last], v[last]
    return t, v


def _shift_hit(ratios: np.ndarray) -> int | None:
    with np.errstate(divide="ignore", invalid="ignore"):
        lg = np.log10(ratios)
    for k in UNIT_SHIFT_KS:
        if bool((np.abs(lg - k) <= UNIT_SHIFT_TOLERANCE).any()):
            return k
    return None


def unit_shift(
    stored_times: np.ndarray,
    stored_values: np.ndarray,
    new_times: np.ndarray,
    new_values: np.ndarray,
    *,
    overlap_only: bool = False,
) -> UnitShift:
    """P4: overlap median ratio over the last 24 common times, then each value from the last stored time on against
    the median of the last 24 stored values. Fewer than 24 stored rows: not judged. Zeros are left out.

    Times are int64 (nanoseconds since the epoch, UTC) or any other comparable numpy array."""
    keep = np.isfinite(stored_values) & (stored_values != 0)
    s_t, s_v = _last_per_time(stored_times[keep], stored_values[keep])
    if len(s_v) < UNIT_SHIFT_WINDOW:
        return UnitShift(judged=False, hit=False)
    keep_new = np.isfinite(new_values) & (new_values != 0)
    n_t, n_v = _last_per_time(new_times[keep_new], new_values[keep_new])
    if len(n_v) == 0:
        return UnitShift(judged=False, hit=False)

    _, s_idx, n_idx = np.intersect1d(s_t, n_t, assume_unique=True, return_indices=True)
    if len(s_idx) >= UNIT_SHIFT_MIN_OVERLAP:
        s_idx, n_idx = s_idx[-UNIT_SHIFT_WINDOW:], n_idx[-UNIT_SHIFT_WINDOW:]
        ratio = float(np.median(n_v[n_idx] / s_v[s_idx]))
        k = _shift_k(ratio)
        if k is not None:
            return UnitShift(judged=True, hit=True, k=k, test="overlap")
    if overlap_only:
        return UnitShift(judged=True, hit=False)

    ref = float(np.median(s_v[-UNIT_SHIFT_WINDOW:]))
    tail = n_v[n_t >= s_t[-1]]
    k = _shift_hit(tail / ref) if len(tail) and ref > 0 else None
    if k is not None:
        return UnitShift(judged=True, hit=True, k=k, test="newest")
    return UnitShift(judged=True, hit=False)


_HOUR_NS = 3600 * 10**9


def jump_hits(
    stored_times: np.ndarray,
    stored_closes: np.ndarray,
    new_times: np.ndarray,
    new_closes: np.ndarray,
    now_ns: int,
) -> int:
    """P7: closed 1h bars not judged before (opening after the last stored CLOSED bar), each against 8 rolling MADs
    of the log returns over the previous 168 h, taken over the hours with a trade (at least 48), floor 0.1 %.

    A stored bar that was still forming when it was stored is judged once, when it comes back closed; later re-reads
    of the same closed bar are never judged again (one jump counts once). Times are int64 nanoseconds, UTC."""
    closed = stored_times + _HOUR_NS <= now_ns
    s_t, s_v = _last_per_time(stored_times[closed], stored_closes[closed])
    n_closed = new_times + _HOUR_NS <= now_ns
    c_t, c_v = _last_per_time(new_times[n_closed], new_closes[n_closed])
    if len(s_t):
        later = c_t > s_t[-1]
        c_t, c_v = c_t[later], c_v[later]
    if len(c_t) == 0:
        return 0
    t = np.concatenate([s_t, c_t])
    values = np.concatenate([s_v, c_v]).astype("float64")
    with np.errstate(divide="ignore", invalid="ignore"):
        rets = np.diff(np.log(values))
    ret_times = t[1:]
    # Returns on an hourly grid from the first window's start on; hours without a bar, without a trade (return 0) or
    # without a finite value stay NaN, so each window holds only the hours with a trade. The window of a bar is the
    # 168 hours before it, the bar itself left out.
    grid_start = int(c_t[0]) - JUMP_WINDOW_HOURS * _HOUR_NS
    in_grid = ret_times >= grid_start
    if not in_grid.any():
        return 0
    offsets = ret_times[in_grid] - grid_start
    if bool((offsets % _HOUR_NS).any()):
        return 0  # not on whole hours: never true for 1h bars, and nothing to judge against
    slots = offsets // _HOUR_NS
    grid = np.full(int(slots[-1]) + 1, np.nan)
    traded = rets[in_grid]
    grid[slots] = np.where(np.isfinite(traded) & (traded != 0), traded, np.nan)

    pos = np.searchsorted(ret_times, c_t)
    found = pos < len(ret_times)
    found[found] = ret_times[pos[found]] == c_t[found]
    r = np.full(len(c_t), np.nan)
    r[found] = rets[pos[found]]
    judged = found & np.isfinite(r)
    if not judged.any():
        return 0
    bar_slots = (c_t[judged] - grid_start) // _HOUR_NS
    windows = np.lib.stride_tricks.sliding_window_view(grid, JUMP_WINDOW_HOURS)[bar_slots - JUMP_WINDOW_HOURS]
    counts = np.isfinite(windows).sum(axis=1)
    med = _row_median(windows, counts)
    mad = _row_median(np.abs(windows - med[:, None]), counts)
    with np.errstate(invalid="ignore"):
        hit = (counts >= JUMP_MIN_TRADED_HOURS) & (np.abs(r[judged]) > JUMP_MADS * np.maximum(mad, JUMP_MAD_FLOOR))
    return int(hit.sum())


def _row_median(rows: np.ndarray, counts: np.ndarray) -> np.ndarray:
    """Median of the finite values of each row; NaN for a row without any (NaN sorts last)."""
    ordered = np.sort(rows, axis=1)
    safe = np.maximum(counts, 1)
    idx = np.arange(len(rows))
    out = (ordered[idx, (safe - 1) // 2] + ordered[idx, safe // 2]) / 2.0
    return np.where(counts > 0, out, np.nan)


def shrunk(stored_rows: int, new_rows: int) -> bool:
    """P9: a feed that sends its full history returned fewer than 90 % of the stored rows."""
    return stored_rows > 0 and new_rows < SHRUNK_RATIO * stored_rows


def too_old(last_bar_open, timeframe: str, now) -> bool:
    """P8: the one rule for "too old" on bars that trade day and night. A stored `1w` bar is too old after 7 days and
    900 seconds (as in `TickerSnapshot.facts`); every other timeframe uses `freshness.is_stale`."""
    last = freshness.as_utc(last_bar_open)
    now = freshness.as_utc(now)
    if last is None or now is None:
        return False
    if timeframe == "1w":
        return (now - last).total_seconds() >= WEEKLY_TOO_OLD_SECONDS
    if timeframe not in freshness.TIMEFRAME_SECONDS:
        return False
    return freshness.is_stale(last, timeframe, now)
