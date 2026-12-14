// Mirror of api/models/pair_trading/screen.py (Phase 03; contracts REF 8.4, 10). Values are fractions.
import type { Coverage, Sourced, SourceStatus, ValueState } from "@/lib/types/pair-trading/common";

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
}
