"""`/section`, `/universe`, `/identity` (contracts REF 10, Phase 01). Store reads only; no provider call.

No prefix here: the section router in `__init__.py` holds `/api/pair-trading`.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query

from api.analytics.pair_trading import universe as universe_analytics
from api.models.pair_trading.universe import IdentityResponse, SectionResponse, UniverseResponse

router = APIRouter()

SYMBOL_PATTERN = r"^[A-Z0-9_\-]{1,24}$"


def _now() -> datetime:
    return datetime.now(timezone.utc)


@router.get("/section", response_model=SectionResponse)
def section() -> SectionResponse:
    now = _now()
    return universe_analytics.build_section(now.date(), now)


@router.get("/universe", response_model=UniverseResponse)
def universe() -> UniverseResponse:
    now = _now()
    return universe_analytics.build_universe(now.date(), now)


@router.get("/identity", response_model=IdentityResponse)
def identity(symbol: str = Query(..., pattern=SYMBOL_PATTERN)) -> IdentityResponse:
    now = _now()
    out = universe_analytics.build_identity(symbol, now.date(), now)
    if out is None:
        raise HTTPException(status_code=404, detail=f"{symbol} is not in the Pair Trading list")
    return out
