"""`/conditions` (Phase 08 Step B2; contracts REF 10). Store reads only; no provider call inside a request.

`/conditions?tf=` returns the dated market-condition numbers at one interval (default `1h`); 422 for a bad `tf`.
No prefix here: the section router holds `/api/pair-trading`.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query

from api.analytics.pair_trading import conditions as conditions_analytics
from api.models.pair_trading.conditions import ConditionsResponse

router = APIRouter()


def _now() -> datetime:
    return datetime.now(timezone.utc)


@router.get("/conditions", response_model=ConditionsResponse)
def conditions(tf: str | None = Query(None, max_length=4)) -> ConditionsResponse:
    """Dated market-condition numbers at one interval, each with its window, counts and source."""
    try:
        return conditions_analytics.build_conditions(tf or None, _now())
    except conditions_analytics.ConditionsInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
