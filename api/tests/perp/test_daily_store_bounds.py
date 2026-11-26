"""Bounded local RFC-002 CSV reads/writes; temporary roots only."""
from __future__ import annotations

import datetime as dt

import pytest

from api.data.perp import daily_store
from api.data.perp.paths import daily_path, events_dir, events_path

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 1, 10, tzinfo=UTC)


def test_production_csv_caps_are_the_selected_contract():
    assert daily_store.MAX_CSV_FIELD_BYTES == 4_096
    assert daily_store.MAX_CSV_RECORD_BYTES == 16_384
    assert daily_store.MAX_SOURCE_ROWS == 1_000_000
    assert daily_store.MAX_SERIES_SOURCE_BYTES == 256 * 1024 * 1024


def test_bounded_reader_accepts_exact_aggregate_bytes_and_rejects_one_more(monkeypatch):
    path = daily_path("Binance", "BTC", "premium")
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = b"2026-01-01,1,2026-01-02T00:00:00Z,forward,1\n"
    monkeypatch.setattr(daily_store, "MAX_SERIES_SOURCE_BYTES", len(raw))
    path.write_bytes(raw)
    assert daily_store.read_daily("Binance", "BTC", "premium", NOW).rows
    path.write_bytes(raw + b" ")
    with pytest.raises(daily_store.StoreIntegrityError):
        daily_store.read_daily("Binance", "BTC", "premium", NOW)


def test_bounded_reader_counts_physical_source_rows_before_filtering(monkeypatch):
    path = daily_path("Binance", "BTC", "premium")
    path.parent.mkdir(parents=True, exist_ok=True)
    row = b"2026-01-01,1,2026-01-02T00:00:00Z,forward,1\n"
    monkeypatch.setattr(daily_store, "MAX_SOURCE_ROWS", 1)
    path.write_bytes(row)
    assert daily_store.read_daily("Binance", "BTC", "premium", NOW).rows
    path.write_bytes(row + b"malformed\n")
    with pytest.raises(daily_store.StoreIntegrityError):
        daily_store.read_daily("Binance", "BTC", "premium", NOW)


def test_missing_event_directory_is_empty_store():
    read = daily_store.read_events("Binance", "BTC")
    assert read.events == [] and read.problems == []
    assert read.source_bytes == read.source_rows == 0


def test_event_year_enumeration_failure_and_out_of_range_file_fail_closed(monkeypatch):
    folder = events_dir("Binance", "BTC")
    folder.mkdir(parents=True, exist_ok=True)
    original = type(folder).iterdir

    def denied(path):
        if path == folder:
            raise PermissionError("private path sentinel")
        return original(path)

    monkeypatch.setattr(type(folder), "iterdir", denied)
    with pytest.raises(daily_store.StoreIntegrityError):
        daily_store.read_events("Binance", "BTC")
    monkeypatch.setattr(type(folder), "iterdir", original)
    (folder / "2201.csv").write_bytes(b"")
    with pytest.raises(daily_store.StoreIntegrityError):
        daily_store.read_events("Binance", "BTC")


def test_event_file_rows_are_read_under_shared_per_series_budget(monkeypatch):
    first = events_path("Binance", "BTC", 2025)
    second = events_path("Binance", "BTC", 2026)
    first.parent.mkdir(parents=True, exist_ok=True)
    first.write_bytes(b"2025-12-31T23:00:00Z,0.1,,2026-01-01T00:00:00Z,backfill\n")
    second.write_bytes(b"2026-01-01T00:00:00Z,0.2,,2026-01-01T00:00:00Z,forward\n")
    monkeypatch.setattr(daily_store, "MAX_SOURCE_ROWS", 1)
    with pytest.raises(daily_store.StoreIntegrityError):
        daily_store.read_events("Binance", "BTC")


def test_append_caps_fail_before_partial_write(monkeypatch):
    path = daily_path("Binance", "BTC", "premium")
    monkeypatch.setattr(daily_store, "MAX_SOURCE_ROWS", 1)
    result = daily_store.append_daily(
        "Binance", "BTC", "premium",
        [(dt.date(2026, 1, 1), "1", 1), (dt.date(2026, 1, 2), "2", 1)], NOW,
    )
    assert result.failed and result.written == 0
    assert not path.exists()


