"""Timeline fixture for the Pair Trading E2E (Phase 07 step 10; G1; REF 11.2, 11.4; CR-P07-3, CR-P07-6).

Runs after the Phase 05, 06 and 08 seeds and relies on them for the universe, the curated unlock archive (FIL's
month-precision, revised and flagged unlocks), the Bybit borrow sample, the market-wide announcements and the
protocol lane recorded as failed. It writes, through the real writers only: a fixture coin-to-space map at
`PAIR_TRADING_GOVERNANCE_SPACES_PATH` (default: under the active cache root; refused when it points at the committed
map), synthetic 05b-shaped
Snapshot items (four FIL proposals, two pairs of overlapping periods, closed and active) via `headline_store.append`,
a dense cluster of FIL listing notices and one delisting notice, and earlier successful runs so the covered spans
start 60 days back. Then it runs the real `timeline.compose` and `evidence.leg_evidence` for FIL/POL and `check()`
names every designed state that did not come out. No DPAPI, no network: identical on every OS.

The manifest's `agenda` is the Timetable v2 stub order (Slice 1b, owner decision B-1): the read model built once on
the seeded files, in its date order (frozen 7.1, 4.3: effective time, ties by id). It holds the same events as the
composition's `agenda`, which orders by publication time and breaks ties by row.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from api.analytics.pair_trading import evidence, governance, timeline_index, timeline_wire
from api.analytics.pair_trading import timeline as tl
from api.data import cache
from api.data.pair_trading import announcements_bybit as ab
from api.data.pair_trading import headline_store
from api.data.pair_trading import universe as universe_data
from api.models.pair_trading.timeline import EVENT_KINDS
from api.scripts.pair_trading_seed import screen as screen_seed

V1_KINDS = EVENT_KINDS[:5]          # the Phase 07 composition's kinds; the headline five are served from Slice 4 only

LONG, SHORT = "FIL", "POL"
SPACE = "filecoin-fixture.eth"
BLOCKS = ("unlocks", "headlines", "supply", "narrative", "dated_events")
MAP = {
    "as_of": "2026-12-09", "status": "reviewed", "note": "E2E fixture map (Phase 07 seed); never the committed file",
    "spaces": {
        "filecoin": [{"space_id": SPACE, "status": "verified", "valid_from": None, "valid_to": None, "note": "",
                      "evidence": {"method": "owner-check", "ref": "E2E fixture", "checked_at": "2026-12-09"}}],
        "sky": [{"space_id": "sky.eth", "status": "verified", "valid_from": None, "valid_to": None, "note": "",
                 "evidence": {"method": "owner-check", "ref": "E2E fixture", "checked_at": "2026-12-09"}}],
        "mantle": [{"space_id": "mantle-fixture.eth", "status": "unverified", "valid_from": None, "valid_to": None,
                    "note": "name match only",
                    "evidence": {"method": "project-site", "ref": "E2E fixture", "checked_at": "2026-12-09"}}],
    },
}


def _iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _guard() -> Path:
    raw = os.environ.get(governance.ENV)
    if not raw:                       # a run without the env (e.g. the D18 fixture) keeps the map in its cache root
        raw = str(cache.cache_root() / "pair_trading_governance_spaces.json")
        os.environ[governance.ENV] = raw
    p = Path(raw)
    if p.resolve() == governance.DEFAULT_PATH.resolve():
        sys.exit(f"REFUSING: {governance.ENV} points at the committed {governance.DEFAULT_PATH.name}.")
    return p


def _item(iid: str, *, lane: str, publisher: str, label: str, title: str, url: str, at: datetime, tags: list[dict],
          event_type: str | None = None, scheduled: str | None = None, state: str | None = None,
          starts: str | None = None, ends: str | None = None) -> dict:
    return {"id": iid, "lane": lane, "publisher_id": publisher, "publisher_label": label, "title": title,
            "summary": None, "source_state": state, "url": url, "published_at": _iso(at),
            "first_seen_at": _iso(at + timedelta(minutes=5)), "coins": tags, "story_id": iid,
            "other_source_count": 0, "is_roundup": False, "event_type": event_type, "scope": "coin",
            "scheduled_for": scheduled, "starts_at": starts, "ends_at": ends}


def _votes(now: datetime) -> list[dict]:
    tag = [{"coin_id": "filecoin", "symbol": "FIL", "rule": "source-tag", "matched_text": SPACE}]
    d = lambda n: _iso(now + timedelta(days=n))      # noqa: E731
    rows = [("fil-v1", "FIP fixture: storage proof parameters", -20, -18, -11, "closed"),
            ("fil-v2", "FIP fixture: retrieval market budget", -14, -12, -5, "closed"),
            ("fil-v3", "FIP fixture: grants round", -3, -2, 5, "active"),
            ("fil-v4", "FIP fixture: treasury reporting", -2, -1, 3, "active")]
    out = [_item(iid, lane="protocol", publisher=governance.SOURCE_ID, label="Snapshot", title=title,
                 url=f"https://snapshot.box/#/{SPACE}/proposal/{iid}", at=now + timedelta(days=c), tags=tag,
                 state=state, starts=d(s), ends=d(e)) for iid, title, c, s, e, state in rows]
    out.append(_item("mnt-v1", lane="protocol", publisher=governance.SOURCE_ID, label="Snapshot",
                     title="Mantle fixture proposal", url="https://snapshot.box/#/mantle-fixture.eth/proposal/1",
                     at=now - timedelta(days=4), state="active", starts=d(-3), ends=d(2),
                     tags=[{"coin_id": "mantle", "symbol": "MNT", "rule": "source-tag",
                            "matched_text": "mantle-fixture.eth"}]))
    return out


def _notices(now: datetime) -> list[dict]:
    tag = [{"coin_id": "filecoin", "symbol": "FIL", "rule": "cashtag", "matched_text": "$FIL"}]
    base = now - timedelta(days=3)
    out = [_item(f"fil-l{i}", lane="exchange-announcement", publisher=ab.SOURCE_ID, label="Bybit announcements",
                 title=f"New listing: $FIL pair {i}", url=f"https://announcements.bybit.com/en/article/seed-fil-l{i}/",
                 at=base + timedelta(hours=i), tags=tag, event_type="listing") for i in range(1, 4)]
    out.append(_item("fil-d1", lane="exchange-announcement", publisher=ab.SOURCE_ID, label="Bybit announcements",
                     title="Delisting notice: $FIL margin pair", at=now - timedelta(days=8), tags=tag,
                     url="https://announcements.bybit.com/en/article/seed-fil-d1/", event_type="delisting",
                     scheduled=_iso(now + timedelta(days=10))))
    return out


def _headline_kinds(at: datetime) -> list[dict]:
    """One item per Slice 4 headline kind (TT-40): news and a release on the long leg, an advisory on the short leg,
    an official notice and a running exchange incident in the market-wide band. Each on its own day, so a 10-day
    window draws every one as its own mark (none clusters with another)."""
    fil = [{"coin_id": "filecoin", "symbol": "FIL", "rule": "cashtag", "matched_text": "$FIL"}]
    pol = [{"coin_id": "polygon-ecosystem-token", "symbol": "POL", "rule": "cashtag", "matched_text": "$POL"}]
    out = [_item("fil-news1", lane="publisher", publisher="gdelt-crypto", label="GDELT", tags=fil,
                 title="Filecoin storage deal volume reported", url="https://news.example/fil-news1",
                 at=at - timedelta(days=6)),
           _item("fil-rel1", lane="protocol", publisher="github-releases", label="GitHub releases", tags=fil,
                 title="lotus v1.30.0", url="https://github.com/filecoin-project/lotus/releases/tag/v1.30.0",
                 at=at - timedelta(days=4)),
           _item("pol-adv1", lane="protocol", publisher="github-advisories", label="GitHub advisories", tags=pol,
                 title="Advisory: bor RPC input handling", url="https://github.com/advisories/seed-pol-adv1",
                 at=at - timedelta(days=1)),
           _item("sec-off1", lane="official", publisher="sec-press", label="SEC press releases", tags=[],
                 title="SEC fixture statement on custody", url="https://www.sec.gov/seed-off1",
                 at=at - timedelta(days=2)),
           _item("kraken-inc1", lane="service-status", publisher="status-kraken", label="Kraken status", tags=[],
                 title="Degraded funding gateway", url="https://status.kraken.com/incidents/seed-inc1",
                 at=at - timedelta(days=5), state="investigating", starts=_iso(at - timedelta(days=5)))]
    for it in out[3:]:
        it["scope"] = "market-wide"
    return out


STUDY_LONG, STUDY_SHORT = "QNT", "XLM"           # screen-seeded USD pair with 1h bars, used by no other timeline spec
STUDY_IDS = tuple(f"study-{k}" for k in range(8))


def _study_items(clock: datetime) -> list[dict]:
    """Slice 6 (Bundle D gate): eight news items on the screen-seeded QNT/XLM pair, five on the long leg and three
    on the short, 4 days apart and 20 to 48 days before the bar clock at minute 15, so every `7d_14d` window is
    closed on the stored 1h bars and each preset has n >= 5. News is drawn for the pinned legs only (TT-41), so the
    other views' rows and counts do not change. On the bar clock (`bar_clock(facts)`)."""
    qnt = [{"coin_id": "quant-network", "symbol": "QNT", "rule": "cashtag", "matched_text": "$QNT"}]
    xlm = [{"coin_id": "stellar", "symbol": "XLM", "rule": "cashtag", "matched_text": "$XLM"}]
    out = []
    for k, iid in enumerate(STUDY_IDS):
        tags = qnt if k < 5 else xlm
        at = (clock - timedelta(days=20 + 4 * k)).replace(minute=15, second=0)
        out.append(_item(iid, lane="publisher", publisher="gdelt-crypto", label="GDELT", tags=tags,
                         title=f"{tags[0]['symbol']} fixture report {k}", at=at,
                         url=f"https://news.example/{iid}"))
    return out


