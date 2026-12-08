"""`/conditions`, `/conditions/market`, `/conditions/aggregate-prices` (Phase 08 Steps B2, CG3; contracts REF 10, 16).
Store reads only; no provider call inside a request.

`/conditions?tf=` returns the dated market-condition numbers at one interval (default `1h`); 422 for a bad `tf`.
`/conditions/market` returns CoinGecko rows 6 and 7 (dated, labelled CoinGecko); `/conditions/aggregate-prices`
returns row 5's aggregate daily price for coins without a verified market only. No prefix here: the section router
holds `/api/pair-trading`.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query

from api.analytics.pair_trading import coingecko_market
from api.analytics.pair_trading import conditions as conditions_analytics
from api.models.pair_trading.conditions import AggregatePricesResponse, ConditionsMarketResponse, ConditionsResponse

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


@router.get("/conditions/market", response_model=ConditionsMarketResponse)
def conditions_market() -> ConditionsMarketResponse:
    """CoinGecko global figures (row 6) and category figures (row 7), dated."""
    return coingecko_market.market(_now())


@router.get("/conditions/aggregate-prices", response_model=AggregatePricesResponse)
def conditions_aggregate_prices() -> AggregatePricesResponse:
    """CoinGecko aggregate daily price (row 5) for coins without a verified market only."""
    return coingecko_market.aggregate_prices(_now())
