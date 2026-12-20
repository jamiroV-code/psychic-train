"""`/conditions`, `/conditions/market`, `/conditions/aggregate-prices` responses (Phase 08; contracts REF 4, 10, 16).

Every number is a `Sourced[float]` with its window and counts, or a named missing state (never 0). No field names a
state of the market, judges a value or proposes a timeframe: apart from ids, times, units and value states there is
no string field (no label, description, category or wording field). CoinGecko figures (rows 5-7) are dated and
carry their CoinGecko source; the aggregate price exists only for coins without a verified market.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from api.models.pair_trading.common import BarInterval, Distribution, SourceStatus, Sourced
from api.models.screener import ChartHealth

_SOURCE_TEXT = {"source_text": True}


class ConditionsWindow(BaseModel):
    interval: BarInterval
    bars: int
    start: str                                 # open of the first bar of the window
    end: str                                   # close of the newest bar of the window


class CoinCounts(BaseModel):
    used: int
    left_out: int
    left_out_states: dict[str, int]            # value state -> coins left out for it
    total: int


class BtcAverage(BaseModel):
    interval: BarInterval
    length: int
    bars_used: int
    close: Sourced[float]
    average: Sourced[float]
    distance_pct: Sourced[float]
    bar_time: str | None                       # close of the newest bar used
    window: ConditionsWindow


class ShareAboveAverage(BaseModel):
    share: Sourced[float]                      # percent of computable coins
    above: int
    computable: int
    left_out: int
    length: int
    coins: CoinCounts
    window: ConditionsWindow


class CrossCoinNumber(BaseModel):
    value: Sourced[float]
    coins: CoinCounts
    window: ConditionsWindow
    pair_count: int | None = None


class WithMedianNumber(BaseModel):
    btc: Sourced[float]
    universe_median: Sourced[float]
    coins: CoinCounts
    window: ConditionsWindow
    without_trade_count: int | None = None


class ConditionsParameters(BaseModel):
    length: int
    window: int
    lookback: int
    min_bars: int
    btc_intervals: list[BarInterval]


class ConditionsCrossSection(BaseModel):
    """Per-coin inputs of the served cross-coin numbers (PT-UI-2b1 D-P2b-4), columnar, in universe order: every
    universe coin with a coin id. `null` where that coin's measure is not `ok` (its state is counted in `coins`)."""
    window: ConditionsWindow                   # the return and volatility window (`return_dispersion.window`)
    coin_ids: list[str]
    return_pct: list[float | None]             # window return, percent: the inputs of `return_dispersion`
    relative_volume: list[float | None]        # the inputs of `relative_volume.universe_median`
    volatility: list[float | None]             # percent per bar: the inputs of `volatility.universe_median`
    distribution: dict[str, Distribution]      # keys return_pct, relative_volume, volatility


class ConditionsResponse(BaseModel):
    tf: BarInterval
    btc_vs_average: list[BtcAverage]
    share_above_average: ShareAboveAverage
    return_dispersion: CrossCoinNumber
    co_movement: CrossCoinNumber
    relative_volume: WithMedianNumber
    relative_trade_count: WithMedianNumber
    volatility: WithMedianNumber
    parameters: ConditionsParameters
    universe_as_of: str | None
    generated_at: str
    sources: list[SourceStatus]
    chart_health: ChartHealth | None = None
    cross_section: ConditionsCrossSection | None = None   # PT-UI-2b1 D-P2b-3/4
    refreshing: bool = False     # these are the last figures; newer ones are being computed (ask again shortly)


# --- CoinGecko rows 6 and 7 (`/conditions/market`) and row 5 (`/conditions/aggregate-prices`) -------------------

class MarketShare(BaseModel):
    coin_id: str                               # CoinGecko's own key in `market_cap_percentage`
    share_pct: Sourced[float]


class GlobalFigures(BaseModel):
    total_market_cap_usd: Sourced[float]
    total_volume_usd: Sourced[float]
    market_cap_change_24h_pct: Sourced[float]
    active_cryptocurrencies: Sourced[float]
    markets: Sourced[float]
    market_cap_shares: list[MarketShare]


class CategoryFigures(BaseModel):
    category_id: str
    name: str | None = Field(json_schema_extra=_SOURCE_TEXT)   # CoinGecko's own category name, verbatim
    market_cap_usd: Sourced[float]
    market_cap_change_24h_pct: Sourced[float]
    volume_24h_usd: Sourced[float]


class ConditionsMarketResponse(BaseModel):
    global_figures: GlobalFigures
    categories: list[CategoryFigures]
    categories_state: Sourced[float]           # count of categories stored, or the store's missing state
    generated_at: str
    sources: list[SourceStatus]
    chart_health: ChartHealth | None = None


class AggregatePrice(BaseModel):
    coin_id: str
    symbol: str
    price_usd: Sourced[float]                  # CoinGecko aggregate daily price, current value (stale past 24 h)
    history_days: int                          # dated daily records kept ("via CoinGecko"), never current values
    history_first: str | None
    history_last: str | None


class AggregatePricesResponse(BaseModel):
    series_kind: str                           # "coingecko-aggregate-daily"
    coins: list[AggregatePrice]                # coins whose state is no-market-data-source only
    generated_at: str
    sources: list[SourceStatus]
    chart_health: ChartHealth | None = None
