// Timetable v2 fixtures: the Phase 07 fixture (`fixtures.ts`) as the v2 server would serve it (stubs in its date
// order: effective time, ties by id; day-dated ends at their midnight), the matching `/timeline/events` and
// `/timeline/ledger` answers, and a large seeded response for the DOM-budget and linear-time checks.
import { toMs } from "@/components/pair-trading/timeline/layout";
import { timeline } from "./fixtures";
import { rng } from "./prng";
import {
  EVENT_KINDS, STUB_FLAG, type DatePrecision, type EventKind, type LedgerPage, type TimelineEvent, type TimelineEventsResponse,
  type TimelineEventV2, type TimelineResponse, type TimelineResponseV2, type TimelineRow, type TimelineRowV2,
} from "@/lib/types/pair-trading/timeline";

const PRECS: DatePrecision[] = ["instant", "day", "month", "quarter"];
const KIND_CODES = Object.fromEntries(EVENT_KINDS.map((k, i) => [String(i), k])) as Record<string, EventKind>;
const PREC_CODES = Object.fromEntries(PRECS.map((p, i) => [String(i), p])) as Record<string, DatePrecision>;
const BITS = { announced: 1, scheduled: 2, observed: 4 } as const;

const rowV2 = ({ events: _events, ...row }: TimelineRow): TimelineRowV2 => row;

/** The store's retention cutoff as the server serves it: 90 days before `generated_at`. */
export const retainedFrom = (generatedAt: string) =>
  new Date(Date.parse(generatedAt) - 90 * 86_400_000).toISOString().replace(".000Z", "Z");

/** The v1 response's events as v2 stubs, with every other field carried over. */
export function toV2(v1: TimelineResponse, over: Partial<TimelineResponseV2> = {}): TimelineResponseV2 {
  const all: { e: TimelineEvent; row: number; market?: boolean }[] = [];
  v1.rows.forEach((r, k) => r.events.forEach((e) => all.push({ e, row: k })));
  v1.market_wide_rows.forEach((r, k) => r.events.forEach((e) => all.push({ e, row: k, market: true })));
  const start = (e: TimelineEvent) => toMs(e.record.start);
  all.sort((a, b) => start(a.e) - start(b.e) || (a.e.record.id < b.e.record.id ? -1 : 1));
  const col = <T,>(f: (x: { e: TimelineEvent; row: number; market?: boolean }) => T) => all.map(f);
  return {
    range: v1.range, kinds: v1.kinds, scope: "all", news: "legs", families: [], tf: "1d", asof: null,
    rows: v1.rows.map(rowV2), market_wide_rows: v1.market_wide_rows.map(rowV2), counts: v1.counts,
    lane_health: v1.lanes, draw_scale_limits: v1.draw_scale_limits, kind_codes: KIND_CODES, prec_codes: PREC_CODES,
    stubs: {
      id: col(({ e }) => e.record.id),
      kind: col(({ e }) => EVENT_KINDS.indexOf(e.record.kind)),
      row: col(({ row }) => row),
      start_ms: col(({ e }) => start(e)),
      end_ms: col(({ e }) => (e.record.end ? toMs(e.record.end) : null)),
      known_ms: col(({ e }) => start(e)),
      prec: col(({ e }) => PRECS.indexOf(e.record.date_precision)),
      basis: col(({ e }) => e.date_basis.reduce((m, b) => m | BITS[b], 0)),
      scale: col(({ e }) => e.draw_scale),
      size_pct: col(({ e }) => e.record.size?.value ?? null),
      flags: col(({ e, market }) => (e.record.revision ? STUB_FLAG.revised : 0) | (market ? STUB_FLAG.market_row : 0)),
    },
    snapshot_gen: 1, index_as_of: v1.generated_at, generated_at: v1.generated_at, sources: v1.sources,
    chart_health: v1.chart_health, headlines_retained_from: retainedFrom(v1.generated_at), emission_segments: [],
    planned: [], ...over,
  };
}

/** Every v1 event of the response by id. */
export function eventsOf(v1: TimelineResponse): Map<string, TimelineEvent> {
  return new Map([...v1.rows, ...v1.market_wide_rows].flatMap((r) => r.events.map((e) => [e.record.id, e] as const)));
}

