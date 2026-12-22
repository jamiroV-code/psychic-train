"""Timeline composition (Phase 07; D1-D5; contracts REF 10, 11.4; CR-P07-1, CR-P07-6).

Reads only the producers' pure readers: `headlines.announcement_events` / `announcement_coverage` (Phase 05),
`supply.unlock_events` / `schedule_coverage` (Phase 06), `governance.vote_events` / `vote_coverage` (this phase) and
`conditions.build_conditions("1d", now)` (Phase 08, embedded unchanged). No fetch, no recomputation of a measure, no
merging of two events. Titles, links and recipient labels are looked up by event id (REF 11.4). One producer
failing marks only its kind (or the conditions lane) `source-unavailable`; the others stay intact.

Display facts computed once here (C-10): `date_basis`, `draw_scale` on a fixed logarithmic scale, the per-kind
coverage note ("no event in range" only where the covered span holds the whole range), the agenda order and the
three counts.
"""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone

from api.analytics.chart_health import chart_health_for_status
from api.analytics.pair_trading import conditions, governance, headlines, supply
from api.analytics.pair_trading.screen import narrative_filter
from api.data.pair_trading import headline_store, sources, supply_archive
from api.data.pair_trading import universe as universe_data
from api.models.pair_trading.common import Sourced
from api.models.pair_trading.headlines import CoverageGap, LaneCoverage
from api.models.pair_trading.supply import ScheduleCoverage
from api.models.pair_trading.timeline import (EVENT_KINDS, LANE_KINDS, DrawScaleLimits, EventDetail, KindCoverage,
                                              LaneHealth, TimelineCounts, TimelineEvent, TimelineRange,
                                              TimelineResponse, TimelineRow)

LOWER_PCT, UPPER_PCT = 0.05, 50.0          # D5: unlock marker limits, percent of circulating supply (clamped)
DEFAULT_BACK_DAYS, DEFAULT_AHEAD_DAYS = 90, 90
MAX_DAYS = 731
COIN_KINDS = ("unlock", "listing", "delisting", "governance-vote")
ANNOUNCEMENT_SOURCES = headlines.LANE_SOURCES["exchange-announcement"]
SOURCE_STATE = {"ok": "ok", "stale": "stale", "unavailable": "source-unavailable",
                "not-approved": "source-not-approved", "not-collected-yet": "not-collected-yet"}
STATE_CODE = {"stale": "source_stale", "source-unavailable": "source_unavailable",
              "source-not-approved": "source_not_approved", "not-collected-yet": "not_started"}
HAS_SCHEDULE = ("has-schedule", "zero-events")


def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _t(ts: str, *, end: bool = False) -> datetime:
    """ISO date or date-time -> UTC instant; a date upper bound covers its whole day."""
    if len(ts) == 10:
        d = datetime.combine(date.fromisoformat(ts), datetime.min.time(), tzinfo=timezone.utc)
        return d + timedelta(days=1) - timedelta(seconds=1) if end else d
    t = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def default_range(now: datetime) -> tuple[str, str]:
    today = now.date()
    return ((today - timedelta(days=DEFAULT_BACK_DAYS)).isoformat(),
            (today + timedelta(days=DEFAULT_AHEAD_DAYS)).isoformat())


def draw_scale(size: Sourced[float] | None) -> float | None:
    """Unlock marker size in [0, 1]: log10 of the percent of circulating supply between the fixed limits, clamped.
    None when the size is not `ok`/`stale` (the marker keeps its minimum size and reads "size unavailable")."""
    if size is None or size.value is None or size.state not in ("ok", "stale") or size.value <= 0:
        return None
    lo, hi = math.log10(LOWER_PCT), math.log10(UPPER_PCT)
    return min(1.0, max(0.0, (math.log10(size.value) - lo) / (hi - lo)))


def _basis(r) -> list[str]:
    return [b for b, v in (("announced", r.announced_at), ("scheduled", r.scheduled_for),
                           ("observed", r.observed_at)) if v]


