"""`/supply/unlocks`, `/supply/unlocks/revisions`, `/supply/coverage` (Phase 06 Stage 2a, S2-F2; contracts REF 10
row 06, 12) and `/supply/evidence` (Stage 2b, S2-F1). Archive and store reads only; no provider call inside a request.

`coin` is a symbol of the Pair Trading list (the Screen's pattern): 422 when malformed, 404 when not in the list or
without a CoinGecko id; while the list itself is missing, 200 with the named state (R-6). No prefix here: the section
router holds `/api/pair-trading`.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query

from api.analytics.pair_trading import supply as supply_analytics
from api.data.pair_trading import universe as universe_data
from api.models.pair_trading.supply import (SupplyCoverageResponse, SupplyEvidenceResponse, SupplyRevisionsResponse,
                                            SupplyUnlocksResponse)
from api.routers.pair_trading.screen import SYMBOL_PATTERN

router = APIRouter()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _coin(symbol: str, now: datetime) -> str | None:
    """The coin's CoinGecko id; None while the coin list itself is missing (the response names it, R-6)."""
    pu = universe_data.load(now.date())
    if not pu.coins:
        return None
    row = next((c for c in pu.coins if c.symbol == symbol), None)
    if row is None or not row.coin_id:
        raise HTTPException(status_code=404, detail=f"{symbol} is not in the Pair Trading list")
    return row.coin_id


@router.get("/supply/unlocks", response_model=SupplyUnlocksResponse)
def supply_unlocks(coin: str = Query(..., pattern=SYMBOL_PATTERN)) -> SupplyUnlocksResponse:
    """Dated unlock events, yearly emission rows and stated rates of one coin, each size with its source and date."""
    now = _now()
    return supply_analytics.unlocks(_coin(coin, now), coin, now)


@router.get("/supply/unlocks/revisions", response_model=SupplyRevisionsResponse)
def supply_revisions(coin: str = Query(..., pattern=SYMBOL_PATTERN)) -> SupplyRevisionsResponse:
    """Changes between archived schedule snapshots, with the days the archive does not cover."""
    now = _now()
    return supply_analytics.revisions(_coin(coin, now), coin, now)


@router.get("/supply/coverage", response_model=SupplyCoverageResponse)
def supply_coverage() -> SupplyCoverageResponse:
    """Schedule coverage and the curation reason per coin of the newest archived list."""
    now = _now()
    symbols = {c.coin_id: c.symbol for c in universe_data.load(now.date()).coins if c.coin_id}
    return supply_analytics.coverage(now, symbols)


@router.get("/supply/evidence", response_model=SupplyEvidenceResponse)
def supply_evidence(coin: str = Query(..., pattern=SYMBOL_PATTERN)) -> SupplyEvidenceResponse:
    """Phase 06 Stage 2b: dated borrow sample (Bybit), treasury holdings (via CoinGecko), families not built."""
    now = _now()
    return supply_analytics.evidence(_coin(coin, now), coin, now)
