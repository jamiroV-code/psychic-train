"""The Screen events group (PT-UI-2b1 D-P2b-5, D-P2b-6; UI spec 7.1 group 4; UI-14) from the Timetable read model.

Per universe coin: stored headlines in `[start, end]` by family (the timetable's overlap rule and tag membership, the
version known at `asof`) and the next scheduled unlock with its size, exactly as `/timeline/events` prints it. Reads
only the pinned `IndexSnapshot` and the status overlay: no bar, no file. Missing data is never 0: a window outside
headline retention or a family with no usable source is `null`, and `families[]` names each source's state.
"""
from __future__ import annotations

import contextlib
from collections.abc import Callable
from datetime import datetime, timezone

import numpy as np

from api.analytics.chart_health import chart_health_for_status
from api.analytics.pair_trading import headlines, timeline_select, timeline_supply, timeline_wire
from api.analytics.pair_trading import timeline as v1
from api.analytics.pair_trading.timeline_index import KINDS, PRECS, IndexSnapshot, StatusOverlay, iso_ms
from api.data.pair_trading import sources
from api.models.pair_trading.screen import (HeadlineFamily, NextUnlock, ScreenEventsResponse, ScreenEventsRow)

# family -> its headline-lane sources (`headlines.LANE_SOURCES`); the governance source's items are votes, not counted
FAMILY_SOURCES: dict[str, tuple[str, ...]] = {
    "exchange": headlines.LANE_SOURCES["exchange-announcement"],
    "official": headlines.LANE_SOURCES["official"],
    "news": headlines.LANE_SOURCES["publisher"],
    "protocol": tuple(s for s in headlines.LANE_SOURCES["protocol"] if s != "snapshot-governance"),
    "service-status": headlines.LANE_SOURCES["service-status"],
}
FAMILIES = tuple(FAMILY_SOURCES)
COUNTED_STATES = ("ok", "stale")
_VOTE = KINDS.index("governance-vote")
CURATED = v1.supply.CURATED


def _no_phase(_name: str) -> contextlib.AbstractContextManager:
    return contextlib.nullcontext()


def _date(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).date().isoformat()


def _iso(now: datetime) -> str:
    return now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _unlock(snap: IndexSnapshot, k: int, at_ms: int, live: bool) -> NextUnlock:
    """`record.start` is the event's date (`supply.unlock_record`), `record.end` its stated end (month and quarter
    spans; a day unlock with no span has none); `size` is `timeline_supply.sourced` as `timeline_wire.event_item`."""
    start, end, prec = int(snap.start_ms[k]), int(snap.end_ms[k]), PRECS[int(snap.prec[k])]
    part = snap.partitions[int(snap.seg_part[k])]
    coin = int(snap.coin[k])
    size = timeline_supply.sourced(snap.supply_archive, snap.supply.get(coin), part.amount[int(snap.seg_idx[k])],
                                   at_ms, live=live)
    return NextUnlock(id=snap.id[k], start=_date(start), end=None if prec == "day" and end == start else _date(end),
                      prec=prec, size=size)


def _unlock_note(snap: IndexSnapshot, cid: str, curated_state: str | None) -> str:
    """Why a coin has no next unlock (the Pair evidence order): approval, the supply lane, the schedule."""
    if curated_state == "not-approved":
        return "source-not-approved"
    if not snap.coverage.supply_ok:
        return "source-unavailable"
    cov = snap.coverage.sched.get(cid)
    if cov is not None and cov.state in v1.HAS_SCHEDULE:
        return "schedule-has-no-upcoming-unlock"
    return "no-unlock-schedule-in-source"


def build_screen_events(snap: IndexSnapshot, status: StatusOverlay | None, start_ms: int, end_ms: int,
                        asof_iso: str | None, asof_ms: int | None, now: datetime,
                        phase: Callable[[str], contextlib.AbstractContextManager] = _no_phase) -> ScreenEventsResponse:
    coins = [(c.coin_id, c.symbol) for c in snap.universe.coins if c.coin_id]
    ids = [c for c, _ in coins]
    live = asof_ms is None
    at_ms = timeline_supply.now_ms(now) if live else asof_ms
    cutoff = int(snap.retention_cutoff_ms)
    with phase("slice"):
        retained = end_ms > cutoff
        lo = max(start_ms, cutoff)
        pos = timeline_select.window(snap, lo, end_ms) if retained else np.zeros(0, dtype=np.int64)
        pos = pos[timeline_select.known_mask(snap, pos, asof_ms) & (snap.kind[pos] != _VOTE)]
        nxt = timeline_select.next_unlocks(snap, ids, at_ms, asof_ms)
    with phase("facets"):
        counts = timeline_select.coin_family_counts(snap, pos, ids, FAMILIES) if retained else None
        wanted = {s for ss in FAMILY_SOURCES.values() for s in ss}
        family_rows = timeline_wire.status_rows(snap, status, now, total=len(snap.universe.coins), wanted=wanted)
        state = {r["source_id"]: v1.SOURCE_STATE[r["state"]] for r in family_rows}
        families = [HeadlineFamily(family=f, sources=[s for s in ss if s in state],
                                   states=[state[s] for s in ss if s in state],
                                   counted=any(state.get(s) in COUNTED_STATES for s in ss))
                    for f, ss in FAMILY_SOURCES.items()]
        srcs = timeline_wire.status_rows(snap, status, now, total=len(snap.universe.coins),
                                         wanted=wanted | set(v1.supply.SUPPLY_SOURCES) | set(sources.INTERNAL_SOURCES))
        curated_state = next((r["state"] for r in srcs if r["source_id"] == CURATED), None)
    with phase("ser"):
        counted = np.array([f.counted for f in families], dtype=bool)
        rows = []
        for j, (cid, sym) in enumerate(coins):
            heads = None if counts is None else {
                f: int(counts[j, i]) if counted[i] else None for i, f in enumerate(FAMILIES)}
            k = int(nxt[j])
            unlock = _unlock(snap, k, at_ms, live) if k >= 0 else None
            rows.append(ScreenEventsRow(coin_id=cid, symbol=sym, headlines=heads, next_unlock=unlock,
                                        unlock_note=None if unlock is not None else _unlock_note(snap, cid,
                                                                                               curated_state)))
        supply_down = not snap.coverage.supply_ok
        not_ok = sorted({st for f in families for st in f.states if st != "ok"}
                        | ({"source-unavailable"} if supply_down else set()))
        word = ("unavailable" if supply_down and not counted.any() else "warning" if not_ok else "ok")
        health = chart_health_for_status(word, source="pair_trading_screen_events", as_of=_iso(now),
                                         reasons=[v1.STATE_CODE[s] for s in not_ok if s in v1.STATE_CODE])
        return ScreenEventsResponse(
            snapshot_gen=snap.gen, index_as_of=snap.index_as_of, asof=asof_iso, start=iso_ms(start_ms),
            end=iso_ms(end_ms), counted_from=iso_ms(lo) if start_ms < cutoff and retained else None,
            headlines_reason="headlines_not_retained" if start_ms < cutoff else None, families=families, rows=rows,
            generated_at=_iso(now), sources=srcs, chart_health=health)
