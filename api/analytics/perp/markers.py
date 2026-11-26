"""Percentile markers over a trailing window of closed days (RFC-002 Stage 4). Pure.

For a day D with a value v, the window is the `WINDOW_DAYS` calendar days strictly
before D. With n present window values (n >= `MIN_PRESENT`):

    percentile_low   marked when (count of window values <= v) / n <= 0.10
    percentile_high  marked when (count of window values <  v) / n >= 0.90

A day without a value is never marked. Only earlier days are read, so markers up to
D do not change when later data arrives. The response describes dates only: it has
no return or outcome field.
"""
from __future__ import annotations

import datetime as dt
from collections.abc import Mapping
from dataclasses import dataclass

WINDOW_DAYS = 180
MIN_PRESENT = 90
RULE_LOW = "percentile_low"
RULE_HIGH = "percentile_high"
# Thresholds as exact tenths, so the comparison is integer arithmetic (9/90 is exactly 0.10).
_TENTHS = {RULE_LOW: 1, RULE_HIGH: 9}
THRESHOLDS = {RULE_LOW: 0.10, RULE_HIGH: 0.90}
RULES = tuple(THRESHOLDS)

_DAY = dt.timedelta(days=1)


@dataclass(frozen=True)
class MarkerResult:
    dates: list[dt.date]
    # First day whose window holds enough values; every earlier day is "insufficient". None: no such day.
    insufficient_before: dt.date | None


def is_marked(rule: str, value: float, window: list[float]) -> bool:
    """The rule on one day. `window` holds the present values of the trailing window."""
    n = len(window)
    if n < MIN_PRESENT:
        return False
    if rule == RULE_LOW:
        return sum(1 for w in window if w <= value) * 10 <= _TENTHS[rule] * n
    if rule == RULE_HIGH:
        return sum(1 for w in window if w < value) * 10 >= _TENTHS[rule] * n
    raise ValueError(f"unknown marker rule: {rule!r}")


def compute(values: Mapping[dt.date, float], rule: str) -> MarkerResult:
    """Marked dates over the days from the first to the last value in `values`."""
    if rule not in THRESHOLDS:
        raise ValueError(f"unknown marker rule: {rule!r}")
    if not values:
        return MarkerResult([], None)
    first, last = min(values), max(values)
    dates: list[dt.date] = []
    sufficient_from: dt.date | None = None
    day = first
    while day <= last:
        window = [values[d] for d in (day - _DAY * k for k in range(WINDOW_DAYS, 0, -1)) if d in values]
        if len(window) >= MIN_PRESENT:
            if sufficient_from is None:
                sufficient_from = day
            if day in values and is_marked(rule, values[day], window):
                dates.append(day)
        day += _DAY
    return MarkerResult(dates, sufficient_from)
