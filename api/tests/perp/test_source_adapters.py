"""Synthetic Stage 0-shaped provider responses; no provider calls or real waits."""
from __future__ import annotations

import asyncio
import datetime as dt
import json

import httpx
import pytest

from api.data.perp.sources import binance_funding, bybit, hyperliquid_funding, transport

UTC = dt.timezone.utc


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


def test_binance_funding_uses_bounded_windows_and_keeps_rate_text():
    calls = []
    receipt_times = iter([
        dt.datetime(2026, 1, 2, 8, tzinfo=UTC),
        dt.datetime(2026, 1, 2, 9, tzinfo=UTC),
    ])

    def handler(request):
        params = request.url.params
        calls.append(dict(params))
        return httpx.Response(200, json=[{
            "symbol": "BTCUSDT", "fundingTime": int(params["startTime"]),
            "fundingRate": "0.0001000", "markPrice": "1", "rateType": "cap",
        }])

    start = dt.datetime(1970, 1, 1, tzinfo=UTC)
    end = start + dt.timedelta(days=301)
    result = _fetch(binance_funding.fetch_funding,
        "BTC", start, end, client=_client(handler), sleep=lambda _: None,
        utc_clock=lambda: next(receipt_times),
    )
    expected_receipts = [
        dt.datetime(2026, 1, 2, 8, tzinfo=UTC),
        dt.datetime(2026, 1, 2, 9, tzinfo=UTC),
    ]
    assert result.status == "ok" and len(calls) == 2
    assert all(int(params["endTime"]) - int(params["startTime"]) < 301 * transport.DAY_MS for params in calls)
    assert all(params["limit"] == "1000" for params in calls)
    assert int(calls[1]["startTime"]) > 0
    assert result.rows == [
        (transport.from_ms(0), "0.0001000", None),
        (transport.from_ms(300 * transport.DAY_MS), "0.0001000", None),
    ]
    assert result.page_receipts == expected_receipts
    assert result.row_receipts == expected_receipts


def test_bybit_funding_parses_timestamp_strings_and_keeps_blank_premium():
    def handler(request):
        assert request.url.params["category"] == "linear"
        return httpx.Response(200, json={"retCode": 0, "result": {"list": [
            {"symbol": "ETHUSDT", "fundingRate": "-0.0010", "fundingRateTimestamp": "1760000000000"}
        ]}})

    start = transport.from_ms(1760000000000)
    receipt = dt.datetime(2026, 1, 2, 8, tzinfo=UTC)
    result = _fetch(bybit.fetch_funding,
        "ETH", start, start, client=_client(handler), sleep=lambda _: None,
        utc_clock=lambda: receipt,
    )
    assert result.status == "ok"
    assert result.rows == [(start, "-0.0010", None)]
    assert result.page_receipts == [receipt] and result.row_receipts == [receipt]


def test_bybit_open_interest_maps_exact_midnight_and_keeps_raw_as_of():
    raw = transport.to_ms(transport.midnight(dt.date(2020, 8, 5)))
    calls = []
    pages = [
        {"retCode": 0, "result": {"list": [{"openInterest": "123.4500", "timestamp": str(raw)}], "nextPageCursor": "next"}},
        {"retCode": 0, "result": {"list": [{"openInterest": "124", "timestamp": str(raw + transport.DAY_MS)}], "nextPageCursor": ""}},
    ]

    def handler(request):
        calls.append(dict(request.url.params))
        return httpx.Response(200, json=pages.pop(0))

    receipt_times = iter([
        dt.datetime(2026, 1, 2, 8, tzinfo=UTC),
        dt.datetime(2026, 1, 2, 9, tzinfo=UTC),
    ])
    result = _fetch(bybit.fetch_open_interest,
        "BTC", dt.date(2020, 8, 4), dt.date(2020, 8, 5), client=_client(handler),
        sleep=lambda _: None, utc_clock=lambda: next(receipt_times),
    )
    expected_receipts = [
        dt.datetime(2026, 1, 2, 8, tzinfo=UTC),
        dt.datetime(2026, 1, 2, 9, tzinfo=UTC),
    ]
    assert result.status == "ok" and len(calls) == 2
    assert result.rows == [
        (dt.date(2020, 8, 4), "123.4500", transport.from_ms(raw), 1),
        (dt.date(2020, 8, 5), "124", transport.from_ms(raw + transport.DAY_MS), 1),
    ]
    assert result.page_receipts == expected_receipts
    assert result.row_receipts == expected_receipts
    assert calls[0]["intervalTime"] == "1d" and calls[0]["limit"] == "200"
    assert calls[1]["cursor"] == "next"


