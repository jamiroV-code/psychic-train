"""`/collection` response (Phase 02 Step G1; contracts REF 10): what the collector has stored, its gaps, conversion
coverage, the venue budget use and whether the collector is alive. Built from the store, the ledger snapshot and the
heartbeat only; no provider call. Every figure that can be missing is `Sourced`.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from api.models.pair_trading.common import SourceStatus, Sourced
from api.models.pair_trading.screen import FamilySourceState, ScreenEventFamily
from api.models.pair_trading.supply import CurationState, ScheduleCoverage


class IntervalCoverage(BaseModel):
    interval: Literal["1m", "15m", "1h", "1d"]
    covered: int                               # coins (or the reference series) with at least one stored bar
    total: int                                 # coins with a verified market on this source
    first_bar: Sourced[str]                    # ts_open, ISO-8601 Z
    last_bar: Sourced[str]
    gap_count: Sourced[int]                    # holes inside the stored span, summed over the covered series


class SourceCollection(BaseModel):
    source_id: str
    label: str
    state: Literal["ok", "stale", "unavailable", "not-approved", "not-collected-yet"]
    last_success_at: str | None
    unavailable_since: str | None
    intervals: list[IntervalCoverage]


class ConversionCoverage(BaseModel):
    quote: Literal["USDT", "USDC"]
    reference_id: str
    source_id: str | None                      # None when no verified conversion market exists for the quote
    market: str | None
    intervals: list[IntervalCoverage]


class HostUse(BaseModel):
    host: str
    unit: Literal["weight", "requests"]
    share: int
    window_seconds: int
    used: int
    halted_until: str | None
    last_status: int | None
    month_share: int | None
    month_used: int | None


class CollectorStatus(BaseModel):
    state: Literal["running", "not-running", "not-started"]
    placement: Literal["process", "in-api"] | None
    last_tick: str | None
    last_sweep: dict[str, str]
    last_error: str | None
    last_notice: str | None                         # a condition such as a missing Demo key, never a data-path error


class CollectionResponse(BaseModel):
    generated_at: str
    sources: list[SourceStatus]
    bar_sources: list[SourceCollection]
    conversion: list[ConversionCoverage]
    budget: list[HostUse]
    collector: CollectorStatus


# --- PT-UI-2c1 (D-P2c-2 to D-P2c-4): `/coverage`, the Coverage tab -------------------------------------------------

CoverageInterval = Literal["1m", "15m", "1h", "1d"]


class CoinIntervalBars(BaseModel):
    """One interval of a coin's primary series, from its series summary (no bar file read). Missing is `null`,
    never 0: an interval with no stored bar reads `not-collected-yet`."""
    interval: CoverageInterval
    source_id: str                             # the series' source (AC-20: the row names it)
    state: Literal["ok", "not-collected-yet"]
    first_bar: str | None                      # ts_open, ISO-8601 Z
    last_bar: str | None
    stored: int | None                         # bars in the series summary
    expected: int | None                       # bars from max(first_bar, now - retention) to last_bar, inclusive
    retention_days: int | None                 # `bar_store.RETENTION`; None for 1d (kept without limit)
    gap_count: int | None                      # holes inside the stored span (`bar_store.series_stats`' rule)


class CoinSupply(BaseModel):
    """The coin's schedule coverage and curation exactly as `/supply/coverage` serves them."""
    source_id: str                             # the curated schedule source (AC-20: the block names it)
    coverage: ScheduleCoverage
    curation: CurationState


class CoverageCoin(BaseModel):
    coin_id: str | None
    symbol: str
    # `ok`: at least one interval stored; otherwise why the coin has no bars (no primary series, or none stored)
    state: Literal["ok", "no-market-data-source", "identity-unverified", "not-collected-yet"]
    source_id: str | None                      # the primary series (`bar_store.primary_series`), None without one
    market: str | None
    intervals: list[CoinIntervalBars]          # 1m, 15m, 1h, 1d; empty without a primary series
    supply: CoinSupply | None                  # None: the coin is not in the newest supply manifest
    governance: Literal["mapped", "not-mapped", "map-unreadable"]


class CoverageFamily(BaseModel):
    """Stored headlines of one family over the retention window, each item once (columnar sources, as 2b1)."""
    family: ScreenEventFamily
    sources: list[str]
    states: list[FamilySourceState]
    counted: bool
    count: int | None                          # None when `counted` is false, never 0


class CoverageResponse(BaseModel):
    generated_at: str
    sources: list[SourceStatus]
    coins: list[CoverageCoin]                  # universe order
    headline_families: list[CoverageFamily]
    window_from: str                           # headline retention cutoff, ISO-8601 Z
    window_to: str