def test_csv_field_and_record_limits_reject_without_repair():
    malformed = b"x" * (daily_store.MAX_CSV_FIELD_BYTES + 1) + b",1,2026-01-02T00:00:00Z,forward,1\n"
    path = daily_path("Binance", "BTC", "premium")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(malformed)
    before = path.read_bytes()
    with pytest.raises(daily_store.StoreIntegrityError):
        daily_store.read_daily("Binance", "BTC", "premium", NOW)
    assert path.read_bytes() == before

    path.write_bytes(b"x" * (daily_store.MAX_CSV_RECORD_BYTES + 1) + b"\n")
    before = path.read_bytes()
    with pytest.raises(daily_store.StoreIntegrityError):
        daily_store.read_daily("Binance", "BTC", "premium", NOW)
    assert path.read_bytes() == before


def test_reparse_daily_file_rejected_for_read_and_append_without_outside_change(tmp_path, monkeypatch):
    root = tmp_path / "perp"
    monkeypatch.setenv("SCREENER_PERP_ROOT", str(root))
    outside = tmp_path / "outside.csv"
    outside.write_bytes(b"outside sentinel\n")
    path = daily_path("Binance", "BTC", "premium")
    path.parent.mkdir(parents=True)
    try:
        path.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("file symlinks are unavailable")
    before = outside.read_bytes()
    with pytest.raises(daily_store.StoreIntegrityError):
        daily_store.read_daily("Binance", "BTC", "premium", NOW)
    result = daily_store.append_daily(
        "Binance", "BTC", "premium", [(dt.date(2026, 1, 1), "1", 1)], NOW,
    )
    assert result.failed
    assert outside.read_bytes() == before


def test_reparse_event_directory_rejected_without_outside_change(tmp_path, monkeypatch):
    root = tmp_path / "perp"
    monkeypatch.setenv("SCREENER_PERP_ROOT", str(root))
    outside = tmp_path / "outside"
    outside.mkdir()
    sentinel = outside / "2026.csv"
    sentinel.write_bytes(b"outside sentinel\n")
    folder = events_dir("Binance", "BTC")
    folder.parent.mkdir(parents=True)
    try:
        folder.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("directory symlinks are unavailable")
    before = sentinel.read_bytes()
    with pytest.raises(daily_store.StoreIntegrityError):
        daily_store.read_events("Binance", "BTC")
    assert sentinel.read_bytes() == before
@pytest.mark.parametrize("cap_kind", ["rows", "bytes"])
def test_concurrent_annual_event_writers_share_the_series_caps(monkeypatch, cap_kind):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    now = dt.datetime(2026, 1, 10, tzinfo=UTC)
    rows = [
        (dt.datetime(2025, 12, 31, 12, tzinfo=UTC), "0.1"),
        (dt.datetime(2026, 1, 1, 12, tzinfo=UTC), "0.2"),
    ]
    one_line = ",".join((
        daily_store.format_utc(rows[0][0]),
        rows[0][1],
        "",
        daily_store.format_utc(now),
        daily_store.origin_for(rows[0][0], now),
    )) + "\n"
    byte_cap = len(one_line.encode("utf-8"))
    row_cap = 1 if cap_kind == "rows" else 100
    series_byte_cap = 1_000_000 if cap_kind == "rows" else byte_cap
    monkeypatch.setattr(daily_store, "MAX_SOURCE_ROWS", row_cap)
    monkeypatch.setattr(daily_store, "MAX_SERIES_SOURCE_BYTES", series_byte_cap)
    original_read = daily_store.read_events
    both_reading = Barrier(2)

    def synchronize_preflight(venue, symbol):
        result = original_read(venue, symbol)
        try:
            both_reading.wait(timeout=0.25)
        except Exception:
            pass
        return result

    monkeypatch.setattr(daily_store, "read_events", synchronize_preflight)
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(
            lambda row: daily_store.append_events("Binance", "BTC", [row], now),
            rows,
        ))
    stored = original_read("Binance", "BTC")
    assert sum(outcome.written for outcome in outcomes) == 1
    assert stored.source_rows <= row_cap
    assert stored.source_bytes <= series_byte_cap


