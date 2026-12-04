"""Derived volatility series from closed daily OHLC bars (RFC-002 Stage 3). Pure.

Trailing only, closed bars only. Every window is a run of consecutive UTC calendar
days ending on the day itself, never "the last N rows that exist":

    day_range        (high - low) / close * 100                       1 bar
    dist_30d_high    (close / max(high, 30 days) - 1) * 100           30 bars
    rv10             stdev(ddof=1) of 10 daily log returns * sqrt(365)   11 closes
    vol_ratio_10_30  rv10 / rv30 (rv30: 30 log returns)                31 closes
    atr14            mean of 14 true ranges / close * 100              15 bars

`rv10` is a decimal fraction (1.9194 = 191.94 % a year); the ratio has no unit; the
other three are percentage points. Nothing is rounded here.

Per series, the first computable day is the first day whose whole window exists.
Earlier days are not returned (the series reader shows them as `not-started`,
VA-38). From that day on, a day whose window has a hole is returned without a value
and with reason `input-gap`. There is no partial-window substitute.
"""
from __future__ import annotations

import datetime as dt
import math
from collections.abc import Iterable
from dataclasses import dataclass

from api.analytics.perp.reduce import DayValue

UTC = dt.timezone.utc
REASON_INPUT_GAP = "input-gap"
ORIGIN_DERIVED = "derived"
ANNUALISATION_DAYS = 365
# Consecutive closed days a value needs, the day itself included.
WINDOW_DAYS = {
    "day_range": 1,
    "dist_30d_high": 30,
    "rv10": 11,
    "vol_ratio_10_30": 31,
    "atr14": 15,
}
SERIES_IDS = tuple(WINDOW_DAYS)

_DAY = dt.timedelta(days=1)


@dataclass(frozen=True)
class Bar:
    high: float
    low: float
    close: float


def _valid(bar: Bar) -> bool:
    numbers = (bar.high, bar.low, bar.close)
    return all(isinstance(n, (int, float)) and math.isfinite(n) for n in numbers) \
        and bar.low > 0 and bar.close > 0 and bar.high >= bar.low


def closed_bars(
    rows: Iterable[tuple[dt.datetime, float, float, float]], today: dt.date
) -> dict[dt.date, Bar]:
    """`(timestamp, high, low, close)` rows keyed by UTC day.

    A bar stamped on or after today's 00:00 UTC (the forming day) is dropped before
    anything is calculated. An invalid bar is dropped too, which leaves a hole.
    """
    cutoff = dt.datetime.combine(today, dt.time(0), tzinfo=UTC)
    out: dict[dt.date, Bar] = {}
    for stamp, high, low, close in rows:
        if not isinstance(stamp, dt.datetime) or stamp.tzinfo is None:
            continue
        when = stamp.astimezone(UTC)
        if when >= cutoff:
            continue
        try:
            bar = Bar(float(high), float(low), float(close))
        except (TypeError, ValueError):
            continue
        if _valid(bar):
            out[when.date()] = bar
    return out


def _window(bars: dict[dt.date, Bar], day: dt.date, size: int) -> list[Bar]:
    return [bars[day - _DAY * offset] for offset in range(size - 1, -1, -1)]


def realised_volatility(closes: list[float], ddof: int = 1) -> float:
    """Standard deviation of the daily log returns of `closes`, annualised with sqrt(365)."""
    returns = [math.log(b / a) for a, b in zip(closes, closes[1:])]
    mean = math.fsum(returns) / len(returns)
    variance = math.fsum((r - mean) ** 2 for r in returns) / (len(returns) - ddof)
    return math.sqrt(variance) * math.sqrt(ANNUALISATION_DAYS)


def true_range(high: float, low: float, previous_close: float) -> float:
    return max(high - low, abs(high - previous_close), abs(low - previous_close))

def impact_price_spread(impact_pxs: object) -> float | None:
    """Impact-price spread in bps; invalid/nonpositive/wrong-count inputs are gaps."""
    if not isinstance(impact_pxs, (list, tuple)) or len(impact_pxs) != 2:
        return None
    if any(isinstance(value, bool) for value in impact_pxs):
        return None
    try:
        p0, p1 = (float(value) for value in impact_pxs)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(p0) or not math.isfinite(p1) or p0 <= 0 or p1 <= 0:
        return None
    midpoint = p0 / 2 + p1 / 2
    return abs(p1 - p0) / midpoint * 10_000

def _value(series_id: str, window: list[Bar]) -> float | None:
    last = window[-1]
    if series_id == "day_range":
        return (last.high - last.low) / last.close * 100
    if series_id == "dist_30d_high":
        return (last.close / max(bar.high for bar in window) - 1) * 100
    closes = [bar.close for bar in window]
    if series_id == "rv10":
        return realised_volatility(closes)
    if series_id == "vol_ratio_10_30":
        rv30 = realised_volatility(closes)
        return realised_volatility(closes[-11:]) / rv30 if rv30 > 0 else None
    if series_id == "atr14":
        ranges = [true_range(bar.high, bar.low, prev.close) for prev, bar in zip(window, window[1:])]
        return math.fsum(ranges) / len(ranges) / last.close * 100
    raise ValueError(f"unknown derived series: {series_id!r}")


def derive(bars: dict[dt.date, Bar]) -> dict[str, dict[dt.date, DayValue]]:
    """Every derived series over the days from its first computable day to the last bar.

    A flat 30-day window gives `rv30 = 0`; the ratio then has no value and carries
    `input-gap`, the only no-value reason a derived point may have.
    """
    out: dict[str, dict[dt.date, DayValue]] = {series_id: {} for series_id in SERIES_IDS}
    if not bars:
        return out
    first, last = min(bars), max(bars)
    started = {series_id: False for series_id in SERIES_IDS}
    run = 0
    day = first
    while day <= last:
        run = run + 1 if day in bars else 0
        for series_id, size in WINDOW_DAYS.items():
            value = _value(series_id, _window(bars, day, size)) if run >= size else None
            if run >= size:
                started[series_id] = True
            if not started[series_id]:
                continue
            if value is None:
                out[series_id][day] = DayValue(None, REASON_INPUT_GAP)
            else:
                out[series_id][day] = DayValue(value, None, ORIGIN_DERIVED, size)
        day += _DAY
    return out
