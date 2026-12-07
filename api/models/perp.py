"""Strict RFC-002/S2 response contracts for Perp history and markers."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictStr, model_validator

from api.models.screener import ChartHealth

PerpStatus = Literal["ok", "stale", "unavailable"]
PointReason = Literal[
    "not-started", "awaiting-collection", "no-data", "partial", "input-gap",
    "stale", "conflicting-source-rows",
]
PointOrigin = Literal["backfill", "forward", "derived", "cache"]
MarkerRule = Literal["percentile_low", "percentile_high"]


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PerpPoint(_StrictModel):
    date: str
    value: float | None
    missing: bool
    reason: PointReason | None
    gap_before: bool
    as_of_utc: str | None
    origin: PointOrigin | None
    source: str | None
    derived: bool

    @model_validator(mode="after")
    def _validate_value_semantics(self) -> PerpPoint:
        if self.value is None:
            if self.reason is None or self.origin is not None:
                raise ValueError("missing points require a reason and null origin")
            expected_missing = self.reason not in {"not-started", "awaiting-collection"}
            if self.missing != expected_missing:
                raise ValueError("missing must match the point reason")
        elif self.reason is not None or self.origin is None or self.missing:
            raise ValueError("valued points require an origin, no reason, and missing=false")
        return self


class PerpSeries(_StrictModel):
    id: str
    venue: str
    label: str
    unit: str
    derived: bool
    display_only: bool
    status: PerpStatus
    reason: str | None
    source: str | None
    as_of_utc: str | None
    last_closed_date: str | None
    staleness_limit_days: int
    backfill_from: str | None
    forward_from: str | None
    points: list[PerpPoint]
    chart_health: ChartHealth | None = None


class PerpSeriesResponse(_StrictModel):
    server_time: str
    symbol: str
    display_only: bool
    closed_through: str
    history_from: str | None
    grid_dates: list[str]
    series: list[PerpSeries]
    chart_health: ChartHealth | None = None

class PerpMarkersResponse(_StrictModel):
    series_id: str
    venue: str
    rule: MarkerRule
    window_days: int
    min_present: int
    threshold: float
    dates: list[str]
    insufficient_before: str | None = None


class PerpModelInput(_StrictModel):
    series_id: str
    venue: str
    value: float | None
    as_of_utc: str | None
    date: str | None


class PerpSuggestion(_StrictModel):
    reading: str | None
    data_day: str | None
    reason: Literal["missing-input", "stale-input", "insufficient-history", "output-outside-range"] | None


class PerpLastConfirmed(_StrictModel):
    reading: str
    data_day: str
    confirmed_at_utc: str
    model_version: str
    older_version: bool


class PerpQuietRejection(_StrictModel):
    reading: str
    data_day: str
    rejected_at_utc: str


class PerpModel(_StrictModel):
    id: str
    name: str
    version: str
    module: str
    signal_range: list[str]
    inputs: list[PerpModelInput]
    suggestion: PerpSuggestion
    state: Literal["error", "insufficient", "confirmed", "rejected-quiet", "pending"]
    quiet_rejection: PerpQuietRejection | None
    approved: bool
    approved_version: str | None
    approved_older_version: bool
    last_confirmed: PerpLastConfirmed | None


class PerpModelsResponse(_StrictModel):
    history_status: Literal["ok", "empty", "unreadable"]
    torn_tail: int = Field(ge=0)
    models: list[PerpModel]


class PerpHistoryEntry(_StrictModel):
    ts_utc: str
    event: Literal["confirm", "reject", "approve", "withdraw"]
    model_id: str
    model_name: str
    model_version: str
    reading: str | None
    data_day: str | None


class PerpHandoverEntry(_StrictModel):
    reading: str
    data_day: str
    confirmed_at_utc: str
    model_id: str
    model_name: str
    model_version: str


class PerpHandoverResponse(_StrictModel):
    status: Literal["confirmed", "no confirmed perp reading", "history unreadable"]
    entries: list[PerpHandoverEntry]


class PerpVersionRequest(_StrictModel):
    model_version: StrictStr = Field(min_length=1)


class PerpDecisionRequest(PerpVersionRequest):
    reading: StrictStr = Field(min_length=1)
    data_day: StrictStr


class PerpMutationResponse(_StrictModel):
    status: Literal["ok"] = "ok"
    appended: bool
