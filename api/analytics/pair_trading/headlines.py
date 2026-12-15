"""Headline analytics (Phase 05a Step F; contracts REF 11.1, 11.3, 11.4; CR-P05-4).

Pure readers over `headline_store` and the source status files; no source is called. `classify_announcement` is the
collection-time rule (design decisions 8-9): the venue's own category key gives the event type (unmapped: `other`);
an announcement is `market-wide` when its category is venue-wide or it names two or more coins.

Per-coin state when a coin's list is empty, in this order: the coin is not in the last collection's collectable list
-> `cannot-be-collected`; no source of the lane is `ok` -> `source-unavailable`; otherwise `no-headlines-in-period`,
naming the healthy sources the claim covers and the unavailable ones.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from api.analytics.pair_trading import coin_list
from api.data.pair_trading import announcements_bybit, headline_store, sources
from api.data.pair_trading import status_incidents
from api.data.pair_trading import universe as universe_data
from api.models.pair_trading.common import Provenance, SourceStatus, Sourced
from api.models.pair_trading.universe import HeadlineCount
from api.models.pair_trading.events import EventRecord
from api.models.pair_trading.headlines import (CoverageGap, HeadlineCoinState, HeadlineItem, HeadlinesResponse,
                                               LaneCoverage)

LANE_SOURCES: dict[str, tuple[str, ...]] = {
    "publisher": ("gdelt-crypto", "rekt-news"),                                                    # 05b
    "exchange-announcement": (announcements_bybit.SOURCE_ID, announcements_bybit.DIFF_SOURCE_ID),
    "service-status": tuple(status_incidents.SOURCES),
    "official": ("sec-press", "sec-filings", "fed-press", "fed-speeches", "cftc-press", "bls-latest",  # 05b; no
                 "ecb-press"),                                                                     # sec-submissions job
    "protocol": ("github-releases", "github-advisories", "snapshot-governance"),                   # 05b
}
ANNOUNCEMENT_SOURCES: tuple[str, ...] = LANE_SOURCES["exchange-announcement"] + LANE_SOURCES["service-status"]
HEADLINE_SOURCES: tuple[str, ...] = tuple(s for ids in LANE_SOURCES.values() for s in ids)
FAMILIES = ("announcements", "service-status", "official", "publisher", "protocol", "governance")
DEFAULT_PERIOD = timedelta(days=7)
EVENT_KINDS = ("listing", "delisting")


def iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _t(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def classify_announcement(category: str | None, coin_ids: list[str]) -> tuple[str, str]:
    """-> (event_type, scope)."""
    wide = announcements_bybit.venue_wide(category) or len(set(coin_ids)) >= 2
    return announcements_bybit.event_type(category), "market-wide" if wide else "coin"


def source_rows(now: datetime, total: int) -> list[SourceStatus]:
    """The announcement and service-status rows of the registry (approved or not), file order."""
    rows = {sid: r for sid, r in sources.load().items() if r.family in FAMILIES}
    return sources.status_rows(total=total, covered={}, now=now, rows=rows)


def coin_state(coin_id: str, lane: str | None, since: str, until: str,
               rows: list[SourceStatus]) -> HeadlineCoinState:
    lane_ids = LANE_SOURCES[lane] if lane else HEADLINE_SOURCES
    states = {r.source_id: r.state for r in rows if r.source_id in lane_ids}
    healthy = [s for s in lane_ids if states.get(s) == "ok"]
    down = [s for s in lane_ids if states.get(s) != "ok"]
    tagging = headline_store.read_tagging_state()
    if tagging is not None and not (tagging.get("collectable") or {}).get(coin_id):
        return HeadlineCoinState(state="cannot-be-collected", reason="", period_start=since, period_end=until,
                                 healthy_sources=healthy, unavailable_sources=down)
    if not healthy:
        return HeadlineCoinState(state="source-unavailable", reason="source_unavailable", period_start=since,
                                 period_end=until, healthy_sources=[], unavailable_sources=down)
    return HeadlineCoinState(state="no-headlines-in-period", reason="", period_start=since, period_end=until,
                             healthy_sources=healthy, unavailable_sources=down)


def pair_scope(item: HeadlineItem, long_id: str, short_id: str) -> str:
    """A tagged leg wins (a delisting batch naming the long leg reads `long-leg`); an untagged market-wide item
    reads `market-wide`; anything else `unrelated`."""
    coins = {t.coin_id for t in item.coins}
    if long_id in coins and short_id in coins:
        return "both-legs"
    if long_id in coins:
        return "long-leg"
    if short_id in coins:
        return "short-leg"
    return "market-wide" if item.scope == "market-wide" else "unrelated"


def feed(coin_id: str | None, lane: str | None, since: str, until: str,
         hide_roundups: bool) -> tuple[list[HeadlineItem], int]:
    items = [HeadlineItem(**i) for i in headline_store.read(since=since, until=until, lane=lane, coin_id=coin_id)]
    if not hide_roundups:
        return items, 0
    kept = [i for i in items if not i.is_roundup]
    return kept, len(items) - len(kept)


def headlines(now: datetime, *, total: int, coin: tuple[str, str] | None = None, lane: str | None = None,
              since: str | None = None, hide_roundups: bool = False,
              legs: tuple[str, str] | None = None) -> HeadlinesResponse:
    """`coin` is (symbol, coin_id); `legs` is (long coin_id, short coin_id)."""
    until = iso(now)
    since = since or iso(now - DEFAULT_PERIOD)
    rows = source_rows(now, total)
    items, hidden = feed(coin[1] if coin else None, lane, since, until, hide_roundups)
    if legs is not None:
        items = [i.model_copy(update={"pair_scope": pair_scope(i, *legs)}) for i in items]
    state = coin_state(coin[1], lane, since, until, rows) if coin and not items else None
    return HeadlinesResponse(generated_at=until, sources=rows, items=items, coin=coin[0] if coin else None,
                             coin_state=state, last_collected_at=headline_store.last_collected_at(),
                             hidden_roundups=hidden)


def list_missing(now: datetime, *, coin: str | None, lane: str | None = None, since: str | None = None,
                 hide_roundups: bool = False) -> HeadlinesResponse:
    """The coin list itself is missing (`coin_list`), so no coin can be looked up: a `coin` request lists nothing
    and names the missing list in `coin_state`; a `long`/`short` request keeps the market-wide items (scope
    `market-wide`). The universe source's row joins the status rows."""
    until = iso(now)
    since = since or iso(now - DEFAULT_PERIOD)
    rows = sources.status_rows(total=0, covered={}, now=now, rows={
        sid: r for sid, r in sources.load().items() if r.family in FAMILIES or sid == universe_data.UNIVERSE_SOURCE})
    items, hidden = ([], 0) if coin else feed(None, lane, since, until, hide_roundups)
    items = [i.model_copy(update={"pair_scope": "market-wide"}) for i in items if i.scope == "market-wide"]
    state = None
    if coin:
        st, _, why = coin_list.resolve(now)
        state = HeadlineCoinState(state="source-unavailable" if st == "source-unavailable" else "cannot-be-collected",
                                  reason=why, period_start=since, period_end=until, healthy_sources=[],
                                  unavailable_sources=[])
    return HeadlinesResponse(generated_at=until, sources=rows, items=items, coin=coin, coin_state=state,
                             last_collected_at=headline_store.last_collected_at(), hidden_roundups=hidden)