def seed(today: date, facts: dict) -> dict:
    p = _guard()
    p.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_write_json(MAP, p)
    now = min(datetime.combine(today, time(12, 0), tzinfo=timezone.utc),
              datetime.now(timezone.utc).replace(second=0, microsecond=0))
    # The Slice 4 items on the chain's bar clock (Bundle B fix); a standalone call (no screen facts) uses `now`.
    clock = screen_seed.bar_clock(facts) if facts.get("screen") else now
    study = _study_items(clock) if facts.get("screen") else []
    headline_store.append(_votes(now) + _notices(now) + _headline_kinds(clock - timedelta(days=2)) + study)
    earlier = _iso(now - timedelta(days=60))
    for sid in (ab.SOURCE_ID, governance.SOURCE_ID, "gdelt-crypto", "github-releases", "github-advisories",
                "sec-press", "status-kraken"):
        headline_store.record_run(sid, earlier, ok=True, items=1)
    headline_store.record_run(governance.SOURCE_ID, _iso(now - timedelta(hours=2)), ok=True, items=5)
    pu = universe_data.load(today)
    ids = {c.symbol: c.coin_id for c in pu.coins if c.coin_id}
    if LONG not in ids or SHORT not in ids:
        return {"now": _iso(now), "long": LONG, "short": SHORT, "legs_in_universe": False}
    start, end = tl.default_range(now)
    resp = tl.compose(start, end, ids[LONG], ids[SHORT], [], None, now=now, universe=pu)
    ev = evidence.leg_evidence(ids[LONG], ids[SHORT], now=now, universe=pu)
    out = _read_back(now, resp, ev, ids, _stub_order(now, start, end, ids[LONG], ids[SHORT]))
    out["study"] = {"long": STUDY_LONG, "short": STUDY_SHORT, "events": [it["id"] for it in study],
                    "from": (clock - timedelta(days=60)).date().isoformat(), "to": clock.date().isoformat()}
    return out


