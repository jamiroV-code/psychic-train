// Mirror of api/models/pair_trading/common.py (contracts REF section 4). Frozen after Phase 01.

export type ValueState =
  | "ok"
  | "stale"
  | "source-unavailable"
  | "identity-unverified"
  | "no-market-data-source"
  | "not-covered"
  | "missing"
  | "unavailable-input"
  | "not-enough-history"
  | "not-collected-yet"
  | "anchor-not-covered"
  | "conversion-unavailable"
  | "source-not-approved";

export const VALUE_STATES: readonly ValueState[] = [
  "ok",
  "stale",
  "source-unavailable",
  "identity-unverified",
  "no-market-data-source",
  "not-covered",
  "missing",
  "unavailable-input",
  "not-enough-history",
  "not-collected-yet",
  "anchor-not-covered",
  "conversion-unavailable",
  "source-not-approved",
];

export type BarInterval = "1m" | "5m" | "15m" | "1h" | "4h" | "1d";

export interface Provenance {
  source_id: string;
  source_label: string;
  venue: string | null;
  observed_at: string | null;
  fetched_at: string | null;
  unit: string | null;
  quote: string | null;
  fx_source_id: string | null;
  fx_observed_at: string | null;
}

export interface Sourced<T> {
  value: T | null;
  state: ValueState;
  reason: string;
  prov: Provenance | null;
  unavailable_since: string | null;
}

export type SourceState = "ok" | "stale" | "unavailable" | "not-approved" | "not-collected-yet";

export interface SourceStatus {
  source_id: string;
  label: string;
  family: string;
  state: SourceState;
  last_success_at: string | null;
  unavailable_since: string | null;
  covered: number;
  total: number;
  /** CR-P06-REASON: one closed reason code (PAIR_TRADING_CLOSED_CODES) or null; never free text. */
  reason?: string | null;
}

export interface Coverage {
  shown: number;
  hidden: number;
  unavailable: number;
  total: number;
}
