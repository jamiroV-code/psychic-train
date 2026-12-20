// Mirror of api/models/pair_trading/supply.py (Phase 06 Stage 2a; contracts REF 10 row 06, 11.4, 12).
import type { Provenance, SourceStatus, Sourced } from "@/lib/types/pair-trading/common";

export type KindCode = "one-off" | "step-change" | "continuous-emission" | "as-published";
export type CurationReason =
  | "has-schedule"
  | "continuous-emission"
  | "no-schedule-published"
  | "not-yet-researched"
  | "awaiting-review"
  | "no-file"
  | "source-not-approved";

export interface MeasureInputs {
  supply_date: string | null;
  price_usd: number | null;
  price_date: string | null;
  venue: string | null;
  window_start: string | null;
  window_end: string | null;
  days_used: number | null;
}

export interface Measured {
  pct_circulating: Sourced<number>;
  pct_max_supply: Sourced<number>;
  usd_value: Sourced<number>;
  usd_vs_average_daily_volume: Sourced<number>;
  inputs: MeasureInputs;
}

export interface UnlockEvent extends Measured {
  /** PT-Supply-PIT (UI-41): the US-dollar measures use the last daily close before the event. */
  valued_at_event?: boolean;
  id: string;
  coin_id: string;
  event_id: string;
  kind: "one-off" | "step-change" | null;
  kind_text: KindCode;
  date: string;
  date_precision: "day" | "month" | "quarter";
  end: string | null;
  tokens: string | null;
  tokens_per_year: string | null;
  tokens_derivation: "stated" | "computed-from-stated-share" | null;
  recipient_label: string | null;
  source_url: string;
  source_published_on: string | null;
  checked_at: string;
  schedule_recorded_on: string;
  reconstructed_from: string | null;
  treasury_transfer: boolean | null;
  relocked: boolean | null;
  flag_basis: "project-statement" | null;
  flag_source_url: string | null;
}

export interface EmissionRate extends Measured {
  id: string;
  coin_id: string;
  event_id: string;
  tokens_per_year: string;
  start: string | null;
  end: string | null;
  rate_basis: string | null;
  recipient_label: string | null;
  source_url: string;
  checked_at: string;
  schedule_recorded_on: string;
}

export interface RateIssuance {
  id: string;
  coin_id: string;
  event_id: string;
  valid_from: string;
  rate_percent: string | null;
  rate_text: string | null;
  rate_base: "total-supply" | "staked-supply" | "as-stated";
  rate_base_text: string;
  recipient_label: string | null;
  source_url: string;
  checked_at: string;
  schedule_recorded_on: string;
  issuance_per_year_calculated: Sourced<string>;
  label: string | null;
}

export interface CurationState {
  reason: CurationReason;
  status: string | null;
  review_status: "proposed" | "approved" | null;
  approved_on: string | null;
  batch: string | null;
  checked_at: string | null;
}

export interface ScheduleCoverage {
  state: "has-schedule" | "zero-events" | "no-schedule-in-source";
  covered_from: string | null;
  covered_to: string | null;
  prov: Provenance;
}

export interface RevisionValue {
  date: string | null;
  date_precision: string | null;
  end: string | null;
  tokens: string | null;
  tokens_per_year: string | null;
  rate_percent: string | null;
  rate_base: string | null;
  stated_base_amount: string | null;
}

export interface UnlockRevision {
  id: string;
  event_id: string;
  change: "moved" | "resized" | "added" | "removed";
  first_seen_on: string;
  earlier_on: string;
  earlier: RevisionValue | null;
  later: RevisionValue | null;
  later_checked_at: string | null;
  gap_days: number;
}

export interface ArchiveGap {
  kind: "archive_gap" | "not_effective";
  start: string;
  end: string;
  days: number;
}

interface Envelope {
  generated_at: string;
  sources: SourceStatus[];
  chart_health: unknown | null;
}

export interface SupplyUnlocksResponse extends Envelope {
  coin_id: string | null; // null only while the coin list itself is missing
  symbol: string;
  curation: CurationState;
  coverage: ScheduleCoverage;
  schedule_recorded_on: string | null;
  reconstructed_from: string | null;
  events: UnlockEvent[];
  emission_rates: EmissionRate[];
  rate_rows: RateIssuance[];
  unclassified: number;
}

export interface SupplyRevisionsResponse extends Envelope {
  coin_id: string | null; // null only while the coin list itself is missing
  symbol: string;
  first_effective_on: string | null;
  last_archive_on: string | null;
  revisions: UnlockRevision[];
  gaps: ArchiveGap[];
}

export interface CoinCoverage {
  coin_id: string;
  symbol: string | null;
  coverage: ScheduleCoverage;
  curation: CurationState;
}

export interface SupplyCoverageResponse extends Envelope {
  coins: CoinCoverage[];
  has_schedule: string[];
  zero_events: string[];
  no_schedule_in_source: string[];
  archive_from: string | null;
  archive_to: string | null;
}

// --- Phase 06 Stage 2b (S2-G): /supply/evidence ---------------------------------------------------------------------

export type EvidenceState =
  "ok" | "stale" | "not-covered" | "not-collected-yet" | "source-unavailable" | "not-approved";

export interface BorrowSample {
  venue_id: string;
  label: string;
  cap_label: string;
  state: EvidenceState;
  reason: string | null;
  sample_date: string | null;
  fetched_at: string | null;
  last_good_date: string | null;
  borrowable: boolean | null;
  hourly_borrow_rate: number | null;
  per_account_borrow_cap: number | null;
}

export interface TreasuryEntry {
  name: string;
  symbol: string | null;
  country: string | null;
  total_holdings: number | null;
  total_entry_value_usd: number | null;
  percentage_of_total_supply: number | null;
}

export interface TreasuryHolding {
  entity: "companies" | "governments";
  state: EvidenceState;
  reason: string | null;
  fetched_at: string | null;
  label: string;
  page_limit: number;
  total_holdings: number | null;
  entries: TreasuryEntry[];
}

export interface NotBuiltFamily {
  family: "staking" | "exchange-balances" | "labelled-transfers" | "buyback-burn";
  state: "not-built";
  reason: "no-approved-source";
}

export interface SupplyEvidenceResponse extends Envelope {
  coin_id: string | null; // null only while the coin list itself is missing
  symbol: string;
  borrow: BorrowSample[];
  treasury: TreasuryHolding[];
  not_built: NotBuiltFamily[];
}
