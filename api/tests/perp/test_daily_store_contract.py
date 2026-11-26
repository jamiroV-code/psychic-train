"""RFC-002 event provenance and torn-CSV recovery contracts.

All inputs and files are synthetic and live under the autouse temporary roots.
"""
from __future__ import annotations

import datetime as dt

from api.data.perp import daily_store as store, textlog
from api.data.perp.paths import daily_path, events_path

UTC = dt.timezone.utc
COLLECTED = dt.datetime(2026, 1, 10, tzinfo=UTC)


def test_event_csv_has_exact_five_columns_and_preserves_nullable_premium():
    stamp = dt.datetime(2026, 1, 2, 8, 0, 0, 123000, tzinfo=UTC)
    result = store.append_events("Hyperliquid", "BTC", [(stamp, "0.001", "0.0001234500")], COLLECTED)
    assert result.written == 1
    line = events_path("Hyperliquid", "BTC", 2026).read_text(encoding="utf-8").splitlines()[0]
    fields = line.split(",")
    assert len(fields) == 5
    assert fields[:3] == ["2026-01-02T08:00:00.123Z", "0.001", "0.0001234500"]
    read = store.read_events("Hyperliquid", "BTC")
    assert read.events[0].source_premium == "0.0001234500"

    store.append_events("Binance", "ETH", [(stamp, "-0.002")], COLLECTED)
    binance_fields = events_path("Binance", "ETH", 2026).read_text(encoding="utf-8").splitlines()[0].split(",")
    assert len(binance_fields) == 5 and binance_fields[2] == ""


def test_event_identity_uses_rate_and_premium_but_not_collection_metadata():
    stamp = dt.datetime(2026, 1, 2, 8, tzinfo=UTC)
    first = dt.datetime(2026, 1, 10, tzinfo=UTC)
    later = dt.datetime(2026, 1, 3, tzinfo=UTC)
    a = store.append_events("Hyperliquid", "ETH", [(stamp, "0.0010", "0.25")], first)
    b = store.append_events("Hyperliquid", "ETH", [(stamp, "0.001", "0.2500")], later)
    assert a.written == 1 and b.written == 0 and b.duplicates == 1
    assert store.read_events("Hyperliquid", "ETH").conflict_times == ()

    store.append_events("Hyperliquid", "ETH", [(stamp, "0.002", "0.25")], first)
    store.append_events("Hyperliquid", "ETH", [(stamp, "0.001", "0.5")], first)
    read = store.read_events("Hyperliquid", "ETH")
    assert read.conflict_times == (stamp,)
    assert "conflicting-event-rows" in read.problems


def test_torn_event_suffix_is_ignored_reported_and_closed_before_append():
    path = events_path("Bybit", "BTC", 2026)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"2026-01-02T08:00:00Z,0.001,,2026-01-10T00:00:00Z,backfill\nfragment")
    before = store.read_events("Bybit", "BTC")
    assert before.events[0].source_premium is None
    assert before.torn_tail is True

    result = store.append_events(
        "Bybit", "BTC", [(dt.datetime(2026, 1, 3, 8, tzinfo=UTC), "0.002")], COLLECTED
    )
    assert result.written == 1 and result.torn_tails == 1
    assert path.read_bytes().endswith(b"fragment,!TORN\n2026-01-03T08:00:00Z,0.002,,2026-01-10T00:00:00Z,backfill\n")
    after = store.read_events("Bybit", "BTC")
    assert len(after.events) == 2 and after.torn_lines == 1


