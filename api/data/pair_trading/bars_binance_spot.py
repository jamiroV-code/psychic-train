"""Binance spot bar adapter `binance-spot` (Phase 02 Step D2; contracts REF 6, 8.1, 9).

`GET https://api.binance.com/api/v3/klines` (weight 2, up to 1,000 bars, `startTime` paging), documented at
https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints#klinecandlestick-data .
Row `[open time, open, high, low, close, volume, close time, quote asset volume, number of trades, taker buy base
asset volume, taker buy quote asset volume, ignore]`.

Order inside every call: `sources.gated_client("binance-spot", "collect")` (refused: `source-not-approved`, no client
is constructed), `budget.acquire("api.binance.com", 2)`, the request, `budget.report(...)` with the IP-wide
`X-MBX-USED-WEIGHT-1M` header (Binance is the only host that sends one). A 429, 418 or 403 is reported (the ledger
halts the host for every caller) and returned as `source-unavailable`, never raised into a sweep.

Allow-list projection to the store row; prices are divided by the identity `multiplier` (`identity.to_coin_units`)
and base volumes multiplied by it, so every stored bar is per one coin. The still-open bar is dropped. Only the
fetched intervals 1m, 15m, 1h and 1d are requested.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable

import httpx

from api.data.pair_trading import budget, identity, sources
from api.models.pair_trading.universe import Market

SOURCE = "binance-spot"
HOST = "api.binance.com"
URL = "https://api.binance.com/api/v3/klines"
WEIGHT = 2
LIMIT = 1000
STEP_S = {"1m": 60, "15m": 900, "1h": 3600, "1d": 86400}
HEADER = "X-MBX-USED-WEIGHT-1M"
HALT_STATUSES = (403, 418, 429)


@dataclass
class FetchResult:
    rows: list[dict]
    state: str                          # ok | source-not-approved | source-unavailable
    reason: str = ""
    requests: int = 0


def _ms(t: datetime) -> int:
    return int(t.timestamp() * 1000)


def fetch_bars(market: Market, interval: str, start: datetime, end: datetime, *, now: datetime,
               client_factory: Callable[[], httpx.Client] | None = None, caller: str = SOURCE,
               timeout_s: float = 60.0) -> FetchResult:
    """Completed bars with `start <= ts_open < end`, per one coin."""
    if interval not in STEP_S:
        raise ValueError(f"{SOURCE}: interval {interval} is not fetched")
    client = sources.gated_client(SOURCE, "collect", client_factory or (lambda: httpx.Client(timeout=20.0)))
    if client is None:
        return FetchResult([], "source-not-approved", f"{SOURCE} not approved for collect")
    step, rows, requests = STEP_S[interval], [], 0
    cursor, stop = _ms(start), min(_ms(end), _ms(now)) - 1
    with client:
        while cursor <= stop:
            g = budget.acquire(HOST, WEIGHT, caller=caller, timeout_s=timeout_s)
            if isinstance(g, budget.Refused):
                return FetchResult(rows, "source-unavailable", f"ledger refused {HOST}: {g.reason}", requests)
            requests += 1
            status, header = 0, None
            try:
                r = client.get(URL, params={"symbol": market.market, "interval": interval, "startTime": cursor,
                                            "endTime": stop, "limit": LIMIT})
                status = r.status_code
                h = r.headers.get(HEADER)
                header = int(h) if h and h.isdigit() else None
                if status in HALT_STATUSES:
                    return FetchResult(rows, "source-unavailable", "rate-limited" if status != 403 else "HTTP 403",
                                       requests)
                if status >= 400:
                    return FetchResult(rows, "source-unavailable", f"HTTP {status}", requests)
                raw = r.json()
            except (httpx.HTTPError, ValueError) as exc:
                return FetchResult(rows, "source-unavailable", type(exc).__name__, requests)
            finally:
                budget.report(HOST, used_weight_header=header, status=status)
            for k in raw:
                t = int(k[0]) // 1000
                if t + step > now.timestamp() or t * 1000 < _ms(start) or t * 1000 >= _ms(end):
                    continue
                m = market.multiplier
                rows.append({"ts_open": datetime.fromtimestamp(t, tz=timezone.utc),
                             "open": identity.to_coin_units(float(k[1]), market),
                             "high": identity.to_coin_units(float(k[2]), market),
                             "low": identity.to_coin_units(float(k[3]), market),
                             "close": identity.to_coin_units(float(k[4]), market),
                             "volume_base": float(k[5]) * m, "volume_quote": float(k[7]), "trade_count": int(k[8]),
                             "taker_buy_base": float(k[9]) * m, "source_id": SOURCE, "market": market.market,
                             "quote": market.quote, "fetched_at": now})
            if len(raw) < LIMIT:
                break
            cursor = int(raw[-1][0]) + step * 1000
    return FetchResult(rows, "ok", "", requests)
