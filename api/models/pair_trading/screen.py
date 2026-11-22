"""`/screen` response (Phase 03 Step C1; contracts REF 8.4, 10). Values are fractions (0.1 = +10%); the model
carries no price and no dollar amount. Rows are in universe order; no position, order or label field (C-7).
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from api.models.pair_trading.common import Coverage, SourceStatus, Sourced, ValueState


class AnchorOut(BaseModel):
    instant: str                 # resolved anchor, ISO-8601 Z
    kind: Literal["day", "week", "month", "bars", "custom"]
    requested: str               # the anchor as asked (default `month`)
    rounded: bool                # a custom time was rounded up to the bar grid
    tf: str


class OwnStart(BaseModel):
    date: str                    # the market's listing date (REF 8.4 late start)
    first_bar: str               # open of the coin's own first bar, where its line starts at 0


class ScreenLine(BaseModel):
    coin_id: str | None
    symbol: str
    values: list[float | None]   # one per `times[]`; null = no bar (a break), never filled
    state: ValueState
    reason: str = ""
    quote: str | None = None
    source_id: str | None = None
    market: str | None = None
    fx_source_id: str | None = None
    own_start: OwnStart | None = None
    first_bar: str | None = None
    unavailable_since: str | None = None
    observed_at: str | None = None
    is_btc_reference: bool = False


class ScreenListRow(BaseModel):
    coin_id: str | None
    symbol: str
    change: Sourced[float]       # latest value of the line, dated by `prov.observed_at`
    at: str | None               # time of that value


class OwnStartRow(ScreenListRow):
    own_start_date: str
    note: Literal["started-after-anchor"] = "started-after-anchor"


class ScreenResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    generated_at: str
    sources: list[SourceStatus]
    anchor_resolved: AnchorOut
    tf: str
    mode: Literal["usd", "btc"]
    times: list[str]             # times[0] = anchor instant (value 0); times[i] = close of grid bar i
    lines: list[ScreenLine]
    list_: list[ScreenListRow] = Field(alias="list")
    own_start_list: list[OwnStartRow]
    coverage: Coverage
    unavailable_by_state: dict[str, int]
    universe_as_of: str | None
    btc_series: str = "btc-reference"
