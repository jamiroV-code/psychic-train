// Mirrors api/models/freshness.py (GET /api/freshness/summary, POST /api/freshness/retry, GET /api/system/status).

export type FreshnessHealthStatus = "pass" | "warn" | "fail";
export type DatasetStatus =
  | "current"
  | "warning"
  | "unavailable"
  | "bootstrapping"
  | "turned_off_manual"
  | "turned_off_cascade";
export type GlobalBanner =
  | "ok"
  | "refreshing"
  | "bootstrapping"
  | "supervisor_stopped"
  | "upstream_degraded";

export interface SupervisorSummary {
  running: boolean;
  state: string;
  disabled_reason: string | null;
  last_heartbeat_utc: string | null;
  heartbeat_age_seconds: number | null;
  heartbeat_threshold_seconds: number;
  last_refresh_utc: string | null;
  next_refresh_utc: string | null;
  collector_running: boolean;
  collector_last_heartbeat_utc: string | null;
  route_feeder_last_heartbeat_utc: string | null;
}

export interface DomainFreshnessSummary {
  status: DatasetStatus;
  last_refresh_utc: string | null;
  next_refresh_utc: string | null;
  budget_unlock_utc: string | null;
  retry_allowed: boolean;
  retry_cooldown_seconds: number;
  retry_blocked_reason: string | null;
  action_required: string | null;
  alerts: string[];
  datasets: string[];
  display_name?: string | null;
  report_group?: string | null;
  serves_sections?: string[];
  turned_off_count?: number;
  turned_off_reason?: string | null;
}

export interface FreshnessSummaryResponse {
  status: FreshnessHealthStatus;
  server_time: string;
  supervisor_alive: boolean;
  supervisor_heartbeat_at: string | null;
  freshness_revision: number;
  in_flight: boolean;
  in_flight_datasets: string[];
  bootstrapping: boolean;
  supervisor: SupervisorSummary;
  global_banner: GlobalBanner;
  degraded_count: number;
  unavailable_count: number;
  turned_off_count?: number;
  domains: Record<string, DomainFreshnessSummary>;
}

export interface FreshnessRetryRequest {
  domain?: string | null;
  dataset_id?: string | null;
}

export interface FreshnessRetryResponse {
  accepted: boolean;
  freshness_revision: number;
  in_flight: boolean;
  enqueued: string[];
}

export interface SystemHeartbeatEntry {
  worker_name: string;
  pid: number;
  started_at_utc: string;
  last_tick_utc: string;
  bootstrapping: boolean;
  active_jobs: string[];
  revision: number;
  last_digest_date_brussels: string | null;
}

export interface SystemDatasetStatus {
  dataset_id: string;
  domain: string;
  provider: string;
  display_name?: string;
  report_group?: string;
  serves_sections?: string[];
  turned_off_state?: string;
  turned_off_root_id?: string | null;
  turned_off_root_name?: string | null;
  data_day: string | null;
  status: DatasetStatus;
  reason: string | null;
  recovery_mode: string;
  calendar_profile: string;
  breaker_state: string;
  upstream_dataset_id: string | null;
  last_success_utc: string | null;
  last_attempt_utc: string | null;
  last_bar_utc: string | null;
  next_refresh_utc: string | null;
  next_attempt_utc: string | null;
  budget_unlock_utc: string | null;
  action_required: string | null;
  consecutive_failures: number;
  auto_healed_count_24h: number;
  internal_gaps: string[];
  permanent_gaps: string[];
  schema_version: string | null;
}

export interface SystemWorkerStatus {
  worker_id: string;
  display_name: string;
  report_group: string;
  serves_sections: string[];
  depends_on: string[];
  state: "active" | "turned_off_manual" | "turned_off_cascade" | string;
  enabled: boolean;
  reason: string | null;
  root_system_id: string | null;
  root_display_name: string | null;
  root_reason: string | null;
  heartbeat_worker_name: string | null;
  last_tick_utc: string | null;
  running: boolean;
}

export interface CircuitBreakerStatus {
  provider: string;
  state: "closed" | "open" | "half_open";
  consecutive_failures: number;
  failure_threshold: number;
  cooldown_seconds: number;
  opened_at_utc: string | null;
  cooldown_until_utc: string | null;
  last_error_code: string | null;
  probe_in_flight: boolean;
  updated_at_utc: string | null;
}

export interface RollingBudgetStatus {
  budget_key: string;
  window_seconds: number;
  max_units: number;
  used_units: number;
  remaining_units: number;
  window_started_utc: string;
  unlock_at_utc: string;
  last_attempt_utc: string;
  locked: boolean;
}

export interface QuarantineLogEntry {
  id: number;
  dataset_id: string;
  provider: string;
  reason: string;
  quarantine_path: string;
  payload_sha256: string;
  created_at_utc: string;
}

export interface RetentionStats {
  quarantine_count: number;
  quarantine_bytes: number;
  log_files: number;
  log_bytes: number;
}

export interface SystemStatusResponse {
  server_time: string;
  freshness_revision: number;
  bootstrapping: boolean;
  supervisor: SupervisorSummary;
  heartbeats: SystemHeartbeatEntry[];
  datasets: SystemDatasetStatus[];
  workers?: SystemWorkerStatus[];
  circuit_breakers: CircuitBreakerStatus[];
  rolling_budgets: RollingBudgetStatus[];
  quarantine_log: QuarantineLogEntry[];
  auto_healed_count_24h: number;
  retention: RetentionStats;
}
