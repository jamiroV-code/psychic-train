"""Timetable v2 Slice 2: the numbers of the L1 context series and the L1b co-movement strip (frozen spec 3.3, 3.4,
5.1, 5.2; PLAN D2-1 to D2-8, D2-12).

The numerical functions (first part) are pure: arrays in, arrays and closed codes out, no I/O. Later UI slices
import them (Pair canvas, Pair scan, Conditions equality UI-17) and never re-implement them. The tile builder
(second part) reads the bar store once per (coin, tier, tile + lookback) and caches finished tiles.

Conventions. Arrays are aligned on one bar grid (index i = the bar opening at grid[i]); a missing value is NaN. A
value at index i is the value at that bar's close. Every helper returns `(values, valid, codes)` or a tuple that
starts with them: `values` NaN where a code applies, `valid` the paired count each window used, `codes` one
`PAIR_TRADING_CLOSED_CODES` code per bar or None where the value exists. Never 0, NaN or infinity where a code
applies.

Two coverage families (D2-5):
  (a) `rolling_average_distance` and `rolling_relative` keep Phase 08's strict rule by calling its point functions
      (`conditions.average_distance`, `conditions.relative_to_lookback`) per bar: `not-enough-history` reads
      `context_short_history`, `unavailable-input` (a gap in the window) `context_not_collected`, Phase 08's reason
      text kept;
  (b) `rolling_spread`, `rolling_corr` and `rolling_vol_ratio` use paired bars, NaN-aware centred window moments
      (`sliding_window_view`; `ddof = 1` on the valid count; never prefix sums) and need
      `valid >= ceil(0.8 x expected)` (`co_movement.coverage_ok`), else `window_coverage_below_80pct` (FZ-3).
"""
from __future__ import annotations

import os
import re
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view
from numpy.typing import ArrayLike

from api.analytics.chart_health import chart_health_for_status
from api.analytics.pair_trading import anchors, conditions
from api.analytics.pair_trading.anchors import AnchorError
from api.data import cache
from api.data.pair_trading import bar_store, identity, sources, usd_conversion
from api.data.pair_trading import universe as universe_data
from api.models.pair_trading.common import CARRIES_VALUE
from api.models.pair_trading.timeline import (CONTEXT_KEYS, L1B_KEYS, RESERVED_CONTEXT_KEYS, ContextAnchor,
                                              ContextChannel, ContextGap, ContextLine, ContextSeriesResponse, ZHist)

FLAT = 1e-12                                        # relative flatness test (frozen 5.1), scale invariant
SHORT = "context_short_history"
UNPRICED = "context_leg_unpriced"
CONVERSION = "context_conversion_gap"
NOT_COLLECTED = "context_not_collected"
COVERAGE = "window_coverage_below_80pct"
NOT_RETAINED = "bars_not_retained"
NO_LEGS = "legs_not_chosen"
ZERO_VARIANCE = "zero_variance"
CODES: tuple[str, ...] = (SHORT, UNPRICED, CONVERSION, NOT_COLLECTED, COVERAGE, NOT_RETAINED, NO_LEGS, ZERO_VARIANCE)
# Frozen 7.4 wording; `{…}` fields are filled where the code is emitted.
PHRASES: dict[str, str] = {
    SHORT: "fewer than {days} days of history before this date",
    UNPRICED: "{leg} has no US-dollar close here",
    CONVERSION: "quote-to-dollar conversion missing here",
    NOT_COLLECTED: "not collected {start} to {end}",
    COVERAGE: "fewer than 80 % of the bars in this window",
    NOT_RETAINED: "hourly bars are kept for 730 days; this window is older",
    NO_LEGS: "choose both legs to see the pair numbers",
    ZERO_VARIANCE: "the values do not vary in this window",
}


