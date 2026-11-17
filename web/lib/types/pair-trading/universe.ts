// Mirror of api/models/pair_trading/universe.py: /section, /universe, /identity.
import type { SourceStatus, Sourced, ValueState } from "@/lib/types/pair-trading/common";

export type MarketStatus = "verified" | "unverified" | "none" | "legacy";

export interface Evidence {
  method: "venue-field" | "venue-announcement" | "third-party-mapping" | "owner-check" | null;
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
  eligible_count: number;
  identity_status: "proposed" | "reviewed";
}

export interface IdentityMarket {
  source_id: string;
  label: string;
  state: ValueState;
  row: Market;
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
