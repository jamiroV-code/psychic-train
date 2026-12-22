import type { ChartHealth } from "@/lib/types/screener";

export type DiscoveryWindow = 7 | 30 | 90;

export type DiscoveryReason = "" | "reference-missing" | "no-attention-data";

export interface DiscoverySource {
  /** A weighted source, or "coingecko" when it fed the exchange_activity slot. */
  source: string;
  change: number;
  as_of: string;
  /** exchange_activity only: one entry per exchange with data. */
  members?: DiscoverySource[];
  /** The CoinGecko volume fallback (T204): counts toward coverage, never as a rising vote. */
  coverage_only?: boolean;
}

export interface DiscoveryCoinContext {
  funding_binance?: number | null;
  funding_hyperliquid?: number | null;
  taker_ratio?: number | null;
  long_short_ratio?: number | null;
  buy_share?: number | null;
  dex_share_of_volume?: number | null;
  liquidity_growth?: number | null;
  views?: number | null;
}

export interface DiscoveryCoinMetrics {
  rising_groups?: number | null;
  groups_with_data?: number | null;
  early_vs_late?: number | null;
  prior_7d_excess_vs_btc?: number | null;
  prior_7d_excess_range?: "<= +5%" | "+5% to +20%" | "> +20%" | null;
}

export interface DiscoveryCategoryMetrics {
  rising_groups?: number | null;
  groups_with_data?: number | null;
  coverage_ratio?: number | null;
  early_vs_late?: number | null;
  prior_7d_excess_vs_btc?: number | null;
  prior_7d_excess_range?: "<= +5%" | "+5% to +20%" | "> +20%" | null;
}

export interface DiscoveryCoin {
  symbol: string;
  change: number | null;
  raw_change: number | null;
  /** Points of the 100 that had usable data for this coin. */
  covered_weight: number;
  rising_weight: number;
  trigger: boolean;
  sources: DiscoverySource[];
  /** This category is the coin's primary narrative. */
  primary?: boolean;
  /** Snapshot 24h volume (USD); never excludes. */
  volume_24h?: number | null;
  /** Low 24h volume: a label only, the coin stays in. */
  thin_volume?: boolean;
  /** "unverified" = tradeability unknown (no fresh Binance or Hyperliquid list has the coin); never excludes. */
  tradeability?: "tradeable" | "unverified" | "not_listed";
  /** Tracked venues (Binance, Bybit, Hyperliquid) whose fresh list has the coin. */
  listed_on?: string[];
  /** Read-only context facts (FR-23); never scored. */
  context?: DiscoveryCoinContext | null;
  /** Read-only context metrics (FR-24); never scored. */
  metrics?: DiscoveryCoinMetrics | null;
}

export interface DiscoveryCategory {
  id: string;
  name: string;
  score: number | null;
  median: number | null;
  coins_used: number;
  /** Coins with trigger true. */
  gaining_count: number;
  /** False when fewer than `min_category_coins` coins were used: the score is kept but not ranked. */
  ranked: boolean;
  coins: DiscoveryCoin[];
  /** Read-only narrative context metrics (FR-24); never scored. */
  metrics?: DiscoveryCategoryMetrics | null;
}

/** @deprecated Legacy counts object, still served for the old web; the UI reads `excluded_counts`. */
export interface DiscoveryExcluded {
  exclusion_list: number;
  below_volume_floor: number;
  no_category: number;
  no_source_data: number;
}

/** The closed reason list of `excluded_coins` and `excluded_counts`. */
export type DiscoveryExclusionReason =
  | "stablecoin"
  | "wrapped-staked"
  | "commodity-backed"
  | "no-market"
  | "not-tradeable-config"
  | "not-tradeable"
  | "unassigned"
  | "hidden-narrative"
  | "no-source-data"
  | "watching"
  | "inactive"
  | "unclassified";

/** One tracked venue's stored market list; only "ok" proves or rules out a market. */
export interface DiscoveryVenueList {
  venue: string;
  status: "ok" | "missing" | "failed" | "stale";
  as_of: string | null;
}

/** A top-N coin that is not shown, with its reason. */
export interface DiscoveryExcludedCoin {
  symbol: string;
  /** A `DiscoveryExclusionReason`; kept as a string so a newer API reason still renders. */
  reason: string;
  detail?: string;
}

/** A narrative with fewer than `min_category_coins` member coins in the universe: listed, not scored. */
export interface DiscoveryHiddenNarrative {
  id: string;
  name: string;
  coins: string[];
}

