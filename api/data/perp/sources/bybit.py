"""Bybit V5 funding history and daily open interest (linear). Never raises.

Stage 0 shapes:
* `/v5/market/funding/history`: `result.list` of `{symbol, fundingRate,
  fundingRateTimestamp}`, newest first, timestamp a string of milliseconds, at most
  200 rows. Paged in `startTime`/`endTime` windows of at most 59 days (about 180
  events at 3 a day).
* `/v5/market/open-interest` with `intervalTime=1d`: `result.list` of
  `{openInterest, timestamp}` plus `result.nextPageCursor`, followed until it is
  empty. A repeated cursor is a problem, never "complete".

Open-interest date mapping (assistant-selected product behavior, not a provider
guarantee): only an exactly-midnight UTC timestamp is accepted; it maps to the
preceding UTC date and remains the row's raw `as_of_utc`. Other times are rejected.
"""
from __future__ import annotations

import datetime as dt

import httpx

from api.data.perp import daily_store
from api.data.perp.sources import transport

FUNDING_URL = "https://api.bybit.com/v5/market/funding/history"
OPEN_INTEREST_URL = "https://api.bybit.com/v5/market/open-interest"
MARKETS = {"BTC": "BTCUSDT", "ETH": "ETHUSDT"}
FUNDING_WINDOW_DAYS = 59
FUNDING_ROW_CAP = 200
OPEN_INTEREST_PAGE_LIMIT = 200
OPEN_INTEREST_MAX_PAGES = 256

_DAY = dt.timedelta(days=1)


def _result(body: object) -> dict | None:
    """The `result` object of a successful V5 answer, else None."""
    if not isinstance(body, dict) or body.get("retCode") != 0:
        return None
    result = body.get("result")
    if not isinstance(result, dict) or not isinstance(result.get("list"), list):
        return None
    return result


def _number(text: object) -> str | None:
    try:
        daily_store.parse_number(text)
    except ValueError:
        return None
    return text


async def fetch_funding(
    symbol: str,
    start: dt.datetime,
    end: dt.datetime,
    *,
    client: httpx.AsyncClient,
    sleep: transport.Sleeper | None = None,
    on_page: transport.PageHook | None = None,
    utc_clock: transport.ReceiptClock | None = None,
) -> transport.SourceResult:
    """Funding events as `(datetime, rate_text, None)` rows."""
    market = MARKETS.get(symbol)
    if market is None:
        return transport.unavailable(["unknown-symbol"])

    async def fetch_window(lo: int, hi: int):
        got = await transport.request(
            client, "GET", FUNDING_URL,
            params={"category": "linear", "symbol": market, "startTime": lo, "endTime": hi,
                    "limit": FUNDING_ROW_CAP},
            sleep=sleep, utc_clock=utc_clock,
        )
        if got.status != "ok":
            return None, got.problems or [got.status]

        if got.received_at_utc is None:
            return None, ["invalid-receipt-clock"]
        result = _result(transport.parse_json(got.body))
        if result is None:
            return None, ["shape-drift"]
        rows: list[tuple[int, str]] = []
        for item in result["list"]:
            if not isinstance(item, dict) or item.get("symbol") != market:
                return None, ["bad-row"]
            time_ms = transport.int_ms(item.get("fundingRateTimestamp"))
            rate = _number(item.get("fundingRate"))
            if time_ms is None or rate is None:
                return None, ["bad-row"]
            rows.append((time_ms, rate))
        return rows, [], got.received_at_utc

    try:
        return transport.as_events(await transport.walk_windows(
            transport.to_ms(start), transport.to_ms(end),
            window_ms=FUNDING_WINDOW_DAYS * transport.DAY_MS, row_cap=FUNDING_ROW_CAP,
            fetch_window=fetch_window, on_page=on_page,
        ))
    except Exception:  # the adapter boundary never raises
        return transport.unavailable(["unexpected-error"])