def test_torn_event_recovery_marker_counts_toward_cross_year_series_cap(monkeypatch):
    prior_path = events_path("Bybit", "BTC", 2025)
    torn_path = events_path("Bybit", "BTC", 2026)
    prior_path.parent.mkdir(parents=True, exist_ok=True)
    torn_path.parent.mkdir(parents=True, exist_ok=True)
    prior_lines = b"".join(
        (
            f"2025-01-{day:02d}T08:00:00Z,0.001,,"
            f"2025-01-{day:02d}T09:00:00Z,forward\n"
        ).encode("utf-8")
        for day in range(1, 9)
    )
    prior_path.write_bytes(prior_lines)
    torn_path.write_bytes(b"fragment")

    event_time = dt.datetime(2026, 1, 3, 8, tzinfo=UTC)
    new_line = ",".join(
        (
            store.format_utc(event_time),
            "0.002",
            "",
            store.format_utc(COLLECTED),
            store.origin_for(event_time, COLLECTED),
        )
    )
    new_bytes = len((new_line + "\n").encode("utf-8"))
    marker_bytes = len((store.TORN_SUFFIX + "\n").encode("utf-8"))
    exact_total = len(prior_lines) + len(b"fragment") + new_bytes + marker_bytes
    before_prior = prior_path.read_bytes()
    before_torn = torn_path.read_bytes()

    monkeypatch.setattr(store, "MAX_SERIES_SOURCE_BYTES", exact_total - 1)
    refused = store.append_events("Bybit", "BTC", [(event_time, "0.002")], COLLECTED)
    assert refused.failed and refused.written == 0
    assert store.PROBLEM_SOURCE_CAP in refused.problems
    assert prior_path.read_bytes() == before_prior
    assert torn_path.read_bytes() == before_torn

    monkeypatch.setattr(store, "MAX_SERIES_SOURCE_BYTES", exact_total)
    accepted = store.append_events("Bybit", "BTC", [(event_time, "0.002")], COLLECTED)
    assert accepted.written == 1 and accepted.torn_tails == 1
    after = store.read_events("Bybit", "BTC")
    assert after.source_bytes == exact_total
    assert len(after.events) == 9 and after.torn_lines == 1


def test_malformed_interior_event_row_is_not_a_value():
    path = events_path("Binance", "BTC", 2026)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        b"2026-01-02T08:00:00Z,0.001,,2026-01-10T00:00:00Z,backfill\r\n"
        b"bad,row\r\n"
        b"2026-01-03T08:00:00Z,0.002,,2026-01-10T00:00:00Z,backfill\r\n"
    )
    read = store.read_events("Binance", "BTC")
    assert len(read.events) == 2 and read.bad_lines == 1
    assert "malformed-event-row" in read.problems


def test_daily_as_of_is_the_described_close_and_bybit_raw_midnight_is_retained():
    day = dt.date(2020, 8, 4)
    raw_as_of = dt.datetime(2020, 8, 5, tzinfo=UTC)
    result = store.append_daily(
        "Bybit", "BTC", "open_interest", [(day, "123.45", raw_as_of, 1)],
        dt.datetime(2020, 8, 6, tzinfo=UTC),
    )
    assert result.written == 1
    row = store.read_daily("Bybit", "BTC", "open_interest").rows[day]
    assert row.as_of == raw_as_of
    assert daily_path("Bybit", "BTC", "open_interest").read_text(encoding="utf-8").split(",")[2] == "2020-08-05T00:00:00Z"


def test_append_preserves_raw_as_of_before_daily_close():
    day = dt.date(2020, 8, 4)
    raw_as_of = dt.datetime(2020, 8, 4, 23, 59, 59, tzinfo=UTC)
    result = store.append_daily(
        "Bybit", "BTC", "open_interest",
        [(day, "123", raw_as_of, 1)],
        dt.datetime(2020, 8, 6, tzinfo=UTC),
    )
    assert result.written == 1
    row = store.read_daily("Bybit", "BTC", "open_interest").rows[day]
    assert row.as_of == raw_as_of
    assert daily_path("Bybit", "BTC", "open_interest").read_text(encoding="utf-8").split(",")[2] == "2020-08-04T23:59:59Z"

def test_store_append_cannot_bypass_an_held_file_lock():
    stamp = dt.datetime(2026, 1, 2, 8, tzinfo=UTC)
    path = events_path("Binance", "BTC", 2026)
    path.parent.mkdir(parents=True, exist_ok=True)
    with textlog.locked(path, takeover=False):
        result = store.append_events("Binance", "BTC", [(stamp, "0.001")], COLLECTED)
    assert result.failed and result.written == 0
    assert not path.exists()


def test_append_refuses_to_write_when_existing_rows_cannot_be_read(monkeypatch):
    def denied(handle, **kwargs):
        handle.problems.append(textlog.PROBLEM_READ_DENIED)
        return []

    monkeypatch.setattr(textlog.Handle, "read_lines", denied)
    event_time = dt.datetime(2026, 1, 2, 8, tzinfo=UTC)
    events = store.append_events("Binance", "BTC", [(event_time, "0.001")], COLLECTED)
    daily = store.append_daily(
        "Bybit", "BTC", "open_interest", [(dt.date(2026, 1, 2), "123", 1)], COLLECTED,
    )
    for result in (events, daily):
        assert result.failed and result.written == 0
        assert textlog.PROBLEM_READ_DENIED in result.problems