/** GET /api/narrative/discovery */
export interface DiscoveryResponse {
  window: DiscoveryWindow;
  as_of: string;
  categories_as_of: string;
  status: "ok" | "no-data";
  reason: DiscoveryReason;
  universe_size: number;
  eligible_size: number;
  /** Distinct coins listed in any category. */
  shown_size: number;
  /** @deprecated Read `excluded_counts`. */
  excluded?: DiscoveryExcluded;
  /** Every universe coin not shown, with its reason. Absent on an older API. */
  excluded_coins?: DiscoveryExcludedCoin[];
  /** Reason -> count; `shown_size` plus the sum is `universe_size`. Absent on an older API. */
  excluded_counts?: Record<string, number>;
  /** Shown coins whose tradeability is unknown. Absent on an older API. */
  tradeability_unknown?: number;
  /** Per tracked venue, the state of its stored market list. Absent on an older API. */
  venue_lists?: DiscoveryVenueList[];
  min_category_coins: number;
  /** A source change at or above this percent counts as rising. */
  rising_threshold_pct: number;
  /** Covered weight needed before a coin can trigger. */
  min_covered_weight: number;
  categories: DiscoveryCategory[];
  narratives_status?: "proposed" | "reviewed";
  /** Universe coins in no narrative. */
  unassigned?: string[];
  hidden_narratives?: DiscoveryHiddenNarrative[];
  chart_health?: ChartHealth | null;
}

export type DiscoverySourceState =
  | "ok"
  | "insufficient-history"
  | "unavailable"
  | "not-probed"
  | "off"
  | "young"
  | "low-breadth"
  | "not-applicable"
  | "missing"
  | "partial"
  | "paused"
  | "switched-off"
  | "ended";

/** One line of GET /api/narrative/sources */
export interface DiscoverySourceRow {
  id: string;
  label: string;
  kind: "weighted" | "exchange-member" | "fallback" | "helper";
  weight: number | null;
  state: DiscoverySourceState;
  newest: string | null;
  history_days: number;
  coins_with_data: number;
  eligible_size: number;
  note: string;
  /** W8f reason code; "" when none. */
  reason?: DiscoverySourceReason;
  /** W8f: the store (method) the row reports; null when unknown. */
  impl?: string | null;
  /** W8e2: PC worker sources only; absent without worker state. */
  health?: DiscoverySourceHealth;
  chart_health?: ChartHealth | null;
  /** P3 AC-16 additive fields. */
  v3_weight?: number | null;
  v4_weight?: number | null;
  requests_used?: number | null;
  requests_limit?: number | null;
  universe_coverage_ok?: number | null;
  universe_coverage_eligible?: number | null;
  switch_enabled?: boolean | null;
  terms_status?: string | null;
  key_present?: boolean | null;
  end_date?: string | null;
  pause_reason?: string | null;
  pause_until?: string | null;
}

export type DiscoverySourceReason =
  | "" | "parked" | "x_live_off" | "not_probed" | "stale" | "insufficient_history" | "no_stored_data" | "invalid_file"
  | "young" | "low_breadth" | "not_applicable" | "missing" | "partial" | "paused" | "switched_off" | "ended"
  | "unapproved_terms" | "no_key";

export interface ReadinessCoinTypeRow {
  coin_type: "defi_l1_l2_with_trends" | "other_with_trends" | "without_trends";
  label: string;
  coin_count: number;
  max_coverable_weight: number;
  median_coverable_weight?: number | null;
  min_coverable_weight?: number | null;
  coins_reaching_floor: number;
  share_reaching_floor?: number | null;
}

export interface ReadinessCoverageCell {
  source: string;
  state: "ok" | "filling" | "waiting" | "no-market" | "ended";
  days: number;
  counts_from?: string | null;
}

export interface ReadinessCoverageRow {
  symbol: string;
  covered_weight: number;
  cells: ReadinessCoverageCell[];
}

export interface DiscoveryReadinessResponse {
  as_of: string;
  window: DiscoveryWindow;
  weights_version: number;
  min_covered_weight: number;
  status: "ok" | "no-data";
  reason: string;
  total_coins: number;
  coins_reaching_floor: number;
  share_reaching_floor?: number | null;
  by_coin_type: ReadinessCoinTypeRow[];
  coverage_sources?: { source: string; weight: number }[];
  coverage?: ReadinessCoverageRow[];
  chart_health?: ChartHealth | null;
}

export interface MindshareV2Day {
  date: string;
  fractional: Record<string, number>;
  capital_neutral: Record<string, number>;
}

