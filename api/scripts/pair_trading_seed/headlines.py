"""Headline fixture for the Pair Trading E2E (Phase 05a Step H, Phase 05b step 12; REF 11.1, 11.3).

`seed()` builds items with the real collection path (`headlines_jobs.announcement_items` / `status_items` /
`feed_items` / `store_items`: real tagging with fixture rules, real classification, real clustering, real store),
records a run and a status for every headline source, then reads everything back through the real analytics.
Designed states: an item per tag rule, a Bybit notice and an instruments-diff listing in one story, a round-up, each
event type, an untagged market-wide row, an incident per status source, a title with a listed word (source text),
one coin per empty state and each `pair_scope` value for the pair PEPE/SHIB. 05b: an item in each new lane, an
untagged market-wide official item, one publisher story across GDELT and rekt.news, and the protocol lane's sources
recorded as failed (its items stay; one coin reads `source-unavailable` there). The three event types the Bybit map
never yields (caution notice, suspension, migration) are set on fixture items after classification.

`append_new_item()` (the E2E refresh scenario) adds one official item and a successful run; it refuses unless
`COMPARISON_E2E=1` and the active cache root is `E2E_CACHE_ROOT`. CLI: `python -m
api.scripts.pair_trading_seed.headlines append` prints the new title.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import get_args

from api.analytics.pair_trading import headline_tagging
from api.analytics.pair_trading import headlines as hl
from api.data import cache
from api.data.pair_trading import announcements_bybit as ab
from api.data.pair_trading import headline_store, headlines_jobs, sources
from api.data.pair_trading import status_incidents as si
from api.models.pair_trading.headlines import TagRule


def _row(cid, sym, name, ow_t, ow_n, phrases=(), source_tags=None):
    return {"coin_id": cid, "symbol": sym, "names": [name], "ordinary_word_ticker": ow_t, "ordinary_word_name": ow_n,
            "supporting_phrases": list(phrases), "source_tags": source_tags or {}}


RULES = headline_tagging.parse_rules({"roundup_min_coins": 4, "roundup_categories": [], "coins": [
    _row("shiba-inu", "SHIB", "Shiba Inu", False, False, source_tags={ab.SOURCE_ID: ["SHIB"]}),
    _row("pepe", "PEPE", "Pepe", False, False, source_tags={"github-releases": ["pepe-fixture/node"]}),
    _row("mantle", "MNT", "Mantle", False, True, ["Mantle Network"]),
    _row("blockstack", "STX", "Stacks", False, True),
    _row("pump-fun", "PUMP", "Pump.fun", True, False),
    _row("sky", "SKY", "Sky", True, True, ["Sky Protocol"], source_tags={"snapshot-governance": ["sky.eth"]}),
    _row("polygon-ecosystem-token", "POL", "Polygon", True, False)]})
LONG, SHORT = "pepe", "shiba-inu"
EMPTY_STATES = {"quartzine-fixture": None, "mantle": "protocol", "polygon-ecosystem-token": None}
DOWN_LANE = "protocol"
LISTED_WORD = "selling"
OVERRIDES = {"Selling restrictions lifted for $STX": "caution-notice",
             "Mantle Network upgrade: deposits paused": "deposit-withdrawal-suspension",
             "Sky Protocol migration notice": "token-migration"}
LANES = ("exchange-announcement", "service-status", "official", "publisher", "protocol")


def _iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _ref(title: str) -> str:
    return hashlib.sha256(title.encode("utf-8")).hexdigest()[:8]          # no title words in a computed field


def _ann(title, category, at, tags=()):
    return {"title": title, "url": f"https://announcements.bybit.com/en/article/seed-{_ref(title)}/",
            "published_at": at, "category": category, "source_tags": list(tags), "starts_at": None, "ends_at": None,
            "scheduled_for": None, "event_key": ""}


def _rec(title, host, at, tags=(), **extra):
    return {"title": title, "url": f"https://{host}/seed-{_ref(title)}", "published_at": at,
            "source_tags": list(tags), **extra}


def _05b_items(at: str, earlier: str, story_at: str) -> list[dict]:
    feeds = {
        "sec-press": [_rec("SEC announces a market structure roundtable", "www.sec.gov", earlier)],
        "fed-speeches": [_rec("Speech on payment systems and $PEPE settlement", "www.federalreserve.gov", earlier)],
        "rekt-news": [_rec("Fixture Bridge drained in overnight exploit", "rekt.news", story_at)],
        "gdelt-crypto": [_rec("Fixture Bridge Drained in Overnight Exploit", "news.example", earlier,
                              domain="news.example")],
        "github-releases": [_rec("node v2.1.0", "github.com", earlier, ["pepe-fixture/node"])],
        "snapshot-governance": [_rec("Sky Protocol: treasury parameter vote", "snapshot.box", earlier, ["sky.eth"],
                                     source_state="active")],
    }
    out = []
    for sid, recs in feeds.items():
        out += headlines_jobs.feed_items(sid, recs, RULES, at)
    return out


def seed(today: date, facts: dict) -> dict:
    now = min(datetime.combine(today, time(12, 0), tzinfo=timezone.utc),
              datetime.now(timezone.utc).replace(second=0, microsecond=0))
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
    items += _05b_items(at, earlier, _iso(now - timedelta(hours=3)))
    headlines_jobs.store_items(items, now, RULES)
    headline_store.record_run(ab.DIFF_SOURCE_ID, _iso(now - timedelta(minutes=15)), ok=True, baseline=True)
    down = set(hl.LANE_SOURCES[DOWN_LANE])
    # The runs and statuses at the seed's wall clock, not at `now` (capped at 12:00 UTC): a source with a 45-minute
    # stale limit (`gdelt-crypto`) would otherwise read stale for any run seeded after 12:45 UTC.
    ran = _iso(datetime.now(timezone.utc).replace(second=0, microsecond=0))
    for sid in hl.HEADLINE_SOURCES:
        headline_store.record_run(sid, ran, ok=sid not in down, reason="timeout" if sid in down else "")
        sources.record_status(sid, ok=sid not in down, at=ran, **({"reason": "timeout"} if sid in down else {}))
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
        "clustered_story_count": len([i for i in leads if i.lane == "exchange-announcement"]),
        "lanes": sorted({i.lane for i in items}),                                                   # 05b
        "publisher_story_count": len([i for i in leads if i.lane == "publisher"]),                  # 05b
        "official_market_wide": [i.id for i in items if i.lane == "official" and i.scope == "market-wide"],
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
    want.update({f"lane {lane}": lane in facts.get("lanes", []) for lane in LANES})
    want.update({
        "an incident per status source": len(facts.get("status_sources", [])) == len(si.SOURCES),
        "a round-up": bool(facts.get("roundups")),
        "an untagged market-wide row": bool(facts.get("market_wide")),
        "a title with a listed word": bool(facts.get("listed_word_title")),
        "a clustered Bybit story": facts.get("clustered_story_count", 0) >= 1,
        "a publisher story across sources": facts.get("publisher_story_count", 0) >= 1,
        "an untagged market-wide official item": bool(facts.get("official_market_wide")),
    })
    return [name for name, ok in want.items() if not ok]


def _guard_e2e() -> None:
    raw = os.environ.get("E2E_CACHE_ROOT")
    root = cache.cache_root()
    if os.environ.get("COMPARISON_E2E") != "1" or not raw:
        sys.exit("REFUSING: append_new_item runs only with COMPARISON_E2E=1 and E2E_CACHE_ROOT set.")
    if Path(raw).resolve() != root.resolve() or root.resolve() == cache.DEFAULT_CACHE_ROOT.resolve():
        sys.exit("REFUSING: the active cache root is not the E2E cache root.")


UNDO = ".e2e-undo"


def _undo_targets() -> list[Path]:
    """The files `append_new_item` changes: this month's items file and the `sec-press` runs file."""
    month = datetime.now(timezone.utc).strftime("%Y-%m")
    return [headline_store.root() / f"items-{month}.json", headline_store.root() / "runs" / "sec-press.json"]


