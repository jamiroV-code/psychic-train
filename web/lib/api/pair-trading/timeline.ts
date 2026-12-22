import { COMPUTED_TIMEOUT_MS, apiUrl, getJson } from "@/lib/api/pair-trading/client";
import type {
  AlignBy, EventStudyResponse, EvidenceResponse, LedgerDir, LedgerPage, LedgerSort, Orient, StudyPreset, StudySubject,
  TimelineEventsResponse, TimelineQuery, TimelineResponseV2,
} from "@/lib/types/pair-trading/timeline";
import type { ContextQuery, ContextSeriesResponse } from "@/lib/types/pair-trading/timeline-context";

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
  if (q.scope && q.scope !== "all" && q.long && q.short) params.set("scope", q.scope);
  if (q.news === "all") params.set("news", "all");
  if (q.span_h && q.span_h !== 48) params.set("span_h", String(q.span_h));
  if (q.asof) params.set("asof", q.asof);
  return params;
}

function withQuery(path: string, params: URLSearchParams): string {
  const qs = params.toString();
  return `${path}${qs ? `?${qs}` : ""}`;
}

/** GET /api/pair-trading/timeline: columnar event stubs over the whole query range, with rows, coverage, lane
 *  health and the counts (Timetable v2). Legs are sent only as a pair; `asof` only when "as known on" is set. */
export function getTimeline(q: TimelineQuery = {}, signal?: AbortSignal): Promise<TimelineResponseV2> {
  return getJson<TimelineResponseV2>(withQuery("/api/pair-trading/timeline", queryParams(q)), signal);
}

/** GET /api/pair-trading/timeline/events: full detail of up to 200 events as known at `asof` (live when null); an id
 *  the index no longer holds comes back in `missing_ids`. */
export function getTimelineEvents(ids: readonly string[], signal?: AbortSignal,
                                  asof: string | null = null): Promise<TimelineEventsResponse> {
  if (!ids.length || ids.length > MAX_EVENT_IDS) {
    throw new RangeError(`between 1 and ${MAX_EVENT_IDS} event ids per request, got ${ids.length}`);
  }
  const params = new URLSearchParams({ ids: ids.join(",") });
  if (asof) params.set("asof", asof);
  return getJson<TimelineEventsResponse>(withQuery("/api/pair-trading/timeline/events", params), signal);
}

/** The ledger's order and filters (frozen 7.3, TT-73): sorted on the server by date, coin or kind; facets as
 *  `name:value`. The client never re-sorts a page. */
export interface LedgerOptions {
  sort: LedgerSort;
  dir: LedgerDir;
  facets: readonly string[];
  /** Slice 6: the footprint columns' alignment and orientation (sent only when not the default). */
  align_by?: AlignBy;
  orient?: Orient;
}
export const LEDGER_DEFAULT: LedgerOptions = { sort: "date", dir: "asc", facets: [] };

function footprintParams(params: URLSearchParams, align_by?: AlignBy, orient?: Orient) {
  if (align_by && align_by !== "effective_at") params.set("align_by", align_by);
  if (orient && orient !== "long_minus_short") params.set("orient", orient);
}

/** The event-aligned view's settings (frozen 5.4); defaults are left out of the request. */
export interface StudyOptions {
  subject: StudySubject;
  preset: StudyPreset;
  align_by: AlignBy;
  orient: Orient;
  include_day: boolean;
  known_after: boolean;
  facets: readonly string[];
}
export const STUDY_DEFAULT: StudyOptions = {
  subject: "pair", preset: "7d_14d", align_by: "effective_at", orient: "long_minus_short", include_day: false,
  known_after: false, facets: [],
};
/** The scan's small multiples line events up by when they became known: most events are only recorded after they
 *  took effect, so aligning them by effective time (and leaving those out) would leave every panel empty. */
export const SCAN_STUDY_DEFAULT: StudyOptions = { ...STUDY_DEFAULT, align_by: "known_at" };

/** GET /api/pair-trading/timeline/study: the cohort of the ledger's selection, each path rebased at its t0, with the
 *  per-offset n, missing, median and quartiles computed on the server. */