export interface MindshareV2NarrativeRow {
  id: string;
  name: string;
  fractional_share_pct?: number | null;
  capital_neutral_share_pct?: number | null;
  matched_cohort_change_pct?: number | null;
  winsorised_mean?: number | null;
  median_value?: number | null;
  coins_ok: number;
  coins_total: number;
  low_data: boolean;
}

export interface MindshareV2Response {
  as_of: string;
  days_requested: number;
  status: "ok" | "no-data";
  reason: string;
  sources_used: string[];
  narratives: MindshareV2NarrativeRow[];
  series: MindshareV2Day[];
  chart_health?: ChartHealth | null;
}

export interface CalibrationWeightRow {
  source: string;
  current_weight: number;
  suggested_weight: number;
  change_points: number;
}

export interface CalibrationHorizonRow {
  horizon: number;
  status: "suggestion" | "diagnostics-only" | "rejected" | "error";
  clean_days: number;
  t_eff: number;
  m_trials: number;
  best_cell?: string;
  mean_ic?: number | null;
  nw_se?: number | null;
  t_stat?: number | null;
  p_value?: number | null;
  bootstrap_lo?: number | null;
  bootstrap_hi?: number | null;
  dsr?: number | null;
  bh_q?: number | null;
  pbo?: number | null;
  gates: Record<string, boolean>;
  weights: CalibrationWeightRow[];
}

export interface CalibrationReportResponse {
  run_id?: string | null;
  run_date?: string | null;
  status: "suggestion" | "diagnostics-only" | "rejected" | "error" | "no-data";
  canary_status?: string | null;
  mixed_freeze_timing?: boolean;
  m_trials: number;
  date_start?: string | null;
  date_end?: string | null;
  horizons: CalibrationHorizonRow[];
  chart_health?: ChartHealth | null;
}

export type DiscoveryProxyState = "direct" | "unknown" | "healthy" | "quarantined" | "blocked";
export type DiscoveryProxyReason =
  | "proxy_config" | "proxy_private" | "proxy_assignment" | "proxy_policy" | "proxy_address"
  | "proxy_transport" | "proxy_timeout" | "proxy_redirect" | "proxy_response" | "proxy_exit"
  | "proxy_region" | "proxy_feed" | "proxy_baseline" | "proxy_budget" | "proxy_quarantine"
  | "proxy_revision" | "proxy_lock";

/** One X account of the pool: opaque label only. */
export interface DiscoveryAccountHealth {
  label: string;
  state: "active" | "locked" | "inactive" | "suspect";
  reason: string | null;
  last_used: string | null;
  /** null: never refreshed through `--refresh-cookies`. */
  cookie_age_days: number | null;
  reads_today?: number | null;
  /** Absent/null means no per-account limit. */
  cap?: number | null;
  rest_until?: string | null;
  ready?: boolean | null;
  parse_strikes?: number | null;
  parse_strike_last_at?: string | null;
  proxy_id?: string;
  proxy_state?: DiscoveryProxyState;
  proxy_reason?: DiscoveryProxyReason;
  proxy_checked_at?: string;
  proxy_quarantine_until?: string;
  region?: string;
  connection_style?: "plain" | "curl";
  identity_revision?: string;
  /** Finish plan (S-StatusAPI): optional; absent on older APIs and while their producers are off. */
  endpoint_state?: "ok" | "restricted" | "unknown";
  behaviour?: XAccountBehaviour;
  harvest?: XAccountHarvest;
  ct0_rotations_seen?: number;
}

/** B3 per-account behaviour; every null is unknown. */
export interface XAccountBehaviour {
  quiet_until: string | null;
  cooldown_until: string | null;
  cooldown_reason: string | null;
  warmup_stage: number | null;
  effective_cap: number | null;
  mixed_calls_today: number | null;
}

/** X cookie harvest outcome: codes and a time only, never a cookie. */
export interface XAccountHarvest {
  state: "none" | "ok" | "needs_owner" | "refused" | "failed" | "unknown";
  reason: string | null;
  last_at: string | null;
}

/** One Reddit throwaway account (its own model, tagged by `site`): opaque label only. */
export interface DiscoveryRedditAccountHealth {
  site: "reddit";
  label: string;
  state: "active" | "resting" | "paused" | "locked" | "unknown";
  reason: string | null;
  reads_today: number | null;
  cap: number | null;
  rest_until: string | null;
  ready: boolean | null;
  session_state: string | null;
  session_checked_at: string | null;
  proxy_state?: DiscoveryProxyState | null;
}