def _keep_for_undo() -> None:
    """The files as seeded, kept once before the first append (a missing file is noted as missing)."""
    aside = headline_store.root() / UNDO
    if aside.exists():
        return
    aside.mkdir(parents=True)
    kept = {}
    for p in _undo_targets():
        rel = p.relative_to(headline_store.root()).as_posix()
        kept[rel] = p.exists()
        if p.exists():
            (aside / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, aside / rel)
    (aside / "kept.json").write_text(json.dumps(kept), encoding="utf-8")


def restore() -> int:
    """Undo every `append_new_item` since the seed, so a later spec sees the seeded headlines only (the timeline's
    ledger lists the manifest's ids exactly). Returns the number of files put back or removed."""
    _guard_e2e()
    aside = headline_store.root() / UNDO
    if not aside.exists():
        return 0
    kept = json.loads((aside / "kept.json").read_text(encoding="utf-8"))
    for rel, existed in kept.items():
        p = headline_store.root() / rel
        if existed:                                     # the store's own atomic writer; a fresh mtime for every cache
            cache._atomic_write_json(json.loads((aside / rel).read_text(encoding="utf-8")), p)
        elif p.exists():
            p.unlink()
    shutil.rmtree(aside)
    return len(kept)


def append_new_item() -> str:
    """One new official item now (the refresh scenario), with a successful run; returns its title. `restore` undoes
    it."""
    _guard_e2e()
    _keep_for_undo()
    now = datetime.now(timezone.utc).replace(microsecond=0)
    at = _iso(now)
    title = f"Fixture official notice {now.strftime('%H%M%S')}-{len(headline_store.read(lane='official'))}"
    items = headlines_jobs.feed_items("sec-press", [_rec(title, "www.sec.gov", at)], RULES, at)
    headlines_jobs.store_items(items, now, RULES)
    headline_store.record_run("sec-press", at, ok=True, items=1)
    return title


if __name__ == "__main__":
    if sys.argv[1:] not in (["append"], ["restore"]):
        sys.exit("usage: python -m api.scripts.pair_trading_seed.headlines append|restore")
    print(append_new_item() if sys.argv[1] == "append" else restore())
