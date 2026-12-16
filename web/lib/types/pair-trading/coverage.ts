// Mirror of the `/coverage` models in api/models/pair_trading/collection.py (PT-UI-2c1, D-P2c-2 to D-P2c-4).
import type { FetchedInterval } from "@/lib/types/pair-trading/collection";
import type { SourceStatus } from "@/lib/types/pair-trading/common";
import type { FamilySourceState, ScreenEventFamily } from "@/lib/types/pair-trading/screen";
import type { CurationState, ScheduleCoverage } from "@/lib/types/pair-trading/supply";

/** One interval of a coin's primary series, from its series summary. Missing is `null`, never 0. */
export interface CoinIntervalBars {
  interval: FetchedInterval;
  source_id: string;
  state: "ok" | "not-collected-yet";
  first_bar: string | null;
  last_bar: string | null;
  stored: number | null;
  expected: number | null;
  /** `null` for 1d (kept without limit). */
  retention_days: number | null;
  gap_count: number | null;
}

export interface CoinSupply {
  source_id: string;
  coverage: ScheduleCoverage;
  curation: CurationState;
}

export type CoverageCoinState = "ok" | "no-market-data-source" | "identity-unverified" | "not-collected-yet";
export type GovernanceMapState = "mapped" | "not-mapped" | "map-unreadable";

export interface CoverageCoin {
  coin_id: string | null;
  symbol: string;
  state: CoverageCoinState;
  source_id: string | null;
  market: string | null;
  intervals: CoinIntervalBars[];
  /** `null`: the coin is not in the newest supply manifest. */
  supply: CoinSupply | null;
  governance: GovernanceMapState;
}

export interface CoverageFamily {
  family: ScreenEventFamily;
  sources: string[];
  states: FamilySourceState[];
  counted: boolean;
  /** `null` when `counted` is false, never 0. */
  count: number | null;
}

export interface CoverageResponse {
  generated_at: string;
  sources: SourceStatus[];
  coins: CoverageCoin[];
  headline_families: CoverageFamily[];
  window_from: string;
  window_to: string;
}