def _span(kind: str, state: str, first: str | None, last: str | None, gaps: list[CoverageGap], has_events: bool,
          lo: datetime, hi: datetime, *, unavailable_since: str | None = None) -> KindCoverage:
    """The coverage note of one kind on one row against the requested range."""
    reason = STATE_CODE.get(state)
    base = dict(kind=kind, state=state, reason=reason, covered_from=first, covered_to=last,
                unavailable_since=unavailable_since if state == "source-unavailable" else None)
    if first is None or last is None:
        return KindCoverage(**{**base, "note": "not-collected-yet"})
    a, b = _t(first), _t(last, end=True)
    inside = [g for g in gaps if _t(g.start) < hi and _t(g.end) > lo]
    if b < lo or a > hi:
        note = "not-covered"
    elif a > lo or b < hi:
        note = "partly-covered"
    elif has_events:
        note = "events-in-range"
    else:
        note = "collection-gap" if inside else "no-event-in-range"
    return KindCoverage(**base, note=note, gaps=inside)


def _failed(kind: str) -> KindCoverage:
    return KindCoverage(kind=kind, state="source-unavailable", note="source-unavailable",
                        reason="source_unavailable", covered_from=None, covered_to=None)


def _merge_lanes(covs: list[LaneCoverage]) -> tuple[str, str | None, str | None, list[CoverageGap]]:
    """Several announcement sources for one kind: the union span, the best state, the gaps all of them report."""
    oks = [c for c in covs if c.first_collected_at]
    if not oks:
        return "not-collected-yet", None, None, []
    states = [SOURCE_STATE[c.state] for c in covs]
    state = "ok" if "ok" in states else "stale" if "stale" in states else states[0]
    gaps = [g for g in oks[0].gaps if all(g in c.gaps for c in oks[1:])]
    return (state, min(c.first_collected_at for c in oks), max(c.last_collected_at for c in oks), gaps)


def _unlock_cov(cov: ScheduleCoverage | None, has_events: bool, lo, hi) -> KindCoverage:
    if cov is None:
        return KindCoverage(kind="unlock", state="not-covered", note="not-covered", covered_from=None,
                            covered_to=None)
    if cov.state == "no-schedule-in-source":
        return KindCoverage(kind="unlock", state="not-covered", note="no-unlock-schedule-in-source",
                            covered_from=None, covered_to=None)
    if cov.state == "zero-events":
        return KindCoverage(kind="unlock", state="ok", note="schedule-has-no-events", covered_from=cov.covered_from,
                            covered_to=cov.covered_to)
    lo_s = cov.covered_from or lo.date().isoformat()
    hi_s = cov.covered_to or hi.date().isoformat()
    return _span("unlock", "ok", lo_s, hi_s, [], has_events, lo, hi)


class _Read:
    """One producer call; `ok` False when it raised (that kind reads `source-unavailable`)."""

    def __init__(self, fn, *args, **kw):
        try:
            self.value, self.ok = fn(*args, **kw), True
        except Exception:               # noqa: BLE001 - a failing producer marks only its own kind (D7, P07-9)
            self.value, self.ok = None, False


def _lookups(events, now: datetime) -> dict[str, tuple[str | None, str | None, EventDetail | None]]:
    """id -> (title, url, detail): stored headline/proposal items by id; unlock links and recipients from Phase 06
    `/supply/unlocks` by id."""
    out = {}
    unlock_coins = {r.coin_id for r in events if r.kind == "unlock"}
    for cid in sorted(unlock_coins):
        got = _Read(supply.unlocks, cid, cid, now)
        for e in (got.value.events if got.ok else []):
            out[e.id] = (None, e.source_url, EventDetail(recipient_label=e.recipient_label))
    for r in events:
        if r.kind == "unlock":
            continue
        it = headline_store.get(r.id)
        if it is not None:
            detail = EventDetail(source_state=it.get("source_state")) if r.kind == "governance-vote" else None
            out[r.id] = (it.get("title"), it.get("url"), detail)
    return out


def _lane_state(reads: list[_Read], state: str | None, as_of: str | None = None) -> tuple[str, str | None, str | None]:
    if not all(r.ok for r in reads):
        return "source-unavailable", "source_unavailable", as_of
    st = state or "ok"
    return st, STATE_CODE.get(st), as_of


def _sources(now: datetime, total: int, pu: universe_data.PairUniverse | None = None):
    """The event sources' rows and the two coin-list rows (the rows are the list's coins; R-6 names a missing list)."""
    ids = (set(ANNOUNCEMENT_SOURCES) | {governance.SOURCE_ID} | set(supply.SUPPLY_SOURCES)
           | set(sources.INTERNAL_SOURCES))
    rows = {sid: r for sid, r in sources.load().items() if sid in ids}
    return sources.status_rows(total=total, covered={}, now=now, rows=rows,
                               internal_success=universe_data.internal_success(pu) if pu is not None else None)