export function getTimelineStudy(q: TimelineQuery, opts: StudyOptions = STUDY_DEFAULT,
                                 signal?: AbortSignal): Promise<EventStudyResponse> {
  const params = queryParams(q);
  if (opts.subject !== "pair") params.set("subject", opts.subject);
  if (opts.preset !== "7d_14d") params.set("preset", opts.preset);
  footprintParams(params, opts.align_by, opts.orient);
  if (opts.include_day) params.set("include_day", "true");
  if (opts.known_after) params.set("known_after", "true");
  if (opts.facets.length) params.set("facets", opts.facets.join(","));
  return getJson<EventStudyResponse>(withQuery("/api/pair-trading/timeline/study", params), signal);
}

export type ExportFormat = "csv" | "json" | "parquet";

/** The download link of the research export (frozen 5.6): the same filters as the view, built and hashed on the
 *  server; the browser only follows the link. */
export function timelineExportUrl(q: TimelineQuery, format: ExportFormat,
                                  opts: { tf?: string; align_by?: AlignBy; orient?: Orient; hedge?: string;
                                          z_fit?: string; anchor?: string | null; preset?: StudyPreset } = {}): string {
  const params = queryParams(q);
  params.set("format", format);
  if (opts.tf) params.set("tf", opts.tf);
  footprintParams(params, opts.align_by, opts.orient);
  if (opts.hedge && opts.hedge !== "unit") params.set("hedge", opts.hedge);
  if (opts.z_fit && opts.z_fit !== "same") params.set("z_fit", opts.z_fit);
  if (opts.anchor) params.set("anchor", opts.anchor);
  if (opts.preset && opts.preset !== "7d_14d") params.set("preset", opts.preset);
  return apiUrl(withQuery("/api/pair-trading/timeline/export", params));
}

/** GET /api/pair-trading/timeline/ledger: one page (100) of event ids in server order over `q`'s range (the visible
 *  window's days by default, frozen 7.3). */
export function getTimelineLedger(q: TimelineQuery, page: number, signal?: AbortSignal,
                                  opts: LedgerOptions = LEDGER_DEFAULT): Promise<LedgerPage> {
  const params = queryParams(q);
  params.set("sort", opts.sort);
  params.set("dir", opts.dir);
  params.set("page", String(page));
  if (opts.facets.length) params.set("facets", opts.facets.join(","));
  footprintParams(params, opts.align_by, opts.orient);
  return getJson<LedgerPage>(withQuery("/api/pair-trading/timeline/ledger", params), signal);
}

/** GET /api/pair-trading/timeline/context: one calendar tile (ISO week at 1h, month at 4h, quarter at 1d) of the
 *  L1 and L1b channels (Timetable v2 Slice 2, frozen 7.2). Defaults are left out of the request. */
export function getTimelineContext(q: ContextQuery, tile: string, signal?: AbortSignal): Promise<ContextSeriesResponse> {
  const params = new URLSearchParams({ channels: q.channels.join(","), tf: q.tf, tile });
  if (q.anchor) params.set("anchor", q.anchor);
  if (q.long && q.short) {
    params.set("long", q.long);
    params.set("short", q.short);
  }
  if (q.z_l !== 60) params.set("z_l", String(q.z_l));
  if (q.c_l !== 20) params.set("c_l", String(q.c_l));
  if (q.hedge !== "unit") params.set("hedge", q.hedge);
  if (q.z_fit !== "same") params.set("z_fit", q.z_fit);
  if (q.asof) params.set("asof", q.asof);
  return getJson<ContextSeriesResponse>(`/api/pair-trading/timeline/context?${params.toString()}`, signal);
}

/** GET /api/pair-trading/evidence: five blocks per leg, each with items or a stated reason. */
export function getEvidence(long: string, short: string): Promise<EvidenceResponse> {
  const params = new URLSearchParams({ long, short });
  return getJson<EvidenceResponse>(`/api/pair-trading/evidence?${params.toString()}`, { timeoutMs: COMPUTED_TIMEOUT_MS });
}
