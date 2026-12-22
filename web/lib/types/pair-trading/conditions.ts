// Mirror of api/models/pair_trading/conditions.py (Phase 08): dated market-condition numbers and CoinGecko
// figures. No field names a market state, judges a value or proposes a timeframe.
import type { BarInterval, SourceStatus, Sourced } from "@/lib/types/pair-trading/common";
import type { Distribution } from "@/lib/types/pair-trading/screen";
import type { ChartHealth } from "@/lib/types/screener";

export interface ConditionsWindow {
  interval: BarInterval;
  bars: number;
  start: string;
  end: string;
}

export interface CoinCounts {
  used: number;
  left_out: number;
  left_out_states: Record<string, number>;
  total: number;
}

export interface BtcAverage {
  interval: BarInterval;
  length: number;
  bars_used: number;
  close: Sourced<number>;
  average: Sourced<number>;
  distance_pct: Sourced<number>;
  bar_time: string | null;
  window: ConditionsWindow;
}

export interface ShareAboveAverage {
  share: Sourced<number>;
  above: number;
  computable: number;
  left_out: number;
  length: number;
  coins: CoinCounts;
  window: ConditionsWindow;
}

export interface CrossCoinNumber {
  value: Sourced<number>;
  coins: CoinCounts;
  window: ConditionsWindow;
  pair_count: number | null;
}

export interface WithMedianNumber {
  btc: Sourced<number>;
  universe_median: Sourced<number>;
  coins: CoinCounts;
  window: ConditionsWindow;
  without_trade_count: number | null;
}

export interface ConditionsParameters {
  length: number;
  window: number;
  lookback: number;
  min_bars: number;
  btc_intervals: BarInterval[];
}

/** PT-UI-2b1 D-P2b-4: per-coin inputs of the served cross-coin numbers, universe order, null where not `ok`. */
export interface ConditionsCrossSection {
  window: ConditionsWindow;
  coin_ids: string[];
  return_pct: (number | null)[];
  relative_volume: (number | null)[];
  volatility: (number | null)[];
  distribution: Record<string, Distribution>;
}

export interface ConditionsResponse {
  /** The last figures, sent while newer ones are being computed; the page asks again shortly. */
  refreshing?: boolean;
  tf: BarInterval;
  btc_vs_average: BtcAverage[];
  share_above_average: ShareAboveAverage;
  return_dispersion: CrossCoinNumber;
  co_movement: CrossCoinNumber;
  relative_volume: WithMedianNumber;
  relative_trade_count: WithMedianNumber;
  volatility: WithMedianNumber;
  parameters: ConditionsParameters;
  universe_as_of: string | null;
  generated_at: string;
  sources: SourceStatus[];
  chart_health?: ChartHealth | null;
  cross_section?: ConditionsCrossSection | null;
}

export interface MarketShare {
  coin_id: string;
  share_pct: Sourced<number>;
}

export interface GlobalFigures {
  total_market_cap_usd: Sourced<number>;
  total_volume_usd: Sourced<number>;
  market_cap_change_24h_pct: Sourced<number>;
  active_cryptocurrencies: Sourced<number>;
  markets: Sourced<number>;
  market_cap_shares: MarketShare[];
}

export interface CategoryFigures {
  category_id: string;
  /** CoinGecko's own category name, verbatim (source text). */
  name: string | null;
  market_cap_usd: Sourced<number>;
  market_cap_change_24h_pct: Sourced<number>;
  volume_24h_usd: Sourced<number>;
}

export interface ConditionsMarketResponse {
  global_figures: GlobalFigures;
  categories: CategoryFigures[];
  categories_state: Sourced<number>;
  generated_at: string;
  sources: SourceStatus[];
  chart_health?: ChartHealth | null;
}

export interface AggregatePrice {
  coin_id: string;
  symbol: string;
  price_usd: Sourced<number>;
  history_days: number;
  history_first: string | null;
  history_last: string | null;
}

export interface AggregatePricesResponse {
  series_kind: string;
  coins: AggregatePrice[];
  generated_at: string;
  sources: SourceStatus[];
  chart_health?: ChartHealth | null;
}
