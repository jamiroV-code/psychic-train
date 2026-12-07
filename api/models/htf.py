"""Private cycle-evidence interchange; no owner direction rules or readings."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, NotRequired, TypedDict

AvailabilityBasis = Literal['first_seen', 'modeled_lag']
ComponentStatus = Literal['ok', 'unavailable', 'invalid', 'insufficient', 'stale', 'not_applicable']


@dataclass
class HtfSeries:
    """ISO-day observations of one compatible provider computation version.

    Absent days and explicit nulls are not zero. ``issues`` retains invalid or
    partial-row reasons. First-seen UTC instants change only when values change.
    Metadata describes the metric/method; transport details belong to audit.
    """

    provider: str
    version: str
    unit: str
    values: dict[str, float | None] = field(default_factory=dict)
    first_seen: dict[str, str] = field(default_factory=dict)
    issues: dict[str, str] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class HtfDataset:
    """Keys: price, the ten Bitview metric IDs, ofr, etf_flow_btc.

    ``finalized_through`` is the last crypto day whose advancing Bitview block
    boundaries and computed/tip depth were verified. Audit is not semantic ID.
    """

    series: dict[str, HtfSeries] = field(default_factory=dict)
    finalized_through: str | None = None
    halvings: dict[str, str] = field(default_factory=dict)
    audit: dict[str, Any] = field(default_factory=dict)


class HtfComponent(TypedDict):
    id: str
    label: str
    weight: float
    value: float | None
    raw_value: float | None
    unit: str
    status: ComponentStatus
    reason: str | None
    data_day: str | None
    measurement_dates: dict[str, str]
    lag_days: int | None
    description: str
    contribution: float | None
    availability_basis: AvailabilityBasis


class HtfEvidence(TypedDict):
    source_id: str
    algorithm: str
    method_hash: str
    semantic_digest: str
    data_day: str | None
    evaluated_at: str
    availability_basis: AvailabilityBasis
    profile: str
    status: Literal['ok', 'stale', 'unavailable']
    reason: str | None
    score: float | None
    expected_weight: float
    available_weight: float
    components: list[HtfComponent]
    fresh_until: str | None
    provenance: list[dict[str, Any]]
    chart_health: NotRequired[dict[str, Any] | None]
