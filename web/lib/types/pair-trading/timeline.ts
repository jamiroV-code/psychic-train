// Mirror of api/models/pair_trading/timeline.py (Phase 07; contracts REF 10, 11.4; CR-P07-1, CR-P07-6).
// `title`, `url`, `detail.source_state` and `detail.recipient_label` are the source's own words: render them inside
// a `data-source-text` element. No score, position or outcome field exists; a missing value is a named note.
import type { Provenance, SourceStatus, Sourced, ValueState } from "@/lib/types/pair-trading/common";
import type { ConditionsResponse } from "@/lib/types/pair-trading/conditions";
import type { HeadlineItem } from "@/lib/types/pair-trading/headlines";
import type { BorrowSample, NotBuiltFamily, TreasuryHolding, UnlockEvent } from "@/lib/types/pair-trading/supply";
import type { ChartHealth } from "@/lib/types/screener";

export type EventKind =
  | "unlock" | "listing" | "delisting" | "governance-vote" | "market-wide"
  | "official-notice" | "news" | "protocol-release" | "security-advisory" | "service-incident";
/** Kind-code order (the server's `kind_codes`); the last five are the Slice 4 headline kinds (frozen 3.5). */
export const EVENT_KINDS: readonly EventKind[] = [
  "unlock", "listing", "delisting", "governance-vote", "market-wide", "official-notice", "news", "protocol-release",
  "security-advisory", "service-incident",
];
export type DateBasis = "announced" | "scheduled" | "observed";
export type DatePrecision = "instant" | "day" | "month" | "quarter";
export type LaneId = "conditions" | "headlines" | "governance" | "supply";
export const LANES: readonly LaneId[] = ["conditions", "headlines", "governance", "supply"];
export const LANE_KINDS: Readonly<Record<LaneId, readonly EventKind[]>> = {
  conditions: [],
  headlines: ["listing", "delisting", "market-wide", "official-notice", "news", "protocol-release", "security-advisory",
              "service-incident"],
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

/** The `/timeline`, `/timeline/ledger` query (Timetable v2): the range, the pinned pair and the narrative filter.
 *  Layer toggles are applied on the client and never reach the server (DF-6). */
export interface TimelineQuery {
  start?: string;
  end?: string;
  long?: string | null;
  short?: string | null;
  narr?: string[];
  /** "As known on" instant (`tl_asof`, frozen 4.5); absent or null: live. */
  asof?: string | null;
  /** `tl_scope` (frozen 7.1): sent only with both legs; `all` is left out. */
  scope?: TimelineScope;
  /** `tl_news` (frozen 7.1, TT-41): `all` draws news for every coin; `legs` (the default) is left out. */
  news?: NewsScope;
  /** `tl_span_h` (Slice 6, frozen 5.5): the span half-width in hours, 6 to 168; 48 (the default) is left out. */
  span_h?: number;
}

// --- Timetable v2 (frozen 7.1, 7.2; mirror of the Slice 1a models) ------------------------------------------------

export type TimelineScope = "all" | "legs" | "long" | "short";
export type TimelineTier = "1h" | "4h" | "1d";
/** Footprint columns (Slice 6, frozen 5.3, 7.3): "<subject>.<field>", sorted on the server with `align_by` and
 *  `orient`; missing values come last with their code. */
export const PAIR_FOOTPRINT_FIELDS = [
  "change_pre_7d", "change_pre_24h", "change_post_24h", "change_post_72h", "change_post_7d", "change_post_14d",
  "vol_ratio_24h_vs_20d", "corr_change_7d_vs_30d", "volume_relative_24h_long", "volume_relative_24h_short",
] as const;
export const COIN_FOOTPRINT_FIELDS = [
  "change_pre_7d", "change_pre_24h", "change_post_24h", "change_post_72h", "change_post_7d", "change_post_14d",
  "vol_ratio_24h_vs_20d", "volume_relative_24h", "unlock_days_of_adv",
] as const;
export type PairFootprintField = (typeof PAIR_FOOTPRINT_FIELDS)[number];
export type CoinFootprintField = (typeof COIN_FOOTPRINT_FIELDS)[number];
export type FootprintSort = `pair.${PairFootprintField}` | `coin.${CoinFootprintField}`;
export type LedgerSort = "date" | "coin" | "kind" | FootprintSort;
export type AlignBy = "effective_at" | "known_at" | "announced_at";
export type Orient = "long_minus_short" | "event_leg_minus_other";
export type StudyPreset = "24h_72h" | "7d_14d" | "14d_30d";
export type StudySubject = "pair" | "coin";

export interface FootprintMeasured {
  value: number | null;
  unit: "log_return" | "ratio" | "correlation_diff" | "days";
  state: "ok" | "missing";
  reason: string | null;
  window: { start: string; end: string } | null;
  bars_used: number;
  bars_expected: number;
  price_date?: string | null;
}

export interface EventFootprint {
  event_id: string;
  align_by: AlignBy;
  orient: Orient;
  alignment: "hour" | "day-open" | "day-end" | null;
  t0: string | null;
  reason: string | null;
  known_after_event: boolean;
  known_after_alignment: boolean;
  inside_bar: boolean;
  pair: Record<PairFootprintField, FootprintMeasured>;
  coin: (Record<Exclude<CoinFootprintField, "unlock_days_of_adv">, FootprintMeasured>
         & { unlock_days_of_adv?: FootprintMeasured | null }) | null;
}

export interface TimelineSpan {
  row_id: string;
  start: string;
  end: string;
  families: string[];
  event_ids: string[];
}

export interface EventStudyResponse {
  range: { start: string; end: string; default: boolean; max_days: number };
  asof: string | null;
  offsets_h: number[];
  cohort: {
    n: number; excluded: Record<string, number>; excluded_total: number; overlapping_windows: number;
    /** Events in the ledger's selection; above 1,000 the newest 1,000 are studied. */
    selected?: number | null;
    align_by: AlignBy; orient: Orient; preset: StudyPreset; step_h: number; subject: StudySubject;
    include_day: boolean; known_after: boolean;
  };
  paths: { event_ids: string[]; values: (number | null)[][] } | null;
  paths_omitted: boolean;
  paths_step_h: number | null;
  paths_offsets_h: number[] | null;
  stats: {
    n: number[]; missing: Record<string, number[]>; median: (number | null)[]; q25: (number | null)[];
    q75: (number | null)[]; quantile_method: "linear"; min_n: number; below_min_reason: "fewer_than_min_paths";
  };
  headlines_stored_from: string | null;
  generated_at: string;
  sources: SourceStatus[];
}
export type LedgerDir = "asc" | "desc";

/** Stub flag bits (frozen 7.1); `inside_1h`, `inside_4h`, `inside_1d` (Slice 2, D2-4) are set for every tier.
 *  Slice 4: `market_row` (the stub's `row` indexes `market_wide_rows`), `one_off` and `step_change` (the curated
 *  unlock kind: a one-off draws on a cliff stem, TT-44; a step starts its emission band, TT-43). */
export const STUB_FLAG = {
  revised: 1, inside_bar: 2, known_after_event: 4, both_legs: 8, open_end: 16, in_span: 32, inside_1h: 64, inside_4h: 128,
  inside_1d: 256, market_row: 512, one_off: 1024, step_change: 2048,
} as const;
/** Date-basis bitmask. */
export const BASIS_BIT = { announced: 1, scheduled: 2, observed: 4 } as const;

/** Parallel columns, one entry per event, in the server's date order. No title, link or provenance: see
 *  `/timeline/events`. */
export interface EventStubs {
  id: string[];
  kind: number[];                    // code -> `kind_codes`
  row: number[];                     // index into `rows` (coin events) or `market_wide_rows` (market-wide events)
  start_ms: number[];                // effective time, epoch ms
  end_ms: (number | null)[];         // span end; null for a point and for an open end
  known_ms: number[];
  prec: number[];                    // code -> `prec_codes`
  basis: number[];                   // BASIS_BIT mask
  scale: (number | null)[];          // unlock draw scale
  size_pct: (number | null)[];       // unlock size, percent of circulating supply
  flags: number[];                   // STUB_FLAG bits
}

/** A row without its events: the stubs point at it through `row`. */
export interface TimelineRowV2 {
  row_id: string;
  coin_id: string | null;
  symbol: string | null;
  source_id: string | null;
  pinned: "long" | "short" | null;
  coverage: KindCoverage[];
}

/** `news` (frozen 7.1, TT-41): news for the pinned legs only, or for all coins. */
export type NewsScope = "legs" | "all";
export type EventFamily = "exchange" | "official" | "news" | "protocol" | "service-status" | "supply";

/** One event family of the response: the kinds asked for, the best source state, and for which coins it is drawn
 *  (`none` with a closed `reason` when it cannot be, e.g. news without legs). */
export interface TimelineFamily {
  family: EventFamily;
  kinds: EventKind[];
  state: ValueState;
  drawn: "all" | "legs" | "none";
  reason: string | null;
  sources: string[];                 // the family's sources whose states make `state`
}

/** A stated emission rate of a `step-change` unlock (frozen 3.7, TT-43): from its step to the next, or an open end.
 *  `tokens_per_year` is the curated text as stated; the web prints it, never recomputes it. */
export interface EmissionSegment {
  coin_id: string;
  event_id: string;
  start: string;
  end: string | null;
  open_end: boolean;
  tokens_per_year: string;
  rate_basis: string | null;
  source_id: string;
  prov: Provenance;
}

/** A future scheduled item of a pinned leg (frozen 3.9, TT-45): the server sends all in range; the view draws at
 *  most 8 and says "+N scheduled" (D-C-4). */
export interface PlannedLine {
  id: string;
  kind: "unlock" | "governance-vote";
  coin_id: string;
  symbol: string | null;
  side: "long" | "short";
  at: string;
  prec: DatePrecision;
  source_id: string;
}

export interface TimelineResponseV2 {
  range: { start: string; end: string; default: boolean; max_days: number };
  kinds: EventKind[];
  scope: TimelineScope;
  news: NewsScope;
  families: TimelineFamily[];
  tf: TimelineTier;
  asof: string | null;
  rows: TimelineRowV2[];
  market_wide_rows: TimelineRowV2[];
  counts: TimelineCounts;
  lane_health: LaneHealth[];
  draw_scale_limits: { measure: "pct_circulating"; lower_pct: number; upper_pct: number };
  kind_codes: Record<string, EventKind>;
  prec_codes: Record<string, DatePrecision>;
  stubs: EventStubs;
  snapshot_gen: number;
  index_as_of: string;
  generated_at: string;
  sources: SourceStatus[];
  chart_health: ChartHealth | null;
  /** Headlines first seen before this instant are not kept (frozen Q8): L2 and L3 draw the `headlines_not_retained`
   *  band from the range start to here (TT-72). */
  headlines_retained_from: string;
  emission_segments: EmissionSegment[];
  planned: PlannedLine[];
  /** Slice 6: multi-family spans (frozen 5.5); `span_h` the H used, `span_market` whether market items count. */
  spans?: TimelineSpan[];
  span_h?: number;
  span_market?: boolean;
}

export interface EventRevision {
  rev_seq: number;
  change: "moved" | "resized" | "added" | "removed" | null;
  removed: boolean;
  effective_at: string;
  end_at: string | null;
  known_at: string;
  announced_at: string | null;
  publish_lag_s: number | null;
  publish_lag_reason: "instant_not_stated" | null;
  notice_s: number;
}

/** The v1 event content plus its instants and the versions known at the request's `asof`. */
export interface TimelineEventV2 extends TimelineEvent {
  effective_at: string;
  known_at: string;
  announced_at: string | null;
  publish_lag_s: number | null;
  publish_lag_reason: "instant_not_stated" | null;
  notice_s: number;
  known_after_event: boolean;
  revisions: EventRevision[];
  /** Slice 6: present when the request names both legs. */
  footprint?: EventFootprint | null;
}

export interface TimelineEventsResponse {
  snapshot_gen: number;
  index_as_of: string;
  asof: string | null;
  items: TimelineEventV2[];
  missing_ids: string[];
  generated_at: string;
  sources: SourceStatus[];
}

export interface LedgerPage {
  snapshot_gen: number;
  index_as_of: string;
  range: { start: string; end: string; default: boolean; max_days: number };
  kinds: EventKind[];
  scope: TimelineScope;
  asof: string | null;
  sort: LedgerSort;
  dir: LedgerDir;
  align_by?: AlignBy;
  orient?: Orient;
  /** Footprint sorts: the page's values in order, missing last with a code; never a rank. */
  sort_values?: { value: number | null; reason: string | null }[] | null;
  page: number;                      // 1-based
  page_size: number;
  pages: number;
  total: number;
  in_window: number;
  ids: string[];
  facet_counts: Record<string, Record<string, number>>;
  generated_at: string;
  sources: SourceStatus[];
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