@pytest.mark.parametrize("text,expected", [
    ("0", 0.0),
    ("1e-100", 1e-100),
    ("1e100", 1e100),
    ("0.1", 0.1),
])
def test_source_decimal_accepts_bounded_ascii_values(text, expected):
    assert daily_store.parse_number(text) == expected


@pytest.mark.parametrize("text", [
    "0e-101",
    "0e101",
    "1e-101",
    "1e101",
    "0." + "0" * 100 + "1",
    "1" + "0" * 101,
    " " + "1",
    "NaN",
    "Infinity",
    "١",
    "1" * 129,
])
def test_source_decimal_rejects_out_of_bounds_or_noncanonical_values(text):
    with pytest.raises(ValueError):
        daily_store.parse_number(text)


@pytest.mark.parametrize("n_obs", [0, -1, True, 1.0, "1"])
def test_daily_writer_rejects_nonpositive_or_non_integer_n_obs(n_obs):
    outcome = daily_store.append_daily(
        "Binance", "BTC", "premium",
        [(dt.date(2026, 1, 1), "1", n_obs)],
        NOW,
    )
    assert outcome.written == 0 and outcome.refused == 1


@pytest.mark.parametrize("as_of,collected_at", [
    (
        dt.datetime(2026, 1, 3, 0, 0, 0, 1, tzinfo=UTC),
        dt.datetime(2026, 1, 10, tzinfo=UTC),
    ),
    (
        dt.datetime(2026, 1, 2, 23, 59, 58, tzinfo=UTC),
        dt.datetime(2026, 1, 2, 23, 59, 57, tzinfo=UTC),
    ),
    (
        dt.datetime(2026, 1, 3, 0, 0, 0, tzinfo=UTC),
        dt.datetime(2026, 1, 2, 23, 59, 59, tzinfo=UTC),
    ),
])
def test_daily_writer_rejects_future_source_and_unclosed_receipt(as_of, collected_at):
    outcome = daily_store.append_daily(
        "Binance", "BTC", "premium",
        [(dt.date(2026, 1, 2), "1", as_of, 1)],
        collected_at,
    )
    assert outcome.written == 0 and outcome.refused == 1


def test_daily_reader_rejects_source_after_day_close():
    path = daily_path("Binance", "BTC", "premium")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "2026-01-02,1,2026-01-03T00:00:00.000001Z,forward,1\n",
        encoding="utf-8",
    )
    read = daily_store.read_daily("Binance", "BTC", "premium", NOW)
    assert read.rows == {}
    assert read.invalid_rows == 1


@pytest.mark.parametrize("n_obs", ["0", "-1"])
def test_daily_reader_rejects_nonpositive_n_obs(n_obs):
    row = f"2026-01-01,1,2026-01-02T00:00:00Z,forward,{n_obs}"
    assert daily_store._parse_daily(row) is None


def test_reader_consumes_only_one_byte_past_the_series_byte_cap(monkeypatch):
    path = daily_path("Binance", "BTC", "premium")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * 100)
    original_open_file = daily_store.securefs.open_file
    consumed = 0

    class CountingFile:
        def __init__(self, target, mode, root):
            self.context = original_open_file(target, mode, root=root)
            self.stream = None

        def __enter__(self):
            self.stream = self.context.__enter__()
            return self

        def __exit__(self, exc_type, exc, tb):
            return self.context.__exit__(exc_type, exc, tb)

        def readline(self, limit):
            nonlocal consumed
            raw = self.stream.readline(limit)
            consumed += len(raw)
            return raw

    def counted_open_file(target, mode="rb", *, root=None):
        return CountingFile(target, mode, root)

    monkeypatch.setattr(daily_store.securefs, "open_file", counted_open_file)
    monkeypatch.setattr(daily_store, "MAX_SERIES_SOURCE_BYTES", 3)
    with pytest.raises(daily_store.StoreIntegrityError):
        daily_store.read_daily("Binance", "BTC", "premium", NOW)
    assert consumed == 4
