import { getJson } from "@/lib/api/pair-trading/client";
import type { HeadlinesQuery, HeadlinesResponse } from "@/lib/types/pair-trading/headlines";

/** GET /api/pair-trading/headlines: stored headlines per lane, the source rows and, for an empty coin list, its
 *  named state. Store reads only; the request never calls a source. */
export function fetchHeadlines(q: HeadlinesQuery = {}, signal?: AbortSignal): Promise<HeadlinesResponse> {
  const params = new URLSearchParams();
  if (q.lane) params.set("lane", q.lane);
  if (q.coin) params.set("coin", q.coin);
  if (q.long && q.short) {
    params.set("long", q.long);
    params.set("short", q.short);
  }
  if (q.hide_roundups) params.set("hide_roundups", "true");
  const qs = params.toString();
  return getJson<HeadlinesResponse>(`/api/pair-trading/headlines${qs ? `?${qs}` : ""}`, signal);
}
