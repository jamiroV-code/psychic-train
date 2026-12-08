"""CoinGecko public treasury holdings, row 8 (`coingecko-treasury`; contracts REF 16.1-16.4; Phase 06 Stage 2b S2-CG).

`GET /{entity}/public_treasury/{coin_id}` with `entity` in `companies` | `governments`, page 1 only with
`per_page=250` (the 250 largest holders, sorted by holdings), documented at
https://docs.coingecko.com/demo/reference/companies-public-treasury . Candidate coins are the docs' listed coins
that are in the Pair Trading list; an hourly collector check requests a (coin, entity) only when its newest stored
copy is missing, unreadable or older than 23 h, and never more than `MAX_CALLS` requests a run. Every request goes
through `coingecko_client.get` (permit, key, ledger acquire/report); a stop reason (no key, refusal, 429) ends the
run at once.

Allow-list (REF 16.1 row 8): top level `total_holdings`; per entry `name`, `symbol`, `country`, `total_holdings`,
`total_entry_value_usd`, `percentage_of_total_supply` (price-derived fields dropped). Each fetch replaces that
(coin, entity)'s previous copy, encrypted by `coingecko_store`. A coin the endpoint does not list (a 4xx answer or
an empty list) is stored as not covered and read as `not-covered`, never 0.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta

from api.data.pair_trading import coingecko_client, coingecko_store, collector

SOURCE_ID = "coingecko-treasury"
ENTITIES = ("companies", "governments")
CANDIDATES = ("bitcoin", "ethereum", "solana", "binancecoin")      # the docs' listed coins (S2bR-13)
TOP_FIELDS = ("total_holdings",)
ENTRY_FIELDS = ("name", "symbol", "country", "total_holdings", "total_entry_value_usd", "percentage_of_total_supply")
PARAMS = {"per_page": 250}
REFRESH_AFTER = timedelta(hours=23)
MAX_CALLS = 10
NOT_COVERED = "not-covered"
NOT_COLLECTED = "not-collected-yet"


def _eligible_ids(today: date) -> list[str]:
    from api.data.pair_trading import universe
    return [c.coin_id for c in universe.load(today).coins if c.coin_id]


def _key(coin_id: str, entity: str) -> str:
    return f"{coin_id}__{entity}"                    # a folder name: no ':' (an NTFS stream separator)


def project(raw: bytes | str, entity: str) -> dict:
    doc = json.loads(raw)
    if not isinstance(doc, dict) or not isinstance(doc.get(entity, []), list):
        raise ValueError("public treasury: unexpected body")
    entries = [e for e in doc.get(entity) or [] if isinstance(e, dict)]
    return {**{k: doc[k] for k in TOP_FIELDS if k in doc},
            "entries": coingecko_client.project(entries, ENTRY_FIELDS)}


def due(coin_ids: list[str], now: datetime) -> list[tuple[str, str]]:
    """(coin, entity) pairs to refresh, missing or unreadable first, then oldest; at most `MAX_CALLS`."""
    ranked = []
    for cid in coin_ids:
        for entity in ENTITIES:
            got = coingecko_store.newest_key(SOURCE_ID, _key(cid, entity))
            if got is None or got[1].state != "ok":
                ranked.append((datetime.min.replace(tzinfo=now.tzinfo), cid, entity))
            elif now - got[0] > REFRESH_AFTER:
                ranked.append((got[0], cid, entity))
    return [(cid, entity) for _, cid, entity in sorted(ranked, key=lambda x: x[0])][:MAX_CALLS]


def _run(ctx: collector.Context) -> collector.JobResult:
    now = ctx.now()
    at = coingecko_store.iso(now)
    eligible = set(_eligible_ids(now.date()))
    todo = due([c for c in CANDIDATES if c in eligible], now)
    if not todo:
        return collector.JobResult(ok=True, detail="treasury not due")
    requests, errors = 0, []
    for cid, entity in todo:                     # `due` caps it at MAX_CALLS
        res = coingecko_client.get(SOURCE_ID, f"/{entity}/public_treasury/{cid}", dict(PARAMS), ctx=ctx,
                                   transport=ctx.fetchers.get(SOURCE_ID))
        requests += res.requests
        if res.stop:
            ctx.record_status(SOURCE_ID, ok=False, at=at, reason=res.reason)
            return collector.JobResult(ok=False, detail=res.reason, requests=requests,
                                       notice=res.reason == coingecko_client.KEY_MISSING)
        if not res.ok and not 400 <= res.status < 500:     # 5xx or no answer: due again next hour, not "not covered"
            errors.append(f"{cid}:{entity}: {res.reason or 'no answer'}")
            continue
        doc: dict = {"coin_id": cid, "entity": entity, "covered": False}
        if res.ok:
            try:
                got = project(res.body, entity)
            except ValueError:
                errors.append(f"{cid}:{entity}: unreadable body")
                continue
            if got["entries"]:
                doc = {**doc, **got, "covered": True}
        coingecko_store.replace_newest(SOURCE_ID, _key(cid, entity), doc, fetched_at=now)
    ok = len(errors) < len(todo)
    ctx.record_status(SOURCE_ID, ok=ok, at=at, reason="; ".join(errors[:3]))
    return collector.JobResult(ok=ok, detail=f"{len(todo) - len(errors)} treasury lists stored", requests=requests,
                               errors=errors)


def _empty(entity: str, state: str, reason: str = "", fetched_at: str | None = None) -> dict:
    return {"entity": entity, "state": state, "reason": reason, "fetched_at": fetched_at,
            "label": coingecko_store.LABEL, "total_holdings": None, "entries": []}


def holdings(coin_id: str, now: datetime) -> list[dict]:
    """One row per entity type: `ok`, `stale` (> 24 h), `not-covered`, `not-collected-yet` or `source-unavailable`."""
    out = []
    for entity in ENTITIES:
        if coin_id not in CANDIDATES:
            out.append(_empty(entity, NOT_COVERED))
            continue
        got = coingecko_store.newest_key(SOURCE_ID, _key(coin_id, entity))
        if got is None:
            out.append(_empty(entity, NOT_COLLECTED))
            continue
        _, s = got
        if s.state != "ok" or not isinstance(s.value, dict):
            out.append(_empty(entity, "source-unavailable", s.reason or coingecko_store.UNREADABLE))
            continue
        doc = s.value
        fetched = doc.get("fetched_at")
        if not doc.get("covered"):
            out.append(_empty(entity, NOT_COVERED, fetched_at=fetched))
            continue
        state, reason = coingecko_store.age_state({"fetched_at": fetched}, now)
        out.append({"entity": entity, "state": state, "reason": reason, "fetched_at": fetched,
                    "label": coingecko_store.LABEL, "total_holdings": doc.get("total_holdings"),
                    "entries": doc.get("entries") or []})
    return out


def collector_jobs() -> list[collector.Job]:
    return [collector.Job(SOURCE_ID, "api.coingecko.com", 3600, 9, _run)]