def announcement_record(it: HeadlineItem) -> EventRecord | None:
    """Pure mapper (PVL PV-1): a stored exchange-announcement item to its Timeline record, None when it is not one:
    `market-wide` (coin_id None) for a market-wide story lead, `listing`/`delisting` for a single-coin story lead.
    `announcement_events` and the Timetable v2 read model both build their records here."""
    if it.story_id != it.id:
        return None
    if it.scope == "market-wide":
        kind, coin = "market-wide", None
    elif it.event_type in EVENT_KINDS and len(it.coins) == 1:
        kind, coin = it.event_type, it.coins[0].coin_id
    else:
        return None
    return EventRecord(
        id=it.id, kind=kind, coin_id=coin, date_precision="instant", start=it.published_at, end=None,
        announced_at=it.published_at, scheduled_for=it.scheduled_for, observed_at=it.first_seen_at, size=None,
        size_measure=None, revision=None,
        prov=Provenance(source_id=it.publisher_id, source_label=it.publisher_label, venue="Bybit",
                        observed_at=it.published_at, fetched_at=it.first_seen_at))


def announcement_events(coin_ids: list[str], start: str, end: str) -> list[EventRecord]:
    """One record per announcement story lead in [start, end]: `listing`/`delisting` for a single-coin item of one
    of `coin_ids`, `market-wide` (coin_id None) for a market-wide item. `id` == the item's id (REF 11.4)."""
    wanted = set(coin_ids)
    out = []
    for raw in headline_store.read(since=start, until=end, lane="exchange-announcement"):
        r = announcement_record(HeadlineItem(**raw))
        if r is not None and (r.coin_id is None or r.coin_id in wanted):
            out.append(r)
    return out