def _stub_order(now: datetime, start: str, end: str, long: str, short: str) -> dict:
    """From the v2 payload for the default range with the legs pinned (one snapshot built on the seeded files): the
    stub ids, the kinds they hold and the served emission segments."""
    m = timeline_index.IndexManager(now=lambda: now)
    try:
        m.refresh(force=True)
        p = timeline_wire.ViewParams(start=start, end=end, default=True, long=long, short=short, narr=(),
                                     kinds=tuple(EVENT_KINDS))
        body = json.loads(timeline_wire.timeline_payload(m.current, m.status, p, now))
        codes = body["kind_codes"]
        return {"order": body["stubs"]["id"], "kinds": sorted({codes[str(k)] for k in body["stubs"]["kind"]}),
                "emission": [s["event_id"] for s in body["emission_segments"]],
                "planned": [p["id"] for p in body["planned"]]}
    finally:
        m.close()


def _style(e) -> str:
    r = e.record
    return "observed" if r.observed_at else "scheduled" if r.scheduled_for else "announced"


def _read_back(now: datetime, resp, ev, ids: dict[str, str], v2: dict) -> dict:
    order, served = v2["order"], v2["kinds"]
    rows = {r.coin_id: r for r in resp.rows}
    events = [e for r in resp.rows + resp.market_wide_rows for e in r.events]
    long_row, short_row = rows.get(ids[LONG]), rows.get(ids[SHORT])
    votes = sorted((e for e in (long_row.events if long_row else []) if e.record.kind == "governance-vote"),
                   key=lambda e: e.record.start)
    overlapping = sorted({e.record.id for a in votes for e in votes
                          if e is not a and a.record.start < e.record.end and e.record.start < a.record.end})
    long_ev, short_ev = ev.legs
    covered = [b for b in BLOCKS if (getattr(long_ev, b).row.events if b == "dated_events"
                                     else getattr(long_ev, b).state == "ok" if b == "supply"
                                     else getattr(long_ev, b).items)]
    gov = [c for r in resp.rows for c in r.coverage if c.kind == "governance-vote"]
    return {
        "now": _iso(now), "long": LONG, "short": SHORT, "legs_in_universe": True,
        "range": {"start": resp.range.start, "end": resp.range.end},
        "agenda": order,
        "agenda_holds_the_composed_events": set(resp.agenda) <= set(order),
        "kinds": sorted({e.record.kind for e in events}),
        "served_kinds": served,
        "emission_segments": v2["emission"],
        "planned": v2["planned"],
        "month_events": sorted(e.record.id for e in events if e.record.date_precision in ("month", "quarter")),
        "vote_periods": [e.record.id for e in votes],
        "market_wide_rows": len(resp.market_wide_rows),
        "revised_unlocks": sorted(e.record.id for e in events if e.record.kind == "unlock" and e.record.revision),
        "bases": sorted({_style(e) for e in events}),
        "empty_leg": {c.kind: c.note for c in short_row.coverage} if short_row and not short_row.events else {},
        "counts": resp.counts.model_dump(),
        "no_governance_source": sorted(r.coin_id for r in resp.rows for c in r.coverage
                                       if c.kind == "governance-vote" and c.note == "no-governance-source"),
        "outside_covered_span": sorted({c.kind for r in resp.rows for c in r.coverage
                                        if c.note in ("partly-covered", "not-covered") and c.covered_from}),
        "evidence_covered_leg": covered,
        "evidence_uncovered_reasons": {b: getattr(short_ev, b).reason for b in BLOCKS if getattr(short_ev, b).reason},
        "cluster": sorted(e.record.id for e in (long_row.events if long_row else [])
                          if e.record.id in ("fil-l1", "fil-l2", "fil-l3")),
        "overlapping_votes": overlapping,
        "governance_gap": any(c.state == "source-unavailable" and c.unavailable_since for c in gov),
        "titles": {e.record.id: e.title for e in events if e.title and e.record.id.startswith("fil-")},
    }


