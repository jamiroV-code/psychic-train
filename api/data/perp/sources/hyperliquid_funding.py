"""Hyperliquid funding history (`info` endpoint, `fundingHistory`). Never raises.

Stage 0 shape: a list of `{coin, fundingRate, premium, time}`, `time` in numeric
milliseconds (often a few milliseconds, sometimes minutes, after the hour), at most
500 rows per request, paged by `startTime`/`endTime` only (no cursor).

Windows are at most 19 days (456 events at 24 a day, under the 500-row cap) and are
asked one after another, never at the same time: the Stage 0 parallel capture drew
HTTP 429 and the serial retries at about 1.2 seconds spacing recovered. The nullable
`premium` is retained unchanged as event `source_premium`; snapshot `hl_premium` is
a distinct S1 `metaAndAssetCtxs` field.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import inspect


from api.data.perp import daily_store
from api.data.perp.sources import transport

URL = "https://api.hyperliquid.xyz/info"
COINS = ("BTC", "ETH")
WINDOW_DAYS = 19
ROW_CAP = 500
REQUEST_SPACING_SECONDS = 1.2


def _row(item: object, coin: str) -> tuple[int, str, str | None] | None:
    if not isinstance(item, dict) or item.get("coin") != coin:
        return None
    time_ms = item.get("time")
    rate = item.get("fundingRate")
    premium = item.get("premium")
    if isinstance(time_ms, bool) or not isinstance(time_ms, int) or time_ms < 0:
        return None
    try:
        daily_store.parse_number(rate)
        if premium is not None:
            if not isinstance(premium, str):
                return None
            daily_store.parse_number(premium)
    except ValueError:
        return None
    return time_ms, rate, premium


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
    """Funding events with their unchanged nullable premium source value."""
    if symbol not in COINS:
        return transport.unavailable(["unknown-symbol"])
    pause = asyncio.sleep if sleep is None else sleep

    async def fetch_window(lo: int, hi: int):
        got = await transport.request(
            client, "POST", URL,
            json_body={"type": "fundingHistory", "coin": symbol, "startTime": lo, "endTime": hi},
            sleep=sleep, utc_clock=utc_clock,
        )
        if got.status != "ok":
            return None, got.problems or [got.status]
        if got.received_at_utc is None:
            return None, ["invalid-receipt-clock"]
        body = transport.parse_json(got.body)
        if not isinstance(body, list):
            return None, ["shape-drift"]
        rows = [_row(item, symbol) for item in body]
        if any(row is None for row in rows):
            return None, ["bad-row"]
        return rows, [], got.received_at_utc
    async def between():
        result = pause(REQUEST_SPACING_SECONDS)
        if inspect.isawaitable(result):
            await result


    try:
        return transport.as_events(await transport.walk_windows(
            transport.to_ms(start), transport.to_ms(end),
            window_ms=WINDOW_DAYS * transport.DAY_MS, row_cap=ROW_CAP,
            fetch_window=fetch_window, on_page=on_page, between=between,
        ))
    except Exception:  # the adapter boundary never raises
        return transport.unavailable(["unexpected-error"])