def announcement_coverage(now: datetime | None = None) -> dict[str, LaneCoverage]:
    """Per 05a source (`ANNOUNCEMENT_SOURCES`): first and last successful collection, the gaps between successful
    runs longer than the source's staleness threshold, and (instruments diff) the baseline time."""
    now = now or datetime.now(timezone.utc)
    reg = sources.load()
    states = {r.source_id: r.state for r in source_rows(now, 0)}
    out = {}
    for sid in ANNOUNCEMENT_SOURCES:
        runs = headline_store.runs(sid)
        oks = [r for r in runs if r.get("ok")]
        limit = reg[sid].stale_after_seconds if sid in reg else None
        gaps = [CoverageGap(start=a["at"], end=b["at"]) for a, b in zip(oks, oks[1:])
                if limit is not None and (_t(b["at"]) - _t(a["at"])).total_seconds() > limit]
        baseline = next((r["at"] for r in oks if r.get("baseline")), None)
        span = "not-covered" if not oks else "baseline-only" if all(r.get("baseline") for r in oks) else "covered"
        out[sid] = LaneCoverage(source_id=sid, state=states.get(sid, "not-approved"),
                                first_collected_at=oks[0]["at"] if oks else None,
                                last_collected_at=oks[-1]["at"] if oks else None, gaps=gaps, baseline_at=baseline,
                                span=span)
    return out


COUNT_WINDOW = timedelta(hours=24)


def stored_count(now: datetime) -> HeadlineCount:
    """The shell's headline count (PT-UI-2a D-P2-7): items whose `first_seen_at` lies in `(now - 24 h, now]`, every
    lane, round-ups included. A lane is approved when one of its sources is not `not-approved`, and collected when one
    of its approved sources has an `ok` run in the window. `ok` with the count when at least one approved lane is
    collected; `source-unavailable` with no value, since the newest earlier `ok` run, when none is; the never-collected
    state with no value when no approved source ever had an `ok` run. Never 0 for a failure."""
    start = now - COUNT_WINDOW
    states = {r.source_id: r.state for r in source_rows(now, 0)}
    labels = {sid: r.label for sid, r in sources.load().items()}
    approved = {lane: [s for s in ids if s in states and states[s] != "not-approved"]
                for lane, ids in LANE_SOURCES.items()}
    approved = {lane: ids for lane, ids in approved.items() if ids}
    ok_runs = [(sid, _t(r["at"])) for ids in approved.values() for sid in ids
               for r in headline_store.runs(sid) if r.get("ok") and isinstance(r.get("at"), str)]
    in_window = [(sid, t) for sid, t in ok_runs if start < t <= now]
    collected = sum(1 for ids in approved.values() if any(sid in ids for sid, _ in in_window))
    window = {"window_start": iso(start), "window_end": iso(now), "lanes_collected": collected,
              "lanes_approved": len(approved)}
    if collected:
        sid, t = max(in_window, key=lambda x: x[1])
        value = headline_store.count_first_seen(iso(start), iso(now))
        prov = Provenance(source_id=sid, source_label=labels.get(sid, sid), observed_at=iso(t), fetched_at=iso(t))
        return HeadlineCount(stored=Sourced[int](value=value, state="ok", prov=prov), **window)
    before = [t for _, t in ok_runs if t <= start]
    if before:
        since = iso(max(before))
        return HeadlineCount(stored=Sourced[int](value=None, state="source-unavailable", unavailable_since=since,
                                                 reason="no headline lane collected in the last 24 hours"), **window)
    return HeadlineCount(stored=Sourced[int](value=None, state="not-collected-yet",
                                             reason="no headline source has been collected yet"), **window)
