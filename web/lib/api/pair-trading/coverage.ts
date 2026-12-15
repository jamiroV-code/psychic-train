import { getJson } from "@/lib/api/pair-trading/client";
import type { CoverageResponse } from "@/lib/types/pair-trading/coverage";

/** GET /api/pair-trading/coverage (PT-UI-2c1): per coin, stored of expected bars per interval against retention,
 *  supply curation and the governance space; per headline family, stored items over the retention window. */
export function fetchCoverage(signal?: AbortSignal): Promise<CoverageResponse> {
  return getJson<CoverageResponse>("/api/pair-trading/coverage", signal);
}
