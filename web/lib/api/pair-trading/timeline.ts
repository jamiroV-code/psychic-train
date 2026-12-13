import { getJson } from "@/lib/api/pair-trading/client";
import type {
  EventKind, EvidenceResponse, LedgerPage, TimelineEventsResponse, TimelineQuery, TimelineResponse, TimelineResponseV2,
} from "@/lib/types/pair-trading/timeline";

/** Most ids one `/timeline/events` request may carry (the server's `MAX_EVENT_IDS`). */
export const MAX_EVENT_IDS = 200;

function queryParams(q: TimelineQuery): URLSearchParams {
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
  return params;
}

function withQuery(path: string, params: URLSearchParams): string {
  const qs = params.toString();
  return `${path}${qs ? `?${qs}` : ""}`;
}

/** GET /api/pair-trading/timeline: columnar event stubs over the whole query range, with rows, coverage, lane
 *  health and the counts (Timetable v2). Legs are sent only as a pair. */
export function getTimeline(q: TimelineQuery = {}, signal?: AbortSignal): Promise<TimelineResponseV2> {
  return getJson<TimelineResponseV2>(withQuery("/api/pair-trading/timeline", queryParams(q)), signal);
}

/** The Phase 07 page's v1 request, kept only until the page moves to v2 (Slice 1b step 8 removes it). */
export function getTimelineV1(q: TimelineQuery & { kinds?: EventKind[] } = {}): Promise<TimelineResponse> {
  const params = queryParams(q);
  if (q.kinds?.length) params.set("kinds", q.kinds.join(","));
  return getJson<TimelineResponse>(withQuery("/api/pair-trading/timeline", params));
}

/** GET /api/pair-trading/timeline/events: full detail of up to 200 events; an id the index no longer holds comes
 *  back in `missing_ids`. */
export function getTimelineEvents(ids: readonly string[], signal?: AbortSignal): Promise<TimelineEventsResponse> {
  if (!ids.length || ids.length > MAX_EVENT_IDS) {
    throw new RangeError(`between 1 and ${MAX_EVENT_IDS} event ids per request, got ${ids.length}`);
  }
  return getJson<TimelineEventsResponse>(
    withQuery("/api/pair-trading/timeline/events", new URLSearchParams({ ids: ids.join(",") })), signal);
}

/** GET /api/pair-trading/timeline/ledger: one page (100) of event ids in date order over the query range. */
export function getTimelineLedger(q: TimelineQuery, page: number, signal?: AbortSignal): Promise<LedgerPage> {
  const params = queryParams(q);
  params.set("sort", "date");
  params.set("dir", "asc");
  params.set("page", String(page));
  return getJson<LedgerPage>(withQuery("/api/pair-trading/timeline/ledger", params), signal);
}

/** GET /api/pair-trading/evidence: five blocks per leg, each with items or a stated reason. */
export function getEvidence(long: string, short: string): Promise<EvidenceResponse> {
  const params = new URLSearchParams({ long, short });
  return getJson<EvidenceResponse>(`/api/pair-trading/evidence?${params.toString()}`);
}
