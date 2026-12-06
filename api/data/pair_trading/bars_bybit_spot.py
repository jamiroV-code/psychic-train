"""Bybit spot bar adapter `bybit-spot` (Phase 02 Step D2; contracts REF 6, 8.1, 9).

`GET https://api.bybit.com/v5/market/kline?category=spot` (one request each, up to 1,000 bars, list sorted newest
first), documented at https://bybit-exchange.github.io/docs/v5/market/kline . Row `[startTime, open, high, low,
close, volume, turnover]`: base volume and quote turnover only, so `trade_count` and `taker_buy_base` are null.

Order inside every call: `sources.gated_client("bybit-spot", "collect")`, `budget.acquire("api.bybit.com", 1)`, the
request, `budget.report(...)` (Bybit sends no IP-wide used-weight header). HTTP 403 ("access too frequent", stop for
10 minutes), 429 and `retCode` 10006 ("too many visits") are reported as halts and returned as `source-unavailable`.

Pages walk backwards with `end` from the newest wanted bar. Prices are divided by the identity `multiplier`, base
volume multiplied by it; the still-open bar is dropped.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable

import httpx

from api.data.pair_trading import budget, identity, sources
from api.data.pair_trading.bars_binance_spot import FetchResult
from api.models.pair_trading.universe import Market

SOURCE = "bybit-spot"
HOST = "api.bybit.com"
URL = "https://api.bybit.com/v5/market/kline"
LIMIT = 1000
INTERVAL = {"1m": "1", "15m": "15", "1h": "60", "1d": "D"}
STEP_S = {"1m": 60, "15m": 900, "1h": 3600, "1d": 86400}
RATE_CODES = (10006,)


def fetch_bars(market: Market, interval: str, start: datetime, end: datetime, *, now: datetime,
               client_factory: Callable[[], httpx.Client] | None = None, caller: str = SOURCE,
               timeout_s: float = 60.0) -> FetchResult:
    """Completed bars with `start <= ts_open < end`, per one coin."""
    if interval not in INTERVAL:
        raise ValueError(f"{SOURCE}: interval {interval} is not fetched")
    client = sources.gated_client(SOURCE, "collect", client_factory or (lambda: httpx.Client(timeout=20.0)))
    if client is None:
        return FetchResult([], "source-not-approved", f"{SOURCE} not approved for collect")
    step, rows, requests = STEP_S[interval], {}, 0
    lo = int(start.timestamp() * 1000)
    hi = min(int(end.timestamp() * 1000), int(now.timestamp() * 1000)) - 1
    with client:
        while hi >= lo:
            g = budget.acquire(HOST, 1, caller=caller, timeout_s=timeout_s)
            if isinstance(g, budget.Refused):
                return FetchResult(_sorted(rows), "source-unavailable", f"ledger refused {HOST}: {g.reason}",
                                   requests)
            requests += 1
            status = 0
            try:
                r = client.get(URL, params={"category": "spot", "symbol": market.market,
                                            "interval": INTERVAL[interval], "start": lo, "end": hi, "limit": LIMIT})
                status = r.status_code
                if status in (403, 429):
                    return FetchResult(_sorted(rows), "source-unavailable",
                                       "rate-limited" if status == 429 else "HTTP 403", requests)
                if status >= 400:
                    return FetchResult(_sorted(rows), "source-unavailable", f"HTTP {status}", requests)
                body = r.json()
                if body.get("retCode") in RATE_CODES:
                    status = 429
                    return FetchResult(_sorted(rows), "source-unavailable", "rate-limited", requests)
                if body.get("retCode") != 0:
                    return FetchResult(_sorted(rows), "source-unavailable", f"retCode {body.get('retCode')}",
                                       requests)
                raw = (body.get("result") or {}).get("list") or []
            except (httpx.HTTPError, ValueError) as exc:
                return FetchResult(_sorted(rows), "source-unavailable", type(exc).__name__, requests)
            finally:
                budget.report(HOST, used_weight_header=None, status=status)
            for k in raw:
                t = int(k[0]) // 1000
                if t + step > now.timestamp() or not lo <= t * 1000 <= hi:
                    continue
                rows[t] = {"ts_open": datetime.fromtimestamp(t, tz=timezone.utc),
                           "open": identity.to_coin_units(float(k[1]), market),
                           "high": identity.to_coin_units(float(k[2]), market),
                           "low": identity.to_coin_units(float(k[3]), market),
                           "close": identity.to_coin_units(float(k[4]), market),
                           "volume_base": float(k[5]) * market.multiplier, "volume_quote": float(k[6]),
                           "trade_count": None, "taker_buy_base": None, "source_id": SOURCE,
                           "market": market.market, "quote": market.quote, "fetched_at": now}
            if len(raw) < LIMIT:
                break
            prev, hi = hi, min(int(k[0]) for k in raw) - 1
            if hi >= prev or hi < -(-lo // (step * 1000)) * step * 1000:
                break                                   # no progress, or no grid bar left above an off-grid start
    return FetchResult(_sorted(rows), "ok", "", requests)


def _sorted(rows: dict) -> list[dict]:
    return [rows[t] for t in sorted(rows)]
