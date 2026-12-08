"""CoinGecko categories, row 7 (`coingecko-categories`; contracts REF 16.1-16.5; Phase 08 CG2).

`GET /coins/categories` once a day: an hourly collector check requests it only when the newest stored copy is
missing, unreadable or older than 23 h, so it is refreshed about every 23-24 h and never passes the 24 h stale line
by schedule. The REF 16.1 allow-list per category is kept (every other field dropped), stored encrypted by
`coingecko_store`; copies older than 48 h are pruned after each fetch and the newest is never deleted.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta

from api.data.pair_trading import coingecko_client, coingecko_store, collector

SOURCE_ID = "coingecko-categories"
FIELDS = ("id", "name", "market_cap", "market_cap_change_24h", "volume_24h", "updated_at")
REFRESH_AFTER = timedelta(hours=23)
KEEP = timedelta(hours=48)


def project(raw: bytes | str) -> list[dict]:
    rows = json.loads(raw)
    if not isinstance(rows, list):
        raise ValueError("categories: body is not a list")
    return coingecko_client.project([r for r in rows if isinstance(r, dict) and isinstance(r.get("id"), str)],
                                    FIELDS)


def due(now: datetime) -> bool:
    got = coingecko_store.newest(SOURCE_ID)
    return got is None or got[1].state != "ok" or now - got[0] > REFRESH_AFTER


def _run(ctx: collector.Context) -> collector.JobResult:
    now = ctx.now()
    at = coingecko_store.iso(now)
    if not due(now):
        return collector.JobResult(ok=True, detail="categories not due")
    res = coingecko_client.get(SOURCE_ID, "/coins/categories", {}, ctx=ctx, transport=ctx.fetchers.get(SOURCE_ID))
    if not res.ok:
        ctx.record_status(SOURCE_ID, ok=False, at=at, reason=res.reason)
        return collector.JobResult(ok=False, detail=res.reason, requests=res.requests,
                                   notice=res.reason == coingecko_client.KEY_MISSING)
    try:
        rows = project(res.body)
    except ValueError:
        ctx.record_status(SOURCE_ID, ok=False, at=at, reason="unreadable body")
        return collector.JobResult(ok=False, detail="unreadable body", requests=res.requests)
    coingecko_store.write(SOURCE_ID, {"rows": rows}, fetched_at=now)
    coingecko_store.prune(SOURCE_ID, max_age=KEEP, now=now)
    ctx.record_status(SOURCE_ID, ok=True, at=at)
    return collector.JobResult(ok=True, detail=f"{len(rows)} categories stored", requests=res.requests)


def collector_jobs() -> list[collector.Job]:
    return [collector.Job(SOURCE_ID, "api.coingecko.com", 3600, 9, _run)]
