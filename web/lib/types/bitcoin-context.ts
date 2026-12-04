import type { ChartHealth } from "@/lib/types/screener";

export interface EvidenceFactor {
  id: string; label: string; weight: number; value: number | null; raw_value: number | null;
  unit: string; status: string; reason: string | null; data_day: string | null;
  measurement_dates: Record<string, string>;
  lag_days: number | null; description: string; contribution: number | null;
  availability_basis: "first_seen" | "modeled_lag";
}
export interface EvidenceHistoryPoint {
  data_day: string; score: number | null; status: string; reason: string | null;
  profile: string; expected_weight: number; available_weight: number;
  availability_basis: "first_seen" | "modeled_lag";
}
export interface BitcoinEvidence extends EvidenceHistoryPoint {
  source_id: string; algorithm: string; method_hash: string; semantic_digest: string;
  evaluated_at: string; fresh_until?: string | null; components: EvidenceFactor[];
  provenance: { id: string; provider: string; version: string; unit: string;
    metadata: Record<string, unknown>; data_day?: string | null; first_seen_at?: string | null }[];
}
export interface ComparisonPoint {
  data_day: string; score: number | null; status: "ok" | "unavailable"; reason: string | null;
  btc_price_usd: number | null; missing_factors: string[]; primary_missing_factors: string[];
}
export interface ComparisonHistory {
  schema: 1; profile: "core-13"; label: string; expected_weight: 7.71;
  availability_basis: "modeled_lag"; method_hash: string;
  included_factors: { id: string; label: string; weight: number }[];
  excluded_factors: { id: string; label: string; weight: number }[];
  price_source: { provider: string; unit: "USD"; description: string };
  rows: ComparisonPoint[];
}
export interface BitcoinContextResponse {
  status: string; reason: string | null; evidence: BitcoinEvidence | null;
  history: EvidenceHistoryPoint[]; last_valid: EvidenceHistoryPoint | null;
  collected_at: string | null; comparison: ComparisonHistory | null;
  chart_health?: ChartHealth | null;
}
