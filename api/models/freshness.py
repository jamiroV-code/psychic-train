"""Pydantic contracts for unified freshness summary, retry control, and system status."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

FreshnessHealthStatus = Literal["pass", "warn", "fail"]
DatasetStatus = Literal["current", "warning", "unavailable", "bootstrapping"]
GlobalBanner = Literal[
    "ok",
    "refreshing",
    "bootstrapping",
    "supervisor_stopped",
    "upstream_degraded",
]


class SupervisorSummary(BaseModel):
    running: bool
    state: str
    disabled_reason: str | None = None
    last_heartbeat_utc: str | None = None
    heartbeat_age_seconds: float | None = None
    heartbeat_threshold_seconds: float = 90.0
    last_refresh_utc: str | None = None
    next_refresh_utc: str | None = None
    collector_running: bool = False
    collector_last_heartbeat_utc: str | None = None
    route_feeder_last_heartbeat_utc: str | None = None


class DomainFreshnessSummary(BaseModel):
    status: DatasetStatus
    last_refresh_utc: str | None = None
    next_refresh_utc: str | None = None
    budget_unlock_utc: str | None = None
    retry_allowed: bool = True
    retry_cooldown_seconds: int = 0
    retry_blocked_reason: str | None = None
    action_required: str | None = None
    alerts: list[str] = Field(default_factory=list)
    datasets: list[str] = Field(default_factory=list)


class FreshnessSummaryResponse(BaseModel):
    status: FreshnessHealthStatus
    server_time: str
    supervisor_alive: bool
    supervisor_heartbeat_at: str | None = None
    freshness_revision: int
    in_flight: bool
    in_flight_datasets: list[str] = Field(default_factory=list)
    bootstrapping: bool
    supervisor: SupervisorSummary
    global_banner: GlobalBanner
    degraded_count: int = 0
    unavailable_count: int = 0
    domains: dict[str, DomainFreshnessSummary] = Field(default_factory=dict)


class FreshnessRetryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    domain: str | None = None
    dataset_id: str | None = None


class FreshnessRetryResponse(BaseModel):
    accepted: bool = True
    freshness_revision: int
    in_flight: bool
    enqueued: list[str] = Field(default_factory=list)


class SystemHeartbeatEntry(BaseModel):
    worker_name: str
    pid: int
    started_at_utc: str
    last_tick_utc: str
    bootstrapping: bool
    active_jobs: list[str] = Field(default_factory=list)
    revision: int
    last_digest_date_brussels: str | None = None


class SystemDatasetStatus(BaseModel):
    dataset_id: str
    domain: str
    provider: str
    data_day: str | None = None
    status: DatasetStatus
    reason: str | None = None
    recovery_mode: str
    calendar_profile: str
    breaker_state: str
    upstream_dataset_id: str | None = None
    last_success_utc: str | None = None
    last_attempt_utc: str | None = None
    last_bar_utc: str | None = None
    next_refresh_utc: str | None = None
    next_attempt_utc: str | None = None
    budget_unlock_utc: str | None = None
    action_required: str | None = None
    consecutive_failures: int = 0
    auto_healed_count_24h: int = 0
    internal_gaps: list[str] = Field(default_factory=list)
    permanent_gaps: list[str] = Field(default_factory=list)
    schema_version: str | None = None


class CircuitBreakerStatus(BaseModel):
    provider: str
    state: Literal["closed", "open", "half_open"]
    consecutive_failures: int = 0
    failure_threshold: int = 3
    cooldown_seconds: float = 900.0
    opened_at_utc: str | None = None
    cooldown_until_utc: str | None = None
    last_error_code: str | None = None
    probe_in_flight: bool = False
    updated_at_utc: str | None = None


class RollingBudgetStatus(BaseModel):
    budget_key: str
    window_seconds: int
    max_units: int
    used_units: int
    remaining_units: int
    window_started_utc: str
    unlock_at_utc: str
    last_attempt_utc: str
    locked: bool


class QuarantineLogEntry(BaseModel):
    id: int
    dataset_id: str
    provider: str
    reason: str
    quarantine_path: str
    payload_sha256: str
    created_at_utc: str


class RetentionStats(BaseModel):
    quarantine_count: int = 0
    quarantine_bytes: int = 0
    log_files: int = 0
    log_bytes: int = 0


class SystemStatusResponse(BaseModel):
    server_time: str
    freshness_revision: int
    bootstrapping: bool
    supervisor: SupervisorSummary
    heartbeats: list[SystemHeartbeatEntry] = Field(default_factory=list)
    datasets: list[SystemDatasetStatus] = Field(default_factory=list)
    circuit_breakers: list[CircuitBreakerStatus] = Field(default_factory=list)
    rolling_budgets: list[RollingBudgetStatus] = Field(default_factory=list)
    quarantine_log: list[QuarantineLogEntry] = Field(default_factory=list)
    auto_healed_count_24h: int = 0
    retention: RetentionStats = Field(default_factory=RetentionStats)
