"""CoinGecko markets, row 1 (`coingecko-supply`; contracts REF 16.1, REF 12.1; Phase 06 Stage 1 S1-C1, S1-CG2).

`project_row1` keeps the REF 16.1 row-1 allow-list of a `/coins/markets` body, parsed with `parse_float=Decimal`
so every number is kept as an exact decimal string. `supply_projection` is the supply-only view the daily archive
keeps (`coin_id`, `circulating_supply`, `max_supply`, `total_supply`, `observed_at`, `fetched_at`): keyed by
CoinGecko id (accepting `alt_ids`), never by ticker; a `max_supply` of none stays `None`, never 0 and never the
total supply. No HTTP code here: requests, key and ledger belong to `coingecko_client.py`.

`collector_jobs()` is the hourly row-1 job for the Pair Trading collector: one `/coins/markets` call per 250
eligible ids, the projection stored encrypted by `coingecko_store`, then snapshots older than 48 h pruned and the
row's status recorded once per run.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from decimal import Decimal

from api.data.pair_trading import coingecko_client, coingecko_store, collector

SOURCE_ID = "coingecko-supply"
ROW1_FIELDS = ("id", "current_price", "market_cap", "circulating_supply", "total_supply", "max_supply",
               "total_volume", "price_change_percentage_24h", "last_updated")
PAGE = 250
SUPPLY_FIELDS = ("coin_id", "circulating_supply", "max_supply", "total_supply", "observed_at", "fetched_at")


def _num(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, Decimal):
        return format(v, "f")
    if isinstance(v, int):
        return str(v)
    return v


def project_row1(raw: bytes | str) -> list[dict]:
    rows = json.loads(raw, parse_float=Decimal)
    if not isinstance(rows, list):
        raise ValueError("coins/markets: body is not a list")
    out = []
    for r in rows:
        if not isinstance(r, dict) or not isinstance(r.get("id"), str):
            continue
        out.append({k: (_num(r.get(k)) if k not in ("id", "last_updated") else r.get(k)) for k in ROW1_FIELDS})
    return out


def supply_projection(snapshot: dict, *, wanted_ids=None, alt_ids: dict[str, list[str]] | None = None) -> list[dict]:
    """Supply fields only. With `wanted_ids`, a row joins a wanted coin by its id or one of the coin's `alt_ids`."""
    fetched_at = snapshot.get("fetched_at")
    rows = [r for r in snapshot.get("rows") or [] if isinstance(r, dict) and isinstance(r.get("id"), str)]
    if wanted_ids is None:
        pairs = [(r["id"], r) for r in rows]
    else:
        by_id = {r["id"]: r for r in rows}
        pairs = []
        for cid in wanted_ids:
            for key in (cid, *((alt_ids or {}).get(cid) or [])):
                if key in by_id:
                    pairs.append((cid, by_id[key]))
                    break
    return [{"coin_id": cid, "circulating_supply": r.get("circulating_supply"), "max_supply": r.get("max_supply"),
             "total_supply": r.get("total_supply"), "observed_at": r.get("last_updated"), "fetched_at": fetched_at}
            for cid, r in pairs]


def _eligible_ids(today: date) -> list[str]:
    from api.data.pair_trading import universe
    out: list[str] = []
    for c in universe.load(today).coins:
        if c.coin_id and c.coin_id not in out:
            out.append(c.coin_id)
    return out


def _run(ctx: collector.Context) -> collector.JobResult:
    now = ctx.now()
    at = coingecko_store.iso(now)
    ids = _eligible_ids(now.date())
    if not ids:
        return collector.JobResult(ok=False, detail="no eligible coin ids", notice=True)
    rows: list[dict] = []
    requests = 0
    for i in range(0, len(ids), PAGE):
        res = coingecko_client.get(SOURCE_ID, "/coins/markets",
                                   {"vs_currency": "usd", "ids": ",".join(ids[i:i + PAGE]), "per_page": PAGE,
                                    "page": 1},
                                   ctx=ctx, transport=ctx.fetchers.get(SOURCE_ID))
        requests += res.requests
        if not res.ok:
            ctx.record_status(SOURCE_ID, ok=False, at=at, reason=res.reason)
            return collector.JobResult(ok=False, detail=res.reason, requests=requests,
                                       notice=res.reason == coingecko_client.KEY_MISSING)
        rows += project_row1(res.body)
    coingecko_store.write(SOURCE_ID, {"rows": rows}, fetched_at=now)
    coingecko_store.prune(SOURCE_ID, max_age=timedelta(hours=48), now=now)
    ctx.record_status(SOURCE_ID, ok=True, at=at)
    return collector.JobResult(ok=True, detail=f"{len(rows)} coins stored", requests=requests)


def collector_jobs() -> list[collector.Job]:
    return [collector.Job("coingecko-markets-hourly", "api.coingecko.com", 3600, 7, _run)]
