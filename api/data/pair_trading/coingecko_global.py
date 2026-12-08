"""CoinGecko global figures, row 6 (`coingecko-global`; contracts REF 16.1-16.5; Phase 08 CG2).

`GET /global` hourly through `coingecko_client.get` (gate, key, ledger). The REF 16.1 allow-list of `data` is kept
(every other field dropped), stored encrypted by `coingecko_store` one file per fetch; copies older than 48 h are
pruned after each fetch and the newest is never deleted. The figures are current values (`stale` past 24 h).
"""
from __future__ import annotations

import json
from datetime import timedelta

from api.data.pair_trading import coingecko_client, coingecko_store, collector

SOURCE_ID = "coingecko-global"
FIELDS = ("total_market_cap.usd", "total_volume.usd", "market_cap_percentage",
          "market_cap_change_percentage_24h_usd", "active_cryptocurrencies", "markets", "updated_at")
KEEP = timedelta(hours=48)


def project(raw: bytes | str) -> dict:
    doc = json.loads(raw)
    data = doc.get("data") if isinstance(doc, dict) else None
    if not isinstance(data, dict):
        raise ValueError("global: body has no data object")
    return coingecko_client.project([data], FIELDS)[0]


def _run(ctx: collector.Context) -> collector.JobResult:
    now = ctx.now()
    at = coingecko_store.iso(now)
    res = coingecko_client.get(SOURCE_ID, "/global", {}, ctx=ctx, transport=ctx.fetchers.get(SOURCE_ID))
    if not res.ok:
        ctx.record_status(SOURCE_ID, ok=False, at=at, reason=res.reason)
        return collector.JobResult(ok=False, detail=res.reason, requests=res.requests,
                                   notice=res.reason == coingecko_client.KEY_MISSING)
    try:
        doc = project(res.body)
    except ValueError:
        ctx.record_status(SOURCE_ID, ok=False, at=at, reason="unreadable body")
        return collector.JobResult(ok=False, detail="unreadable body", requests=res.requests)
    coingecko_store.write(SOURCE_ID, doc, fetched_at=now)
    coingecko_store.prune(SOURCE_ID, max_age=KEEP, now=now)
    ctx.record_status(SOURCE_ID, ok=True, at=at)
    return collector.JobResult(ok=True, detail="global figures stored", requests=res.requests)


def collector_jobs() -> list[collector.Job]:
    return [collector.Job(SOURCE_ID, "api.coingecko.com", 3600, 9, _run)]
