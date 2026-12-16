"""`/collection` (Phase 02 Step G1; contracts REF 10) and `/coverage` (PT-UI-2c1, D-P2c-2). Store, summary, ledger,
heartbeat and Timetable snapshot reads only; no provider call.

No prefix here: the section router in `__init__.py` holds `/api/pair-trading`.
"""
from __future__ import annotations

import anyio.from_thread
from fastapi import APIRouter

from api.analytics.pair_trading import collection as collection_analytics
from api.analytics.pair_trading import coverage as coverage_analytics
from api.analytics.pair_trading import timeline_index
from api.models.pair_trading.collection import CollectionResponse, CoverageResponse

router = APIRouter()


@router.get("/collection", response_model=CollectionResponse)
def collection() -> CollectionResponse:
    return collection_analytics.build_collection()


@router.get("/coverage", response_model=CoverageResponse)
def coverage() -> CoverageResponse:
    """Per coin: bar coverage per interval against retention (series summaries only), supply curation and the
    governance space; per headline family: stored items over the retention window (the pinned Timetable snapshot, at
    the timetable's clock as `/screen/events` reads it). A sync route (it reads summary files); before the first
    snapshot it waits for the one shared build."""
    # the timetable router imports the Screen router, so its clock is imported here, as `/screen/events` does
    from api.routers.pair_trading.timeline import _now as _timeline_now
    m = timeline_index.manager()
    snap = m.current if m.current is not None else anyio.from_thread.run(m.ready)
    status = m.status
    m.poke()
    return coverage_analytics.build_coverage(snap, status, _timeline_now())
