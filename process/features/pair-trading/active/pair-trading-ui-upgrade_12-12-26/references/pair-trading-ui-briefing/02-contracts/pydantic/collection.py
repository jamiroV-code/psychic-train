"""`/collection` response (Phase 02 Step G1; contracts REF 10): what the collector has stored, its gaps, conversion
coverage, the venue budget use and whether the collector is alive. Built from the store, the ledger snapshot and the
heartbeat only; no provider call. Every figure that can be missing is `Sourced`.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from api.models.pair_trading.common import SourceStatus, Sourced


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