@supply_archive.read_scope()
def compose(start: str, end: str, long: str | None, short: str | None, narr: list[str], kinds: list[str] | None,
            *, now: datetime, universe: universe_data.PairUniverse | None = None,
            range_default: bool = False) -> TimelineResponse:
    """`long`/`short` are coin ids of the universe (or None); `narr` narrative ids; `kinds` a subset of the
    `EventRecord` kinds (None: all). Raises `AnchorError` for an unknown narrative id."""
    pu = universe if universe is not None else universe_data.load(now.date())
    wanted = [k for k in EVENT_KINDS if kinds is None or k in kinds]
    lo, hi = _t(start), _t(end, end=True)
    s_iso, e_iso = _iso(lo), _iso(hi)
    shown = narrative_filter(pu, narr)
    legs = [(c, side) for c, side in ((long, "long"), (short, "short")) if c]
    leg_ids = {c for c, _ in legs}
    coins = [(r.coin_id, r.symbol) for r in pu.coins if r.coin_id]
    symbol = dict(coins)
    visible = [c for c, s in coins if c in leg_ids or shown(s)]
    hidden = sum(1 for c, s in coins if c not in leg_ids and not shown(s))
    ids = list(dict.fromkeys([c for c, _ in legs] + visible))

    ann = _Read(headlines.announcement_events, ids, s_iso, e_iso)
    ann_cov = _Read(headlines.announcement_coverage, now)
    unl = _Read(supply.unlock_events, ids, start, end, now=now)
    sched = _Read(supply.schedule_coverage, now)
    votes = _Read(governance.vote_events, ids, start, end)
    vote_cov = _Read(governance.vote_coverage, ids, now=now)
    cond = _Read(conditions.build_conditions, "1d", now, stand_in=False)

    events = [r for r in (ann.value or []) + (unl.value or []) + (votes.value or []) if r.kind in wanted]
    looked = _lookups(events, now)

    def tev(r) -> TimelineEvent:
        title, url, detail = looked.get(r.id, (None, None, None))
        return TimelineEvent(record=r, date_basis=_basis(r), draw_scale=draw_scale(r.size) if r.kind == "unlock"
                             else None, title=title, url=url, detail=detail)

    by_coin: dict[str, list] = {}
    wide: dict[str, list] = {}
    for r in events:
        if r.coin_id is None:
            wide.setdefault(r.prov.source_id, []).append(r)
        elif r.coin_id in ids:
            by_coin.setdefault(r.coin_id, []).append(r)

    ann_lanes = ann_cov.value or {}
    a_state, a_first, a_last, a_gaps = _merge_lanes([ann_lanes[s] for s in ANNOUNCEMENT_SOURCES if s in ann_lanes])
    sched_map = sched.value or {}
    votes_by = vote_cov.value or {}
    gov_since = governance.unavailable_since() if any(c.state == "unavailable" for c in votes_by.values()) else None

    def coverage(cid: str) -> list[KindCoverage]:
        evs = by_coin.get(cid, [])
        has = lambda k: any(r.kind == k for r in evs)    # noqa: E731
        out = []
        for k in (k for k in COIN_KINDS if k in wanted):
            if k == "unlock":
                ok = unl.ok and sched.ok
                out.append(_unlock_cov(sched_map.get(cid), has(k), lo, hi) if ok else _failed(k))
            elif k in ("listing", "delisting"):
                out.append(_span(k, a_state, a_first, a_last, a_gaps, has(k), lo, hi)
                           if ann.ok and ann_cov.ok else _failed(k))
            elif not (votes.ok and vote_cov.ok):
                out.append(_failed(k))
            elif cid in votes_by:
                c = votes_by[cid]
                out.append(_span(k, SOURCE_STATE[c.state], c.first_collected_at, c.last_collected_at, c.gaps,
                                 has(k), lo, hi, unavailable_since=gov_since))
            elif governance.governance_state(cid) == "identity-unverified":
                out.append(KindCoverage(kind=k, state="identity-unverified", note="governance-space-unverified",
                                        covered_from=None, covered_to=None))
            else:
                out.append(KindCoverage(kind=k, state="not-covered", note="no-governance-source", covered_from=None,
                                        covered_to=None))
        return out

    order = {c: i for i, c in enumerate(ids)}
    pinned = dict(legs)
    row_coins = [c for c, _ in legs] + [c for c in visible if c not in leg_ids and by_coin.get(c)]
    rows = [TimelineRow(row_id=c, coin_id=c, symbol=symbol.get(c), pinned=pinned.get(c),
                        events=[tev(r) for r in sorted(by_coin.get(c, []), key=lambda r: (_t(r.start), r.id))],
                        coverage=coverage(c)) for c in row_coins]
    wide_rows = []
    if "market-wide" in wanted:
        for sid in sorted(wide):
            cov = ann_lanes.get(sid)
            kc = (_span("market-wide", SOURCE_STATE[cov.state], cov.first_collected_at, cov.last_collected_at,
                        cov.gaps, True, lo, hi) if cov is not None and ann_cov.ok else _failed("market-wide"))
            wide_rows.append(TimelineRow(row_id=f"market-wide:{sid}", coin_id=None, symbol=None, source_id=sid,
                                         pinned=None, events=[tev(r) for r in sorted(wide[sid],
                                                                                     key=lambda r: (_t(r.start), r.id))],
                                         coverage=[kc]))

    rank = {row.row_id: i for i, row in enumerate(rows + wide_rows)}
    agenda = [e.record.id for _, _, e in sorted(
        ((row.row_id, i, e) for row in rows + wide_rows for i, e in enumerate(row.events)),
        key=lambda x: (_t(x[2].record.start), rank[x[0]], x[2].record.id))]

    rest = [c for c in visible if c not in set(row_coins)]
    counts = TimelineCounts(
        coins_shown=sum(1 for c in row_coins if c in symbol),
        coins_with_schedule_nothing_in_range=sum(1 for c in rest if sched.ok and sched_map.get(c) is not None
                                                 and sched_map[c].state in HAS_SCHEDULE),
        coins_without_schedule_source=sum(1 for c in rest if sched.ok and (sched_map.get(c) is None or
                                                                           sched_map[c].state not in HAS_SCHEDULE)),
        coins_schedule_source_unavailable=0 if sched.ok else len(rest),
        hidden_by_filter=hidden, total=len(coins))

    gov_states = [SOURCE_STATE[c.state] for c in votes_by.values()]
    lane_reads = {"headlines": ([ann, ann_cov], a_state, a_last),
                  "governance": ([votes, vote_cov], gov_states[0] if gov_states else None,
                                 next((c.last_collected_at for c in votes_by.values()), None)),
                  "supply": ([unl, sched], None, max((c.covered_to for c in sched_map.values() if c.covered_to),
                                                     default=None))}
    lanes = [LaneHealth(lane="conditions", kinds=[], state="ok" if cond.ok else "source-unavailable",
                        reason=None if cond.ok else "source_unavailable",
                        as_of=getattr(cond.value, "generated_at", None) if cond.ok else None)]
    for lane, (reads, st, as_of) in lane_reads.items():
        if any(k in wanted for k in LANE_KINDS[lane]):
            state, reason, as_of = _lane_state(reads, st, as_of)
            lanes.append(LaneHealth(lane=lane, kinds=[k for k in LANE_KINDS[lane] if k in wanted], state=state,
                                    reason=reason, as_of=as_of))
    failed = [ln for ln in lanes if ln.state == "source-unavailable"]
    not_ok = [ln for ln in lanes if ln.state != "ok"]
    status = "unavailable" if len(failed) == len(lanes) else "warning" if not_ok else "ok"
    health = chart_health_for_status(status, source="pair_trading_timeline", as_of=_iso(now),
                                     reasons=list(dict.fromkeys(ln.reason for ln in not_ok if ln.reason)))
    return TimelineResponse(
        range=TimelineRange(start=start, end=end, default=range_default, max_days=MAX_DAYS), kinds=wanted,
        rows=rows, market_wide_rows=wide_rows, agenda=agenda, counts=counts, lanes=lanes,
        draw_scale_limits=DrawScaleLimits(lower_pct=LOWER_PCT, upper_pct=UPPER_PCT),
        conditions_context=cond.value if cond.ok else None, generated_at=_iso(now),
        sources=_sources(now, len(coins), pu), chart_health=health)
