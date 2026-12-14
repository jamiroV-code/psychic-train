import { getJson } from "@/lib/api/pair-trading/client";
import type { IdentityResponse, SectionResponse, UniverseResponse } from "@/lib/types/pair-trading/universe";

/** GET /api/pair-trading/section: list date, count and every source's status. */
export function fetchSection(): Promise<SectionResponse> {
  return getJson<SectionResponse>("/api/pair-trading/section");
}

/** GET /api/pair-trading/universe: the coin list with per-source identity states. */
export function fetchUniverse(): Promise<UniverseResponse> {
  return getJson<UniverseResponse>("/api/pair-trading/universe");
}

/** GET /api/pair-trading/identity?symbol=: one coin's registry rows with evidence and lineage. */
export function fetchIdentity(symbol: string): Promise<IdentityResponse> {
  return getJson<IdentityResponse>(`/api/pair-trading/identity?symbol=${encodeURIComponent(symbol)}`);
}
