// Mirror of api/models/pair_trading/collection.py (Phase 02, `/api/pair-trading/collection`).
import type { SourceState, SourceStatus, Sourced } from "@/lib/types/pair-trading/common";

export type FetchedInterval = "1m" | "15m" | "1h" | "1d";

export interface IntervalCoverage {
  interval: FetchedInterval;
  covered: number;
  total: number;
  first_bar: Sourced<string>;
  last_bar: Sourced<string>;
  gap_count: Sourced<number>;
}

export interface SourceCollection {
  source_id: string;
  label: string;
  state: SourceState;
  last_success_at: string | null;
  unavailable_since: string | null;
  intervals: IntervalCoverage[];
}

export interface ConversionCoverage {
  quote: "USDT" | "USDC";
  reference_id: string;
  source_id: string | null;
  market: string | null;
  intervals: IntervalCoverage[];
}

export interface HostUse {
  host: string;
  unit: "weight" | "requests";
  share: number;
  window_seconds: number;
  used: number;
  halted_until: string | null;
  last_status: number | null;
  month_share: number | null;
  month_used: number | null;
}

export interface CollectorStatus {
  state: "running" | "not-running" | "not-started";
  placement: "process" | "in-api" | null;
  last_tick: string | null;
  last_sweep: Record<string, string>;
  last_error: string | null;
  last_notice: string | null;
}

export interface CollectionResponse {
  generated_at: string;
  sources: SourceStatus[];
  bar_sources: SourceCollection[];
  conversion: ConversionCoverage[];
  budget: HostUse[];
  collector: CollectorStatus;
}