export type DiscoveryQueryIdState = "ok" | "candidate" | "stale" | "unknown" | "blocked" | "refused_by_policy";

/** X GraphQL query-id registry state (X row only). */
export interface DiscoveryQueryIdHealth {
  mode: "off" | "sentinel" | "auto";
  state: DiscoveryQueryIdState;
  active_source?: "pinned" | "bundle" | "mixed" | null;
  active_age_days?: number | null;
  last_check?: string | null;
}

export type DiscoveryRedditMethodState =
  | "ok" | "degraded" | "needs_probe" | "disabled" | "blocked" | "stale" | "unknown";

/** One Reddit method's own status row; methods are never merged. */
export interface DiscoveryRedditMethodHealth {
  method: "reddit_live_browser" | "reddit_live_gql" | "reddit_web" | "reddit_stream";
  label: string;
  state: DiscoveryRedditMethodState;
  reason: string | null;
  last_settled_day: string | null;
  /** coverage share of the last close poll, 0..1 */
  lanes: Partial<Record<"posts" | "comments", number>> | null;
  comments_scope: "threads_opened" | null;
  requests_today: number | null;
  cap: number | null;
}

export interface DiscoveryReportCounts {
  eligible: number;
  stored: number;
  exact: number;
  estimated: number;
  missing: number;
  reasons: Record<string, number>;
}

/** Newest durable daily report; unreadable counts are null (unknown), never zero. */
export interface DiscoveryDailyReportStatus {
  day: string;
  revision: number | null;
  /** "<source>/<method>" -> counts */
  per_source_method: Record<string, DiscoveryReportCounts> | null;
  complete: boolean | null;
}

export interface DiscoveryDoctorStatus {
  state: "PASS" | "WARN" | "FAIL" | "UNKNOWN";
  checked_at: string | null;
  failures: number | null;
  warnings: number | null;
}

/** Browser host: profile state and the top (at most 5) refused public hostnames. */
export interface DiscoveryBrowserHealth {
  relay_refusals: { host: string; count: number }[];
  profile_state: "ok" | "missing" | "policy_unsatisfied" | "unknown";
}

/** W8e2 health line, computed by the API; the web only formats it. */
export interface DiscoverySourceHealth {
  last_unit_at: string | null;
  paused: boolean;
  pause_reason: string | null;
  /** null while paused: owner action needed or state unreadable. */
  pause_until: string | null;
  collection_day: string;
  attempted: number | null;
  fetched: number | null;
  completeness_day: string;
  completeness_attempted: number | null;
  completeness_fetched: number | null;
  missing: number | null;
  missing_reasons: Record<string, number> | null;
  capped: number | null;
  newest_age_hours: number | null;
  budget_used: number | null;
  effective_budget: number | null;
  budget_spent: boolean | null;
  mode: "baseline" | "degraded" | null;
  expected_gap_s: number | null;
  stale: boolean | null;
  completeness: string;
  accounts_active: number | null;
  accounts_total: number | null;
  accounts: (DiscoveryAccountHealth | DiscoveryRedditAccountHealth)[];
  free_disk_bytes: number | null;
  clock_sync_age_seconds: number | null;
  /** X row only; absent while off and never checked. */
  queryids?: DiscoveryQueryIdHealth;
  /** Reddit row only; absent while no live method or Reddit account is configured. */
  methods?: DiscoveryRedditMethodHealth[];
}

/** T180: an eligible coin the daily Google Trends pull skips (no data, never a 0). */
export interface DiscoveryKeywordGap {
  symbol: string;
  reason: "no-trends-keyword";
  /** no-entry, no-keyword, skipped-unqualified or bad-file */
  detail: string;
}

/** T180: Google Trends keyword coverage over the eligible coins. */
export interface DiscoveryTrendsKeyword {
  eligible_size: number;
  with_keyword: number;
  missing: DiscoveryKeywordGap[];
}

/** Stage 2: a coin waking up in the daily Trends pulls; shown on the Sources panel only, never scored. */
export interface DiscoveryTrendsWatch {
  symbol: string;
  /** consecutive quiet-then-surge days; 30 is the file cap and reads "30+" */
  days_held: number;
}

