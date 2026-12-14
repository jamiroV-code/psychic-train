import { getJson } from "@/lib/api/pair-trading/client";
import type { EvidenceResponse, TimelineQuery, TimelineResponse } from "@/lib/types/pair-trading/timeline";

/** GET /api/pair-trading/timeline: dated events per coin on one axis with per-kind coverage and the three counts.
 *  Store reads only. Legs are sent only as a pair; `kinds` narrows the composition on the server (counts too). */
export function getTimeline(q: TimelineQuery = {}): Promise<TimelineResponse> {
  const params = new URLSearchParams();
  if (q.start && q.end) {
    params.set("start", q.start);
    params.set("end", q.end);
  }
  if (q.long && q.short) {
    params.set("long", q.long);
    params.set("short", q.short);
  }
  if (q.narr?.length) params.set("narr", q.narr.join(","));
  if (q.kinds?.length) params.set("kinds", q.kinds.join(","));
  const qs = params.toString();
  return getJson<TimelineResponse>(`/api/pair-trading/timeline${qs ? `?${qs}` : ""}`);
}

/** GET /api/pair-trading/evidence: five blocks per leg, each with items or a stated reason. */
export function getEvidence(long: string, short: string): Promise<EvidenceResponse> {
  const params = new URLSearchParams({ long, short });
  return getJson<EvidenceResponse>(`/api/pair-trading/evidence?${params.toString()}`);
}
