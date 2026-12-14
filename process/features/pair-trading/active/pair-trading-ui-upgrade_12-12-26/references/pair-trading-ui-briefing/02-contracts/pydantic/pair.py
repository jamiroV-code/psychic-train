"""Pair view responses (Phase 04 Step D1; contracts REF 4, 10 row 04, 16.1 rows 2-3, 17.4).

`/pair`: the ratio of two legs' prices with gaps at their real width, three separately named figures since the
anchor and each leg's own change, all from US-dollar prices. `/pair/activity`: per leg one row per venue market and
one per CoinGecko ticker or derivative, never added together. `/pair/context`: each leg's co-movement numbers (the
Screen's own rows) and the pair's spread volatility and BTC exposure at the split. Data, not verdicts (REF 13).
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from api.models.pair_trading.common import SourceStatus, Sourced, ValueState
from api.models.pair_trading.screen import AnchorOut, CorrValue, WindowSpan


class GapSpan(BaseModel):
    start: str                   # open of the first grid bar without a joined US-dollar close on both legs
    end: str                     # close of the last such bar (half-open, as the store's gaps)


class RatioSeries(BaseModel):
    times: list[str]
    values: list[float | None]   # null inside a gap; never filled
    gaps: list[GapSpan]


class InsetSeries(RatioSeries):
    tf: Literal["15m"]


class PairLeg(BaseModel):
    symbol: str
    coin_id: str | None
    state: ValueState            # the leg's series state
    reason: str = ""
    source_id: str | None
    source_label: str | None
    market: str | None
    quote: str | None
    fx_source_id: str | None
    fx_observed_at: str | None
    first_bar: str | None
    observed_at: str | None      # close of the leg's newest bar read
    unavailable_since: str | None = None
    baseline_state: Literal["ok", "own_start", "anchor-not-covered", "conversion-unavailable", "none"]
    p0_usd: float | None         # open in US dollars of the anchor bar (baseline ok only)
    last_usd: float | None       # close in US dollars of the last bar where both legs are priced
    last_at: str | None          # close time of that bar
    changes: list[float | None]  # one per `ratio.times`: close_usd / p0_usd - 1; null where not priced


class PairLegs(BaseModel):
    long: PairLeg
    short: PairLeg


class PairResponse(BaseModel):
    generated_at: str
    sources: list[SourceStatus]
    anchor_resolved: AnchorOut
    tf: str
    wl: float
    n: float
    ratio: RatioSeries
    inset: InsetSeries
    legs: PairLegs
    ratio_change: Sourced[float]
    fixed_amount_result_usd: Sourced[float]
    fixed_amount_result_fraction: Sourced[float]
    fixed_amount_label_key: Literal["before-costs"]
    long_change: Sourced[float]
    short_change: Sourced[float]


RowKind = Literal["venue-bars", "coingecko-ticker", "coingecko-derivative"]


class ActivityRow(BaseModel):
    row_kind: RowKind
    venue: str                   # named in every row
    market: str | None
    label: str                   # "Binance spot", "Binance via CoinGecko", "Binance USD-M perp via CoinGecko"
    source_id: str
    quote: str | None
    last_close_usd: Sourced[float]
    volume: Sourced[float]                       # 24 h, US dollars
    buyer_initiated_volume: Sourced[float]       # 24 h, coins
    seller_initiated_volume: Sourced[float]      # 24 h, coins (derived: base volume minus buyer-initiated)
    open_interest: Sourced[float]
    funding_rate: Sourced[float]
    perp_spot_gap: Sourced[float]
    spread: Sourced[float]
    depth_up_usd: Sourced[float]
    depth_down_usd: Sourced[float]


class ActivityLeg(BaseModel):
    symbol: str
    coin_id: str | None
    state: ValueState
    reason: str = ""
    rows: list[ActivityRow]
    other_coingecko_tickers: list[ActivityRow]


class PairActivityLegs(BaseModel):
    long: ActivityLeg
    short: ActivityLeg


class PairActivityResponse(BaseModel):
    generated_at: str
    sources: list[SourceStatus]
    legs: PairActivityLegs


class ContextLeg(BaseModel):
    symbol: str
    coin_id: str | None
    state: ValueState
    reason: str = ""
    corr_btc: Sourced[CorrValue]
    corr_btc_7d: Sourced[CorrValue]
    corr_btc_90d: Sourced[CorrValue]
    beta_btc: Sourced[float]
    residual_vol_per_day: Sourced[float]
    span: WindowSpan
    quote: str | None
    source_id: str | None
    market: str | None
    fx_source_id: str | None


class PairContextLegs(BaseModel):
    long: ContextLeg
    short: ContextLeg


class PairContextResponse(BaseModel):
    generated_at: str
    sources: list[SourceStatus]
    tf: str
    window: str
    coverage_rule: str
    reference: Sourced[WindowSpan]
    legs: PairContextLegs
    corr_legs: Sourced[CorrValue]
    corr_legs_span: WindowSpan
    pair_spread_vol_per_day: Sourced[float]
    spread_span: WindowSpan
    btc_exposure_at_split: Sourced[float]
    wl: float
    beta_long: float | None
    beta_short: float | None
