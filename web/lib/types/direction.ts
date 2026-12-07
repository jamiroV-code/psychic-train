import type { ChartHealth } from "@/lib/types/screener";

export type DirectionLane = "cycle" | "htf" | "mtf" | "ltf";
export type DirectionReading = -1 | 0 | 1;
export interface SuggestionRule { lower: number; upper: number; higher_is_positive: boolean }
export interface DirectionInputConfig {
  id: string; source_id: string; lane: DirectionLane; contribute: boolean; weight: number;
  suggestion: SuggestionRule | null;
}
export interface DirectionConfig {
  name: string; inputs: DirectionInputConfig[];
  boundaries: Record<DirectionLane, number>;
  cycle_influence: Record<"htf" | "mtf" | "ltf", number>;
}
export interface DirectionSource {
  id: string; label: string; period: string; period_label: string; lanes: DirectionLane[];
  unit: string; transform: string; value: number | null; data_day: string | null;
  source: string; source_version: string; status: "ok" | "stale" | "unavailable";
  staleness_limit_days: number; reason: string | null; token: string;
}
export interface ConfirmedDirectionInput {
  reading: DirectionReading; source: DirectionSource; binding: string;
  confirmed_at_utc: string; confirmation_id: string;
}
export interface DirectionInput extends DirectionInputConfig {
  source: DirectionSource; confirmed: ConfirmedDirectionInput | null; status: string;
  reason: string | null; suggestion_reading: DirectionReading | null;
  rejected_quiet: boolean; observation_changed: boolean; pending: boolean;
}
export interface DirectionLaneResult {
  reading: DirectionReading | null; status: string; reason: string | null;
  baseline: number | null; balance: number | null; data_day: string | null; boundary?: number;
  cycle_context: { reading: DirectionReading; influence: number; confirmation_ids: string[]; config_version: string; data_day: string } | null;
  contributions: { id: string; source_id: string; reading: DirectionReading; weight: number; weighted_term: number; confirmed_at_utc: string; data_day: string; confirmation_id: string }[];
}
export interface DirectionSnapshot {
  revision: string; history_status: "ok" | "empty"; generated_utc: string;
  config: DirectionConfig | null; config_version: string | null;
  catalogue: DirectionSource[]; inputs: DirectionInput[];
  lanes: Record<DirectionLane, DirectionLaneResult>;
  prior_readings: Partial<Record<DirectionLane, { recorded_at_utc: string; config_version: string; result: DirectionLaneResult }>>;
  chart_health?: ChartHealth | null;
}
export interface DirectionHistoryEntry {
  sequence: number; recorded_at_utc: string; event: string; revision: string;
  config: DirectionConfig | null; config_version: string | null;
  detail: { input_id?: string; source?: DirectionSource; reading?: DirectionReading | null };
  snapshot: { inputs: DirectionInput[]; lanes: Record<DirectionLane, DirectionLaneResult> };
}
export interface DirectionHistory { entries: DirectionHistoryEntry[]; next_before: number | null }
