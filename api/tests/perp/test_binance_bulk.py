"""Bounded, in-memory Binance bulk archive parsing; never extracts or writes data."""
from __future__ import annotations

import asyncio
import csv
import io
import zipfile
import datetime as dt
import httpx

import pytest

from api.data.perp.sources import binance_bulk


def _client(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def _fetch(fetcher, *args, **kwargs):
    client = kwargs["client"]

    async def execute():
        try:
            return await fetcher(*args, **kwargs)
        finally:
            await client.aclose()

    return asyncio.run(execute())

METRICS_HEADER = [
    "create_time", "symbol", "sum_open_interest", "sum_open_interest_value",
    "count_toptrader_long_short_ratio", "sum_toptrader_long_short_ratio",
    "count_long_short_ratio", "sum_taker_long_short_vol_ratio",
]
METRICS_ROW = ["2026-01-02 23:55:00", "BTCUSDT", "101", "202", "1", "2", "3", "4"]
PREMIUM_HEADER = ["open_time", "open", "high", "low", "close", "volume", "close_time",
                  "quote_volume", "count", "taker_buy_volume", "taker_buy_quote_volume", "ignore"]
PREMIUM_ROW = ["1767312000000", "1", "2", "0.5", "1.234500", "4", "1767398399999", "5", "6", "7", "8", "0"]


def _csv(rows):
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8")


def _zip(name, body):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(name, body)
    return buffer.getvalue()


def test_metrics_and_premium_archive_urls_and_member_shape_match_source_layout():
    day = dt.date(2026, 1, 2)
    metrics_url, metrics_name = binance_bulk._url("metrics", "BTCUSDT", day, monthly=False)
    monthly_url, monthly_name = binance_bulk._url("metrics", "BTCUSDT", day, monthly=True)
    premium_url, premium_name = binance_bulk._url("premium", "BTCUSDT", day, monthly=False)
    premium_monthly_url, premium_monthly_name = binance_bulk._url("premium", "BTCUSDT", day, monthly=True)
    assert metrics_url == f"{binance_bulk.BASE_URL}/daily/metrics/BTCUSDT/BTCUSDT-metrics-2026-01-02.zip"
    assert metrics_name == "BTCUSDT-metrics-2026-01-02.csv"
    assert monthly_url == f"{binance_bulk.BASE_URL}/monthly/metrics/BTCUSDT/BTCUSDT-metrics-2026-01.zip"
    assert monthly_name == "BTCUSDT-metrics-2026-01.csv"
    assert metrics_url.rsplit("/", 1)[1] == f"{metrics_name[:-4]}.zip"
    assert monthly_url.rsplit("/", 1)[1] == f"{monthly_name[:-4]}.zip"
    assert premium_url == f"{binance_bulk.BASE_URL}/daily/premiumIndexKlines/BTCUSDT/1d/BTCUSDT-1d-2026-01-02.zip"
    assert premium_name == "BTCUSDT-1d-2026-01-02.csv"
    assert premium_monthly_url == f"{binance_bulk.BASE_URL}/monthly/premiumIndexKlines/BTCUSDT/1d/BTCUSDT-1d-2026-01.zip"
    assert premium_monthly_name == "BTCUSDT-1d-2026-01.csv"
    payload = _csv([METRICS_HEADER, METRICS_ROW])
    assert binance_bulk.read_archive(_zip(metrics_name, payload), metrics_name) == payload

def test_metrics_parser_is_positional_and_preserves_unsorted_duplicates():
    payload = _csv([METRICS_HEADER, METRICS_ROW, METRICS_ROW])
    parsed = binance_bulk.parse_metrics_csv(payload, "BTCUSDT")
    assert len(parsed) == 2
    assert parsed[0].timestamp.isoformat() == "2026-01-02T23:55:00+00:00"
    assert parsed[0].open_interest == "101" and parsed[0].long_short_accounts == "3"
    assert parsed[0] == parsed[1]


def test_metrics_parser_accepts_headerless_rows():
    parsed = binance_bulk.parse_metrics_csv(_csv([METRICS_ROW]), "BTCUSDT")
    assert len(parsed) == 1 and parsed[0].open_interest == "101"


def test_metrics_parser_preserves_blank_optional_values_as_missing():
    blank_unused = METRICS_ROW.copy()
    blank_unused[7] = ""
    blank_open_interest = METRICS_ROW.copy()
    blank_open_interest[2] = ""
    blank_long_short = METRICS_ROW.copy()
    blank_long_short[6] = ""

    parsed = binance_bulk.parse_metrics_csv(
        _csv([METRICS_HEADER, blank_unused, blank_open_interest, blank_long_short]),
        "BTCUSDT",
    )

    assert parsed[0].open_interest == "101" and parsed[0].long_short_accounts == "3"
    assert parsed[1].open_interest is None and parsed[1].long_short_accounts == "3"
    assert parsed[2].open_interest == "101" and parsed[2].long_short_accounts is None
    assert [record.raw_fields for record in parsed] == [
        tuple(blank_unused), tuple(blank_open_interest), tuple(blank_long_short),
    ]


@pytest.mark.parametrize("field_index", [2, 6, 7])
def test_metrics_parser_rejects_nonblank_malformed_numeric_values(field_index):
    row = METRICS_ROW.copy()
    row[field_index] = "not-a-number"
    with pytest.raises(ValueError, match="invalid-metrics-row"):
        binance_bulk.parse_metrics_csv(_csv([METRICS_HEADER, row]), "BTCUSDT")


def test_premium_parser_accepts_headered_and_headerless_and_keeps_close_text():
    for payload in (_csv([PREMIUM_HEADER, PREMIUM_ROW]), _csv([PREMIUM_ROW])):
        parsed = binance_bulk.parse_premium_csv(payload, "BTCUSDT")
        assert len(parsed) == 1
        assert parsed[0].close == "1.234500"
        assert parsed[0].timestamp.year == 2026


@pytest.mark.parametrize("payload", [
    _csv([METRICS_HEADER, ["x"]]),
    _csv([METRICS_HEADER, METRICS_ROW[:-1]]),
    _csv([METRICS_HEADER, ["x" * 4097] + METRICS_ROW[1:]]),
])
def test_csv_parser_rejects_malformed_or_overlong_rows(payload):
    with pytest.raises(ValueError):
        binance_bulk.parse_metrics_csv(payload, "BTCUSDT")


def test_csv_row_cap_is_enforced_before_rows_are_returned():
    assert len(binance_bulk.parse_metrics_csv(_csv([METRICS_ROW] * 10_000), "BTCUSDT")) == 10_000
    with pytest.raises(ValueError, match="csv-row-limit"):
        binance_bulk.parse_metrics_csv(_csv([METRICS_ROW] * 10_001), "BTCUSDT")

def test_archive_limit_boundaries_and_member_read_are_bounded():
    name = "BTCUSDT-metrics-2026-01-02.csv"
    body = _csv([METRICS_HEADER, METRICS_ROW])
    archive = _zip(name, body)
    assert binance_bulk.read_archive(archive, name, max_archive_bytes=len(archive), max_member_bytes=len(body)) == body
    with pytest.raises(ValueError, match="archive-too-large"):
        binance_bulk.read_archive(archive, name, max_archive_bytes=len(archive) - 1, max_member_bytes=len(body))
    with pytest.raises(ValueError, match="member-too-large"):
        binance_bulk.read_archive(archive, name, max_archive_bytes=len(archive), max_member_bytes=len(body) - 1)



def test_bulk_fetch_rejects_member_stream_overrun_and_returns_no_partial_rows(monkeypatch):
    good_body = _csv([METRICS_HEADER, METRICS_ROW])
    good_archive = _zip("BTCUSDT-metrics-2026-01-02.csv", good_body)
    overrun_archive = _zip("BTCUSDT-metrics-2026-01-03.csv", b"x" * 1025)
    expected_member = [""]
    read_sizes = []

    class TrackedStream(io.BytesIO):
        def read(self, size=-1):
            read_sizes.append(size)
            return super().read(size)

    class FakeArchive:
        def __init__(self, fileobj, *_args, **_kwargs):
            payload = fileobj.getvalue()
            self.member_body = good_body if payload == good_archive else b"x" * 1025
            self.info = zipfile.ZipInfo(expected_member[0])
            self.info.file_size = len(good_body) if payload == good_archive else 1024
            self.info.compress_size = self.info.file_size

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def infolist(self):
            return [self.info]

        def open(self, _info, _mode="r"):
            return TrackedStream(self.member_body)

    read_archive = binance_bulk.read_archive

    def small_limit_read_archive(payload, expected):
        expected_member[0] = expected
        return read_archive(payload, expected, max_member_bytes=1024)

    monkeypatch.setattr(binance_bulk, "read_archive", small_limit_read_archive)
    monkeypatch.setattr(binance_bulk.zipfile, "ZipFile", FakeArchive)

    def respond(request):
        if "/monthly/" in request.url.path:
            return httpx.Response(404)
        if request.url.path.endswith("2026-01-02.zip"):
            return httpx.Response(200, content=good_archive)
        return httpx.Response(200, content=overrun_archive)

    result = _fetch(
        binance_bulk.fetch_metrics,
        "BTC", dt.date(2026, 1, 2), dt.date(2026, 1, 3),
        client=_client(respond), sleep=lambda _: None,
    )
    assert result.status == "unavailable" and result.rows == []
    assert result.problems == ["member-too-large"] and result.pages == 3
    assert read_sizes[-1] == 1025 and all(0 <= size <= 1025 for size in read_sizes)


def test_archive_rejects_unexpected_duplicate_traversal_absolute_and_directory_members():
    expected = "BTCUSDT-metrics-2026-01-02.csv"
    content = _csv([METRICS_HEADER, METRICS_ROW])
    hostile = [
        _zip("other.csv", content),
        _zip("../" + expected, content),
        _zip("C:/" + expected, content),
        _zip("/" + expected, content),
    ]
    for archive in hostile:
        with pytest.raises(ValueError):
            binance_bulk.read_archive(archive, expected)

    duplicate = io.BytesIO()
    with zipfile.ZipFile(duplicate, "w") as zf:
        zf.writestr(expected, content)
        zf.writestr(expected, content)
    with pytest.raises(ValueError, match="member-count"):
        binance_bulk.read_archive(duplicate.getvalue(), expected)

    directory = io.BytesIO()
    with zipfile.ZipFile(directory, "w") as zf:
        zf.writestr(expected + "/", b"")
    with pytest.raises(ValueError):
        binance_bulk.read_archive(directory.getvalue(), expected)


def test_archive_rejects_encrypted_member_without_reading_rows():
    name = "BTCUSDT-metrics-2026-01-02.csv"
    archive = bytearray(_zip(name, _csv([METRICS_ROW])))
    local = archive.index(b"PK\x03\x04")
    central = archive.index(b"PK\x01\x02")
    archive[local + 6] |= 1
    archive[central + 8] |= 1
    with pytest.raises(ValueError, match="unsafe-archive-member"):
        binance_bulk.read_archive(bytes(archive), name)


def test_bulk_fetch_falls_back_from_missing_month_archive_to_daily_archive():
    calls = []
    expected = "BTCUSDT-1d-2026-01-02.csv"
    archive = _zip(expected, _csv([PREMIUM_HEADER, PREMIUM_ROW]))
    receipt = dt.datetime(2026, 1, 3, 4, tzinfo=dt.timezone.utc)

    def handler(request):
        calls.append(request.url.path)
        if "/monthly/" in request.url.path:
            return httpx.Response(404)
        assert request.url.path.endswith(expected[:-4] + ".zip")
        return httpx.Response(200, content=archive)

    result = _fetch(
        binance_bulk.fetch_premium,
        "BTC", dt.date(2026, 1, 2), dt.date(2026, 1, 2),
        client=_client(handler), sleep=lambda _: None, utc_clock=lambda: receipt,
    )
    assert result.status == "ok"
    assert len(result.rows) == 1 and result.rows[0].close == "1.234500"
    assert result.page_receipts == [receipt]
    assert len(calls) == 2 and any("/monthly/" in path for path in calls)

def test_partial_month_request_accepts_full_month_rows_then_filters_requested_dates():
    calls = []
    filename = "BTCUSDT-metrics-2026-01.csv"
    rows = [
        METRICS_HEADER,
        ["2026-01-02 00:00:00", "BTCUSDT", "100", "202", "1", "2", "3", "4"],
        ["2026-01-09 23:55:00", "BTCUSDT", "101", "202", "1", "2", "3", "4"],
        ["2026-01-10 00:00:00", "BTCUSDT", "102", "202", "1", "2", "3", "4"],
        ["2026-01-31 23:55:00", "BTCUSDT", "103", "202", "1", "2", "3", "4"],
    ]
    archive = _zip(filename, _csv(rows))

    def handler(request):
        calls.append(request.url.path)
        return httpx.Response(200, content=archive)

    result = _fetch(
        binance_bulk.fetch_metrics,
        "BTC", dt.date(2026, 1, 2), dt.date(2026, 1, 9),
        client=_client(handler), sleep=lambda _: None,
    )

    assert result.status == "ok"
    assert [row.timestamp.date() for row in result.rows] == [
        dt.date(2026, 1, 2), dt.date(2026, 1, 9),
    ]
    assert len(calls) == 1 and "/monthly/" in calls[0]


def test_bulk_fetch_rejects_monthly_row_outside_actual_archive_month():
    filename = "BTCUSDT-metrics-2026-01.csv"
    row = ["2026-02-01 00:00:00", "BTCUSDT", "100", "202", "1", "2", "3", "4"]
    archive = _zip(filename, _csv([METRICS_HEADER, row]))

    result = _fetch(
        binance_bulk.fetch_metrics,
        "BTC", dt.date(2026, 1, 2), dt.date(2026, 1, 9),
        client=_client(lambda _request: httpx.Response(200, content=archive)),
        sleep=lambda _: None,
    )

    assert result.status != "ok"
    assert "row-outside-archive" in result.problems


def test_bulk_daily_fallback_rejects_row_outside_actual_archive_day():
    filename = "BTCUSDT-metrics-2026-01-02.csv"
    row = ["2026-01-03 00:00:00", "BTCUSDT", "100", "202", "1", "2", "3", "4"]
    archive = _zip(filename, _csv([METRICS_HEADER, row]))

    def handler(request):
        if "/monthly/" in request.url.path:
            return httpx.Response(404)
        return httpx.Response(200, content=archive)

    result = _fetch(
        binance_bulk.fetch_metrics,
        "BTC", dt.date(2026, 1, 2), dt.date(2026, 1, 2),
        client=_client(handler), sleep=lambda _: None,
    )

    assert result.status != "ok"
    assert "row-outside-archive" in result.problems


def test_archive_rejects_central_directory_above_64_kib():
    name = "BTCUSDT-metrics-2026-01.csv"
    info = zipfile.ZipInfo(name)
    info.extra = (0xCAFE).to_bytes(2, "little") + (65_531).to_bytes(2, "little") + b"x" * 65_531
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as output:
        output.writestr(info, b"header\n")
    with pytest.raises(ValueError, match="central-directory-too-large"):
        binance_bulk.read_archive(archive.getvalue(), name)
