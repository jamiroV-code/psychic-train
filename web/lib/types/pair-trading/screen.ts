// Mirror of api/models/pair_trading/screen.py (Phase 03; contracts REF 8.4, 10). Values are fractions.
import type { Coverage, Sourced, SourceStatus, ValueState } from "@/lib/types/pair-trading/common";
import type { ChartHealth } from "@/lib/types/screener";

/** One column's cross-section (PT-UI-2b1 D-P2b-2): Python computes it; `n = 0` gives null points, never 0. */
export interface Distribution {
  min: number | null;
  q25: number | null;
  median: number | null;
  q75: number | null;
  max: number | null;
  n: number;
}

export interface AnchorOut {
  instant: string;
  kind: "day" | "week" | "month" | "bars" | "custom";
  requested: string;
  rounded: boolean;
  tf: string;
}

export interface OwnStart {
  date: string;
  first_bar: string;
}

export interface ScreenLine {
  coin_id: string | null;
  symbol: string;
  values: (number | null)[];
  state: ValueState;
  reason: string;
  quote: string | null;
  source_id: string | null;
  market: string | null;
  fx_source_id: string | null;
  own_start: OwnStart | null;
  first_bar: string | null;
  unavailable_since: string | null;
  observed_at: string | null;
  is_btc_reference: boolean;
}

export interface ScreenListRow {
  coin_id: string | null;
  symbol: string;
  change: Sourced<number>;
  at: string | null;
}

export interface OwnStartRow extends ScreenListRow {
  own_start_date: string;
  note: "started-after-anchor";
}

export interface ScreenResponse {
  /** The last figures, sent while newer ones are being computed; the page asks again shortly. */
  refreshing?: boolean;
  generated_at: string;
  sources: SourceStatus[];
  anchor_resolved: AnchorOut;
  tf: string;
  mode: "usd" | "btc";
  times: string[];
  lines: ScreenLine[];
  list: ScreenListRow[];
  own_start_list: OwnStartRow[];
  coverage: Coverage;
  unavailable_by_state: Partial<Record<ValueState, number>>;
  universe_as_of: string | null;
  btc_series: string;
  /** PT-UI-2b1 D-P2b-3: key `change` (ok rows, no BTC reference, no own-start row). */
  distribution?: Record<string, Distribution>;
}

// --- Screen events group (PT-UI-2b1 D-P2b-5, D-P2b-6; `GET /screen/events`) ------------------------------------

export type ScreenEventFamily = "exchange" | "official" | "news" | "protocol" | "service-status";
export type FamilySourceState = "ok" | "stale" | "source-unavailable" | "source-not-approved" | "not-collected-yet";

export interface HeadlineFamily {
  family: ScreenEventFamily;
  /** The family's headline-lane source ids; `states` is in the same order. */
  sources: string[];
  states: FamilySourceState[];
  counted: boolean;
}

export interface NextUnlock {
  id: string;
  start: string;
  end: string | null;
  prec: "day" | "month" | "quarter";
  size: Sourced<number>;
}

export interface ScreenEventsRow {
  coin_id: string;
  symbol: string;
  headlines: Record<string, number | null> | null;
  next_unlock: NextUnlock | null;
  unlock_note:
    | "no-unlock-schedule-in-source"
    | "schedule-has-no-upcoming-unlock"
    | "source-unavailable"
    | "source-not-approved"
    | null;
}

export interface ScreenEventsResponse {
  snapshot_gen: number;
  index_as_of: string;
  asof: string | null;
  start: string;
  end: string;
  counted_from: string | null;
  headlines_reason: "headlines_not_retained" | null;
  families: HeadlineFamily[];
  rows: ScreenEventsRow[];
  generated_at: string;
  sources: SourceStatus[];
  chart_health: ChartHealth;
}
