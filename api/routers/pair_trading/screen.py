"""`/screen` (Phase 03 Step C2; contracts REF 8.4, 10). Store reads only; no provider call.

Every parameter is optional (defaults: anchor `month`, tf `1h`, mode `usd`, no narrative filter) and re-validated
here: 422 with a plain message for a bad value, then an anchor older than the interval's retention, then a span
above `MAX_POINTS`, then no completed bar since the anchor. No prefix here: the section router holds
`/api/pair-trading`.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query

from api.analytics.pair_trading import screen as screen_analytics
from api.analytics.pair_trading.anchors import AnchorError
from api.models.pair_trading.screen import ScreenResponse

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
