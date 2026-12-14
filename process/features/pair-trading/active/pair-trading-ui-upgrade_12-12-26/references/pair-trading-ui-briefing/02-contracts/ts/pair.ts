// Mirror of api/models/pair_trading/pair.py (Phase 04 Step D1; contracts REF 10 row 04, 16.1 rows 2-3, 17.4).
import type { Sourced, SourceStatus, ValueState } from "@/lib/types/pair-trading/common";
import type { CorrValue, WindowSpan } from "@/lib/types/pair-trading/co-movement";
import type { AnchorOut } from "@/lib/types/pair-trading/screen";

export interface GapSpan {
  start: string;
  end: string;
}

export interface RatioSeries {
  times: string[];
  values: (number | null)[];
  gaps: GapSpan[];
}

export interface InsetSeries extends RatioSeries {
  tf: "15m";
}

export type BaselineState = "ok" | "own_start" | "anchor-not-covered" | "conversion-unavailable" | "none";

export interface PairLeg {
  symbol: string;
  coin_id: string | null;
  state: ValueState;
  reason: string;
  source_id: string | null;
  source_label: string | null;
  market: string | null;
  quote: string | null;
  fx_source_id: string | null;
  fx_observed_at: string | null;
  first_bar: string | null;
  observed_at: string | null;
  unavailable_since: string | null;
  baseline_state: BaselineState;
  p0_usd: number | null;
  last_usd: number | null;
  last_at: string | null;
  changes: (number | null)[];
}

export interface PairResponse {
  generated_at: string;
  sources: SourceStatus[];
  anchor_resolved: AnchorOut;
  tf: string;
  wl: number;
  n: number;
  ratio: RatioSeries;
  inset: InsetSeries;
  legs: { long: PairLeg; short: PairLeg };
  ratio_change: Sourced<number>;
  fixed_amount_result_usd: Sourced<number>;
  fixed_amount_result_fraction: Sourced<number>;
  fixed_amount_label_key: "before-costs";
  long_change: Sourced<number>;
  short_change: Sourced<number>;
}

export type RowKind = "venue-bars" | "coingecko-ticker" | "coingecko-derivative";

export interface ActivityRow {
  row_kind: RowKind;
  venue: string;
  market: string | null;
  label: string;
  source_id: string;
  quote: string | null;
  last_close_usd: Sourced<number>;
  volume: Sourced<number>;
  buyer_initiated_volume: Sourced<number>;
  seller_initiated_volume: Sourced<number>;
  open_interest: Sourced<number>;
  funding_rate: Sourced<number>;
  perp_spot_gap: Sourced<number>;
  spread: Sourced<number>;
  depth_up_usd: Sourced<number>;
  depth_down_usd: Sourced<number>;
}

export interface ActivityLeg {
  symbol: string;
  coin_id: string | null;
  state: ValueState;
  reason: string;
  rows: ActivityRow[];
  other_coingecko_tickers: ActivityRow[];
}

export interface PairActivityResponse {
  generated_at: string;
  sources: SourceStatus[];
  legs: { long: ActivityLeg; short: ActivityLeg };
}

export interface ContextLeg {
  symbol: string;
  coin_id: string | null;
  state: ValueState;
  reason: string;
  corr_btc: Sourced<CorrValue>;
  corr_btc_7d: Sourced<CorrValue>;
  corr_btc_90d: Sourced<CorrValue>;
  beta_btc: Sourced<number>;
  residual_vol_per_day: Sourced<number>;
  span: WindowSpan;
  quote: string | null;
  source_id: string | null;
  market: string | null;
  fx_source_id: string | null;
}

export interface PairContextResponse {
  generated_at: string;
  sources: SourceStatus[];
  tf: string;
  window: string;
  coverage_rule: string;
  reference: Sourced<WindowSpan>;
  legs: { long: ContextLeg; short: ContextLeg };
  corr_legs: Sourced<CorrValue>;
  corr_legs_span: WindowSpan;
  pair_spread_vol_per_day: Sourced<number>;
  spread_span: WindowSpan;
  btc_exposure_at_split: Sourced<number>;
  wl: number;
  beta_long: number | null;
  beta_short: number | null;
}
