// Mirror of the co-movement models in api/models/pair_trading/screen.py (Phase 03; contracts REF 17.4).
import type { Coverage, Sourced, SourceStatus, ValueState } from "@/lib/types/pair-trading/common";
import type { Distribution } from "@/lib/types/pair-trading/screen";

export interface CorrValue {
  r: number;
  low: number | null;
  high: number | null;
}

export interface WindowSpan {
  start: string;
  end: string;
  bars_expected: number;
  bars_used: number;
  first_bar: string | null;
}

export interface CoMoveRow {
  coin_id: string | null;
  symbol: string;
  state: ValueState;
  reason: string;
  corr_btc: Sourced<CorrValue>;
  corr_btc_7d: Sourced<CorrValue>;
  corr_btc_90d: Sourced<CorrValue>;
  corr_btc_change_vs_90d: Sourced<number>;
  beta_btc: Sourced<number>;
  residual_vol_per_day: Sourced<number>;
  ratio_vol_per_day: Sourced<number>;
  corr_btc_history: (number | null)[];
  corr_with_leg: Sourced<CorrValue> | null;
  span: WindowSpan;
  quote: string | null;
  source_id: string | null;
  market: string | null;
  fx_source_id: string | null;
  is_btc_reference: boolean;
}

export interface CoMoveResponse {
  /** The last figures, sent while newer ones are being computed; the page asks again shortly. */
  refreshing?: boolean;
  generated_at: string;
  sources: SourceStatus[];
  tf: string;
  window: string;
  coverage_rule: string;
  reference: { span: Sourced<WindowSpan>; btc_vol_per_day: Record<string, Sourced<number>> };
  with_leg: string | null;
  rows: CoMoveRow[];
  coverage: Coverage;
  history_times: string[];
  universe_as_of: string | null;
  /** PT-UI-2b1 D-P2b-3: one key per numeric column (`corr_with_leg` only with a leg). */
  distribution?: Record<string, Distribution>;
}

export interface CoMoveGridCell {
  tf: string;
  window: string;
  corr: Sourced<CorrValue>;
  span: WindowSpan | null;
}

export interface CoMoveGridResponse {
  generated_at: string;
  sources: SourceStatus[];
  symbol: string;
  coin_id: string | null;
  cells: CoMoveGridCell[];
  history_tf: string;
  history_times: string[];
  corr_btc_history: (number | null)[];
  corr_btc_change_vs_90d: Sourced<number>;
  residual_vol_per_day: Sourced<number>;
  ratio_vol_per_day: Sourced<number>;
  btc_vol_per_day: Record<string, Sourced<number>>;
  quote: string | null;
  source_id: string | null;
  market: string | null;
  fx_source_id: string | null;
  is_btc_reference: boolean;
}
