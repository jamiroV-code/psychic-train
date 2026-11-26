"""RFC-002 Stage 1 contracts; synthetic values and autouse temporary roots only."""
import datetime as dt

import pytest

from api.data.perp import daily_store as store
from api.data.perp.paths import daily_path, events_path

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 1, 10, tzinfo=UTC)
DAY = dt.date(2026, 1, 2)

def test_persisted_daily_row_is_read_and_sets_last_date():
    path = daily_path("Bybit", "BTC", "open_interest")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        b"2026-01-02,10.25,2026-01-03T00:00:00Z,forward,28\r\n"
    )

    assert store.DAILY_COLUMNS == ("date", "value", "as_of_utc", "origin", "n_obs")
    assert store.read_daily("Bybit", "BTC", "open_interest", NOW).rows == {
        DAY: store.DailyRow(
            DAY,
            "10.25",
            dt.datetime(2026, 1, 3, tzinfo=UTC),
            "forward",
            28,
        )
    }
    assert store.last_date("Bybit", "BTC", "open_interest", NOW) == DAY

def test_daily_duplicates_conflicts_keep_first_value_and_expose_coverage_metadata():
    assert store.append_daily("Bybit", "BTC", "open_interest", [(DAY, "100", 1)], NOW).written == 1
    assert store.append_daily("Bybit", "BTC", "open_interest", [(DAY, "100.0", 1)], NOW).duplicates == 1
    assert store.last_date("Bybit", "BTC", "open_interest", NOW) == DAY
    differing = store.append_daily("Bybit", "BTC", "open_interest", [(DAY, "101", 1)], NOW)
    assert differing.written == 1
    read = store.read_daily("Bybit", "BTC", "open_interest", NOW)
    assert DAY in read.conflicts
    assert read.differing == 1
    assert read.rows[DAY].value == "100"
    assert read.rows[DAY].number == 100
    assert store.last_date("Bybit", "BTC", "open_interest", NOW) == DAY


def test_daily_duplicate_and_conflict_comparison_preserves_decimal_precision():
    first = "1.1234567890123456789012345678901"
    equal = "1.12345678901234567890123456789010"
    different = "1.1234567890123456789012345678902"
    assert float(first) == float(different)

    assert store.append_daily("Bybit", "BTC", "open_interest", [(DAY, first, 1)], NOW).written == 1
    assert store.append_daily("Bybit", "BTC", "open_interest", [(DAY, equal, 1)], NOW).duplicates == 1
    store.append_daily("Bybit", "BTC", "open_interest", [(DAY, different, 1)], NOW)
    read = store.read_daily("Bybit", "BTC", "open_interest", NOW)
    assert read.rows[DAY].value == first
    assert DAY in read.conflicts and read.differing == 1


def test_daily_source_as_of_before_close_roundtrips_exactly():
    source_time = dt.datetime(2026, 1, 2, 23, 59, 59, 123456, tzinfo=UTC)
    close = store.day_close(DAY)
    outcome = store.append_daily(
        "Bybit", "BTC", "open_interest",
        [(DAY, "100", source_time, 1)],
        close,
    )
    assert outcome.written == 1 and outcome.refused == 0
    read = store.read_daily("Bybit", "BTC", "open_interest", close)
    assert read.rows[DAY].as_of == source_time
    assert "2026-01-02T23:59:59.123456Z" in daily_path(
        "Bybit", "BTC", "open_interest"
    ).read_text(encoding="utf-8")


@pytest.mark.parametrize("suffix", ["2026-01-02,10,2026-01-03T00:00:00Z,forward,28", "2026-01-02,10,2026-01-03T00:00:00Z,forward,288", "2026-01-02,10,2026-01-03T00:00:00Z,forward,288,!TO", "2026-01-02,10,2026-01-03T00:00:00Z,forward"])
def test_four_torn_cut_positions_are_never_values_and_recover(suffix):
    path = daily_path("Bybit", "BTC", "open_interest")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(suffix.encode())
    assert store.read_daily("Bybit", "BTC", "open_interest", NOW).rows == {}
    assert store.append_daily("Bybit", "BTC", "open_interest", [(DAY, "11", 1)], NOW).written == 1
    read = store.read_daily("Bybit", "BTC", "open_interest", NOW)
    assert read.rows[DAY].number == 11
    assert read.bad_lines == read.torn_lines == 1


def test_forming_day_refused_and_future_planted_row_excluded():
    today = NOW.date()
    assert store.append_daily("Bybit", "BTC", "open_interest", [(today, "10", 1)], NOW).refused == 1
    path = daily_path("Bybit", "BTC", "open_interest")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("2026-01-10,10,2026-01-11T00:00:00Z,forward,1\n", encoding="utf-8")
    assert store.last_date("Bybit", "BTC", "open_interest", NOW) is None
    read = store.read_daily("Bybit", "BTC", "open_interest", NOW, include_raw_metadata=True)
    assert read.raw_dates == [today]
    assert read.raw_as_of == [dt.datetime(2026, 1, 11, tzinfo=UTC)]


def test_event_duplicates_conflicts_and_original_subseconds():
    when = dt.datetime.fromisoformat("2026-01-03T01:00:00.047+01:00")
    rows = [(when, "0.001"), (when, "0.0010"), (when, "0.002")]
    result = store.append_events("Binance", "BTC", rows, NOW)
    assert result.written == 2 and result.duplicates == 1
    read = store.read_events("Binance", "BTC")
    assert len(read.events) == 2 and read.conflict_times == (when.astimezone(UTC),)
    assert ".047Z" in events_path("Binance", "BTC", 2026).read_text()


def test_funding_conflict_reducer_compares_full_decimal_values():
    from api.analytics.perp import reduce

    when = dt.datetime(2026, 1, 3, 8, tzinfo=UTC)
    first = "1.1234567890123456789012345678901"
    equal = "1.12345678901234567890123456789010"
    different = "1.1234567890123456789012345678902"
    assert float(first) == float(different)
    outcome = store.append_events(
        "Binance", "BTC",
        [(when, first), (when, equal), (when, different)],
        NOW,
    )
    assert outcome.written == 2 and outcome.duplicates == 1
    read = store.read_events("Binance", "BTC")
    reduced = reduce.funding_daily(read.events, 1)
    assert read.conflict_times == (when,)
    assert reduced.days[dt.date(2026, 1, 3)].reason == reduce.REASON_CONFLICT


def test_origins_depend_on_delay_not_job():
    instant = dt.datetime(2026, 1, 2, tzinfo=UTC)
    assert store.origin_for(instant, instant + dt.timedelta(hours=47)) == "forward"
    assert store.origin_for(instant, instant + dt.timedelta(hours=49)) == "backfill"


@pytest.mark.parametrize("venue,symbol,series", [("../Bybit", "BTC", "open_interest"), ("Bybit", "../BTC", "open_interest"), ("Bybit", "BTC", "../x")])
def test_invalid_identity_refused(venue, symbol, series):
    with pytest.raises(ValueError):
        daily_path(venue, symbol, series)
