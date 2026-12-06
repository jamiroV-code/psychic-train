"""CoinGecko coin profile, row 4 (`coingecko-coin-profile`; contracts REF 16.1-16.4; Phase 06 Stage 1 S1-CG2).

An hourly collector check requests at most 4 coins whose newest stored profile is older than 23 h (a coin with no
readable profile first, then the oldest), so every coin is refreshed about every 23-24 h without holding the
collector's loop. Each fetch replaces that coin's previous profile (newest copy only, encrypted). The links are
curation leads only: never cited as a CoinGecko statement and never evidence that makes a market `verified`.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta

from api.data.pair_trading import coingecko_client, coingecko_store, collector

SOURCE_ID = "coingecko-coin-profile"
FIELDS = ("id", "symbol", "platforms", "detail_platforms", "links.homepage", "links.blockchain_site",
          "links.whitepaper", "links.repos_url", "categories", "last_updated")
PARAMS = {"localization": "false", "tickers": "false", "market_data": "false", "community_data": "false",
          "developer_data": "false", "sparkline": "false"}
REFRESH_AFTER = timedelta(hours=23)
PER_RUN = 4


def _eligible_ids(today: date) -> list[str]:
    from api.data.pair_trading import universe
    out: list[str] = []
    for c in universe.load(today).coins:
        if c.coin_id and c.coin_id not in out:
            out.append(c.coin_id)
    return out


def due(ids: list[str], now: datetime) -> list[str]:
    """Coins to refresh, missing or unreadable first, then oldest; at most `PER_RUN`."""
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
        return collector.JobResult(ok=True, detail="no profile due")
    requests, errors = 0, []
    for cid in todo:
        res = coingecko_client.get(SOURCE_ID, f"/coins/{cid}", dict(PARAMS), ctx=ctx,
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
            doc = coingecko_client.project([json.loads(res.body)], FIELDS)[0]
        except ValueError:
            errors.append(f"{cid}: unreadable body")
            continue
        coingecko_store.replace_newest(SOURCE_ID, cid, doc, fetched_at=now)
    ok = len(errors) < len(todo)
    ctx.record_status(SOURCE_ID, ok=ok, at=at, reason="; ".join(errors[:3]))
    return collector.JobResult(ok=ok, detail=f"{len(todo) - len(errors)} profiles stored", requests=requests,
                               errors=errors)


def collector_jobs() -> list[collector.Job]:
    return [collector.Job("coingecko-coin-profile", "api.coingecko.com", 3600, 9, _run)]
