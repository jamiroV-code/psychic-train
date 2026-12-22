"""`/screen` response (Phase 03 Step C1; contracts REF 8.4, 10). Values are fractions (0.1 = +10%); the model
carries no price and no dollar amount. Rows are in universe order; no position, order or label field (C-7).
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from api.models.pair_trading.common import Coverage, Distribution, SourceStatus, Sourced, ValueState
from api.models.pair_trading.timeline import UnlocksReason
from api.models.screener import ChartHealth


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
    distribution: dict[str, Distribution]                # PT-UI-2b1 D-P2b-3: key `change` (ok, no BTC, no own-start)
    refreshing: bool = False     # these are the last figures; newer ones are being computed (ask again shortly)


# --- co-movement with BTC (Phase 03 Step CM6; REF 17.4; CR-CM-1) ---------------------------------------------------

class CorrValue(BaseModel):
    r: float
    low: float | None            # 95% range (Fisher z); None with three returns or fewer
    high: float | None


class WindowSpan(BaseModel):
    start: str                   # open of the lead-in bar
    end: str                     # close of the newest completed btc-reference bar
    bars_expected: int
    bars_used: int
    first_bar: str | None        # the coin's first stored bar at this bar size


class CoMoveReference(BaseModel):
    span: Sourced[WindowSpan]    # the btc-reference window
    btc_vol_per_day: dict[str, Sourced[float]]      # "7d" and "90d", BTC's own volatility per day (context)


class CoMoveRow(BaseModel):
    coin_id: str | None
    symbol: str
    state: ValueState            # state of `corr_btc`, so rows without a value list their reason
    reason: str = ""
    corr_btc: Sourced[CorrValue]
    corr_btc_7d: Sourced[CorrValue]
    corr_btc_90d: Sourced[CorrValue]
    corr_btc_change_vs_90d: Sourced[float]
    beta_btc: Sourced[float]
    residual_vol_per_day: Sourced[float]
    ratio_vol_per_day: Sourced[float]
    corr_btc_history: list[float | None]            # one per `history_times`; null = window fails coverage
    corr_with_leg: Sourced[CorrValue] | None
    span: WindowSpan
    quote: str | None
    source_id: str | None
    market: str | None
    fx_source_id: str | None
    is_btc_reference: bool       # true only for the row whose series is the btc-reference series


class CoMoveResponse(BaseModel):
    generated_at: str
    sources: list[SourceStatus]
    tf: str
    window: str
    coverage_rule: str
    reference: CoMoveReference
    with_leg: str | None
    rows: list[CoMoveRow]
    coverage: Coverage
    history_times: list[str]
    universe_as_of: str | None
    distribution: dict[str, Distribution]                # PT-UI-2b1 D-P2b-3: one key per numeric column
    refreshing: bool = False     # these are the last figures; newer ones are being computed (ask again shortly)


class CoMoveGridCell(BaseModel):
    tf: str
    window: str
    corr: Sourced[CorrValue]
    span: WindowSpan | None


class CoMoveGridResponse(BaseModel):
    generated_at: str
    sources: list[SourceStatus]
    symbol: str
    coin_id: str | None
    cells: list[CoMoveGridCell]  # 1h / 4h / 1d x 7d / 30d / 90d
    history_tf: str
    history_times: list[str]
    corr_btc_history: list[float | None]
    corr_btc_change_vs_90d: Sourced[float]
    residual_vol_per_day: Sourced[float]
    ratio_vol_per_day: Sourced[float]
    btc_vol_per_day: dict[str, Sourced[float]]
    quote: str | None
    source_id: str | None
    market: str | None
    fx_source_id: str | None
    is_btc_reference: bool


# --- Screen events group (PT-UI-2b1 D-P2b-5, D-P2b-6; UI spec 7.1 group 4) -----------------------------------------

ScreenEventFamily = Literal["exchange", "official", "news", "protocol", "service-status"]
FamilySourceState = Literal["ok", "stale", "source-unavailable", "source-not-approved", "not-collected-yet"]


class HeadlineFamily(BaseModel):
    """One headline family's sources, columnar (AC-20: the block lists its source ids, as an evidence block does)."""
    family: ScreenEventFamily
    sources: list[str]                          # the family's headline-lane source ids, lane order
    states: list[FamilySourceState]             # each of those sources' state, same order
    counted: bool                               # at least one source `ok` or `stale`; false: `null` in every row


class NextUnlock(BaseModel):
    id: str                                     # `/timeline/events` id
    start: str                                  # = that event's `record.start`
    end: str | None                             # = that event's `record.end`
    prec: Literal["day", "month", "quarter"]
    size: Sourced[float]                        # = that event's `record.size` at the same `asof` (% of circulating)