async def _open_interest(
    market: str, lo: int, hi: int, client: httpx.AsyncClient,
    sleep: transport.Sleeper | None, on_page: transport.PageHook | None,
    utc_clock: transport.ReceiptClock | None,
) -> transport.SourceResult:
    values: dict[int, str] = {}
    value_receipts: dict[int, dt.datetime] = {}
    page_receipts: list[dt.datetime] = []
    seen_cursors: set[str] = set()
    cursor = ""
    pages = 0
    while True:
        params = {"category": "linear", "symbol": market, "intervalTime": "1d",
                  "startTime": lo, "endTime": hi, "limit": OPEN_INTEREST_PAGE_LIMIT}
        if cursor:
            params["cursor"] = cursor
        got = await transport.request(
            client, "GET", OPEN_INTEREST_URL, params=params, sleep=sleep, utc_clock=utc_clock,
        )
        if got.status != "ok":
            return transport.unavailable(got.problems or [got.status], pages)
        pages += 1
        if got.received_at_utc is None:
            return transport.unavailable(["invalid-receipt-clock"], pages)
        page_receipts.append(got.received_at_utc)
        result = _result(transport.parse_json(got.body))
        if result is None or len(result["list"]) > OPEN_INTEREST_PAGE_LIMIT:
            return transport.unavailable(["shape-drift"], pages)
        if len(result["list"]) == OPEN_INTEREST_PAGE_LIMIT and not result.get("nextPageCursor"):
            return transport.unavailable(["page-cap-without-cursor"], pages)
        for item in result["list"]:
            time_ms = transport.int_ms(item.get("timestamp")) if isinstance(item, dict) else None
            value = _number(item.get("openInterest")) if isinstance(item, dict) else None
            if time_ms is None or value is None:
                return transport.unavailable(["bad-row"], pages)
            if time_ms % transport.DAY_MS != 0:
                return transport.unavailable(["non-midnight-open-interest-timestamp"], pages)
            if not lo <= time_ms <= hi:
                return transport.unavailable(["row-outside-window"], pages)
            if time_ms in values:
                if float(values[time_ms]) != float(value):
                    return transport.unavailable(["conflicting-rows"], pages)
            else:
                values[time_ms] = value
                value_receipts[time_ms] = got.received_at_utc
        if on_page is not None and not on_page():
            return transport.unavailable([transport.PROBLEM_LOCK_LOST], pages)
        next_cursor = result.get("nextPageCursor")
        if next_cursor is None or next_cursor == "":
            break
        if not isinstance(next_cursor, str) or next_cursor in seen_cursors:
            return transport.unavailable(["repeated-cursor"], pages)
        if pages >= OPEN_INTEREST_MAX_PAGES:
            return transport.unavailable(["page-limit"], pages)
        seen_cursors.add(next_cursor)
        cursor = next_cursor
    timestamps = sorted(values)
    rows = [(transport.from_ms(time_ms).date() - _DAY, values[time_ms],
             transport.from_ms(time_ms), 1) for time_ms in timestamps]
    return transport.SourceResult(
        transport.STATUS_OK, rows, [], pages, page_receipts,
        [value_receipts[time_ms] for time_ms in timestamps],
    )


async def fetch_open_interest(
    symbol: str,
    first_day: dt.date,
    last_day: dt.date,
    *,
    client: httpx.AsyncClient,
    sleep: transport.Sleeper | None = None,
    on_page: transport.PageHook | None = None,
    utc_clock: transport.ReceiptClock | None = None,
) -> transport.SourceResult:
    """Closed-day OI as `(date, value_text, raw_as_of_utc, n_obs)` rows.

    The request covers the row stamps `first_day + 1 day 00:00` to `last_day + 1 day
    00:00` UTC; every page is read before any row is returned.
    """
    market = MARKETS.get(symbol)
    if market is None:
        return transport.unavailable(["unknown-symbol"])
    lo = transport.to_ms(transport.midnight(first_day + _DAY))
    hi = transport.to_ms(transport.midnight(last_day + _DAY))
    try:
        return await _open_interest(market, lo, hi, client, sleep, on_page, utc_clock)
    except Exception:  # the adapter boundary never raises
        return transport.unavailable(["unexpected-error"])
