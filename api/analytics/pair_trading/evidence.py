"""Per-leg evidence for the Pair view (Phase 07; D6; contracts REF 10 row 07, AC-9).

Five blocks per leg, each `{items, state, reason, sources}` with a stated reason when empty. Four are read from the
Phase 05 and 06 readers that back `/headlines` and `/supply/*` and from the universe, unchanged (P07-12): next
unlocks (`supply.unlocks`), tagged headlines (`headlines.feed`, empty state from `headlines.coin_state`), other
supply evidence (`supply.evidence`) and narrative memberships. The fifth, `dated_events`, is the leg's row of one
`timeline.compose` call for both legs over a stated forward window.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from api.analytics.chart_health import chart_health_for_status
from api.analytics.pair_trading import coin_list, governance, headlines, supply
from api.analytics.pair_trading import timeline
from api.data.pair_trading import sources, supply_archive
from api.data.pair_trading import universe as universe_data
from api.models.pair_trading.timeline import (DatedEventsBlock, EvidenceResponse, HeadlinesBlock, LegEvidence,
                                              NarrativeBlock, NarrativeMembership, SupplyBlock, TimelineRow,
                                              UnlocksBlock)

WINDOW_DAYS = 90
DATED_SOURCES = [*timeline.ANNOUNCEMENT_SOURCES, governance.SOURCE_ID, supply.CURATED]
HEADLINE_STATE = {"no-headlines-in-period": "ok", "cannot-be-collected": "not-covered",
                  "source-unavailable": "source-unavailable"}
SUPPLY_STATE = {"not-covered": ("not-covered", "not-covered"),
                "not-collected-yet": ("not-collected-yet", "not-collected-yet"),
                "source-unavailable": ("source-unavailable", "source-unavailable"),
                "not-approved": ("source-not-approved", "source-unavailable")}


def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _unlocks(cid: str, symbol: str, now: datetime) -> UnlocksBlock:
    src = [supply.CURATED]
    if not sources.permits(supply.CURATED, "display"):
        return UnlocksBlock(items=[], state="source-not-approved", reason="source-not-approved", sources=src)
    got = timeline._Read(supply.unlocks, cid, symbol, now)
    if not got.ok:
        return UnlocksBlock(items=[], state="source-unavailable", reason="source-unavailable", sources=src)
    today = now.date().isoformat()
    items = [e for e in got.value.events if (e.end or e.date) >= today]     # month/quarter events carry `end`
    if items:
        return UnlocksBlock(items=items, state="ok", sources=src)
    if got.value.coverage.state == "no-schedule-in-source":
        return UnlocksBlock(items=[], state="not-covered", reason="no-unlock-schedule-in-source", sources=src)
    return UnlocksBlock(items=[], state="ok", reason="schedule-has-no-upcoming-unlock", sources=src)


def _headlines(cid: str, now: datetime, total: int) -> HeadlinesBlock:
    since, until = _iso(now - headlines.DEFAULT_PERIOD), _iso(now)
    src = list(headlines.HEADLINE_SOURCES)
    items, _ = headlines.feed(cid, None, since, until, False)
    if items:
        return HeadlinesBlock(items=items, state="ok", period_start=since, period_end=until, sources=src)
    st = headlines.coin_state(cid, None, since, until, headlines.source_rows(now, total)).state
    return HeadlinesBlock(items=[], state=HEADLINE_STATE[st], reason=st, period_start=since, period_end=until,
                          sources=src)


def _supply(cid: str, symbol: str, now: datetime) -> SupplyBlock:
    src = list(supply.EVIDENCE_SOURCES)
    got = timeline._Read(supply.evidence, cid, symbol, now)
    if not got.ok:
        return SupplyBlock(borrow=[], treasury=[], not_built=[], state="source-unavailable",
                           reason="source-unavailable", sources=src)
    ev = got.value
    fams = list(ev.borrow) + list(ev.treasury)
    if any(f.state in ("ok", "stale") for f in fams):
        return SupplyBlock(borrow=ev.borrow, treasury=ev.treasury, not_built=ev.not_built, state="ok", sources=src)
    first = next((f.state for f in fams if f.state in SUPPLY_STATE), "not-covered")
    state, reason = SUPPLY_STATE[first]
    return SupplyBlock(borrow=ev.borrow, treasury=ev.treasury, not_built=ev.not_built, state=state, reason=reason,
                       sources=src)


def _narrative(symbol: str, pu: universe_data.PairUniverse, since: str | None) -> NarrativeBlock:
    """`since`: the narratives status row reads `unavailable` from then (a recorded failure); the block keeps the last
    good memberships in state `source-unavailable` with that `unavailable_since` and the closed reason (REF 4)."""
    nm = pu.memberships
    src = ["attention-narratives"]
    if nm is None:
        return NarrativeBlock(items=[], state="source-unavailable", reason="narrative-list-unavailable", sources=src)
    primary = nm.primary.get(symbol)
    items = [NarrativeMembership(id=nid, name=nm.names[nid], primary=nid == primary)
             for nid, members in nm.visible.items() if symbol in members]
    if since:
        return NarrativeBlock(items=items, state="source-unavailable", reason="narrative-list-unavailable",
                              unavailable_since=since, sources=src)
    return NarrativeBlock(items=items, state="ok", reason=None if items else "unassigned", sources=src)


@supply_archive.read_scope()
def leg_evidence(long: str, short: str, *, now: datetime,
                 universe: universe_data.PairUniverse | None = None) -> EvidenceResponse:
    """`long`/`short` are coin ids of the universe."""
    pu = universe if universe is not None else universe_data.load(now.date())
    symbol = {r.coin_id: r.symbol for r in pu.coins if r.coin_id}
    w_start = now.date().isoformat()
    w_end = (now.date() + timedelta(days=WINDOW_DAYS)).isoformat()
    tl = timeline.compose(w_start, w_end, long, short, [], None, now=now, universe=pu)
    row = {r.coin_id: r for r in tl.rows}
    narr_since = next((s.unavailable_since for s in tl.sources
                       if s.source_id == "attention-narratives" and s.state == "unavailable"), None)
    legs = []
    for cid, side in ((long, "long"), (short, "short")):
        sym = symbol.get(cid, cid)
        r = row[cid]
        legs.append(LegEvidence(
            side=side, coin_id=cid, symbol=sym, unlocks=_unlocks(cid, sym, now),
            headlines=_headlines(cid, now, len(symbol)), supply=_supply(cid, sym, now),
            narrative=_narrative(sym, pu, narr_since),
            dated_events=DatedEventsBlock(row=r, window_start=w_start, window_end=w_end, state="ok",
                                          reason=None if r.events else "no-dated-event-in-window",
                                          sources=DATED_SOURCES)))
    blocks = [b for leg in legs for b in (leg.unlocks, leg.headlines, leg.supply, leg.narrative)]
    down = [b for b in blocks if b.state == "source-unavailable"]
    status = "unavailable" if len(down) == len(blocks) else "warning" if down else "ok"
    health = chart_health_for_status(status, source="pair_trading_evidence", as_of=_iso(now),
                                     reasons=["source_unavailable"] if down else [])
    # Every source a block names has its row, so the page shows its label, never its id (20-12-26, live:
    # "gdelt-crypto", "bybit-margin" in Leg evidence).
    named = {sid for b in blocks for sid in b.sources}
    have = {r.source_id for r in tl.sources}
    extra = [r for r in sources.status_rows(total=0, covered={}, now=now) if r.source_id in named - have]
    return EvidenceResponse(legs=legs, generated_at=_iso(now), sources=[*tl.sources, *extra], chart_health=health)


def list_missing(long: str, short: str, *, now: datetime) -> EvidenceResponse:
    """The coin list itself is missing (`coin_list`): `long`/`short` are the requested symbols; every block of both
    legs is in the named state (the closed block reasons: the list it depends on is unavailable) and no store is read
    for a leg."""
    st, list_since = coin_list.state(now)
    down = st == "source-unavailable"
    since, until = _iso(now - headlines.DEFAULT_PERIOD), _iso(now)
    w_start = now.date().isoformat()
    w_end = (now.date() + timedelta(days=WINDOW_DAYS)).isoformat()
    legs = [LegEvidence(
        side=side, coin_id=None, symbol=sym,
        unlocks=UnlocksBlock(items=[], state=st, reason="source-unavailable", sources=[supply.CURATED]),
        headlines=HeadlinesBlock(items=[], state=st, reason="source-unavailable" if down else "cannot-be-collected",
                                 period_start=since, period_end=until, sources=list(headlines.HEADLINE_SOURCES)),
        supply=SupplyBlock(borrow=[], treasury=[], not_built=[], state=st,
                           reason="source-unavailable" if down else "not-collected-yet",
                           sources=list(supply.EVIDENCE_SOURCES)),
        narrative=NarrativeBlock(items=[], state=st, reason="narrative-list-unavailable",
                                 unavailable_since=list_since, sources=["attention-narratives"]),
        dated_events=DatedEventsBlock(
            row=TimelineRow(row_id=sym, coin_id=None, symbol=sym, pinned=side, events=[], coverage=[]),
            window_start=w_start, window_end=w_end, state=st, reason="no-dated-event-in-window",
            sources=DATED_SOURCES))
        for sym, side in ((long, "long"), (short, "short"))]
    health = chart_health_for_status("unavailable" if down else "warning", source="pair_trading_evidence",
                                     as_of=_iso(now), reasons=["source_unavailable"] if down else [])
    return EvidenceResponse(legs=legs, generated_at=_iso(now), sources=timeline._sources(now, 0),
                            chart_health=health)