/** `/timeline/events` for `ids`: the v1 content plus the v2 instants; an unknown id is missing. */
export function eventsAnswer(v1: TimelineResponse, ids: readonly string[], gen = 1): TimelineEventsResponse {
  const known = eventsOf(v1);
  const items: TimelineEventV2[] = ids.flatMap((id) => {
    const e = known.get(id);
    return e ? [{ ...e, effective_at: e.record.start, known_at: e.record.start, announced_at: e.record.announced_at,
                  publish_lag_s: null, publish_lag_reason: null, notice_s: 0, known_after_event: false, revisions: [] }] : [];
  });
  return { snapshot_gen: gen, index_as_of: v1.generated_at, asof: null, items, missing_ids: ids.filter((id) => !known.has(id)),
           generated_at: v1.generated_at, sources: v1.sources };
}

/** `/timeline/ledger` page `page` (1-based) over the stub order, `size` ids a page. */
export function ledgerAnswer(v2: TimelineResponseV2, page: number, size = 100): LedgerPage {
  const ids = v2.stubs.id;
  const pages = Math.max(1, Math.ceil(ids.length / size));
  return { snapshot_gen: v2.snapshot_gen, index_as_of: v2.index_as_of, range: v2.range, kinds: v2.kinds, scope: "all",
           asof: null, sort: "date", dir: "asc", page, page_size: size, pages, total: ids.length, in_window: ids.length,
           ids: ids.slice((page - 1) * size, page * size), facet_counts: {}, generated_at: v2.generated_at, sources: v2.sources };
}

export const timelineV2 = (over: Partial<TimelineResponseV2> = {}) => toV2(timeline(), over);

/** `n` events over `rowCount` coin rows across 731 days (unlocks, listings, votes, month dates), seeded. */
export function bigTimeline(n: number, rowCount: number, seed = 11): TimelineResponseV2 {
  const r = rng(seed);
  const from = Date.parse("2025-12-01T00:00:00Z");
  const to = from + 731 * 86_400_000;
  const rows: TimelineRowV2[] = Array.from({ length: rowCount }, (_, k) => ({
    row_id: `coin-${k}`, coin_id: `coin-${k}`, symbol: `C${k}`, source_id: null, pinned: k === 0 ? "long" : k === 1 ? "short" : null,
    coverage: (["unlock", "listing", "delisting", "governance-vote"] as const).map((kind) => ({
      kind, state: "ok", note: "events-in-range", reason: null, covered_from: "2025-12-01", covered_to: "2027-12-01",
      unavailable_since: null, gaps: [] })),
  }));
  const ev = Array.from({ length: n }, (_, i) => {
    const kind = r.pick(["unlock", "listing", "delisting", "governance-vote"] as const);
    const start = Math.floor(r.uniform(from, to) / 60_000) * 60_000;
    const prec: DatePrecision = kind === "unlock" ? (r.next() < 0.1 ? "month" : "day") : "instant";
    const end = kind === "governance-vote" ? start + r.int(1, 10) * 86_400_000 : prec === "month" ? start + 27 * 86_400_000 : null;
    return { id: `e${i}`, kind, row: r.int(0, rowCount - 1), start, end, prec, size: kind === "unlock" ? r.uniform(0.01, 3) : null };
  }).sort((a, b) => a.start - b.start || (a.id < b.id ? -1 : 1));
  return {
    range: { start: "2025-12-01", end: "2027-12-01", default: false, max_days: 731 },
    kinds: [...EVENT_KINDS], scope: "all", news: "legs", families: [], tf: "1d", asof: null, rows, market_wide_rows: [],
    counts: { coins_shown: rowCount, coins_with_schedule_nothing_in_range: 0, coins_without_schedule_source: 0,
              coins_schedule_source_unavailable: 0, hidden_by_filter: 0, total: rowCount },
    lane_health: (["conditions", "headlines", "governance", "supply"] as const).map((lane) => ({
      lane, kinds: [], state: "ok", reason: null, as_of: null })),
    draw_scale_limits: { measure: "pct_circulating", lower_pct: 0.05, upper_pct: 50 },
    kind_codes: KIND_CODES, prec_codes: PREC_CODES,
    stubs: {
      id: ev.map((e) => e.id), kind: ev.map((e) => EVENT_KINDS.indexOf(e.kind)), row: ev.map((e) => e.row),
      start_ms: ev.map((e) => e.start), end_ms: ev.map((e) => e.end), known_ms: ev.map((e) => e.start),
      prec: ev.map((e) => PRECS.indexOf(e.prec)), basis: ev.map(() => BITS.scheduled), scale: ev.map((e) => (e.size === null ? null : 0.5)),
      size_pct: ev.map((e) => e.size), flags: ev.map(() => 0),
    },
    snapshot_gen: 1, index_as_of: "2026-12-09T12:00:00Z", generated_at: "2026-12-09T12:00:00Z", sources: [], chart_health: null,
    headlines_retained_from: retainedFrom("2026-12-09T12:00:00Z"), emission_segments: [], planned: [],
  };
}
