// Mirror of api/models/pair_trading/universe.py: /section, /universe, /identity.
import type { SourceStatus, Sourced, ValueState } from "@/lib/types/pair-trading/common";

export type MarketStatus = "verified" | "unverified" | "none" | "legacy";

export interface Evidence {
  method: "venue-field" | "venue-announcement" | "third-party-mapping" | "owner-check" | "price-consistency" | null;
  ref: string;
  checked_at: string | null;
}

export interface ListingStart {
  date: string | null;
  at: string | null;
  basis: "venue-onboard-field" | "venue-announcement" | "unknown";
}

export interface Market {
  source_id: string;
  market: string;
  kind: "perp" | "spot";
  quote: "USDT" | "USDC" | "USD";
  multiplier: number;
  status: MarketStatus;
  evidence: Evidence;
  listing_start: ListingStart;
  valid_from: string | null;
  valid_to: string | null;
  flags: string[];
}

export interface LineageRow {
  prior_symbol: string;
  change: "rename" | "redenomination";
  ratio: number | null;
  effective_date: string | null;
  evidence: Evidence;
}

export interface UniverseMarket {
  source_id: string;
  label: string;
  kind: "perp" | "spot" | null;
  state: ValueState;
  registry_status: MarketStatus | null;
  market: string | null;
  quote: string | null;
  multiplier: number | null;
}

export interface UniverseCoin {
  coin_id: string | null;
  symbol: string;
  name: Sourced<string>;
  market_cap_rank: number;
  narratives: string[];
  primary_narrative: string | null;
  unassigned: boolean;
  price_source: Sourced<string>;
  markets: UniverseMarket[];
  lineage: LineageRow[];
}

export interface UniverseNarrative {
  id: string;
  name: string;
  count: number;
}

export interface SourceCoverage {
  source_id: string;
  label: string;
  verified: number;
  unverified: number;
  absent: number;
  total: number;
}

export interface Parity {
  narrative_eligible_count: number;
  count: number;
  match: boolean;
  reason: string;
}

export interface UniverseResponse {
  generated_at: string;
  sources: SourceStatus[];
  as_of: Sourced<string>;
  narratives_as_of: Sourced<string>;
  count: number;
  coins: UniverseCoin[];
  narratives: UniverseNarrative[];
  coverage_by_source: SourceCoverage[];
  parity: Parity;
}

export interface SectionResponse {
  generated_at: string;
  sources: SourceStatus[];
  universe_as_of: Sourced<string>;
  eligible_count: Sourced<number>;
  identity_status: "proposed" | "reviewed";
  /** The shell's one-line headline count (PT-UI-2a D-P2-7), computed in Python. */
  headlines_24h: HeadlineCount;
}

/** Items stored in `(window_start, window_end]` by `first_seen_at`, every lane; a failure is a named state with a
 *  null value, never 0. */
export interface HeadlineCount {
  stored: Sourced<number>;
  window_start: string;
  window_end: string;
  lanes_collected: number;
  lanes_approved: number;
}

/** A registry row with its state; `market` and `multiplier` are null unless the row is verified. */
export interface IdentityMarket {
  source_id: string;
  label: string;
  state: ValueState;
  registry_status: MarketStatus;
  kind: "perp" | "spot";
  quote: "USDT" | "USDC" | "USD";
  market: string | null;
  multiplier: number | null;
  evidence: Evidence;
  listing_start: ListingStart;
  valid_from: string | null;
  valid_to: string | null;
  flags: string[];
}

export interface IdentityResponse {
  generated_at: string;
  sources: SourceStatus[];
  coin_id: string | null;
  symbol: string;
  name: Sourced<string>;
  alt_ids: string[];
  identity_status: "proposed" | "reviewed";
  markets: IdentityMarket[];
  lineage: LineageRow[];
}
