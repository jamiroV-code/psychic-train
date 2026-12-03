"""Bounded XNYS schedules; no minute grids or provider dependency."""
from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache

import exchange_calendars as calendars
import pandas as pd

from api.data.freshness import as_utc, iso_z

BAR_DUE_AFTER_MINUTES = 60
REFRESH_DELAY_MINUTES = 30


@lru_cache(maxsize=16)
def _schedule(year: int):
    return calendars.get_calendar("XNYS", start=f"{year}-01-01", end=f"{year}-12-31").schedule


def is_nyse_session(d: date) -> bool:
    return pd.Timestamp(d) in _schedule(d.year).index.tz_localize(None)


def _session(d: date):
    schedule = _schedule(d.year)
    return schedule.loc[schedule.index.tz_localize(None) == pd.Timestamp(d)].iloc[0]


def session_close_utc(d: date) -> pd.Timestamp:
    return as_utc(_session(d)["close"])


def bar_due_at(d) -> pd.Timestamp:
    return session_close_utc(d) + pd.Timedelta(minutes=BAR_DUE_AFTER_MINUTES)


def last_due_session(now) -> date:
    now = as_utc(now)
    for offset in range(16):
        d = now.date() - timedelta(days=offset)
        if is_nyse_session(d) and bar_due_at(d) <= now:
            return d
    raise ValueError("calendar-coverage-unavailable")


def bar_is_stale(last_bar_date, now) -> bool:
    return last_bar_date is not None and as_utc(last_bar_date).date() < last_due_session(now)


def bar_is_partial(last_bar_date, now, timeframe="1d") -> bool | None:
    if last_bar_date is None:
        return None
    d = as_utc(last_bar_date).date()
    days = [d] if timeframe != "1w" else [d - timedelta(days=d.weekday()) + timedelta(days=i) for i in range(7)]
    return any(is_nyse_session(day) and bar_due_at(day) > as_utc(now) for day in days)


def next_refresh_at(now) -> pd.Timestamp:
    now = as_utc(now)
    for offset in range(16):
        d = now.date() + timedelta(days=offset)
        if is_nyse_session(d):
            at = session_close_utc(d) + pd.Timedelta(minutes=REFRESH_DELAY_MINUTES)
            if at > now:
                return at
    raise ValueError("calendar-coverage-unavailable")


def cash_session_coverage(start, end) -> dict:
    """Inclusive dates, bounded to ten years; errors never masquerade as closed days."""
    start, end = as_utc(start).date(), as_utc(end).date()
    result = dict(status="unavailable", coverage_start=start.isoformat(), coverage_end=end.isoformat(), sessions=[])
    try:
        if end < start or (end - start).days > 3660:
            raise ValueError("calendar-range-out-of-bounds")
        rows = []
        for year in range(start.year, end.year + 1):
            for label, row in _schedule(year).iterrows():
                d = label.date()
                if start <= d <= end:
                    rows.append(dict(session_date=d.isoformat(), open=iso_z(as_utc(row["open"])), close=iso_z(as_utc(row["close"]))))
        result.update(status="ok", sessions=rows)
    except Exception:
        result["reason"] = "calendar-coverage-unavailable"
    return result
