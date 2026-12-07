import type { ChartHealth } from "@/lib/types/screener";

export type PerpSymbol = "BTC" | "ETH";
export type PerpStatus = "ok" | "stale" | "unavailable";
export type PerpPointReason =
  | "not-started" | "awaiting-collection" | "no-data" | "partial"
  | "input-gap" | "stale" | "conflicting-source-rows";
export type PerpPointOrigin = "backfill" | "forward" | "derived" | "cache";
export type PerpMarkerRule = "percentile_low" | "percentile_high";
export type PerpModelState = "error" | "insufficient" | "confirmed" | "rejected-quiet" | "pending";
export type PerpAction = "confirm" | "reject" | "approve" | "withdraw";

export interface PerpPoint {
  date: string;
  value: number | null;
  missing: boolean;
  reason: PerpPointReason | null;
  gap_before: boolean;
  as_of_utc: string | null;
  origin: PerpPointOrigin | null;
  source: string | null;
  derived: boolean;
}

export interface PerpSeries {
  id: string;
  venue: string;
  label: string;
  unit: string;
  derived: boolean;
  display_only: boolean;
  status: PerpStatus;
  reason: string | null;
  source: string | null;
  as_of_utc: string | null;
  last_closed_date: string | null;
  staleness_limit_days: number;
  backfill_from: string | null;
  forward_from: string | null;
  points: PerpPoint[];
  chart_health?: ChartHealth | null;
}

export interface PerpSeriesResponse {
  server_time: string;
  symbol: PerpSymbol;
  display_only: boolean;
  closed_through: string;
  history_from: string | null;
  grid_dates: string[];
  series: PerpSeries[];
  chart_health?: ChartHealth | null;
}

export interface PerpMarkersResponse {
  series_id: string;
  venue: string;
  rule: PerpMarkerRule;
  window_days: number;
  min_present: number;
  threshold: number;
  dates: string[];
  insufficient_before: string | null;
}

export interface PerpModelInput {
  series_id: string;
  venue: string;
  value: number | null;
  as_of_utc: string | null;
  date: string | null;
}

export interface PerpSuggestion {
  reading: string | null;
  data_day: string | null;
  reason: "missing-input" | "stale-input" | "insufficient-history" | "output-outside-range" | null;
}

export interface PerpLastConfirmed {
  reading: string;
  data_day: string;
  confirmed_at_utc: string;
  model_version: string;
  older_version: boolean;
}

export interface PerpQuietRejection {
  reading: string;
  data_day: string;
  rejected_at_utc: string;
}

export interface PerpModel {
  id: string;
  name: string;
  version: string;
  module: string;
  signal_range: string[];
  inputs: PerpModelInput[];
  suggestion: PerpSuggestion;
  state: PerpModelState;
  quiet_rejection: PerpQuietRejection | null;
  approved: boolean;
  approved_version: string | null;
  approved_older_version: boolean;
  last_confirmed: PerpLastConfirmed | null;
}

export interface PerpModelsResponse {
  history_status: "ok" | "empty" | "unreadable";
  torn_tail: number;
  models: PerpModel[];
}

export interface PerpHistoryEntry {
  ts_utc: string;
  event: PerpAction;
  model_id: string;
  model_name: string;
  model_version: string;
  reading: string | null;
  data_day: string | null;
}

export interface PerpHandoverEntry {
  reading: string;
  data_day: string;
  confirmed_at_utc: string;
  model_id: string;
  model_name: string;
  model_version: string;
}

export interface PerpHandoverResponse {
  status: "confirmed" | "no confirmed perp reading" | "history unreadable";
  entries: PerpHandoverEntry[];
}

export interface PerpVersionRequest { model_version: string }
export interface PerpDecisionRequest extends PerpVersionRequest {
  reading: string;
  data_day: string;
}
export interface PerpMutationResponse { status: "ok"; appended: boolean }
