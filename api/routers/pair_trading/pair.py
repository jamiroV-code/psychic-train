"""`/pair`, `/pair/activity`, `/pair/context` (Phase 04 Step D2; contracts REF 7, 10 row 04, 17.4). Store reads only;
no provider call inside a request.

`long` and `short` are required symbols (the Screen's pattern) and must differ; 404 for a symbol outside the list.
422 with a plain message for a malformed or equal leg, a split `wl` outside (0, 1) or not finite, an amount `n` not
positive or not finite, the anchor refusals (retention, span above the point limit, no completed bar yet) and a
context bar size or window outside REF 17.2 (`1d` over `7d` included). No prefix here: the section router holds
`/api/pair-trading`.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query

from api.analytics.pair_trading import activity as activity_analytics
from api.analytics.pair_trading import pair as pair_analytics
from api.analytics.pair_trading import pair_context as context_analytics
from api.analytics.pair_trading.anchors import AnchorError
from api.models.pair_trading.pair import PairActivityResponse, PairContextResponse, PairResponse
from api.routers.pair_trading.screen import SYMBOL_PATTERN

router = APIRouter()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _run(fn):
    try:
        return fn()
    except AnchorError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except pair_analytics.LegNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/pair", response_model=PairResponse)
def pair(long: str = Query(..., pattern=SYMBOL_PATTERN), short: str = Query(..., pattern=SYMBOL_PATTERN),
         anchor: str | None = Query(None, max_length=40), tf: str | None = Query(None, max_length=4),
         wl: float = Query(0.5), n: float = Query(1000.0)) -> PairResponse:
    """Ratio with gaps, three figures since the anchor and each leg's own change (REF 8.5)."""
    return _run(lambda: pair_analytics.build_pair(long, short, anchor or None, tf or None, wl, n, _now()))


@router.get("/pair/activity", response_model=PairActivityResponse)
def pair_activity(long: str = Query(..., pattern=SYMBOL_PATTERN),
                  short: str = Query(..., pattern=SYMBOL_PATTERN)) -> PairActivityResponse:
    """Per leg one row per venue market and per CoinGecko ticker or derivative; nothing added across rows."""
    return _run(lambda: activity_analytics.build_activity(long, short, _now()))


@router.get("/pair/context", response_model=PairContextResponse)
def pair_context(long: str = Query(..., pattern=SYMBOL_PATTERN), short: str = Query(..., pattern=SYMBOL_PATTERN),
                 tf: str | None = Query(None, max_length=4), window: str | None = Query(None, max_length=4),
                 wl: float = Query(0.5)) -> PairContextResponse:
    """Each leg's co-movement numbers, the legs' correlation, spread volatility and BTC exposure at the split."""
    return _run(lambda: context_analytics.build_context(long, short, tf or None, window or None, wl, _now()))
