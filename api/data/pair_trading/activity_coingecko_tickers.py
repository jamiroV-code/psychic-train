"""CoinGecko tickers, row 2 (`coingecko-tickers`; Phase 04 Step CG2; contracts REF 16.1-16.4; owner Q-P04-2 = A).

`GET /coins/{id}/tickers?depth=true&dex_pair_format=symbol&page=1`: the first page only (CoinGecko's 100 highest-volume
tickers of the coin), projected to the REF 16.1 row 2 allow-list and stored encrypted as that coin's newest copy
(`coingecko_store.replace_newest`; older copies removed). An hourly collector check requests at most 4 coins whose
newest copy is missing, unreadable or older than 23 h (missing and unreadable first, then the oldest). The rows are
shown per venue as "<venue> via CoinGecko", never joined to a verified bar market and never summed.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta

from api.data.pair_trading import coingecko_client, coingecko_store, collector

SOURCE_ID = "coingecko-tickers"
FIELDS = ("market.identifier", "market.name", "base", "target", "coin_id", "target_coin_id",
          "bid_ask_spread_percentage", "cost_to_move_up_usd", "cost_to_move_down_usd", "volume",
          "converted_volume.usd", "last_traded_at", "timestamp", "is_stale", "is_anomaly")
PARAMS = {"depth": "true", "dex_pair_format": "symbol", "page": "1"}
# CoinGecko `market.identifier` -> this site's bar source (pinned at CG6).
MARKET_SOURCE = {"binance": "binance-spot", "bybit_spot": "bybit-spot"}
REFRESH_AFTER = timedelta(hours=23)
PER_RUN = 4


def _eligible_ids(today: date) -> list[str]:
    from api.data.pair_trading import universe
    return list(dict.fromkeys(c.coin_id for c in universe.load(today).coins if c.coin_id))


def due(ids: list[str], now: datetime) -> list[str]:
    """Coins to refresh: no copy or an unreadable one first, then the oldest past 23 h; at most `PER_RUN`."""
    ranked = []
    for cid in ids:
        got = coingecko_store.newest_key(SOURCE_ID, cid)
        if got is None or got[1].state != "ok":
            ranked.append((datetime.min.replace(tzinfo=now.tzinfo), cid))
        elif now - got[0] > REFRESH_AFTER:
            ranked.append((got[0], cid))
    return [cid for _, cid in sorted(ranked, key=lambda x: x[0])][:PER_RUN]


def _run(ctx: collector.Context) -> collector.JobResult:
    now = ctx.now()
    at = coingecko_store.iso(now)
    todo = due(_eligible_ids(now.date()), now)
    if not todo:
        return collector.JobResult(ok=True, detail="no ticker page due")
    requests, errors = 0, []
    for cid in todo:
        res = coingecko_client.get(SOURCE_ID, f"/coins/{cid}/tickers", dict(PARAMS), ctx=ctx,
                                   transport=ctx.fetchers.get(SOURCE_ID))
        requests += res.requests
        if res.stop:
            ctx.record_status(SOURCE_ID, ok=False, at=at, reason=res.reason)
            return collector.JobResult(ok=False, detail=res.reason, requests=requests,
                                       notice=res.reason == coingecko_client.KEY_MISSING)
        if not res.ok:
            errors.append(f"{cid}: {res.reason}")
            continue
        try:
            body = json.loads(res.body)
            rows = body.get("tickers") if isinstance(body, dict) else None
            if not isinstance(rows, list):
                raise ValueError("no ticker list")
            tickers = coingecko_client.project([r for r in rows if isinstance(r, dict)], FIELDS)
        except ValueError:
            errors.append(f"{cid}: unreadable body")
            continue
        coingecko_store.replace_newest(SOURCE_ID, cid, {"coin_id": cid, "page": 1, "tickers": tickers},
                                       fetched_at=now)
    ok = len(errors) < len(todo)
    ctx.record_status(SOURCE_ID, ok=ok, at=at, reason="; ".join(errors[:3]))
    return collector.JobResult(ok=ok, detail=f"{len(todo) - len(errors)} ticker pages stored", requests=requests,
                               errors=errors)


def collector_jobs() -> list[collector.Job]:
    return [collector.Job(SOURCE_ID, "api.coingecko.com", 3600, 9, _run)]