/** One PC stream in the collector box (API `DiscoveryCollectorSource`): null values are unknown, never 0. */
export interface DiscoveryCollectorSource {
  /** Discovery source id: xsearch | reddit */
  id: string;
  label: string;
  /** false: the worker never wrote this source's state file */
  has_state: boolean;
  last_unit_at: string | null;
  paused: boolean | null;
  pause_reason: string | null;
  pause_until: string | null;
  stale: boolean | null;
  budget_used: number | null;
  effective_budget: number | null;
  sizing_day?: string | null;
  capacity_reads?: number | null;
  need_reads?: number | null;
  shortfall_reads?: number | null;
  backlog_reads?: number | null;
  /** Reddit: per-method state from the same reader as the row. */
  methods?: DiscoveryRedditMethodHealth[];
}

/** The attention collector process, read by the API from its heartbeat file; the web only formats it. */
export interface DiscoveryCollectorStatus {
  state: "running" | "stopped" | "never_started" | "unknown";
  reason: "" | "stopped_cleanly" | "heartbeat_stale" | "process_gone" | "no_heartbeat" | "unreadable";
  started_at: string | null;
  last_beat: string | null;
  /** seconds since last_beat, computed by the API */
  age_s: number | null;
  mode: "standalone" | "in_api" | null;
  version: string | null;
  running_sources: string[];
  sources: DiscoveryCollectorSource[];
  daily_report?: DiscoveryDailyReportStatus;
  doctor?: DiscoveryDoctorStatus;
  browser?: DiscoveryBrowserHealth;
}

export interface DiscoverySourcesResponse {
  as_of: string;
  universe_size: number;
  eligible_size: number;
  live_sources: number;
  total_sources: number;
  live_weight: number;
  newest: string | null;
  sources: DiscoverySourceRow[];
  trends_keyword?: DiscoveryTrendsKeyword | null;
  trends_watch?: DiscoveryTrendsWatch[] | null;
  /** standalone collector: absent from an older API, then shown as unknown */
  collector?: DiscoveryCollectorStatus | null;
  chart_health?: ChartHealth | null;
}

/** GET /api/narrative/discovery/history: shared by the coin and category payloads. */
interface DiscoveryHistoryBase {
  id: string;
  window: DiscoveryWindow;
  as_of: string;
  status: "ok" | "no-data";
  reason: string;
  min_history_days: number;
  /** Trigger floor: covered_weight below it is a thin day. */
  min_covered_weight: number;
  history_days: Record<string, number>;
  chart_health?: ChartHealth | null;
}

export interface DiscoveryHistoryDay {
  date: string;
  score: number;
  covered_weight: number;
  rising_weight: number;
  /** The stored per-day flag; the chart plots it as is and never recomputes it. */
  trigger: boolean;
  thin: boolean;
}

export interface DiscoveryCategoryDay {
  date: string;
  score: number;
  coins_used: number;
  triggered_count: number;
  /** 0..1 */
  triggered_share: number;
}

export interface DiscoveryCoinHistory extends DiscoveryHistoryBase {
  kind: "coin";
  days: DiscoveryHistoryDay[];
}

export interface DiscoveryCategoryHistory extends DiscoveryHistoryBase {
  kind: "category";
  days: DiscoveryCategoryDay[];
}

/** GET /api/narrative/discovery/price */
export interface DiscoveryPrice {
  symbol: string;
  window: DiscoveryWindow;
  status: "ok" | "no-data";
  last_date: string | null;
  days: { date: string; close: number }[];
}

/** What the table selected for the chart. */
export type DiscoverySelection = { kind: "coin"; symbol: string } | { kind: "category"; id: string; name: string };

export interface OnboardingSource {
  state: "name" | "pending" | "missing" | "none";
  value: string | null;
  reason: string;
}

export interface OnboardingCoin {
  symbol: string;
  state: "watching" | "member" | "inactive";
  days_in_top100: number;
  class: string;
  class_source: "owner" | "auto" | "confirmed";
  class_evidence: Record<string, unknown>;
  sources: Record<"wikipedia" | "trends" | "reddit_x", OnboardingSource>;
  pending: { source: string; reason: string; evidence?: Record<string, unknown> }[];
  proposal: { narrative: string; category: string; as_of?: string | null }[];
  /** Universe filter outcome, rank and Telegram review state (owner view 20-12-26); optional for older APIs. */
  filter?: "approved" | "rejected" | "not-in-snapshot";
  filter_reason?: string;
  rank?: number | null;
  days_in_universe?: number | null;
  telegram?: "rated" | "pending";
}

export interface OnboardingResponse {
  mode: "shadow" | "enforce";
  as_of: string | null;
  status: "ok" | "no-ledger" | "corrupt";
  probation_days: number;
  exit_band_rank: number;
  exit_days: number;
  universe_count?: number | null;
  coins: OnboardingCoin[];
}
