import { getJson } from "@/lib/api/pair-trading/client";
import type {
  SupplyCoverageResponse,
  SupplyEvidenceResponse,
  SupplyRevisionsResponse,
  SupplyUnlocksResponse,
} from "@/lib/types/pair-trading/supply";

/** GET /api/pair-trading/supply/unlocks?coin=: one coin's archived unlock schedule with the four size measures. */
export function fetchSupplyUnlocks(symbol: string): Promise<SupplyUnlocksResponse> {
  return getJson<SupplyUnlocksResponse>(`/api/pair-trading/supply/unlocks?coin=${encodeURIComponent(symbol)}`);
}

/** GET /api/pair-trading/supply/unlocks/revisions?coin=: changes between archived days and the days not covered. */
export function fetchSupplyRevisions(symbol: string): Promise<SupplyRevisionsResponse> {
  return getJson<SupplyRevisionsResponse>(
    `/api/pair-trading/supply/unlocks/revisions?coin=${encodeURIComponent(symbol)}`);
}

/** GET /api/pair-trading/supply/coverage: schedule coverage and curation reason per coin. */
export function fetchSupplyCoverage(): Promise<SupplyCoverageResponse> {
  return getJson<SupplyCoverageResponse>("/api/pair-trading/supply/coverage");
}

/** GET /api/pair-trading/supply/evidence?coin=: dated borrow sample, treasury holdings, families not built. */
export function fetchSupplyEvidence(symbol: string): Promise<SupplyEvidenceResponse> {
  return getJson<SupplyEvidenceResponse>(`/api/pair-trading/supply/evidence?coin=${encodeURIComponent(symbol)}`);
}
