"""Strict response models for `/api/war-room` (Step F, F-3 PR 2)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from api.models.screener import ChartHealth

FlowSeriesName = Literal["etf_flows", "treasury_bills"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PriceSourceInfo(_Strict):
    available: bool
    exchange: str | None = None
    source_id: str | None = None
    instrument: str | None = None
    dataset_id: str | None = None
    source_kind: Literal["lake", "cache", "page_analytics"] | None = None
    ohlc_group_1d: str | None = None
    ohlc_group_1w: str | None = None
    display_from_date: str | None = None
    first_date: str | None = None
    last_date: str | None = None
    is_fallback: bool = False
    note: str | None = None
    unavailable_reason: str | None = None
    chart_health: ChartHealth


class CycleDefinition(_Strict):
    id: str
    label: str
    anchor_date: str
    start_date: str
    start_value_usd: float | None = None
    end_date: str | None = None
    end_value_usd: float | None = None
    dates_verified: bool
    open_ended: bool = False
    note: str | None = None


class CyclesMeta(_Strict):
    heading: str
    cycles: list[CycleDefinition]


class ContextSeriesOption(_Strict):
    id: str
    label: str
    data_source: Literal["catalog", "war_room_flows", "unavailable"]
    series_id: str | None = None
    companion_series_id: str | None = None
    companion_transform: str | None = None
    flow_series: FlowSeriesName | None = None
    window_reported_days: int | None = None
    dataset_id: str
    unit: str
    available: bool
    mutable_warning: bool = False
    badge: str | None = None
    note: str | None = None
    unavailable_reason: str | None = None
    link_path: str | None = None
    provisional_days_count: int | None = None
    latest_issuers_reported_count: int | None = None
    latest_is_provisional: bool | None = None
    chart_health: ChartHealth


class ReadOnlyMarker(_Strict):
    id: str
    timestamp: str
    label: str = Field(json_schema_extra={"source_text": True})


class WarRoomConfigResponse(_Strict):
    generated_at: str
    question: str
    price_source: PriceSourceInfo
    cycles_meta: CyclesMeta
    context_series: list[ContextSeriesOption]
    user_markers: list[ReadOnlyMarker]
    problems: dict[str, str] = {}
    chart_health: ChartHealth


class CyclePoint(_Strict):
    date: str
    day_offset: int
    close: float | None
    multiple: float | None


class CycleCurve(_Strict):
    id: str
    label: str
    anchor_date: str
    start_date: str
    start_value_usd: float | None = None
    end_date: str | None = None
    end_value_usd: float | None = None
    dates_verified: bool
    open_ended: bool = False
    available: bool
    unavailable_reason: str | None = None
    start_close: float | None = None
    observed_days: int = 0
    gap_count: int = 0
    points: list[CyclePoint] = []


class WarRoomCyclesResponse(_Strict):
    generated_at: str
    heading: str
    price_source: PriceSourceInfo
    cycles: list[CycleCurve]
    chart_health: ChartHealth


class FlowSumPoint(_Strict):
    date: str
    timestamp_ms: int
    daily_value: float | None
    sum_value: float | None
    reported_days: int
    gap: bool
    issuers_reported_count: int | None = None
    is_provisional: bool | None = None
    window_has_provisional: bool | None = None
    quality_flag: str | None = None


class WarRoomFlowsResponse(_Strict):
    generated_at: str
    series: FlowSeriesName
    series_id: str
    dataset_id: str
    label: str
    unit: str
    window_reported_days: int
    available: bool
    unavailable_reason: str | None = None
    badge: str | None = None
    note: str | None = None
    provisional_days_count: int = 0
    has_backfill: bool = False
    points: list[FlowSumPoint] = []
    chart_health: ChartHealth