def check(facts: dict) -> list[str]:
    """Every designed state that did not come out, by name."""
    counts = facts.get("counts") or {}
    want = {f"an event of kind {k}": k in facts.get("kinds", []) for k in V1_KINDS}
    want.update({f"a served event of kind {k}": k in facts.get("served_kinds", []) for k in EVENT_KINDS})
    want.update({
        "a month- or quarter-precision event": bool(facts.get("month_events")),
        "an emission segment of a step-change unlock": bool(facts.get("emission_segments")),
        "a planned line for a leg": bool(facts.get("planned")),
        "a vote period": bool(facts.get("vote_periods")),
        "a market-wide row": facts.get("market_wide_rows", 0) >= 1,
        "a revised unlock": bool(facts.get("revised_unlocks")),
        "an observed and a scheduled event": {"observed", "scheduled"} <= set(facts.get("bases", [])),
        "an empty leg with a reason per kind": bool(facts.get("empty_leg")),
        "a coin with a schedule and nothing in range": counts.get("coins_with_schedule_nothing_in_range", 0) > 0,
        "a coin with no schedule source": counts.get("coins_without_schedule_source", 0) > 0,
        "a coin with no governance source": bool(facts.get("no_governance_source")),
        "a requested range reaching outside a kind's covered span": bool(facts.get("outside_covered_span")),
        "a leg fully covered in all five evidence blocks": set(BLOCKS) <= set(facts.get("evidence_covered_leg", [])),
        "a leg with stated evidence reasons": len(facts.get("evidence_uncovered_reasons") or {}) >= 2,
        "a dense cluster of three notices": len(facts.get("cluster", [])) >= 3,
        "a stub order holding the composed events": bool(facts.get("agenda_holds_the_composed_events")),
        "overlapping vote periods": len(facts.get("overlapping_votes", [])) >= 2,
        "a governance source unavailable since a date": bool(facts.get("governance_gap")),
        "seven or more events on one priced pair for the event view": len((facts.get("study") or {}).get("events", []))
        >= 7,
    })
    return [name for name, ok in want.items() if not ok]
