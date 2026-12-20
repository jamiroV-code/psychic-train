"""`/timeline`, `/timeline/events`, `/timeline/ledger`, `/timeline/context` and `/evidence` (Phase 07; Timetable v2
Slices 1a and 2; contracts
REF 10 row 07, 11.4; CR-P07-1; slice spec 4.10). No provider call in a request.

`long`/`short` are symbols of the Pair Trading list (422 malformed, 404 not in an existing list; while the list itself
is missing 200 with the named state, R-6), given together and different (422 otherwise); optional on `/timeline` (no
pinned rows), required on `/evidence`. `start`/`end` are ISO dates given together (default: the stated default
range), `end` after `start`, at most `timeline.MAX_DAYS` days.
`kinds` is a comma list of `EventRecord` kinds (422 on an unknown kind); `narr` a comma list of narrative ids (422
on an unknown id). No prefix here: the section router holds it.

`/timeline` serves only `TimelineResponseV2` (Timetable v2 Slice 1b, D1b-5; a `v` parameter is ignored like any
unknown one). It, `/timeline/events` and `/timeline/ledger` read the in-memory snapshot of `timeline_index` and do
no I/O; the timeline and ledger payloads, which exceed the 10 ms CPU cap on the 20,000-event fixture, are built on a
worker thread (slice spec 4.10), `/timeline/events` on the loop. `compose()` stays for `/evidence` and the E2E seed.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Literal

import anyio
import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from api.analytics.pair_trading import evidence as evidence_analytics
from api.analytics.pair_trading import timeline as timeline_analytics
from api.analytics.pair_trading import timeline_context, timeline_index, timeline_select, timeline_wire
from api.analytics.pair_trading import timeline_export
from api.analytics.pair_trading import timeline_study as timeline_study_analytics
from api.analytics.pair_trading.anchors import AnchorError
from api.data.pair_trading import universe as universe_data
from api.middleware import server_timing
from api.models.pair_trading.timeline import (EVENT_KINDS, AlignBy, ContextSeriesResponse, EventStudyResponse,
                                              EvidenceResponse, LedgerPage, LedgerSort, Orient, StudyPreset,
                                              StudySubject, TimelineEventsResponse, TimelineResponseV2)
from api.routers.pair_trading.screen import SYMBOL_PATTERN

router = APIRouter()
MAX_EVENT_IDS = 200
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
          span_h, news: str = "legs", span_mw: bool = False) -> timeline_wire.ViewParams:
    long_id, short_id = _legs(snap.universe, long, short)
    s, e, default = _range(start, end, now)
    wanted = _kinds(kinds)
    if scope != "all" and long is None:
        raise HTTPException(status_code=422, detail=f"scope {scope} needs long and short")
    asof_iso, asof_ms = _asof(asof)
    return timeline_wire.ViewParams(
        start=s, end=e, default=default, long=long_id, short=short_id, narr=tuple(_list(narr)),
        kinds=tuple(k for k in EVENT_KINDS if wanted is None or k in wanted), scope=scope, asof=asof_iso,
        asof_ms=asof_ms, tf=tf, span_h=span_h, news=news, span_market=span_mw)


@router.get("/timeline", response_model=TimelineResponseV2)
async def timeline(start: str | None = Query(None, max_length=10), end: str | None = Query(None, max_length=10),
                   long: str | None = Query(None, pattern=SYMBOL_PATTERN),
                   short: str | None = Query(None, pattern=SYMBOL_PATTERN),
                   narr: str | None = Query(None, max_length=2000),
                   kinds: str | None = Query(None, max_length=200),
                   scope: Literal["all", "legs", "long", "short"] = Query("all"),
                   asof: str | None = Query(None, max_length=40),
                   tf: Literal["1h", "4h", "1d"] = Query("1d"),
                   span_h: int | None = Query(None, ge=6, le=168),
                   news: Literal["legs", "all"] = Query("legs"),
                   span_mw: bool = Query(False)) -> Response:
    """Dated events of the coins on one time axis (unlocks, listings, delistings, governance votes, market-wide
    notices) with per-kind coverage and the three counts: `TimelineResponseV2`, columnar stubs over the whole range
    from the in-memory snapshot."""
    snap, status = await _snapshot()
    now = _now()
    p = _view(snap, now, start, end, long, short, narr, kinds, scope, asof, tf, span_h, news, span_mw)
    body = await _off_loop(timeline_wire.timeline_payload, snap, status, p, now, server_timing.recorder())
    return Response(body, media_type=_JSON)


@router.get("/timeline/events", response_model=TimelineEventsResponse)
async def timeline_events(ids: str = Query(..., min_length=1, max_length=MAX_EVENT_IDS * 128),
                          asof: str | None = Query(None, max_length=40),
                          long: str | None = Query(None, pattern=SYMBOL_PATTERN),
                          short: str | None = Query(None, pattern=SYMBOL_PATTERN),
                          align_by: AlignBy = Query("effective_at"),
                          orient: Orient = Query("long_minus_short")) -> Response:
    """Full event detail per id (at most 200, deduplicated in first-seen order) from the snapshot's detail store;
    an id without a version known at `asof` is listed in `missing_ids`, never an error. With `long` and `short`
    each item carries its `footprint` (Slice 6, frozen 5.3) for `align_by` and `orient`."""
    wanted = [x for x in ids.split(",") if x]
    if not wanted or len(wanted) > MAX_EVENT_IDS:
        raise HTTPException(status_code=422, detail=f"ids holds 1 to {MAX_EVENT_IDS} event ids")
    asof_iso, asof_ms = _asof(asof)
    snap, status = await _snapshot()
    long_id, short_id = _legs(snap.universe, long, short)
    legs = (long_id, short_id) if long_id and short_id else None
    now = _now()
    if legs is None:
        body = timeline_wire.events_payload(snap, status, wanted, asof_iso, asof_ms, now, server_timing.phase)
    else:                                       # footprints read bars: off the loop
        phase = server_timing.recorder()
        body = await anyio.to_thread.run_sync(lambda: timeline_wire.events_payload(
            snap, status, wanted, asof_iso, asof_ms, now, phase, legs=legs, align_by=align_by, orient=orient))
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
                          sort: LedgerSort = Query("date"),
                          dir: Literal["asc", "desc"] = Query("asc"),
                          page: int = Query(1, ge=1),
                          facets: str | None = Query(None, max_length=2000),
                          news: Literal["legs", "all"] = Query("legs"),
                          align_by: AlignBy = Query("effective_at"),
                          orient: Orient = Query("long_minus_short"),
                          span_h: int | None = Query(None, ge=6, le=168),
                          span_mw: bool = Query(False)) -> Response:
    """One page (100) of event ids in server order from the same selection as `/timeline?v=2`, with facet counts
    over the window; filters by `facets` (`name:value`, comma separated). A footprint column (`pair.<field>` or
    `coin.<field>`, Slice 6) sorts server-side with `align_by` and `orient`; missing values last with their code."""
    wanted_facets = _facets(facets)
    snap, status = await _snapshot()
    now = _now()
    p = _view(snap, now, start, end, long, short, narr, kinds, scope, asof, "1d", span_h, news, span_mw)
    body = await _off_loop(lambda: timeline_wire.ledger_payload(
        snap, status, p, sort=sort, direction=dir, number=page, facets=wanted_facets, now=now,
        phase=server_timing.recorder(), align_by=align_by, orient=orient))
    return Response(body, media_type=_JSON)


@router.get("/timeline/study", response_model=EventStudyResponse)
async def timeline_study(start: str | None = Query(None, max_length=10), end: str | None = Query(None, max_length=10),
                         long: str | None = Query(None, pattern=SYMBOL_PATTERN),
                         short: str | None = Query(None, pattern=SYMBOL_PATTERN),
                         narr: str | None = Query(None, max_length=2000),
                         kinds: str | None = Query(None, max_length=200),
                         scope: Literal["all", "legs", "long", "short"] = Query("all"),
                         asof: str | None = Query(None, max_length=40),
                         facets: str | None = Query(None, max_length=2000),
                         news: Literal["legs", "all"] = Query("legs"),
                         subject: StudySubject = Query("pair"),
                         preset: StudyPreset = Query("7d_14d"),
                         align_by: AlignBy = Query("effective_at"),
                         orient: Orient = Query("long_minus_short"),
                         include_day: bool = Query(False),
                         known_after: bool = Query(False)) -> Response:
    """The event-aligned view (Slice 6, frozen 5.4): the ledger's cohort (same filters and facets), each event's
    path rebased to 0 at its t0 on the preset's grid, exclusions by code, and per-offset n, missing, median and
    quartiles. Above 1,000 events the newest 1,000 are studied and `cohort.selected` counts the whole selection."""
    wanted_facets = _facets(facets)
    snap, status = await _snapshot()
    now = _now()
    p = _view(snap, now, start, end, long, short, narr, kinds, scope, asof, "1h", None, news)
    phase = server_timing.recorder()
    try:
        body = await anyio.to_thread.run_sync(lambda: timeline_wire.study_payload(
            snap, status, p, facets=wanted_facets, subject=subject, preset=preset, align_by=align_by, orient=orient,
            include_day=include_day, known_after=known_after, now=now, phase=phase))
    except timeline_study_analytics.CohortTooLarge as exc:
        raise HTTPException(status_code=422, detail={"code": "cohort_too_large", "message": str(exc)}) from exc
    return Response(body, media_type=_JSON)


@router.get("/timeline/export", response_class=Response)
async def timeline_export_route(format: Literal["json", "csv", "parquet"] = Query("csv"),
                                start: str | None = Query(None, max_length=10),
                                end: str | None = Query(None, max_length=10),
                                long: str | None = Query(None, pattern=SYMBOL_PATTERN),
                                short: str | None = Query(None, pattern=SYMBOL_PATTERN),
                                narr: str | None = Query(None, max_length=2000),
                                kinds: str | None = Query(None, max_length=200),
                                scope: Literal["all", "legs", "long", "short"] = Query("all"),
                                asof: str | None = Query(None, max_length=40),
                                facets: str | None = Query(None, max_length=2000),
                                news: Literal["legs", "all"] = Query("legs"),
                                tf: Literal["1h", "4h", "1d"] = Query("1d"),
                                anchor: str | None = Query(None, max_length=40),
                                align_by: AlignBy = Query("effective_at"),
                                orient: Orient = Query("long_minus_short"),
                                hedge: Literal["unit", "ols"] = Query("unit"),
                                z_fit: Literal["same", "prior"] = Query("same"),
                                preset: StudyPreset = Query("7d_14d")) -> Response:
    """Research export (Slice 6, frozen 5.6): a zip of `bars`, `context`, `events`, `footprints` in the chosen
    format plus `manifest.json`, for the same filters as the view. Built in memory, never stored; above 50 MB a 422
    (`export_too_large`). Under `asof` nothing first seen or closed after it is written."""
    wanted_facets = _facets(facets)
    snap, status = await _snapshot()
    now = _now()
    p = _view(snap, now, start, end, long, short, narr, kinds, scope, asof, tf, None, news)
    legs = (p.long, p.short) if p.long and p.short else None
    symbols = (long, short) if legs else None
    query = {"format": format, "start": p.start, "end": p.end, "long": long, "short": short, "narr": list(p.narr),
             "kinds": list(p.kinds), "scope": scope, "asof": p.asof, "facets": facets, "news": news, "tf": tf,
             "anchor": anchor, "align_by": align_by, "orient": orient, "hedge": hedge, "z_fit": z_fit,
             "preset": preset}

    def build() -> tuple[bytes, str]:
        sc = timeline_wire.scope_of(snap, p)
        pos = timeline_select.select(snap, timeline_wire.query(snap, p, sc))
        kept = timeline_select.facet_filter(snap, pos, wanted_facets) if wanted_facets else pos
        tables = timeline_export.build(
            snap, kept, legs=legs, symbols=symbols, tf_=tf, start=pd.Timestamp(p.start, tz="UTC"),
            end=pd.Timestamp(p.end, tz="UTC") + pd.Timedelta(days=1),
            asof=None if p.asof is None else pd.Timestamp(p.asof), align_by=align_by, orient=orient, hedge=hedge,
            z_fit=z_fit, anchor=anchor, now=now, universe=snap.universe)
        return timeline_export.package_and_hash(tables, fmt=format, query=query,
                                                generated_at=now.strftime("%Y-%m-%dT%H:%M:%SZ"))
    try:
        body, sha = await anyio.to_thread.run_sync(build)
    except timeline_export.ExportTooLarge as exc:
        raise HTTPException(status_code=422, detail={"code": "export_too_large", "message": str(exc)}) from exc
    except (AnchorError, timeline_context.ContextInputError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    name = f"pair-trading-timeline-{p.start}-{p.end}-{format}.zip"
    return Response(body, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{name}"', "X-Content-SHA256": sha})


@router.get("/timeline/context", response_model=ContextSeriesResponse)
async def timeline_context_tile(channels: str = Query(..., min_length=1, max_length=400),
                                tf: Literal["1h", "4h", "1d"] = Query(...),
                                tile: str = Query(..., min_length=6, max_length=8),
                                anchor: str | None = Query(None, max_length=40),
                                long: str | None = Query(None, pattern=SYMBOL_PATTERN),
                                short: str | None = Query(None, pattern=SYMBOL_PATTERN),
                                z_l: int = Query(timeline_context.Z_DEFAULT_DAYS),
                                c_l: int = Query(timeline_context.L1B_DEFAULT_DAYS),
                                hedge: Literal["unit", "ols"] = Query("unit"),
                                z_fit: Literal["same", "prior"] = Query("same"),
                                asof: str | None = Query(None, max_length=40)) -> Response:
    """One calendar tile of L1 and L1b context channels (Timetable v2 Slice 2, frozen 7.2): `channels` a comma list
    of `ContextKey`s, `tile` an ISO week (1h), month (4h) or quarter (1d); `z_l` the spread window (20, 60, 90 days)
    and `c_l` the corr and vol-ratio window (20 or 60 days). Bars are read from the store on a worker
    thread and finished tiles are cached (D2-15). A reserved key (`perp-funding`, `perp-open-interest`), a tile of
    another tier, a future anchor or a custom anchor after `asof` is a 422."""
    if z_l not in timeline_context.Z_WINDOW_DAYS:        # an int Literal never matches a query string, so checked here
        raise HTTPException(status_code=422, detail=f"z_l is one of {', '.join(map(str, timeline_context.Z_WINDOW_DAYS))} days")
    if c_l not in timeline_context.L1B_WINDOW_DAYS:
        raise HTTPException(status_code=422, detail=f"c_l is one of {', '.join(map(str, timeline_context.L1B_WINDOW_DAYS))} days")
    snap, _ = await _snapshot()                          # the universe the stubs use, in memory: no file read on the loop
    now = _now()
    pu = snap.universe
    long_id, short_id = _legs(pu, long, short)
    legs = None if long is None or short is None or long_id is None or short_id is None else (
        timeline_context.Leg(long, long_id), timeline_context.Leg(short, short_id))
    asof_iso, _ = _asof(asof)
    q = timeline_context.TileQuery(channels=tuple(_list(channels)), tf=tf, tile=tile, anchor=anchor, legs=legs,
                                   z_l=z_l, c_l=c_l, hedge=hedge, z_fit=z_fit,
                                   asof=None if asof_iso is None else pd.Timestamp(asof_iso))
    phase = server_timing.recorder()

    def build() -> bytes:                       # the fixed `Server-Timing` names (CR-1a-7): compute is `slice`
        with phase("slice"):
            resp = timeline_context.build_context_tile(q, now, universe=pu)
        with phase("ser"):
            return resp.model_dump_json().encode()
    try:
        body = await anyio.to_thread.run_sync(build)
    except (AnchorError, timeline_context.ContextInputError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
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
