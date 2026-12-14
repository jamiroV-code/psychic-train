import { getJson } from "@/lib/api/pair-trading/client";
import type { CollectionResponse } from "@/lib/types/pair-trading/collection";

/** GET /api/pair-trading/collection: stored bars per source and interval, conversion coverage, budget use and the
 *  collector state. */
export function fetchCollection(): Promise<CollectionResponse> {
  return getJson<CollectionResponse>("/api/pair-trading/collection");
}
