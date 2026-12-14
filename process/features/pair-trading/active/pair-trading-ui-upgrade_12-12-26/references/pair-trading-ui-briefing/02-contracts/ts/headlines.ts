// Mirror of api/models/pair_trading/headlines.py (contracts REF 11.1; CR-P05-4, CR-P05-10).
// `title`, `summary`, `matched_text`, `source_state` and `url` are the source's own words: render them inside a
// `data-source-text` element. No sentiment, importance or score field exists.
import type { SourceStatus } from "@/lib/types/pair-trading/common";
import type { ChartHealth } from "@/lib/types/screener";

export type HeadlineLane = "exchange-announcement" | "official" | "publisher" | "protocol" | "service-status";
export const HEADLINE_LANES: readonly HeadlineLane[] = [
  "exchange-announcement", "official", "publisher", "protocol", "service-status",
];

export type TagRule = "source-tag" | "bracketed-ticker" | "cashtag" | "full-name" | "case-sensitive-ticker";
export type EventType =
  | "listing" | "delisting" | "caution-notice" | "deposit-withdrawal-suspension" | "token-migration" | "other";
export type PairScope = "long-leg" | "short-leg" | "both-legs" | "market-wide" | "unrelated";
export type CoinStateCode = "no-headlines-in-period" | "cannot-be-collected" | "source-unavailable";

export interface HeadlineTag {
  coin_id: string;
  symbol: string;
  rule: TagRule;
  matched_text: string;
}

export interface HeadlineItem {
  id: string;
  lane: HeadlineLane;
  publisher_id: string;
  publisher_label: string;
  title: string;
  summary: string | null;
  source_state: string | null;
  url: string;
  published_at: string;
  first_seen_at: string;
  coins: HeadlineTag[];
  story_id: string;
  other_source_count: number;
  is_roundup: boolean;
  event_type: EventType | null;
  scope: "coin" | "market-wide";
  scheduled_for: string | null;
  starts_at: string | null;
  ends_at: string | null;
  pair_scope: PairScope | null;
}

export interface HeadlineCoinState {
  state: CoinStateCode;
  reason: string;
  period_start: string;
  period_end: string;
  healthy_sources: string[];
  unavailable_sources: string[];
}

export interface HeadlinesResponse {
  generated_at: string;
  sources: SourceStatus[];
  items: HeadlineItem[];
  coin: string | null;
  coin_state: HeadlineCoinState | null;
  last_collected_at: string | null;
  refresh_default_seconds: number;
  hidden_roundups: number;
  chart_health: ChartHealth | null;
}

export interface HeadlinesQuery {
  lane?: HeadlineLane;
  coin?: string;
  long?: string;
  short?: string;
  hide_roundups?: boolean;
}
