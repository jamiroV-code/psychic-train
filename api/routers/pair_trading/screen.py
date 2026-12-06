"""`/screen`, `/screen/co-movement`, `/screen/co-movement/grid` (Phase 03 Steps C2, CM6; contracts REF 8.4, 10, 17.4).
Store reads only; no provider call.

Every parameter is optional (defaults: anchor `month`, tf `1h`, mode `usd`, no narrative filter) and re-validated
here: 422 with a plain message for a bad value, then an anchor older than the interval's retention, then a span
above `MAX_POINTS`, then no completed bar since the anchor. No prefix here: the section router holds
`/api/pair-trading`.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query

from api.analytics.pair_trading import co_movement as co_movement_analytics
from api.analytics.pair_trading import screen as screen_analytics
from api.analytics.pair_trading.anchors import AnchorError
from api.models.pair_trading.screen import CoMoveGridResponse, CoMoveResponse, ScreenResponse

router = APIRouter()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _narr(raw: str | None) -> list[str]:
    return list(dict.fromkeys(x for x in (raw or "").split(",") if x))


@router.get("/screen", response_model=ScreenResponse)
def screen(anchor: str | None = Query(None, max_length=40), tf: str | None = Query(None, max_length=4),
           mode: str | None = Query(None, max_length=4), narr: str | None = Query(None, max_length=2000)
           ) -> ScreenResponse:
    try:
        return screen_analytics.build_screen(anchor or None, tf or None, mode or None, _narr(narr), _now())
    except AnchorError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


SYMBOL_PATTERN = r"^[A-Z0-9_\-]{1,24}$"


@router.get("/screen/co-movement", response_model=CoMoveResponse)
def co_movement(tf: str | None = Query(None, max_length=4), window: str | None = Query(None, max_length=4),
                narr: str | None = Query(None, max_length=2000),
                with_: str | None = Query(None, alias="with", pattern=SYMBOL_PATTERN)) -> CoMoveResponse:
    """Co-movement with BTC per coin (REF 17.4): 422 for a bad value (and `1d` over `7d`), 404 for an unknown leg."""
    try:
        return co_movement_analytics.build_co_movement(tf or None, window or None, _narr(narr), with_, _now())
    except AnchorError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except co_movement_analytics.LegNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/screen/co-movement/grid", response_model=CoMoveGridResponse)
def co_movement_grid(symbol: str = Query(..., pattern=SYMBOL_PATTERN)) -> CoMoveGridResponse:
    """One coin's 3 x 3 grid and rolling 30-day line for the coin drawer (REF 17.4)."""
    try:
        return co_movement_analytics.build_co_movement_grid(symbol, _now())
    except co_movement_analytics.LegNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
