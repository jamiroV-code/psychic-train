"""Headline fixture for the Pair Trading E2E (Phase 05a Step H; REF 11.1, 11.3).

`seed()` builds items with the real collection path (`headlines_jobs.announcement_items` / `status_items` /
`store_items`: real tagging with fixture rules, real classification, real clustering, real store), records a run
and an `ok` status for the eight 05a sources, then reads everything back through the real analytics. Designed
states: an item per tag rule, a Bybit notice and an instruments-diff listing in one story, a round-up, each event
type, an untagged market-wide row, an incident per status source, a title with a listed word (source text), one
coin per empty state and each `pair_scope` value for the pair PEPE/SHIB. The three event types the Bybit map never
yields (caution notice, suspension, migration) are set on fixture items after classification.
"""
from __future__ import annotations

import hashlib
from datetime import date, datetime, time, timedelta, timezone
from typing import get_args

from api.analytics.pair_trading import headline_tagging
from api.analytics.pair_trading import headlines as hl
from api.data.pair_trading import announcements_bybit as ab
from api.data.pair_trading import headline_store, headlines_jobs, sources
from api.data.pair_trading import status_incidents as si
from api.models.pair_trading.headlines import TagRule


def _row(cid, sym, name, ow_t, ow_n, phrases=(), source_tags=None):
    return {"coin_id": cid, "symbol": sym, "names": [name], "ordinary_word_ticker": ow_t, "ordinary_word_name": ow_n,
            "supporting_phrases": list(phrases), "source_tags": source_tags or {}}


RULES = headline_tagging.parse_rules({"roundup_min_coins": 4, "roundup_categories": [], "coins": [
    _row("shiba-inu", "SHIB", "Shiba Inu", False, False, source_tags={ab.SOURCE_ID: ["SHIB"]}),
    _row("pepe", "PEPE", "Pepe", False, False),
    _row("mantle", "MNT", "Mantle", False, True, ["Mantle Network"]),
    _row("blockstack", "STX", "Stacks", False, True),
    _row("pump-fun", "PUMP", "Pump.fun", True, False),
    _row("sky", "SKY", "Sky", True, True, ["Sky Protocol"]),
    _row("polygon-ecosystem-token", "POL", "Polygon", True, False)]})
LONG, SHORT = "pepe", "shiba-inu"
EMPTY_STATES = {"quartzine-fixture": None, "mantle": "publisher", "polygon-ecosystem-token": None}
LISTED_WORD = "selling"
OVERRIDES = {"Selling restrictions lifted for $STX": "caution-notice",
             "Mantle Network upgrade: deposits paused": "deposit-withdrawal-suspension",
             "Sky Protocol migration notice": "token-migration"}


def _iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _ann(title, category, at, tags=()):
    ref = hashlib.sha256(title.encode("utf-8")).hexdigest()[:8]          # no title words in a computed field
    return {"title": title, "url": f"https://announcements.bybit.com/en/article/seed-{ref}/", "published_at": at,
            "category": category, "source_tags": list(tags), "starts_at": None, "ends_at": None,
            "scheduled_for": None, "event_key": ""}


def seed(today: date, facts: dict) -> dict:
    now = datetime.combine(today, time(12, 0), tzinfo=timezone.utc)
    at, earlier = _iso(now), _iso(now - timedelta(hours=2))
    records = [_ann("Campaign notice for holders", "latest_activities", earlier, ["SHIB"]),
               _ann("New Listing: PEPEUSDT Perpetual Contract", "new_crypto", earlier),
               _ann("Selling restrictions lifted for $STX", "latest_bybit_news", earlier),
               _ann("Mantle Network upgrade: deposits paused", "product_updates", earlier),
               _ann("SHIB withdrawals delayed", "product_updates", earlier),
               _ann("Delisting batch: $SHIB, $PEPE, $STX and $PUMP", "delistings", earlier),
               _ann("Scheduled system maintenance", "maintenance_updates", earlier),
               _ann("Sky Protocol migration notice", "product_updates", earlier)]
    items = headlines_jobs.announcement_items(ab.SOURCE_ID, records, RULES, at)
    for it in items:
        it["event_type"] = OVERRIDES.get(it["title"], it["event_type"])
    pepe = {"PEPEUSDT": {"status": ab.TRADING, "base": "PEPE", "quote": "USDT", "launch_ms": 0, "delivery_ms": 0}}
    items += headlines_jobs.announcement_items(ab.DIFF_SOURCE_ID, ab.diff({}, pepe, "linear", at, complete=True),
                                               RULES, at)
    for sid, src in si.SOURCES.items():
        rec = {"title": f"Elevated error rates ({src.host})", "url": f"https://{src.host}/incidents/seed",
               "published_at": earlier, "updated_at": at, "source_state": "investigating, minor"}
        items += headlines_jobs.status_items(sid, [rec], RULES, at)
    headlines_jobs.store_items(items, now, RULES)
    headline_store.record_run(ab.DIFF_SOURCE_ID, _iso(now - timedelta(minutes=15)), ok=True, baseline=True)
    for sid in hl.HEADLINE_SOURCES:
        headline_store.record_run(sid, at, ok=True)
        sources.record_status(sid, ok=True, at=at)
    return _read_back(now)


def _read_back(now: datetime) -> dict:
    since, until = _iso(now - hl.DEFAULT_PERIOD), _iso(now)
    items, _ = hl.feed(None, None, since, until, False)
    rows = hl.source_rows(now, len(RULES.coins))
    leads = [i for i in items if i.story_id == i.id and i.other_source_count >= 1]
    return {
        "now": until, "item_count": len(items), "long": "PEPE", "short": "SHIB",
        "rules_fired": sorted({t.rule for i in items for t in i.coins}),
        "pair_scopes": sorted({hl.pair_scope(i, LONG, SHORT) for i in items}),
        "event_types": sorted({i.event_type for i in items if i.event_type}),
        "coin_states": {cid: hl.coin_state(cid, lane, since, until, rows).state
                        for cid, lane in EMPTY_STATES.items()},
        "status_sources": sorted({i.publisher_id for i in items if i.lane == "service-status"}),
        "roundups": [i.id for i in items if i.is_roundup],
        "market_wide": [i.id for i in items if i.scope == "market-wide" and not i.coins],
        "listed_word_title": [i.id for i in items if LISTED_WORD in i.title.lower()],
        "clustered_story_count": len(leads),
    }


def check(facts: dict) -> list[str]:
    """Every designed state that did not come out, by name."""
    want = {f"tag rule {r}": r in facts.get("rules_fired", []) for r in get_args(TagRule)}
    want.update({f"pair scope {p}": p in facts.get("pair_scopes", [])
                 for p in ("long-leg", "short-leg", "both-legs", "market-wide", "unrelated")})
    want.update({f"event type {e}": e in facts.get("event_types", [])
                 for e in ("listing", "delisting", "caution-notice", "deposit-withdrawal-suspension",
                           "token-migration", "other")})
    states = set((facts.get("coin_states") or {}).values())
    want.update({f"coin state {s}": s in states
                 for s in ("cannot-be-collected", "source-unavailable", "no-headlines-in-period")})
    want.update({
        "an incident per status source": len(facts.get("status_sources", [])) == len(si.SOURCES),
        "a round-up": bool(facts.get("roundups")),
        "an untagged market-wide row": bool(facts.get("market_wide")),
        "a title with a listed word": bool(facts.get("listed_word_title")),
        "a clustered Bybit story": facts.get("clustered_story_count", 0) >= 1,
    })
    return [name for name, ok in want.items() if not ok]