def test_bybit_non_midnight_oi_timestamp_is_a_source_shape_failure():
    raw = transport.to_ms(transport.midnight(dt.date(2020, 8, 5))) + 60_000

    def handler(request):
        return httpx.Response(200, json={"retCode": 0, "result": {
            "list": [{"openInterest": "123", "timestamp": str(raw)}], "nextPageCursor": ""
        }})

    result = _fetch(bybit.fetch_open_interest,
        "BTC", dt.date(2020, 8, 4), dt.date(2020, 8, 4), client=_client(handler), sleep=lambda _: None
    )
    assert result.status == "unavailable" and result.rows == []
    assert "non-midnight-open-interest-timestamp" in result.problems


def test_bybit_open_interest_repeated_cursor_fails_closed():
    raw = transport.to_ms(transport.midnight(dt.date(2020, 8, 5)))

    def handler(request):
        return httpx.Response(200, json={"retCode": 0, "result": {
            "list": [{"openInterest": "123", "timestamp": str(raw)}], "nextPageCursor": "same"
        }})

    result = _fetch(bybit.fetch_open_interest,
        "BTC", dt.date(2020, 8, 4), dt.date(2020, 8, 4), client=_client(handler), sleep=lambda _: None
    )
    assert result.status == "unavailable" and result.rows == []
    assert "repeated-cursor" in result.problems


def test_bybit_open_interest_exact_full_page_without_cursor_fails_closed():
    first_day = dt.date(2020, 8, 4)
    raw_start = transport.to_ms(transport.midnight(first_day + dt.timedelta(days=1)))
    page = [
        {"openInterest": str(index + 1), "timestamp": str(raw_start + index * transport.DAY_MS)}
        for index in range(bybit.OPEN_INTEREST_PAGE_LIMIT)
    ]
    calls = []

    def handler(request):
        calls.append(dict(request.url.params))
        return httpx.Response(200, json={"retCode": 0, "result": {"list": page}})

    result = _fetch(bybit.fetch_open_interest,
        "BTC", first_day, first_day + dt.timedelta(days=bybit.OPEN_INTEREST_PAGE_LIMIT - 1),
        client=_client(handler), sleep=lambda _: None,
    )

    assert result.status == "unavailable" and result.rows == []
    assert result.problems == ["page-cap-without-cursor"] and result.pages == 1
    assert len(calls) == 1 and calls[0]["limit"] == "200" and "cursor" not in calls[0]


def test_hyperliquid_funding_preserves_nullable_premium_and_serial_windows():
    body = [{"coin": "BTC", "fundingRate": "0.0001", "premium": "0.0001234500", "time": 1_700_000_000_123}]
    calls = []
    waits = []

    def handler(request):
        call = json.loads(request.content)
        calls.append(call)
        rows = body if call["startTime"] <= body[0]["time"] <= call["endTime"] else []
        return httpx.Response(200, json=rows)

    start = dt.datetime(2023, 11, 1, tzinfo=UTC)
    end = start + dt.timedelta(days=20)
    receipt_times = iter([
        dt.datetime(2026, 1, 2, 8, tzinfo=UTC),
        dt.datetime(2026, 1, 2, 9, tzinfo=UTC),
    ])
    result = _fetch(hyperliquid_funding.fetch_funding,
        "BTC", start, end, client=_client(handler), sleep=waits.append,
        utc_clock=lambda: next(receipt_times),
    )
    expected_receipts = [
        dt.datetime(2026, 1, 2, 8, tzinfo=UTC),
        dt.datetime(2026, 1, 2, 9, tzinfo=UTC),
    ]
    assert result.status == "ok" and len(calls) == 2
    assert waits == [hyperliquid_funding.REQUEST_SPACING_SECONDS]
    assert result.rows == [(transport.from_ms(body[0]["time"]), "0.0001", "0.0001234500")]
    assert result.page_receipts == expected_receipts
    assert result.row_receipts == [expected_receipts[0]]
    assert all(call["type"] == "fundingHistory" and call["coin"] == "BTC" for call in calls)


