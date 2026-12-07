"""Calendar-aware staleness rules and backfillable vs forward-only gap detection."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from typing import Iterable, Literal

import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar

from api.data import equities_calendar, freshness

CalendarProfile = Literal["crypto_24x7", "xnys_cash", "macro_lag_2bd", "daily_utc_window"]
RecoveryMode = Literal["backfillable", "forward_only", "derived"]


@dataclass(frozen=True)
class GapReport:
    internal_gaps: list[str]
    permanent_gaps: list[str]
    backfillable: list[str]
    should_retry_history: bool


@lru_cache(maxsize=16)
def _federal_holidays(year: int) -> frozenset[date]:
    cal = USFederalHolidayCalendar()
    holidays = cal.holidays(start=f"{year}-01-01", end=f"{year}-12-31")
    return frozenset(pd.Timestamp(ts).date() for ts in holidays)


def _is_federal_business_day(d: date) -> bool:
    return d.weekday() < 5 and d not in _federal_holidays(d.year)


def _to_date(value: date | datetime | pd.Timestamp | str) -> date:
    if isinstance(value, datetime):
        return freshness.as_utc(value).date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        if len(value) == 10 and value[4] == "-" and value[7] == "-":
            return date.fromisoformat(value)
        return freshness.as_utc(value).date()
    return freshness.as_utc(value).date()


def _to_utc_dt(value: datetime | pd.Timestamp | date | str) -> datetime:
    if isinstance(value, date) and not isinstance(value, datetime):
        return datetime(value.year, value.month, value.day, tzinfo=timezone.utc)
    ts = freshness.as_utc(value)
    if ts is None:
        raise ValueError("Invalid timestamp")
    return ts.to_pydatetime()


def expected_latest_date(
    profile: CalendarProfile,
    now_utc: datetime | pd.Timestamp,
    *,
    grace_seconds: int = 0,
) -> date:
    """Return the latest expected observation date for `profile` at `now_utc`."""
    now = _to_utc_dt(now_utc)
    effective = now - timedelta(seconds=max(0, grace_seconds))
    if profile == "crypto_24x7":
        return effective.date()
    if profile == "daily_utc_window":
        return effective.date() - timedelta(days=1)
    if profile == "xnys_cash":
        return equities_calendar.last_due_session(effective)
    if profile == "macro_lag_2bd":
        cursor = effective.date()
        remaining = 2
        while remaining > 0:
            cursor -= timedelta(days=1)
            if _is_federal_business_day(cursor):
                remaining -= 1
        return cursor
    raise ValueError(f"Unknown calendar_profile {profile!r}")


def is_dataset_stale(
    profile: CalendarProfile,
    last_bar: datetime | pd.Timestamp | date | str | None,
    now_utc: datetime | pd.Timestamp,
    *,
    timeframe: str = "1d",
    grace_seconds: int = 0,
    stale_after_seconds: int | None = None,
) -> bool:
    """Judge staleness without false-alarming on closed market days or macro lags."""
    if last_bar is None:
        return True
    now = _to_utc_dt(now_utc)

    if profile == "crypto_24x7":
        if timeframe in freshness.TIMEFRAME_SECONDS and stale_after_seconds is None:
            return freshness.is_stale(last_bar, timeframe, now)
        last_dt = _to_utc_dt(last_bar)
        threshold = stale_after_seconds if stale_after_seconds is not None else freshness.stale_threshold_seconds(timeframe)
        return (now - last_dt).total_seconds() > threshold

    if profile == "xnys_cash":
        return equities_calendar.bar_is_stale(_to_date(last_bar), now)

    if profile in ("macro_lag_2bd", "daily_utc_window"):
        due = expected_latest_date(profile, now, grace_seconds=grace_seconds)
        return _to_date(last_bar) < due

    raise ValueError(f"Unknown calendar_profile {profile!r}")


def expected_dates(
    profile: CalendarProfile,
    start_date: date | str,
    end_date: date | str,
) -> list[date]:
    """Enumerate expected observation dates between `start_date` and `end_date` inclusive."""
    start = _to_date(start_date)
    end = _to_date(end_date)
    if end < start:
        return []

    if profile in ("crypto_24x7", "daily_utc_window"):
        days = (end - start).days + 1
        return [start + timedelta(days=i) for i in range(days)]

    if profile == "xnys_cash":
        out: list[date] = []
        cursor = start
        while cursor <= end:
            if equities_calendar.is_nyse_session(cursor):
                out.append(cursor)
            cursor += timedelta(days=1)
        return out

    if profile == "macro_lag_2bd":
        out = []
        cursor = start
        while cursor <= end:
            if _is_federal_business_day(cursor):
                out.append(cursor)
            cursor += timedelta(days=1)
        return out

    raise ValueError(f"Unknown calendar_profile {profile!r}")


def detect_series_gaps(
    observed_dates: Iterable[date | datetime | pd.Timestamp | str],
    *,
    start_date: date | str,
    end_date: date | str,
    calendar_profile: CalendarProfile,
    recovery_mode: RecoveryMode,
) -> GapReport:
    """Classify missing expected dates into `backfillable` vs `forward_only` permanent gaps.

    `forward_only` feeds record missed windows in `permanent_gaps` with zero
    interpolation, zero zero-fill, and `should_retry_history=False`.
    """
    observed = {_to_date(d) for d in observed_dates}
    expected = expected_dates(calendar_profile, start_date, end_date)
    missing = [d.isoformat() for d in expected if d not in observed]

    if recovery_mode == "backfillable":
        return GapReport(
            internal_gaps=missing,
            permanent_gaps=[],
            backfillable=list(missing),
            should_retry_history=bool(missing),
        )
    if recovery_mode == "forward_only":
        return GapReport(
            internal_gaps=[],
            permanent_gaps=missing,
            backfillable=[],
            should_retry_history=False,
        )
    if recovery_mode == "derived":
        return GapReport(
            internal_gaps=missing,
            permanent_gaps=[],
            backfillable=[],
            should_retry_history=False,
        )
    raise ValueError(f"Unknown recovery_mode {recovery_mode!r}")
