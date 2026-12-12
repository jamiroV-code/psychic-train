"""`/timeline`, `/timeline/events`, `/timeline/ledger` and `/evidence` (Phase 07; Timetable v2 Slice 1a; contracts
REF 10 row 07, 11.4; CR-P07-1; slice spec 4.10). No provider call in a request.

`long`/`short` are symbols of the Pair Trading list (422 malformed, 404 not in an existing list; while the list itself
is missing 200 with the named state, R-6), given together and different (422 otherwise); optional on `/timeline` (no
pinned rows), required on `/evidence`. `start`/`end` are ISO dates given together (default: the stated default
range), `end` after `start`, at most `timeline.MAX_DAYS` days.
`kinds` is a comma list of `EventRecord` kinds (422 on an unknown kind); `narr` a comma list of narrative ids (422
on an unknown id). No prefix here: the section router holds it.

`/timeline` is one `async def` route. `?v=2` (and `/timeline/events`, `/timeline/ledger`) read the in-memory
snapshot of `timeline_index` and do no I/O; the v2 and ledger payloads, which exceed the 10 ms CPU cap on the
20,000-event fixture, are built on a worker thread (slice spec 4.10), `/timeline/events` on the loop. The default
(v1) branch runs as one function on a worker thread through `anyio.to_thread.run_sync`: universe load, checks,
`compose()` and its encoding, returned as bytes, so it never blocks the event loop; it is removed by Slice 1b.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Literal

import anyio
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response
from pydantic import TypeAdapter

from api.analytics.pair_trading import evidence as evidence_analytics
from api.analytics.pair_trading import timeline as timeline_analytics
from api.analytics.pair_trading import timeline_index, timeline_select, timeline_wire
from api.analytics.pair_trading.anchors import AnchorError
from api.data.pair_trading import universe as universe_data
from api.middleware import server_timing
from api.models.pair_trading.timeline import (EVENT_KINDS, EvidenceResponse, LedgerPage, TimelineEventsResponse,
                                              TimelineResponse)
from api.routers.pair_trading.screen import SYMBOL_PATTERN

router = APIRouter()
MAX_EVENT_IDS = 200
_V1 = TypeAdapter(TimelineResponse)
_JSON = "application/json"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _list(raw: str | None) -> list[str]:
    return list(dict.fromkeys(x for x in (raw or "").split(",") if x))


def _legs(pu, long: str | None, short: str | None) -> tuple[str | None, str | None]:
    if (long is None) != (short is None):
        raise HTTPException(status_code=422, detail="long and short are given together")
    if long is None:
        return None, None
    if long == short:
        raise HTTPException(status_code=422, detail="long and short must be different coins")
    if not pu.coins:                    # the list itself is missing: no pinned rows, the status rows name it (R-6)
        return None, None
    ids = {c.symbol: c.coin_id for c in pu.coins if c.coin_id}
    for s in (long, short):
        if s not in ids:
            raise HTTPException(status_code=404, detail=f"{s} is not in the Pair Trading list")
    return ids[long], ids[short]


def _range(start: str | None, end: str | None, now: datetime) -> tuple[str, str, bool]:
    if start is None and end is None:
        return (*timeline_analytics.default_range(now), True)
    if start is None or end is None:
        raise HTTPException(status_code=422, detail="start and end are given together")
    try:
        a, b = date.fromisoformat(start), date.fromisoformat(end)
    except ValueError:
        raise HTTPException(status_code=422, detail="start and end must be ISO dates") from None
    if b <= a:
        raise HTTPException(status_code=422, detail="end must be after start")
    if (b - a).days > timeline_analytics.MAX_DAYS:
        raise HTTPException(status_code=422, detail=f"the range is at most {timeline_analytics.MAX_DAYS} days")
    return a.isoformat(), b.isoformat(), False


def _kinds(kinds: str | None) -> list[str] | None:
    wanted = _list(kinds) or None
    unknown = [k for k in wanted or [] if k not in EVENT_KINDS]
    if unknown:
        raise HTTPException(status_code=422, detail=f"unknown kind: {', '.join(unknown)}")
    return wanted


def _asof(raw: str | None) -> tuple[str | None, int | None]:
    """An ISO date (its 00:00 UTC) or date-time instant -> (normalised instant, epoch ms)."""
    if raw is None:
        return None, None
    try:
        t = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(status_code=422, detail="asof must be an ISO date or date-time") from None
    t = t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), int(t.timestamp() * 1000)


def _timeline_v1(start, end, long, short, narr, kinds) -> Response:
    """The v1 response, unchanged: runs whole on a worker thread (store reads, DuckDB, validation, encoding)."""
    now = _now()
    pu = universe_data.load(now.date())
    long_id, short_id = _legs(pu, long, short)
    s, e, default = _range(start, end, now)
    wanted = _kinds(kinds)
    try:
        resp = timeline_analytics.compose(s, e, long_id, short_id, _list(narr), wanted, now=now, universe=pu,
                                          range_default=default)
    except AnchorError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return Response(_V1.dump_json(_V1.validate_python(resp, from_attributes=True), by_alias=True), media_type=_JSON)


async def _off_loop(fn, *args) -> bytes:
    """Run a payload build on a worker thread (slice spec 4.10: on the 20,000-event fixture the 731-day all-coins
    query costs more than the 10 ms CPU cap on the loop, so the work moves off it). The work reads only the pinned
    snapshot: no I/O, no lock. An unknown narrative id is a 422."""
    try:
        return await anyio.to_thread.run_sync(fn, *args)
    except AnchorError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


async def _snapshot():
    with server_timing.phase("snap"):
        m = timeline_index.manager()
        snap = await m.ready()
        status = m.status
        m.poke()
    server_timing.set_generation(snap.gen)
    return snap, status


def _view(snap, now: datetime, start, end, long, short, narr, kinds, scope, asof, tf,
          span_h) -> timeline_wire.ViewParams:
    long_id, short_id = _legs(snap.universe, long, short)
    s, e, default = _range(start, end, now)
    wanted = _kinds(kinds)
    if scope != "all" and long is None:
        raise HTTPException(status_code=422, detail=f"scope {scope} needs long and short")
    asof_iso, asof_ms = _asof(asof)
    return timeline_wire.ViewParams(
        start=s, end=e, default=default, long=long_id, short=short_id, narr=tuple(_list(narr)),
        kinds=tuple(k for k in EVENT_KINDS if wanted is None or k in wanted), scope=scope, asof=asof_iso,
        asof_ms=asof_ms, tf=tf, span_h=span_h)


@router.get("/timeline", response_model=TimelineResponse)
async def timeline(start: str | None = Query(None, max_length=10), end: str | None = Query(None, max_length=10),
                   long: str | None = Query(None, pattern=SYMBOL_PATTERN),
                   short: str | None = Query(None, pattern=SYMBOL_PATTERN),
                   narr: str | None = Query(None, max_length=2000),
                   kinds: str | None = Query(None, max_length=200),
                   v: int | None = Query(None, ge=1, le=2),
                   scope: Literal["all", "legs", "long", "short"] = Query("all"),
                   asof: str | None = Query(None, max_length=40),
                   tf: Literal["1h", "4h", "1d"] = Query("1d"),
                   span_h: int | None = Query(None, ge=6, le=168)) -> Response:
    """Dated events of the coins on one time axis (unlocks, listings, delistings, governance votes, market-wide
    notices) with per-kind coverage and the three counts. Default: the v1 shape with the Phase 08 conditions figures
    as context. `v=2`: `TimelineResponseV2`, columnar stubs over the whole range from the in-memory snapshot."""
    if v != 2:
        return await anyio.to_thread.run_sync(_timeline_v1, start, end, long, short, narr, kinds)
    snap, status = await _snapshot()
    now = _now()
    p = _view(snap, now, start, end, long, short, narr, kinds, scope, asof, tf, span_h)
    body = await _off_loop(timeline_wire.timeline_payload, snap, status, p, now, server_timing.recorder())
    return Response(body, media_type=_JSON)


@router.get("/timeline/events", response_model=TimelineEventsResponse)
async def timeline_events(ids: str = Query(..., min_length=1, max_length=MAX_EVENT_IDS * 128),
                          asof: str | None = Query(None, max_length=40)) -> Response:
    """Full event detail per id (at most 200, deduplicated in first-seen order) from the snapshot's detail store;
    an id without a version known at `asof` is listed in `missing_ids`, never an error."""
    wanted = [x for x in ids.split(",") if x]
    if not wanted or len(wanted) > MAX_EVENT_IDS:
        raise HTTPException(status_code=422, detail=f"ids holds 1 to {MAX_EVENT_IDS} event ids")
    asof_iso, asof_ms = _asof(asof)
    snap, status = await _snapshot()
    body = timeline_wire.events_payload(snap, status, wanted, asof_iso, asof_ms, _now(), server_timing.phase)
    return Response(body, media_type=_JSON)


def _facets(raw: str | None) -> dict[str, frozenset[str]]:
    out: dict[str, set[str]] = {}
    for part in _list(raw):
        name, sep, value = part.partition(":")
        if not sep or name not in timeline_select.FACETS or not value:
            raise HTTPException(status_code=422, detail=f"facets takes name:value pairs of "
                                                        f"{', '.join(timeline_select.FACETS)}")
        out.setdefault(name, set()).add(value)
    return {k: frozenset(v) for k, v in out.items()}


@router.get("/timeline/ledger", response_model=LedgerPage)
async def timeline_ledger(start: str | None = Query(None, max_length=10), end: str | None = Query(None, max_length=10),
                          long: str | None = Query(None, pattern=SYMBOL_PATTERN),
                          short: str | None = Query(None, pattern=SYMBOL_PATTERN),
                          narr: str | None = Query(None, max_length=2000),
                          kinds: str | None = Query(None, max_length=200),
                          scope: Literal["all", "legs", "long", "short"] = Query("all"),
                          asof: str | None = Query(None, max_length=40),
                          sort: Literal["date", "coin", "kind"] = Query("date"),
                          dir: Literal["asc", "desc"] = Query("asc"),
                          page: int = Query(1, ge=1),
                          facets: str | None = Query(None, max_length=2000)) -> Response:
    """One page (100) of event ids in server order from the same selection as `/timeline?v=2`, with facet counts
    over the window; filters by `facets` (`name:value`, comma separated)."""
    wanted_facets = _facets(facets)
    snap, status = await _snapshot()
    now = _now()
    p = _view(snap, now, start, end, long, short, narr, kinds, scope, asof, "1d", None)
    body = await _off_loop(lambda: timeline_wire.ledger_payload(
        snap, status, p, sort=sort, direction=dir, number=page, facets=wanted_facets, now=now,
        phase=server_timing.recorder()))
    return Response(body, media_type=_JSON)


@router.get("/evidence", response_model=EvidenceResponse)
def evidence(long: str = Query(..., pattern=SYMBOL_PATTERN),
             short: str = Query(..., pattern=SYMBOL_PATTERN)) -> EvidenceResponse:
    """Per leg: next unlocks, tagged headlines, other supply evidence, narrative and dated events, each with its
    source and date or a stated reason when empty."""
    now = _now()
    pu = universe_data.load(now.date())
    long_id, short_id = _legs(pu, long, short)
    if long_id is None:
        return evidence_analytics.list_missing(long, short, now=now)
    return evidence_analytics.leg_evidence(long_id, short_id, now=now, universe=pu)