class ScreenEventsRow(BaseModel):
    coin_id: str
    symbol: str
    headlines: dict[str, int | None] | None     # family -> stored rows in the window; null: not counted or not retained
    next_unlock: NextUnlock | None
    unlock_note: UnlocksReason | None           # why `next_unlock` is null


class ScreenEventsResponse(BaseModel):
    """`GET /screen/events?start&end&asof`: from the Timetable read model's pinned snapshot, no bar or file read."""
    snapshot_gen: int
    index_as_of: str
    asof: str | None
    start: str
    end: str
    counted_from: str | None                    # set when the window starts before the retention cutoff
    headlines_reason: Literal["headlines_not_retained"] | None
    families: list[HeadlineFamily]
    rows: list[ScreenEventsRow]                 # universe order, coins with a coin id
    generated_at: str
    sources: list[SourceStatus]
    chart_health: ChartHealth


# --- Pairs tab scan and Co-movement matrix (PT-UI-3; UI spec 7.2, 7.3; Bundle B D-B-6) -----------------------------

PairScanSort = Literal["pair", "corr_20d", "corr_60d", "corr_90d", "corr_change_20d_vs_90d", "spread_vol_per_day",
                       "spread_standardized", "share_below", "hedge_ratio", "ratio_change_since_anchor", "coverage"]


class ScanCorr(BaseModel):
    """Pearson r of the legs' paired bar returns over one window (Phase 04 `corr_legs` logic): `r` with its 95 % range,
    or null with the closed code; `bars_used` of `bars_expected` returns."""
    r: float | None
    low: float | None
    high: float | None
    bars_used: int
    bars_expected: int
    code: str | None


class ScanValue(BaseModel):
    """One scan figure, or null with the closed code that says why (never 0 for a missing value)."""
    value: float | None
    code: str | None


class ScanShare(BaseModel):
    """`share_below` (daily, UI spec 7.2): the share of the pair's own daily z values with closes in the trailing 365
    days that are below the latest daily z (ties half), over `days_with_z` of `days` daily bars; `z_latest` and the
    five-point `dist` of those z values for the range track. Null with `distribution_short_history` under 180."""
    value: float | None
    code: str | None
    z_latest: float | None
    days_with_z: int
    days: int
    dist: Distribution


class PairScanRow(BaseModel):
    long: str
    short: str
    sources: list[str]                          # the source ids of both legs' series (AC-20: the row names them)
    corr_20d: ScanCorr
    corr_60d: ScanCorr
    corr_90d: ScanCorr
    corr_change_20d_vs_90d: ScanValue
    spread_vol_per_day: ScanValue
    spread_standardized: ScanValue
    share_below: ScanShare
    hedge_ratio: ScanValue
    ratio_change_since_anchor: ScanValue
    coverage: ScanCorr                          # the 90-day window's returns used of expected (Phase 04 rule)
    ratio_spark: list[float | None]             # ratio since the anchor, anchor = 1, at most 60 points; null = gap


class PairScanResponse(BaseModel):
    """`GET /screen/pairs`: every unordered pair of the set once (long first as the set lists them), server-paged."""
    generated_at: str
    sources: list[SourceStatus]
    tf: Literal["1d", "4h"]
    z_l: int
    hedge: Literal["unit", "ols"]
    z_fit: Literal["same", "prior"]
    asof: str | None
    newest_close: str                           # the last bar close read at `tf` (live: newest; under asof: ≤ asof)
    newest_daily_close: str
    anchor_resolved: AnchorOut
    symbols: list[str]                          # the set as served (legs first when given), at most 30
    unknown: list[str]                          # set symbols not in the coin list (dropped, named)
    sort: PairScanSort
    dir: Literal["asc", "desc"]
    page: int
    pages: int
    total: int                                  # pairs in the scan
    rows: list[PairScanRow]                     # this page, in the order asked; nulls last
    codes: dict[str, str]                       # closed code -> phrase for every code in the payload


MatrixOrderName = Literal["aoe", "cluster", "symbol"]


class CoMoveMatrixResponse(BaseModel):
    """`GET /screen/co-movement/matrix` (UI spec 7.3): coin × coin r over one `cm` window, columnar. `r` holds Δr =
    r(now) − r(90 days earlier) when `diff`; `low`/`high` are the 95 % range of r (null in difference mode)."""
    generated_at: str
    sources: list[SourceStatus]
    tf: str
    window: str
    diff: bool
    order_name: MatrixOrderName
    asof: str | None
    end: str                                    # close of the newest bar of the window
    end_earlier: str | None                     # the earlier window's end in difference mode
    coverage_rule: str
    symbols: list[str]                          # the set in the order asked
    unknown: list[str]
    order: list[int]                            # indexes into `symbols`, the display order
    r: list[list[float | None]]
    low: list[list[float | None]]
    high: list[list[float | None]]
    bars_used: list[list[int]]
    bars_expected: int
    states: list[list[str | None]]              # closed code of a missing cell, else null
    codes: dict[str, str]