def need(n: int) -> int:
    """`ceil(0.8 x n)` in integers: the paired count a window of `n` expected values needs (`coverage_ok`)."""
    return -(-4 * n // 5)


def _f64(x) -> np.ndarray:
    return np.asarray(x, dtype="float64")


def _codes(n: int) -> np.ndarray:
    return np.full(n, None, dtype=object)


def _short_mask(first: int, lag: int, width: int, total: int) -> np.ndarray:
    """Bars before a full window of history exists since the first paired value (a recent listing)."""
    return np.arange(total) - lag - first + 1 < width


Z_HIST_DAYS = 365
Z_HIST_EDGES: tuple[float, ...] = tuple(-4.0 + 0.5 * k for k in range(17))   # 16 bins inside, two open tails (D-C-6)


def daily_z(a, b, z_days: int, hedge: str, z_fit: str, days: int = Z_HIST_DAYS) -> np.ndarray:
    """The pair's daily z over the trailing `days` (UI-32): `rolling_spread` on daily ln closes with a `z_days`-bar
    window at the request's hedge and fit, the last `days` values (NaN where z is missing)."""
    return rolling_spread(a, b, z_days, hedge, z_fit)[0][-days:]


def z_histogram(z, window_days: int = Z_HIST_DAYS) -> dict:
    """`z_hist` (UI spec 7.7, UI-32, D-C-6): counts of the finite daily z values in 18 fixed bins: below −4, the
    sixteen half-unit bins from −4 (left edge in, right edge out), and 4 and above. `today_bin` is the bin of the last
    value, None when it is missing. `missing` = days in the window without a value. No band, no threshold."""
    z = np.asarray(z, dtype="float64")
    ok = np.isfinite(z)
    bins = np.searchsorted(np.array(Z_HIST_EDGES), z[ok], side="right")
    counts = np.bincount(bins, minlength=len(Z_HIST_EDGES) + 1)
    today = int(np.searchsorted(np.array(Z_HIST_EDGES), z[-1], side="right")) if len(z) and ok[-1] else None
    n = int(ok.sum())
    return {"edges": list(Z_HIST_EDGES), "counts": [int(c) for c in counts], "today_bin": today, "n": n,
            "missing": window_days - n, "window_days": window_days}


def rolling_spread(a, b, n_bars: int, hedge: str = "unit", z_fit: str = "same"
                   ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """`spread-standardized` and `hedge-ratio` (frozen 5.1; `references/prototypes/zcheck.py`, ported).

    `a`, `b`: ln US-dollar closes of the long and short leg (NaN where missing). Window W_t = the `n_bars` bars ending
    at bar t; a bar counts only when both legs have a value. `z_fit`: `same` fits on W_t, `prior` on W_{t-1}. β = 1
    (`unit`) or the OLS slope of a on b over the window (`ols`). Returns `(z, beta, valid, codes)` per bar."""
    a, b = _f64(a).copy(), _f64(b).copy()
    bad = np.isnan(a) | np.isnan(b)
    a[bad] = np.nan
    b[bad] = np.nan
    T = len(a)
    z, beta = np.full(T, np.nan), np.full(T, np.nan)
    valid = np.zeros(T, dtype=np.int64)
    code = _codes(T)
    lag = 1 if z_fit == "prior" else 0
    if T < n_bars + lag:
        code[:] = SHORT
        return z, beta, valid, code
    A, M = _masked_windows(a, bad, n_bars)
    B, _ = _masked_windows(b, bad, n_bars)
    n = M.sum(axis=1)
    ma, dy = _centred(A, M, n)
    mb, dx = _centred(B, M, n)
    sxx = (dx * dx).sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        bt = np.ones(len(A)) if hedge == "unit" else (dx * dy).sum(axis=1) / sxx
        r = dy - bt[:, None] * dx                   # centred spread residuals inside the window (0 where missing)
        sd = np.sqrt((r * r).sum(axis=1) / (n - 1))
        smax = np.abs(A - bt[:, None] * B).max(axis=1)
        bmax = np.abs(B).max(axis=1)
        sd_b = np.sqrt(sxx / (n - 1))
    ends = np.arange(n_bars - 1, T)                 # the bar each window ends at
    fit_for = ends + lag                            # bar t uses the window ending at t (same) or t - 1 (prior)
    keep = fit_for < T
    w = np.nonzero(keep)[0]
    t = fit_for[keep]
    ok_cov = n[w] >= need(n_bars)
    flat_b = (hedge == "ols") & (sd_b[w] <= FLAT * np.maximum(1.0, bmax[w]))
    flat_s = sd[w] <= FLAT * np.maximum(1.0, smax[w])
    with np.errstate(invalid="ignore", divide="ignore"):
        zz = (a[t] - bt[w] * b[t] - (ma[w] - bt[w] * mb[w])) / sd[w]
    for i, ti in enumerate(t):
        valid[ti] = n[w[i]]
        if np.isnan(a[ti]):
            code[ti] = UNPRICED
        elif not ok_cov[i]:
            code[ti] = COVERAGE
        elif flat_b[i] or flat_s[i] or not np.isfinite(zz[i]):
            code[ti] = ZERO_VARIANCE
        else:
            z[ti] = zz[i]
            beta[ti] = bt[w[i]]
    code[: fit_for[0]] = SHORT
    paired = np.nonzero(~bad)[0]
    first = int(paired[0]) if len(paired) else T
    short = _short_mask(first, lag, n_bars, T)
    code[short & ((code != UNPRICED) | (np.arange(T) < first))] = SHORT
    z[short] = np.nan
    beta[short] = np.nan
    return z, beta, valid, code


def simple_returns_pct(closes) -> np.ndarray:
    """Phase 08 simple returns (`conditions.bar_returns_pct`) on a grid: r[i] = close[i] / close[i - 1] - 1, in
    percent; NaN at i = 0 and wherever either close is missing, so a one-bar hole removes the two returns that touch
    it and never bridges the gap."""
    c = _f64(closes)
    out = np.full(len(c), np.nan)
    if len(c) > 1:
        with np.errstate(invalid="ignore", divide="ignore"):
            out[1:] = (c[1:] / c[:-1] - 1) * 100
    return out


def _masked_windows(v: np.ndarray, bad: np.ndarray, width: int):
    """Windows of `v` with the missing values as 0 and their mask: the NaN-aware reductions without the copies
    `np.nan*` makes per call. Every sum adds the same values in the same order as `np.nansum` on the NaN windows,
    so the results are bit for bit those of the `np.nan*` form (checked in `test_timeline_context.py`)."""
    return sliding_window_view(np.where(bad, 0.0, v), width), sliding_window_view(~bad, width)


def _centred(Z: np.ndarray, M: np.ndarray, n: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The window means (`np.nanmean`) and the centred values, 0 where a value is missing."""
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = Z.sum(axis=1) / n
    return mean, np.where(M, Z - mean[:, None], 0.0)


def _paired_moments(rl, rs, n_ret: int):
    rl, rs = _f64(rl), _f64(rs)
    bad = np.isnan(rl) | np.isnan(rs)
    X, M = _masked_windows(rl, bad, n_ret)
    Y, _ = _masked_windows(rs, bad, n_ret)
    n = M.sum(axis=1)
    _, dx = _centred(X, M, n)
    _, dy = _centred(Y, M, n)
    sxx, syy, sxy = (dx * dx).sum(axis=1), (dy * dy).sum(axis=1), (dx * dy).sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        flat_x = np.sqrt(sxx / (n - 1)) <= FLAT * np.maximum(1.0, np.abs(X).max(axis=1))
        flat_y = np.sqrt(syy / (n - 1)) <= FLAT * np.maximum(1.0, np.abs(Y).max(axis=1))
    return bad, n, sxx, syy, sxy, flat_x | flat_y


def _rolling_pair(rl, rs, n_ret: int, measure, moments=None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    T = len(rl)
    out, valid, code = np.full(T, np.nan), np.zeros(T, dtype=np.int64), _codes(T)
    if T < n_ret:
        code[:] = SHORT
        return out, valid, code
    bad, n, sxx, syy, sxy, flat = moments if moments is not None else _paired_moments(rl, rs, n_ret)
    with np.errstate(invalid="ignore", divide="ignore"):
        vals = measure(sxx, syy, sxy)
    for j in range(len(n)):
        t = j + n_ret - 1
        valid[t] = n[j]
        if bad[t]:
            code[t] = UNPRICED
        elif n[j] < need(n_ret) or n[j] < 2:
            code[t] = COVERAGE
        elif flat[j] or not np.isfinite(vals[j]):
            code[t] = ZERO_VARIANCE
        else:
            out[t] = vals[j]
    code[: n_ret - 1] = SHORT
    paired = np.nonzero(~bad)[0]
    first = int(paired[0]) if len(paired) else T
    short = _short_mask(first, 0, n_ret, T)
    code[short & ((code != UNPRICED) | (np.arange(T) < first))] = SHORT
    out[short] = np.nan
    return out, valid, code


def rolling_corr(rl, rs, n_ret: int, moments=None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """L1b `corr` (frozen 3.4, D2-6): Pearson correlation of the legs' paired simple returns over the `n_ret`
    returns ending at each bar; equal to Phase 08 `mean_pair_correlation([r_long, r_short])` on those values.
    `moments`: `_paired_moments(rl, rs, n_ret)` when the caller already has them (shared with `vol-ratio`)."""
    return _rolling_pair(rl, rs, n_ret, lambda sxx, syy, sxy: sxy / np.sqrt(sxx * syy), moments)


def rolling_vol_ratio(rl, rs, n_ret: int, moments=None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """L1b `vol-ratio`: Phase 08 `volatility(r_long) / volatility(r_short)` (sample sd, n - 1) on the paired
    returns of the window; `zero_variance` when either leg is flat (its log axis cannot take 0)."""
    return _rolling_pair(rl, rs, n_ret, lambda sxx, syy, sxy: np.sqrt(sxx / syy), moments)


def _strict_code(state: str) -> str:
    return SHORT if state == "not-enough-history" else NOT_COLLECTED


def rolling_average_distance(closes: ArrayLike, first: int, length: int = conditions.LENGTH
                             ) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[str], np.ndarray]:
    """`btc-vs-average` and the per-coin input of `share-above-average` (D2-5 a): at each bar, Phase 08
    `average_distance` over the `length` closes ending there. `first` is the index of the series' first stored bar
    on this grid (negative when it lies before the grid), so history is short exactly as Phase 08 `_history_short`
    says. Returns `(distance_pct, bars, codes, reasons, above)`; `above` is 1.0 / 0.0 where the close is above /
    not above its average, NaN where the value is missing."""
    c = _f64(closes)
    T = len(c)
    out, bars, code = np.full(T, np.nan), np.zeros(T, dtype=np.int64), _codes(T)
    above = np.full(T, np.nan)
    reasons = [""] * T
    for t in range(T):
        lo = t - length + 1
        if lo < first or lo < 0:
            stored = max(0, t - first + 1)
            code[t], reasons[t] = SHORT, f"{stored} of {length} bars stored"
            continue
        r = conditions.average_distance(c[lo:t + 1].tolist(), length)
        bars[t] = r.bars
        if r.state != "ok" or r.close is None or r.average is None:
            code[t], reasons[t] = _strict_code(r.state), r.reason
            continue
        out[t] = r.distance_pct
        above[t] = 1.0 if r.close > r.average else 0.0
    return out, bars, code, reasons, above


def rolling_relative(values: ArrayLike, first: int, lookback: int = conditions.LOOKBACK
                     ) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """`volume-relative` (D2-5 a, D2-8): at each bar, Phase 08 `relative_to_lookback` of the `lookback + 1` values
    ending there (the bar over the mean of the `lookback` before it). `first` as in `rolling_average_distance`.
    Returns `(ratio, codes, reasons)`."""
    v = _f64(values)
    T = len(v)
    out, code = np.full(T, np.nan), _codes(T)
    reasons = [""] * T
    for t in range(T):
        lo = t - lookback
        if lo < first or lo < 0:
            code[t], reasons[t] = SHORT, f"{max(0, t - first + 1)} of {lookback + 1} bars stored"
            continue
        m = conditions.relative_to_lookback(v[lo:t + 1].tolist(), lookback)
        if m.state != "ok":
            code[t], reasons[t] = _strict_code(m.state), m.reason
            continue
        out[t] = m.value
    return out, code, reasons


def share_series(aboves: Sequence[np.ndarray]) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """`share-above-average` per bar from each coin's `above` column (`rolling_average_distance`): Phase 08
    `share_above` counts. Returns `(share_pct, above, computable, left_out)`; the share is NaN where no coin is
    computable."""
    if not aboves:
        return np.array([]), np.array([], dtype=np.int64), np.array([], dtype=np.int64), np.array([], dtype=np.int64)
    m = np.vstack([_f64(x) for x in aboves])
    computable = np.sum(~np.isnan(m), axis=0)
    above = np.nansum(m, axis=0).astype(np.int64)
    with np.errstate(invalid="ignore", divide="ignore"):
        share = np.where(computable > 0, above / np.maximum(computable, 1) * 100, np.nan)
    return share, above, computable.astype(np.int64), (m.shape[0] - computable).astype(np.int64)


def index_series(r, r_anchor: float) -> np.ndarray:
    """`pair-ratio` (frozen 3.3, D2-2): `100 x R_t / R_anchor`; NaN where R_t is missing."""
    return 100 * _f64(r) / r_anchor


def change_series(p, p_anchor: float) -> np.ndarray:
    """`leg-changes`: `100 x (P_t / P_anchor - 1)` per leg; NaN where P_t is missing."""
    return 100 * (_f64(p) / p_anchor - 1)



# === tile builder (PLAN step 3; frozen 7.2, 10.2; D2-1 to D2-4, D2-7, D2-8, D2-15) ===================================

BTC_SERIES = "btc-reference"
BARS_PER_DAY = {"1h": 24, "4h": 6, "1d": 1}
Z_WINDOW_DAYS = (20, 60, 90)
Z_DEFAULT_DAYS = 60
L1B_WINDOW_DAYS = (20, 60)                                  # corr and vol-ratio window: 20 d default, 60 d option
L1B_DEFAULT_DAYS = 20                                       # (frozen 3.4, PLAN D2-8)
HEDGES = ("unit", "ols")
Z_FITS = ("same", "prior")                                  # `same` is the default (FZ-1)
ANCHORED = ("pair-ratio", "leg-changes")
TODAY_LIST = "today's coin list"
RETURN_TYPE = "simple returns"
DAY = pd.Timedelta(days=1)
_TILE = {"1h": re.compile(r"^(\d{4})-W(\d{2})$"), "4h": re.compile(r"^(\d{4})-(\d{2})$"),
         "1d": re.compile(r"^(\d{4})-Q([1-4])$")}
TILE_FORM = {"1h": "an ISO week like 2026-W50", "4h": "a month like 2026-12", "1d": "a quarter like 2026-Q4"}
_UNITS = {"pair-ratio": ("index, anchor = 100", "primary", "linear", 100.0),
          "leg-changes": ("percent", "primary", "linear", 0.0),
          "spread-standardized": ("z units", "primary", "linear", 0.0),
          "btc-vs-average": ("percent", "primary", "linear", 0.0),
          "share-above-average": ("percent of coins", "primary", "linear", None),
          "hedge-ratio": ("β", "strip", "linear", 1.0),
          "corr": ("correlation", "strip", "linear", 0.0),
          "vol-ratio": ("ratio", "strip", "log", 1.0),
          "volume-relative": ("ratio", "strip", "log", 1.0)}


class ContextInputError(ValueError):
    """A refused parameter; the message is plain text (a 422)."""


def tile_bounds(tile: str, tf: str) -> tuple[pd.Timestamp, pd.Timestamp]:
    """[start, end) of a calendar tile (frozen 7.2): 1h ISO weeks, 4h calendar months, 1d calendar quarters."""
    m = _TILE[tf].match(tile) if tf in _TILE else None
    if m is None:
        raise ContextInputError(f"At {tf} a tile is {TILE_FORM.get(tf, 'not defined')}; got {tile!r}.")
    y, k = int(m.group(1)), int(m.group(2))
    try:
        if tf == "1h":
            start = pd.Timestamp(datetime.fromisocalendar(y, k, 1)).tz_localize("UTC")
            return start, start + pd.Timedelta(days=7)
        if tf == "4h":
            start = pd.Timestamp(year=y, month=k, day=1, tz="UTC")
            return start, start + pd.DateOffset(months=1)
        start = pd.Timestamp(year=y, month=3 * k - 2, day=1, tz="UTC")
        return start, start + pd.DateOffset(months=3)
    except ValueError:
        raise ContextInputError(f"At {tf} a tile is {TILE_FORM[tf]}; got {tile!r}.") from None


def _iso(t) -> str:
    return pd.Timestamp(t).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def _isos(times) -> list[str]:
    """`_iso` of many instants at once."""
    if not len(times):
        return []
    return pd.DatetimeIndex(times).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ").tolist()


def _utc(t) -> str:
    return pd.Timestamp(t).tz_convert("UTC").strftime("%Y-%m-%d %H:%M UTC")


@dataclass(frozen=True)
class Leg:
    symbol: str
    coin_id: str


@dataclass(frozen=True)
class TileQuery:
    channels: tuple[str, ...]
    tf: str
    tile: str
    anchor: str | None = None
    legs: tuple[Leg, Leg] | None = None
    z_l: int = Z_DEFAULT_DAYS
    c_l: int = L1B_DEFAULT_DAYS
    hedge: str = "unit"
    z_fit: str = "same"
    asof: pd.Timestamp | None = None


def check_query(q: TileQuery) -> None:
    if not q.channels:
        raise ContextInputError("channels names at least one channel.")
    for k in q.channels:
        if k in RESERVED_CONTEXT_KEYS:
            raise ContextInputError(f"Channel {k} is reserved and not built.")
        if k not in CONTEXT_KEYS:
            raise ContextInputError(f"Unknown channel {k!r}; channels are {', '.join(CONTEXT_KEYS)}.")
    if q.tf not in BARS_PER_DAY:
        raise ContextInputError("tf is one of 1h, 4h, 1d.")
    if q.z_l not in Z_WINDOW_DAYS:
        raise ContextInputError("z_l is one of 20, 60, 90 (days).")
    if q.c_l not in L1B_WINDOW_DAYS:
        raise ContextInputError("c_l is one of 20, 60 (days).")
    if q.hedge not in HEDGES:
        raise ContextInputError("hedge is unit or ols.")
    if q.z_fit not in Z_FITS:
        raise ContextInputError("z_fit is same or prior.")
    tile_bounds(q.tile, q.tf)


def resolve_context_anchor(anchor: str | None, now: datetime, asof: pd.Timestamp | None) -> anchors.AnchorResolved:
    """D2-1: resolved once on the 1h grid; under `asof` against `now = asof`, and a custom anchor after `asof` is
    refused. Raises `AnchorError` (kind `bad`) with plain text."""
    if asof is not None and anchor is not None and anchors._INSTANT.match(anchor):
        try:
            raw = pd.Timestamp(anchor).tz_convert("UTC")
        except (ValueError, OverflowError):
            raw = None
        if raw is not None and raw > asof:
            raise AnchorError("bad", "the anchor is after the 'as known on' time")
    return anchors.resolve_anchor(anchor, "1h", asof if asof is not None else now)


# --- tile cache (D2-15: its own instance of the `screen.cached` pattern, bounded, thread-safe) ---------------------

class TileCache:
    """Finished tiles keyed by the full tile key (FZ-2: `z_fit` included) and the bar-store fingerprints of every
    series read; at most `max_entries` tiles, least recently used dropped; an entry older than `ttl_s` is computed
    again; one lock per key so concurrent first requests compute once."""

    def __init__(self, max_entries: int = 256, ttl_s: float = 300.0, clock: Callable[[], float] = time.monotonic):
        self.max_entries, self.ttl_s, self.clock = max_entries, ttl_s, clock
        self._entries: OrderedDict = OrderedDict()
        self._locks: dict = {}
        self._guard = threading.Lock()

    def clear(self) -> None:
        with self._guard:
            self._entries.clear()
            self._locks.clear()

    def __len__(self) -> int:
        with self._guard:
            return len(self._entries)

    def peek(self, key: tuple):
        """The live entry for `key`, or None (no compute)."""
        with self._guard:
            hit = self._entries.get(key)
            if hit is not None and self.clock() - hit[0] < self.ttl_s:
                self._entries.move_to_end(key)
                return hit[1]
        return None

    def put(self, key: tuple, value) -> None:
        with self._guard:
            self._entries[key] = (self.clock(), value)
            self._entries.move_to_end(key)
            while len(self._entries) > self.max_entries:
                old, _ = self._entries.popitem(last=False)
                self._locks.pop(old, None)

    def get(self, key: tuple, compute: Callable[[], object]):
        with self._guard:
            lock = self._locks.setdefault(key, threading.Lock())
        with lock:
            with self._guard:
                hit = self._entries.get(key)
                if hit is not None and self.clock() - hit[0] < self.ttl_s:
                    self._entries.move_to_end(key)
                    return hit[1]
            value = compute()
            with self._guard:
                self._entries[key] = (self.clock(), value)
                self._entries.move_to_end(key)
                while len(self._entries) > self.max_entries:
                    old, _ = self._entries.popitem(last=False)
                    self._locks.pop(old, None)
            return value


TILES = TileCache()
BARS = TileCache(64, 300.0)
"""Whole-history leg and coin bar reads shared by every tile of a tier (one parquet scan per series instead of one
per tile); keyed like the tiles by the read's upper bound and the bar-store fingerprints."""
_HISTORY_FROM = pd.Timestamp("2009-01-01", tz="UTC")


def _stat(p) -> tuple[int, int]:
    try:
        st = os.stat(p)
    except OSError:
        return 0, 0
    return st.st_mtime_ns, st.st_size


def fingerprints(coin_ids: list[str], intervals: tuple[str, ...], *,
                 also: Mapping[str, Sequence[str]] | None = None) -> tuple:
    """The bar-store fingerprint of every series a tile reads (frozen 10.2): the name, mtime and size of each
    partition file of the coin's primary series and of its conversion series, the source status files and the two
    registries. A collector write changes it, so a stale tile is never served. `also`: more coins for one interval
    each (e.g. the daily bars of the coins with an unlock), in the same pass over the registries."""
    rows = sources.load()
    reg = identity.load_registry(rows)
    tail = [_stat(identity.path()), _stat(sources.path())]
    return _fingerprint(rows, reg, coin_ids, intervals, also, tail, {})


def fingerprints_each(coin_ids: list[str], intervals: tuple[str, ...]) -> dict[str, tuple]:
    """`fingerprints([c], intervals)` for each coin, from one registry load and one stat per path."""
    rows = sources.load()
    reg = identity.load_registry(rows)
    tail = [_stat(identity.path()), _stat(sources.path())]
    seen: dict = {}
    return {c: _fingerprint(rows, reg, [c], intervals, None, tail, seen) for c in dict.fromkeys(coin_ids)}


def _fingerprint(rows, reg, coin_ids, intervals, also, tail: list, seen: dict) -> tuple:
    def stat(p):
        if p not in seen:
            seen[p] = _stat(p)
        return seen[p]
    out: list = []
    sids: set[str] = set()
    work = [(interval, coin_ids) for interval in dict.fromkeys(bar_store._base(i) for i in intervals)]
    work += [(bar_store._base(i), list(ids)) for i, ids in (also or {}).items() if ids]
    for interval, ids in work:
        refs: set[str] = set()
        for cid in dict.fromkeys(ids):
            p = bar_store._plan(cid, interval, reg, rows)
            if p.mkt is not None and p.mkt.quote in usd_conversion.REFERENCE_FOR_QUOTE:
                refs.add(usd_conversion.REFERENCE_FOR_QUOTE[p.mkt.quote])
            sids.update([p.sid] if p.sid else [])
            out.append((cid, interval, tuple((f.name, *stat(f)) for f in p.files)))
        for ref in sorted(refs):
            p = bar_store._plan(ref, interval, reg, rows)
            sids.update([p.sid] if p.sid else [])
            out.append((ref, interval, tuple((f.name, *stat(f)) for f in p.files)))
    out += [(s, stat(sources.status_path(s))) for s in sorted(sids)]
    out += tail
    return tuple(out)


# --- one coin on a grid --------------------------------------------------------------------------------------------

@dataclass
class _Series:
    close: np.ndarray                                   # US-dollar close per grid bar
    native: np.ndarray                                  # native close (a missing US-dollar close with it: conversion)
    volume: np.ndarray                                  # US-dollar volume
    first: int                                          # index of the series' first stored bar on the grid
    state: str
    prov: str | None
    sids: tuple[str, ...] = ()                          # the source ids read: the market's and its conversion's


def _on_grid(s: bar_store.UsdBarSeries | None, grid: pd.DatetimeIndex, rows) -> _Series:
    n = len(grid)

    def empty(first: int, state: str) -> _Series:
        return _Series(np.full(n, np.nan), np.full(n, np.nan), np.full(n, np.nan), first, state, None, sids)
    sids = () if s is None else tuple(x for x in (s.source_id, getattr(s.prov, "fx_source_id", None)) if x)
    if s is None:
        return empty(n, "no-market-data-source")
    step = pd.Timedelta(seconds=bar_store.STEP_S[s.interval])
    first = n if s.first_bar is None else int((s.first_bar - grid[0]) // step)
    if s.market is None or s.state not in CARRIES_VALUE:
        return empty(n, s.state)
    label = rows[s.source_id].label if s.source_id in rows else s.source_id
    prov = f"{label} {s.market.market}"
    if s.frame.empty:
        return _Series(np.full(n, np.nan), np.full(n, np.nan), np.full(n, np.nan), first, s.state, prov, sids)
    f = s.frame.drop_duplicates("ts_open").set_index("ts_open")

    def col(c: str) -> np.ndarray:
        if c not in f:
            return np.full(n, np.nan)
        return pd.to_numeric(f[c], errors="coerce").reindex(grid).to_numpy(dtype="float64")
    return _Series(col("close_usd"), col("close"), col("volume_usd"), first, s.state, prov, sids)


def _state(states: list[str]) -> str:
    if "source-unavailable" in states:
        return "source-unavailable"
    if "stale" in states:
        return "stale"
    bad = [s for s in states if s not in CARRIES_VALUE]
    return bad[0] if bad else "ok"


def _read(ids: list[str], tf: str, hi, now) -> dict[str, bar_store.UsdBarSeries]:
    """Every stored bar of `ids` opening before `hi` (a bar close, so no bar closes after it). Callers put the bars on
    their own grid, so one read serves every tile up to that close."""
    ids = [c for c in dict.fromkeys(ids) if c]
    if not ids:
        return {}
    hi = pd.Timestamp(hi)
    key = (tuple(ids), tf, hi.value, str(cache.cache_root()), fingerprints(ids, (tf,)))
    return BARS.get(key, lambda: bar_store.read_usd_bars_many(ids, tf, _HISTORY_FROM, hi, now=now))


def _phrase(code: str | None, **kw) -> str:
    if code is None:
        return ""
    try:
        return PHRASES[code].format(**kw)
    except KeyError:
        return PHRASES[code]


# --- a grid with its tile window -----------------------------------------------------------------------------------

@dataclass
class _Grid:
    """Bars opening on `grid` (lookback included); `keep` marks the bars whose close falls in the tile and at or
    before the cap (live: the newest closed bar; under `asof`: the last bar closed at or before it)."""
    grid: pd.DatetimeIndex
    step: pd.Timedelta
    keep: np.ndarray
    times: list[pd.Timestamp]
    old: np.ndarray                                     # bars older than the 1h retention (1h and 4h only)

    @classmethod
    def make(cls, tf: str, start: pd.Timestamp, end: pd.Timestamp, look: int, cap: pd.Timestamp, now) -> "_Grid":
        step = pd.Timedelta(seconds=bar_store.STEP_S[tf])
        grid = pd.date_range(start - look * step, end - step, freq=step)
        closes = grid + step
        keep = np.asarray((closes > start) & (closes <= end) & (closes <= cap))
        keep_ret = bar_store.RETENTION["1h"]
        old = np.asarray(grid < pd.Timestamp(now).tz_convert("UTC") - keep_ret) if tf in ("1h", "4h") and keep_ret \
            else np.zeros(len(grid), dtype=bool)
        return cls(grid, step, keep, list(closes[keep]), old)


@dataclass
class _Points:
    times: list[pd.Timestamp]
    values: np.ndarray
    codes: np.ndarray
    phrases: list[str]


def _points(g: _Grid, values, codes, phrases) -> _Points:
    codes = np.asarray(codes, dtype=object).copy()
    phrases = list(phrases)
    for i in np.nonzero(g.old)[0]:
        codes[i], phrases[i] = NOT_RETAINED, PHRASES[NOT_RETAINED]
    return _Points(list(g.times), np.asarray(values, dtype="float64")[g.keep], codes[g.keep],
                   [p for p, k in zip(phrases, g.keep) if k])


def _whole(code: str, times: list[pd.Timestamp], **kw) -> _Points:
    n = len(times)
    return _Points(list(times), np.full(n, np.nan), np.full(n, code, dtype=object), [_phrase(code, **kw)] * n)


def _line(key: str, label: str, pts: _Points, tile_start: pd.Timestamp, state: str, prov: str | None, *,
          reason: str | None = None, note: str | None = None, sources: Sequence[str] = ()) -> ContextLine:
    """Values (None in gaps) and the gap runs, each from the previous point's time (or the tile start) to the last
    point of the run."""
    vals: list[float | None] = []
    gaps: list[ContextGap] = []
    run: list | None = None                             # [code, phrase, start, end] (ISO strings)
    times = _isos(pts.times)
    prev = _iso(tile_start)
    ok = np.isfinite(pts.values)
    for t, v, good, c, ph in zip(times, pts.values.tolist(), ok.tolist(), pts.codes, pts.phrases):
        if c is None and good:
            vals.append(v)
            if run:
                gaps.append(ContextGap(start=run[2], end=run[3], reason_code=run[0], phrase=run[1]))
                run = None
        else:
            vals.append(None)
            code = c if c is not None else ZERO_VARIANCE
            if run and run[0] == code and run[1] == ph:
                run[3] = t
            else:
                if run:
                    gaps.append(ContextGap(start=run[2], end=run[3], reason_code=run[0], phrase=run[1]))
                run = [code, ph, prev, t]
        prev = t
    if run:
        gaps.append(ContextGap(start=run[2], end=run[3], reason_code=run[0], phrase=run[1]))
    return ContextLine(key=key, label=label, times=times, values=vals, gaps=gaps, state=state,
                       reason=reason, prov=prov, label_note=note, sources=list(dict.fromkeys(sources)))


def _channel(key: str, lines: list[ContextLine], window: str, extra: dict | None = None) -> ContextChannel:
    unit, axis, scale, ref = _UNITS[key]
    return ContextChannel(key=key, family="co-movement" if key in L1B_KEYS else "context", unit=unit, axis=axis,
                          scale=scale, reference=ref, window=window, lines=lines, extra=extra or {})


def _leg_codes(series: list[tuple[_Series, Leg]], n: int) -> tuple[np.ndarray, list[str]]:
    """Per bar: why a value of these legs is missing (the first leg without a US-dollar close names it)."""
    codes, phrases = _codes(n), [""] * n
    todo = np.ones(n, dtype=bool)                       # no earlier leg has named this bar yet
    for s, leg in series:
        miss = todo & np.isnan(s.close[:n])
        conv = miss & ~np.isnan(s.native[:n])
        for code, m in ((CONVERSION, conv), (UNPRICED, miss & ~conv)):
            idx = np.nonzero(m)[0]
            if len(idx):
                ph = _phrase(code, leg=leg.symbol)
                codes[idx] = code
                for i in idx.tolist():
                    phrases[i] = ph
        todo &= ~miss
    return codes, phrases


def _with_leg_codes(codes: np.ndarray, leg_codes: np.ndarray, leg_ph: list[str], **kw) -> tuple[np.ndarray, list]:
    """A helper's `context_leg_unpriced` reads the bar's own reason (a conversion gap or the unpriced leg)."""
    codes = codes.copy()
    m = (codes == UNPRICED) & np.array([c is not None for c in leg_codes])
    codes[m] = leg_codes[m]
    memo: dict = {}

    def phrase(c):
        if c not in memo:
            memo[c] = _phrase(c, **kw)
        return memo[c]
    return codes, [leg_ph[i] if mi else phrase(c) for i, (mi, c) in enumerate(zip(m.tolist(), codes))]


def _not_collected(pts_codes: np.ndarray, closes: list[pd.Timestamp], step: pd.Timedelta, phrases: list[str]
                   ) -> list[str]:
    """A `context_not_collected` run states its dates (frozen 7.4)."""
    out = list(phrases)
    i = 0
    while i < len(pts_codes):
        if pts_codes[i] == NOT_COLLECTED:
            j = i
            while j + 1 < len(pts_codes) and pts_codes[j + 1] == NOT_COLLECTED:
                j += 1
            ph = PHRASES[NOT_COLLECTED].format(start=_utc(closes[i] - step), end=_utc(closes[j]))
            out[i:j + 1] = [ph] * (j - i + 1)
            i = j + 1
        else:
            i += 1
    return out


# --- the tile ------------------------------------------------------------------------------------------------------

def build_context_tile(q: TileQuery, now: datetime, *, universe: universe_data.PairUniverse | None = None
                       ) -> ContextSeriesResponse:
    """One calendar tile of the requested channels (frozen 7.2), cached (D2-15). The request's own facts are set on
    every call, as on every other route: the `sources` rows read fresh (a cached tile never carries an old source
    state), `generated_at` and the chart health's `as_of`. Raises `ContextInputError` and `AnchorError`."""
    check_query(q)
    resolved = resolve_context_anchor(q.anchor, now, q.asof)
    clock = q.asof if q.asof is not None else now
    want = set(q.channels)
    pu = universe
    if "share-above-average" in want and pu is None:
        pu = universe_data.load(pd.Timestamp(now).date())
    coin_ids = [c.coin_id for c in pu.coins if c.coin_id] if "share-above-average" in want and pu is not None else []
    leg_ids = [q.legs[0].coin_id, q.legs[1].coin_id] if q.legs else []
    fp_ids = list(dict.fromkeys([*leg_ids, *coin_ids, *([BTC_SERIES] if "btc-vs-average" in want else [])]))
    key = (tuple(sorted(want)), tuple(leg_ids), q.tf, q.tile,
           resolved.instant.value if want & set(ANCHORED) else None, q.z_l, q.c_l, q.hedge, q.z_fit,
           None if q.asof is None else q.asof.value, anchors.newest_close(q.tf, clock).value,
           anchors.newest_close("1d", clock).value, tuple(coin_ids), str(cache.cache_root()),
           fingerprints(fp_ids, (q.tf, "1d", "1h")))
    resp, covered, total = TILES.get(key, lambda: _compute(q, resolved, now, coin_ids))
    health = resp.chart_health.model_copy(update={"as_of": _iso(now)}) if resp.chart_health is not None else None
    return resp.model_copy(update={"sources": sources.status_rows(total=total, covered=covered, now=now),
                                   "generated_at": _iso(now), "chart_health": health})


def _compute(q: TileQuery, resolved: anchors.AnchorResolved, now: datetime, coin_ids: list[str]
             ) -> tuple[ContextSeriesResponse, dict[str, int], int]:
    start, end = tile_bounds(q.tile, q.tf)
    clock = q.asof if q.asof is not None else now
    cap = anchors.newest_close(q.tf, clock)
    rows = sources.load()
    want = set(q.channels)
    bpd = BARS_PER_DAY[q.tf]
    n_z, n_ret = q.z_l * bpd, q.c_l * bpd
    look = max(n_z + 1 if want & {"spread-standardized", "hedge-ratio"} else 0,
               n_ret + 1 if want & {"corr", "vol-ratio"} else 0)
    g = _Grid.make(q.tf, start, end, look, cap, now)
    states: list[str] = []
    read: dict[str, bar_store.UsdBarSeries] = {}
    channels: list[ContextChannel] = []
    tier = None
    if q.legs and want - {"btc-vs-average", "share-above-average", "volume-relative"}:
        got = _read([q.legs[0].coin_id, q.legs[1].coin_id], q.tf, cap, now)
        read.update(got)
        tier = (_on_grid(got.get(q.legs[0].coin_id), g.grid, rows), _on_grid(got.get(q.legs[1].coin_id), g.grid, rows))
    anchor_ok = anchors.retention_ok(resolved, now)
    if want & set(ANCHORED):
        channels += _anchored(q, resolved, anchor_ok, start, end, cap, g, tier, now, states)
    if want & {"spread-standardized", "hedge-ratio"}:
        channels += _spread(q, start, g, tier, n_z, states)
        if "spread-standardized" in want and q.legs and start < cap <= end:
            _attach_z_hist(q, channels, anchors.newest_close("1d", clock), rows, now)
    if want & {"corr", "vol-ratio"}:
        channels += _returns(q, start, g, tier, n_ret, states)
    if want & {"volume-relative", "btc-vs-average", "share-above-average"}:
        dcap = anchors.newest_close("1d", clock)
        dlook = conditions.LENGTH if want & {"btc-vs-average", "share-above-average"} else conditions.LOOKBACK
        d = _Grid.make("1d", start, end, dlook, dcap, now)          # tiles start at 00:00 UTC on every tier
        ids = ([q.legs[0].coin_id, q.legs[1].coin_id] if q.legs and "volume-relative" in want else []) \
            + ([BTC_SERIES] if "btc-vs-average" in want else []) + coin_ids
        got = _read(ids, "1d", dcap, now)
        read.update({k: v for k, v in got.items() if k not in read})
        if "volume-relative" in want:
            channels.append(_volume(q, start, d, got, rows, states))
        if "btc-vs-average" in want:
            channels.append(_btc(start, d, got.get(BTC_SERIES), rows, states))
        if "share-above-average" in want:
            channels.append(_share(start, d, coin_ids, got, rows, states))
    order = {k: i for i, k in enumerate(CONTEXT_KEYS)}
    channels.sort(key=lambda c: order[c.key])
    return _response(q, resolved, anchor_ok, start, end, cap, channels, states, read, now, rows)


def _anchored(q: TileQuery, resolved, anchor_ok: bool, start, end, cap, g: _Grid, tier, now, states
              ) -> list[ContextChannel]:
    a = resolved.instant
    want = [k for k in ANCHORED if k in q.channels]
    window = f"anchor {_utc(a)} · {q.tf} bars"
    if q.legs is None or not anchor_ok:
        code = NO_LEGS if q.legs is None else NOT_RETAINED
        reason = None if q.legs is None else f"anchor {_utc(a)}"
        return [_channel(k, [_line("ratio" if k == "pair-ratio" else "legs", k, _whole(code, g.times), start,
                                   "unavailable-input", None, reason=reason)], window) for k in want]
    legs = q.legs
    newest_1h = anchors.newest_close("1h", q.asof if q.asof is not None else now)
    anc = _read([legs[0].coin_id, legs[1].coin_id], "1h", max(newest_1h, a + pd.Timedelta(hours=1)), now)
    p0: list[float | None] = []
    for leg in legs:
        s = anc.get(leg.coin_id)
        f = s.frame if s is not None and not s.frame.empty else None
        v = f.loc[f["ts_open"] == a, "open_usd"] if f is not None else pd.Series(dtype="float64")
        p0.append(float(v.iloc[0]) if len(v) and pd.notna(v.iloc[0]) and float(v.iloc[0]) != 0 else None)
    sl, ss = tier
    st = _state([sl.state, ss.state])
    states.append(st)
    prov = ", ".join(p for p in (sl.prov, ss.prov) if p) or None
    seam_here = start < a <= end and a <= cap

    def seam(pts: _Points, value: float) -> _Points:
        """D2-2: the point at t = anchor is the anchor value from the anchor bar's opens; it replaces the close of
        the bar ending at the anchor, or is inserted where no bar of this tier ends there."""
        if not seam_here:
            return pts
        if a in pts.times:
            i = pts.times.index(a)
            pts.values[i], pts.codes[i], pts.phrases[i] = value, None, ""
            return pts
        i = int(np.searchsorted(np.array([t.value for t in pts.times], dtype=np.int64), a.value))
        return _Points(pts.times[:i] + [a] + pts.times[i:], np.insert(pts.values, i, value),
                       np.insert(pts.codes, i, None), pts.phrases[:i] + [""] + pts.phrases[i:])

    def no_anchor_bar(sym: str) -> tuple[_Points, str]:
        return _whole(UNPRICED, g.times, leg=sym), f"{sym}: no bar at the anchor {_utc(a)}"
    out: list[ContextChannel] = []
    if "pair-ratio" in want:
        label = f"{legs[0].symbol} / {legs[1].symbol}"
        if p0[0] is None or p0[1] is None:
            pts, why = no_anchor_bar(legs[0].symbol if p0[0] is None else legs[1].symbol)
            line = _line("ratio", label, pts, start, st, prov, reason=why, sources=sl.sids + ss.sids)
        else:
            codes, ph = _leg_codes([(sl, legs[0]), (ss, legs[1])], len(g.grid))
            with np.errstate(invalid="ignore", divide="ignore"):
                vals = index_series(sl.close / ss.close, p0[0] / p0[1])
            line = _line("ratio", label, seam(_points(g, vals, codes, ph), 100.0), start, st, prov,
                         sources=sl.sids + ss.sids)
        out.append(_channel("pair-ratio", [line], window))
    if "leg-changes" in want:
        lines = []
        for role, s, leg, p in (("long", sl, legs[0], p0[0]), ("short", ss, legs[1], p0[1])):
            if p is None:
                pts, why = no_anchor_bar(leg.symbol)
                lines.append(_line(role, leg.symbol, pts, start, s.state, s.prov, reason=why, sources=s.sids))
                continue
            codes, ph = _leg_codes([(s, leg)], len(g.grid))
            lines.append(_line(role, leg.symbol, seam(_points(g, change_series(s.close, p), codes, ph), 0.0), start,
                               s.state, s.prov, sources=s.sids))
        out.append(_channel("leg-changes", lines, window))
    return out


def _spread(q: TileQuery, start, g: _Grid, tier, n_z: int, states) -> list[ContextChannel]:
    want = [k for k in ("spread-standardized", "hedge-ratio") if k in q.channels]
    windows = {"spread-standardized": f"{q.z_l} d · {q.tf} bars · {q.hedge} hedge · {q.z_fit} fit",
               "hedge-ratio": f"{q.z_l} d · {q.tf} bars · same fit"}
    keys = {"spread-standardized": "z", "hedge-ratio": "beta"}
    if q.legs is None:
        return [_channel(k, [_line(keys[k], k, _whole(NO_LEGS, g.times), start, "unavailable-input", None)],
                         windows[k]) for k in want]
    legs = q.legs
    sl, ss = tier
    st = _state([sl.state, ss.state])
    states.append(st)
    prov = ", ".join(p for p in (sl.prov, ss.prov) if p) or None
    with np.errstate(divide="ignore", invalid="ignore"):
        la, lb = np.log(sl.close), np.log(ss.close)
    leg_codes, leg_ph = _leg_codes([(sl, legs[0]), (ss, legs[1])], len(g.grid))
    out = []
    for key in want:
        hedge, fit = (q.hedge, q.z_fit) if key == "spread-standardized" else ("ols", "same")
        z, beta, valid, codes = rolling_spread(la, lb, n_z, hedge, fit)
        codes, ph = _with_leg_codes(codes, leg_codes, leg_ph, days=q.z_l)
        values = z if key == "spread-standardized" else beta
        extra = {"bars_used": [int(v) for v in valid[g.keep]], "bars_expected": n_z, "window_days": q.z_l}
        if key == "spread-standardized":
            extra.update(beta=[float(v) if np.isfinite(v) else None for v in beta[g.keep]], hedge=q.hedge,
                         z_fit=q.z_fit)
        label = f"{legs[0].symbol} vs {legs[1].symbol}" if key == "spread-standardized" else "β"
        out.append(_channel(key, [_line(keys[key], label, _points(g, values, codes, ph), start, st, prov,
                                        sources=sl.sids + ss.sids)],
                            windows[key], extra))
    return out


def _attach_z_hist(q: TileQuery, channels: list[ContextChannel], dcap, rows, now) -> None:
    """`z_hist` (UI-32, D-C-6) in the spread channel's `extra` of the tile that holds the newest close: the pair's daily
    z over the trailing 365 days at the request's `z_l`, `hedge` and `z_fit`, from the legs' own 1d bars."""
    legs = q.legs
    g = _Grid.make("1d", dcap, dcap, Z_HIST_DAYS + q.z_l + 1, dcap, now)
    got = _read([legs[0].coin_id, legs[1].coin_id], "1d", dcap, now)
    sl, ss = (_on_grid(got.get(leg.coin_id), g.grid, rows) for leg in legs)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = daily_z(np.log(sl.close), np.log(ss.close), q.z_l, q.hedge, q.z_fit)
    for ch in channels:
        if ch.key == "spread-standardized":
            ch.extra["z_hist"] = ZHist(**z_histogram(z))


def _returns(q: TileQuery, start, g: _Grid, tier, n_ret: int, states) -> list[ContextChannel]:
    window = f"{q.c_l} d · {q.tf} bars · {RETURN_TYPE}"
    want = [k for k in ("corr", "vol-ratio") if k in q.channels]
    if q.legs is None:
        return [_channel(k, [_line(k, f"{k} · {window}", _whole(NO_LEGS, g.times), start, "unavailable-input",
                                   None)], window) for k in want]
    legs = q.legs
    sl, ss = tier
    st = _state([sl.state, ss.state])
    states.append(st)
    prov = ", ".join(p for p in (sl.prov, ss.prov) if p) or None
    rl, rs = simple_returns_pct(sl.close), simple_returns_pct(ss.close)
    leg_codes, leg_ph = _leg_codes([(sl, legs[0]), (ss, legs[1])], len(g.grid))
    moments = _paired_moments(rl, rs, n_ret) if len(rl) >= n_ret else None    # computed once for both channels
    out = []
    for key in want:
        vals, valid, codes = (rolling_corr if key == "corr" else rolling_vol_ratio)(rl, rs, n_ret, moments)
        codes, ph = _with_leg_codes(codes, leg_codes, leg_ph, days=q.c_l)
        extra = {"bars_used": [int(v) for v in valid[g.keep]], "bars_expected": n_ret, "window_days": q.c_l,
                 "return_type": RETURN_TYPE}
        out.append(_channel(key, [_line(key, f"{key} · {window}", _points(g, vals, codes, ph), start, st, prov,
                                        sources=sl.sids + ss.sids)],
                            window, extra))
    return out


def _volume(q: TileQuery, start, d: _Grid, got, rows, states) -> ContextChannel:
    window = f"day over the {conditions.LOOKBACK} days before · 1d bars"
    if q.legs is None:
        return _channel("volume-relative", [_line("volume", "volume", _whole(NO_LEGS, d.times), start,
                                                  "unavailable-input", None)], window)
    lines = []
    closes = list(d.grid + DAY)
    for role, leg in (("long", q.legs[0]), ("short", q.legs[1])):
        s = _on_grid(got.get(leg.coin_id), d.grid, rows)
        states.append(s.state)
        vals, codes, reasons = rolling_relative(s.volume, s.first)
        ph = _not_collected(codes, closes, DAY, [_phrase(c, days=conditions.LOOKBACK + 1) for c in codes])
        why = next((r for r, k in zip(reasons, d.keep) if k and r), None)
        lines.append(_line(role, leg.symbol, _points(d, vals, codes, ph), start, s.state, s.prov, reason=why,
                           sources=s.sids))
    return _channel("volume-relative", lines, window)


def _btc(start, d: _Grid, series, rows, states) -> ContextChannel:
    s = _on_grid(series, d.grid, rows)
    states.append(s.state)
    vals, bars, codes, reasons, _ = rolling_average_distance(s.close, s.first)
    ph = _not_collected(codes, list(d.grid + DAY), DAY, [_phrase(c, days=conditions.LENGTH) for c in codes])
    why = next((r for r, k in zip(reasons, d.keep) if k and r), None)
    line = _line("distance", "BTC vs its 200-day average", _points(d, vals, codes, ph), start, s.state, s.prov,
                 reason=why, sources=s.sids)
    return _channel("btc-vs-average", [line], f"{conditions.LENGTH} bars · 1d bars",
                    {"bars_used": [int(b) for b in bars[d.keep]]})


def _share(start, d: _Grid, coin_ids: list[str], got, rows, states) -> ContextChannel:
    n = len(d.grid)
    cols, used, sids = [], [], []
    for cid in coin_ids:
        s = _on_grid(got.get(cid), d.grid, rows)
        used.append(s.state)
        sids += s.sids
        cols.append(rolling_average_distance(s.close, s.first)[4])
    if cols:
        share, above, computable, left_out = share_series(cols)
    else:
        share, above, computable, left_out = (np.full(n, np.nan), np.zeros(n, np.int64), np.zeros(n, np.int64),
                                              np.zeros(n, np.int64))
    codes = np.array([SHORT if np.isnan(v) else None for v in share], dtype=object)
    ph = [_phrase(c, days=conditions.LENGTH) for c in codes]
    st = _state([x for x in used if x in CARRIES_VALUE] or ["ok"])
    states.append(st)
    line = _line("share", "coins above their 200-day average", _points(d, share, codes, ph), start, st, None,
                 note=TODAY_LIST, sources=sids)
    return _channel("share-above-average", [line], f"{conditions.LENGTH} bars · 1d bars · {TODAY_LIST}",
                    {"above": [int(v) for v in above[d.keep]], "computable": [int(v) for v in computable[d.keep]],
                     "left_out": [int(v) for v in left_out[d.keep]], "coins": len(coin_ids), "label_note": TODAY_LIST})


def _response(q: TileQuery, resolved, anchor_ok: bool, start, end, cap, channels, states, read, now, rows
              ) -> tuple[ContextSeriesResponse, dict[str, int], int]:
    """The tile with the per-source covered counts and the series total its `sources` rows are built from."""
    failed = [s for s in states if s == "source-unavailable"]
    not_ok = [s for s in states if s != "ok"]
    word = "unavailable" if states and len(failed) == len(states) else "warning" if not_ok else "ok"
    health = chart_health_for_status(word, source="pair_trading_timeline_context", as_of=_iso(now),
                                     reasons=list(dict.fromkeys(not_ok)))
    covered: dict[str, int] = {}
    for s in read.values():
        if s.market is not None and s.state in CARRIES_VALUE and s.source_id:
            covered[s.source_id] = covered.get(s.source_id, 0) + 1
    total = max(len(read), 1)
    resp = ContextSeriesResponse(
        tf=q.tf, tile=q.tile, tile_start=_iso(start), tile_end=_iso(end),
        asof=None if q.asof is None else _iso(q.asof), newest_close=_iso(cap),
        anchor_resolved=ContextAnchor(instant=_iso(resolved.instant), kind=resolved.kind, requested=resolved.requested,
                                      rounded=resolved.rounded, tf="1h", retained=anchor_ok),
        channels=channels, generated_at=_iso(now),
        sources=sources.status_rows(total=total, covered=covered, now=now, rows=rows),
        chart_health=health)
    return resp, covered, total
