// Mirror of api/models/pair_trading/timeline.py (Phase 07; contracts REF 10, 11.4; CR-P07-1, CR-P07-6).
// `title`, `url`, `detail.source_state` and `detail.recipient_label` are the source's own words: render them inside
// a `data-source-text` element. No score, position or outcome field exists; a missing value is a named note.
import type { Provenance, SourceStatus, Sourced, ValueState } from "@/lib/types/pair-trading/common";
import type { ConditionsResponse } from "@/lib/types/pair-trading/conditions";
import type { HeadlineItem } from "@/lib/types/pair-trading/headlines";
import type { BorrowSample, NotBuiltFamily, TreasuryHolding, UnlockEvent } from "@/lib/types/pair-trading/supply";
import type { ChartHealth } from "@/lib/types/screener";

export type EventKind = "unlock" | "listing" | "delisting" | "governance-vote" | "market-wide";
export const EVENT_KINDS: readonly EventKind[] = ["unlock", "listing", "delisting", "governance-vote", "market-wide"];
export type DateBasis = "announced" | "scheduled" | "observed";
export type DatePrecision = "instant" | "day" | "month" | "quarter";
export type LaneId = "conditions" | "headlines" | "governance" | "supply";
export const LANES: readonly LaneId[] = ["conditions", "headlines", "governance", "supply"];
export const LANE_KINDS: Readonly<Record<LaneId, readonly EventKind[]>> = {
  conditions: [],
  headlines: ["listing", "delisting", "market-wide"],
  governance: ["governance-vote"],
  supply: ["unlock"],
};
export type CoverageNote =
  | "events-in-range" | "no-event-in-range" | "partly-covered" | "not-covered" | "collection-gap"
  | "no-unlock-schedule-in-source" | "schedule-has-no-events" | "no-governance-source"
  | "governance-space-unverified" | "not-collected-yet" | "source-unavailable";

export interface CoverageGap {
  start: string;
  end: string;
}

export interface EventRecord {
  id: string;
  kind: EventKind;
  coin_id: string | null;
  date_precision: DatePrecision;
  start: string;
  end: string | null;
  announced_at: string | null;
  scheduled_for: string | null;
  observed_at: string | null;
  size: Sourced<number> | null;
  size_measure: string | null;
  revision: "moved" | "resized" | "added" | "removed" | null;
  prov: Provenance;
}

export interface EventDetail {
  source_state: string | null;
  recipient_label: string | null;
}

export interface TimelineEvent {
  record: EventRecord;
  date_basis: DateBasis[];
  draw_scale: number | null;
  title: string | null;
  url: string | null;
  detail: EventDetail | null;
}

export interface KindCoverage {
  kind: EventKind;
  state: ValueState;
  note: CoverageNote;
  reason: string | null;
  covered_from: string | null;
  covered_to: string | null;
  unavailable_since: string | null;
  gaps: CoverageGap[];
}

export interface TimelineRow {
  row_id: string;
  coin_id: string | null;
  symbol: string | null;
  source_id: string | null;
  pinned: "long" | "short" | null;
  events: TimelineEvent[];
  coverage: KindCoverage[];
}

export interface TimelineCounts {
  coins_shown: number;
  coins_with_schedule_nothing_in_range: number;
  coins_without_schedule_source: number;
  coins_schedule_source_unavailable: number;
  hidden_by_filter: number;
  total: number;
}

export interface LaneHealth {
  lane: LaneId;
  kinds: EventKind[];
  state: ValueState;
  reason: string | null;
  as_of: string | null;
}

export interface TimelineResponse {
  range: { start: string; end: string; default: boolean; max_days: number };
  kinds: EventKind[];
  rows: TimelineRow[];
  market_wide_rows: TimelineRow[];
  agenda: string[];
  counts: TimelineCounts;
  lanes: LaneHealth[];
  draw_scale_limits: { measure: "pct_circulating"; lower_pct: number; upper_pct: number };
  conditions_context: ConditionsResponse | null;
  generated_at: string;
  sources: SourceStatus[];
  chart_health: ChartHealth | null;
}

export interface TimelineQuery {
  start?: string;
  end?: string;
  long?: string | null;
  short?: string | null;
  narr?: string[];
  kinds?: EventKind[];
}

interface Block {
  state: ValueState;
  sources: string[];
}

export interface UnlocksBlock extends Block {
  items: UnlockEvent[];
  reason: "no-unlock-schedule-in-source" | "schedule-has-no-upcoming-unlock" | "source-unavailable"
    | "source-not-approved" | null;
}

export interface HeadlinesBlock extends Block {
  items: HeadlineItem[];
  period_start: string;
  period_end: string;
  reason: "no-headlines-in-period" | "cannot-be-collected" | "source-unavailable" | null;
}

export interface SupplyBlock extends Block {
  borrow: BorrowSample[];
  treasury: TreasuryHolding[];
  not_built: NotBuiltFamily[];
  reason: "not-covered" | "source-unavailable" | "not-collected-yet" | null;
}

export interface NarrativeBlock extends Block {
  items: { id: string; name: string; primary: boolean }[];
  reason: "unassigned" | "narrative-list-unavailable" | null;
  /** R-7: the narratives status row's outage start while the block carries the last good list (REF 4). */
  unavailable_since?: string | null;
}

export interface DatedEventsBlock extends Block {
  row: TimelineRow;
  window_start: string;
  window_end: string;
  reason: "no-dated-event-in-window" | null;
}

export interface LegEvidence {
  side: "long" | "short";
  coin_id: string | null; // null only while the coin list itself is missing
  symbol: string;
  unlocks: UnlocksBlock;
  headlines: HeadlinesBlock;
  supply: SupplyBlock;
  narrative: NarrativeBlock;
  dated_events: DatedEventsBlock;
}

export interface EvidenceResponse {
  legs: LegEvidence[];
  generated_at: string;
  sources: SourceStatus[];
  chart_health: ChartHealth | null;
}
