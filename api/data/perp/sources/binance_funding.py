"""Binance USD-M funding history over REST (`/fapi/v1/fundingRate`). Never raises.

Stage 0 shape: a list of `{symbol, fundingTime, fundingRate, markPrice, rateType}`,
`fundingTime` in numeric milliseconds, at most 1,000 rows per request. Paging uses
bounded `startTime`/`endTime` windows of at most 300 days (about 900 events at 3 a
day); `startTime=0` is not an oldest-first cursor and is never used as one.
"""
from __future__ import annotations

import datetime as dt

import httpx

from api.data.perp import daily_store
from api.data.perp.sources import transport

URL = "https://fapi.binance.com/fapi/v1/fundingRate"
MARKETS = {"BTC": "BTCUSDT", "ETH": "ETHUSDT"}
WINDOW_DAYS = 300
ROW_CAP = 1000


def _row(item: object, market: str) -> tuple[int, str] | None:
    if not isinstance(item, dict) or item.get("symbol") != market:
        return None
    time_ms = item.get("fundingTime")
    rate = item.get("fundingRate")
    if isinstance(time_ms, bool) or not isinstance(time_ms, int) or time_ms < 0:
        return None
    try:
        daily_store.parse_number(rate)
    except ValueError:
        return None
    return time_ms, rate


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
    """Funding events with `start <= time <= end` as `(datetime, rate_text)` rows."""
    market = MARKETS.get(symbol)
    if market is None:
        return transport.unavailable(["unknown-symbol"])

    async def fetch_window(lo: int, hi: int):
        got = await transport.request(
            client, "GET", URL,
            params={"symbol": market, "startTime": lo, "endTime": hi, "limit": ROW_CAP},
            sleep=sleep, utc_clock=utc_clock,
        )
        if got.status != "ok":
            return None, got.problems or [got.status]

        if got.received_at_utc is None:
            return None, ["invalid-receipt-clock"]
        body = transport.parse_json(got.body)
        if not isinstance(body, list):
            return None, ["shape-drift"]
        rows = [_row(item, market) for item in body]
        if any(row is None for row in rows):
            return None, ["bad-row"]
        return rows, [], got.received_at_utc

    try:
        return transport.as_events(await transport.walk_windows(
            transport.to_ms(start), transport.to_ms(end),
            window_ms=WINDOW_DAYS * transport.DAY_MS, row_cap=ROW_CAP,
            fetch_window=fetch_window, on_page=on_page,
        ))
    except Exception:  # the adapter boundary never raises
        return transport.unavailable(["unexpected-error"])
