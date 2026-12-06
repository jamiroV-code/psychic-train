"""Hand-computed RFC-002 reductions, with original UTC instants retained."""
import datetime as dt

import pytest

from api.analytics.perp import reduce
from api.data.perp.daily_store import FundingEvent

UTC = dt.timezone.utc
DAY = dt.date(2026, 1, 2)


def event(stamp, rate):
    return FundingEvent(dt.datetime.fromisoformat(stamp), str(rate), dt.datetime(2026, 1, 10, tzinfo=UTC), "backfill")


def test_funding_boundary_sum_and_duplicate():
    # D 00:00 is prior day. D 08:00 + D 16:00 + D+1 00:00 = .0001+.0002-.00005=.00025.
    rows = [event("2026-01-02T00:00:00+00:00", .0009), event("2026-01-02T08:00:00+00:00", .0001), event("2026-01-02T16:00:00+00:00", .0002), event("2026-01-03T00:00:00+00:00", -.00005)]
    result = reduce.funding_daily(rows + [rows[2]], 3)
    assert result.days[DAY].value == pytest.approx(.00025)
    assert result.duplicates == 1
    assert result.days[DAY].origin == "backfill"
    conflict = reduce.funding_daily(rows + [event("2026-01-02T16:00:00+00:00", .0003)], 3)
    assert conflict.days[DAY].value is None
    assert conflict.days[DAY].reason == "conflicting-source-rows"

def test_source_premium_conflict_at_same_timestamp_makes_day_missing():
    when = dt.datetime(2026, 1, 2, 8, tzinfo=UTC)
    collected = dt.datetime(2026, 1, 10, tzinfo=UTC)
    rows = [
        FundingEvent(when, ".001", collected, "backfill", ".01"),
        FundingEvent(when, ".001", collected, "backfill", ".02"),
    ]

    point = reduce.funding_daily(rows, 1).days[DAY]
    assert point.value is None
    assert point.reason == reduce.REASON_CONFLICT


def test_same_funding_values_ignore_collection_metadata():
    when = dt.datetime(2026, 1, 2, 8, tzinfo=UTC)
    rows = [
        FundingEvent(when, ".001", dt.datetime(2026, 1, 10, tzinfo=UTC), "backfill", ".01"),
        FundingEvent(when, ".0010", dt.datetime(2026, 1, 12, tzinfo=UTC), "forward", ".010"),
    ]

    result = reduce.funding_daily(rows, 1)
    point = result.days[DAY]
    assert result.duplicates == 1
    assert point.value == pytest.approx(.001)
    assert point.reason is None


@pytest.mark.parametrize("day,count,reason", [(dt.date(2023, 6, 7), 3, None), (dt.date(2023, 6, 8), 24, None), (dt.date(2023, 6, 9), 23, "partial")])
def test_hyperliquid_date_effective_counts(day, count, reason):
    start = dt.datetime.combine(day, dt.time(), tzinfo=UTC)
    rows = [FundingEvent(start + dt.timedelta(hours=i + 1), ".001", start + dt.timedelta(days=2), "forward") for i in range(count)]
    point = reduce.funding_daily(rows, reduce.hyperliquid_expected).days[day]
    assert point.reason == reason
    assert (point.value is None) == (reason is not None)


@pytest.mark.parametrize(
    "stamp,expected",
    [
        ("2026-01-03T01:00:00+01:00", DAY),
        ("2026-01-03T01:00:59.999+01:00", DAY),
        ("2026-01-03T01:01:00+01:00", dt.date(2026, 1, 3)),
    ],
)
def test_funding_event_day_floors_to_utc_minute(stamp, expected):
    assert reduce.event_day(dt.datetime.fromisoformat(stamp)) == expected


def test_funding_midnight_millisecond_event_reduces_to_prior_day_and_retains_instant():
    row = event("2026-01-03T00:00:00.037+00:00", -.00005)
    original_instant = row.time
    result = reduce.funding_daily([row], 1)

    assert set(result.days) == {DAY}
    point = result.days[DAY]
    assert point.value == pytest.approx(-.00005)
    assert point.n_obs == 1
    assert point.as_of == original_instant
    assert row.time == original_instant
    assert row.time.microsecond == 37_000

def test_metrics_sorted_boundary_and_conflict():
    def row(stamp, value):
        return dt.datetime.fromisoformat(stamp), value

    rows = [
        row("2026-01-03T00:05:00+00:00", "103"),
        row("2026-01-02T23:55:00+00:00", "101"),
        row("2026-01-02T23:50:00+00:00", "100"),
        row("2026-01-03T00:00:00+00:00", "102"),
    ]
    closed = reduce.metrics_daily(rows + [rows[1]])
    assert closed[DAY].value == 102
    assert closed[DAY].as_of == dt.datetime(2026, 1, 3, tzinfo=UTC)
    assert DAY not in reduce.metrics_daily([row("2026-01-02T23:20:00+00:00", "99")])
    conflict = reduce.metrics_daily(rows + [row("2026-01-03T00:00:00+00:00", "102.0")])
    assert conflict[DAY].reason == "conflicting-source-rows"
