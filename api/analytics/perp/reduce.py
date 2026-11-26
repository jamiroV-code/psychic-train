"""Pure closed-day reductions for the perp history store (RFC-002 Stage 1).

One rule for every series (VA-F3): the value of UTC day D is the state at D+1 00:00
UTC, and an event sum covers `D 00:00 < t <= D+1 00:00`.

* `funding_daily`: sum of the day's funding rates. A day whose number of distinct
  events differs from the expected number is `partial`; different `(rate,
  source_premium)` values at one instant conflict. Neither is ever summed as complete.
* `metrics_daily`: the last row at or before D+1 00:00 UTC, no older than the
  tolerance. A day with no such row is a gap and is not returned.
"""
from __future__ import annotations

import datetime as dt
import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

UTC = dt.timezone.utc
REASON_PARTIAL = "partial"
REASON_CONFLICT = "conflicting-source-rows"
ORIGIN_BACKFILL = "backfill"
ORIGIN_FORWARD = "forward"
# Binance bulk `metrics`: how far before D+1 00:00 UTC the closing row may sit (VA-15).
METRICS_TOLERANCE_MINUTES = 30
# Hyperliquid funding cadence (Stage 0): 3 per day through 2023-06-07, hourly from 2023-06-08.
HYPERLIQUID_HOURLY_FROM = dt.date(2023, 6, 8)

_DAY = dt.timedelta(days=1)


@dataclass(frozen=True)
class DayValue:
    """One closed day of one series: a value, or the reason there is none."""

    value: float | None
    reason: str | None = None
    origin: str | None = None
    n_obs: int = 0
    as_of: dt.datetime | None = None
    text: str | None = None  # the source text of the value, when one exists


def hyperliquid_expected(day: dt.date) -> int:
    return 24 if day >= HYPERLIQUID_HOURLY_FROM else 3


EXPECTED_PER_DAY: dict[str, int | Callable[[dt.date], int]] = {
    "Binance": 3,
    "Bybit": 3,
    "Hyperliquid": hyperliquid_expected,
}


def event_day(when: dt.datetime) -> dt.date:
    """Assign by the UTC-minute-floored instant to exact right-closed UTC-day bins.

    The exchange timestamp itself is not changed or rounded for storage.
    """
    minute = when.astimezone(UTC).replace(second=0, microsecond=0)
    if minute.time() == dt.time(0):
        return minute.date() - _DAY
    return minute.date()


@dataclass(frozen=True)
class FundingDaily:
    days: dict[dt.date, DayValue]
    duplicates: int
    problems: tuple[str, ...] = ()


def _decimal_key(value: object) -> Decimal:
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError("funding value is not a decimal") from exc
    if not number.is_finite():
        raise ValueError("funding value is not finite")
    return number


def funding_daily(events: Iterable, expected_per_day: int | Callable[[dt.date], int]) -> FundingDaily:
    """Reduce complete event rows; duplicate identity excludes collection metadata."""
    seen: dict[tuple[dt.datetime, Decimal, Decimal | None], object] = {}
    duplicates = 0
    problems: list[str] = []
    for event in events:
        try:
            when = event.time
            if when.tzinfo is None:
                raise ValueError("naive funding timestamp")
            when = when.astimezone(UTC)
            rate = _decimal_key(event.rate)
            premium_text = getattr(event, "source_premium", None)
            premium = None if premium_text in (None, "") else _decimal_key(premium_text)
            key = (when, rate, premium)
        except (AttributeError, TypeError, ValueError, OverflowError):
            if "malformed-source-row" not in problems:
                problems.append("malformed-source-row")
            continue
        if key in seen:
            duplicates += 1
            continue
        seen[key] = event
    by_day: dict[dt.date, dict[dt.datetime, list]] = {}
    for (when, _rate, _premium), event in seen.items():
        by_day.setdefault(event_day(when), {}).setdefault(when, []).append(event)
    days: dict[dt.date, DayValue] = {}
    for day in sorted(by_day):
        instants = by_day[day]
        expected = expected_per_day(day) if callable(expected_per_day) else expected_per_day
        as_of = max(when for when in instants)
        if any(len(rows) > 1 for rows in instants.values()):
            days[day] = DayValue(None, REASON_CONFLICT, None, len(instants), as_of)
        elif len(instants) != expected:
            days[day] = DayValue(None, REASON_PARTIAL, None, len(instants), as_of)
        else:
            rows = [instants[when][0] for when in sorted(instants)]
            origin = ORIGIN_BACKFILL if any(e.origin == ORIGIN_BACKFILL for e in rows) else ORIGIN_FORWARD
            days[day] = DayValue(math.fsum(float(e.rate) for e in rows), None, origin, len(rows), as_of)
    return FundingDaily(days, duplicates, tuple(problems))

def _close_boundary(when: dt.datetime) -> dt.datetime:
    """The first UTC midnight at or after `when`."""
    midnight = when.replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight if when == midnight else midnight + _DAY


def metrics_daily(
    rows: Iterable[tuple[dt.datetime, str | float]],
    tolerance_minutes: int = METRICS_TOLERANCE_MINUTES,
) -> dict[dt.date, DayValue]:
    """Reduce `(create_time, value)` rows to closed days. Input order does not matter.

    Equal source text at one timestamp collapses. Any differing text at a timestamp
    inside the closing tolerance makes the affected day a conflict.
    """
    texts_at: dict[dt.datetime, dict[str, float]] = {}
    for when, value in rows:
        if not isinstance(when, dt.datetime) or when.tzinfo is None:
            raise ValueError("metrics timestamp must be aware")
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("metrics value is not finite")
        text = value if isinstance(value, str) else repr(number)
        texts_at.setdefault(when.astimezone(UTC), {}).setdefault(text, number)
    tolerance = dt.timedelta(minutes=tolerance_minutes)
    closing: dict[dt.date, dt.datetime] = {}
    counts: dict[dt.date, int] = {}
    conflicts: set[dt.date] = set()
    for when in sorted(texts_at):
        boundary = _close_boundary(when)
        day = boundary.date() - _DAY
        counts[day] = counts.get(day, 0) + 1
        if boundary - when <= tolerance:
            closing[day] = when
            if len(texts_at[when]) > 1:
                conflicts.add(day)
    days: dict[dt.date, DayValue] = {}
    for day, when in closing.items():
        values = texts_at[when]
        if day in conflicts or len(values) > 1:
            days[day] = DayValue(None, REASON_CONFLICT, None, counts[day], when)
        else:
            ((text, number),) = values.items()
            days[day] = DayValue(number, None, None, counts[day], when, text)
    return days