def test_hyperliquid_bad_premium_shape_returns_no_partial_rows():
    calls = []

    def handler(request):
        call = json.loads(request.content)
        calls.append(call)
        premium = None if len(calls) == 1 else "not-a-decimal"
        return httpx.Response(200, json=[{
            "coin": "BTC", "fundingRate": ".001", "premium": premium,
            "time": call["startTime"],
        }])

    start = dt.datetime(1970, 1, 1, tzinfo=UTC)
    result = _fetch(hyperliquid_funding.fetch_funding,
        "BTC", start, start + dt.timedelta(days=20), client=_client(handler), sleep=lambda _: None
    )
    assert result.status == "unavailable" and result.rows == []
    assert "bad-row" in result.problems


@pytest.mark.parametrize("venue,cap", [
    ("Binance", binance_funding.ROW_CAP),
    ("Bybit", bybit.FUNDING_ROW_CAP),
    ("Hyperliquid", hyperliquid_funding.ROW_CAP),
])
def test_funding_adapter_splits_a_full_provider_window_before_return(venue, cap):
    start = dt.datetime(2023, 11, 1, tzinfo=UTC)
    end = start + dt.timedelta(days=20)
    calls = []
    waits = []

    def handler(request):
        if request.method == "POST":
            params = json.loads(request.content)
            lo, hi = params["startTime"], params["endTime"]
        else:
            params = request.url.params
            lo, hi = int(params["startTime"]), int(params["endTime"])
        calls.append(hi - lo + 1)
        count = cap if hi - lo + 1 > 15 * transport.DAY_MS else 1
        if venue == "Binance":
            rows = [{"symbol": "BTCUSDT", "fundingTime": lo + i * 1_000,
                     "fundingRate": ".001"} for i in range(count)]
            return httpx.Response(200, json=rows)
        if venue == "Bybit":
            rows = [{"symbol": "BTCUSDT", "fundingRateTimestamp": str(lo + i * 1_000),
                     "fundingRate": ".001"} for i in range(count)]
            return httpx.Response(200, json={"retCode": 0, "result": {"list": rows}})
        rows = [{"coin": "BTC", "fundingRate": ".001", "premium": None,
                 "time": lo + i * 1_000} for i in range(count)]
        return httpx.Response(200, json=rows)

    client = _client(handler)
    fetch = {
        "Binance": binance_funding.fetch_funding,
        "Bybit": bybit.fetch_funding,
        "Hyperliquid": hyperliquid_funding.fetch_funding,
    }[venue]
    result = _fetch(fetch, "BTC", start, end, client=client, sleep=waits.append)
    assert result.status == "ok" and result.rows
    assert calls[0] > 15 * transport.DAY_MS
    assert result.pages > len(result.rows)
    if venue == "Hyperliquid":
        assert waits == [hyperliquid_funding.REQUEST_SPACING_SECONDS] * (len(calls) - 1)
@pytest.mark.parametrize(("has_next", "expected_status", "expected_problem"), [
    (False, "ok", None),
    (True, "unavailable", "page-limit"),
])
def test_bybit_open_interest_256_page_boundary(has_next, expected_status, expected_problem):
    timestamp = transport.to_ms(transport.midnight(dt.date(2026, 1, 2)))
    calls = []

    def handler(request):
        calls.append(request)
        page_number = len(calls)
        cursor = f"cursor-{page_number}" if page_number < 256 or has_next else ""
        return httpx.Response(200, json={"retCode": 0, "result": {
            "list": [{"openInterest": "1", "timestamp": str(timestamp)}],
            "nextPageCursor": cursor,
        }})

    result = _fetch(bybit.fetch_open_interest,
        "BTC", dt.date(2026, 1, 1), dt.date(2026, 1, 1),
        client=_client(handler), sleep=lambda _: None,
    )
    assert len(calls) == 256 and result.pages == 256
    assert result.status == expected_status
    if expected_problem:
        assert result.problems == [expected_problem] and result.rows == []
