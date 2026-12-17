// Timetable v2 stubs on the client (Slice 1b): the columnar `EventStubs` decoded once per response into typed arrays,
// one `TimetableEvent` per stub with its row's label and accessible name built in one pass per row (DF-3), and the
// lanes and sub-rows assembled from them with the layer filter applied here, never on the server (DF-6).
import { DAY_MS, toMs } from "@/components/pair-trading/timeline/layout";
import {
  markName, rowLabel, type LaneModel, type TimetableEvent, type TimetableLane, type TimetableRow,
} from "@/components/pair-trading/timeline/types";
import {
  BASIS_BIT, LANE_KINDS, STUB_FLAG, type DatePrecision, type EventKind, type LaneId, type TimelineEvent,
  type TimelineResponseV2, type TimelineRowV2,
} from "@/lib/types/pair-trading/timeline";

/** The stub columns as typed arrays; `NaN` stands for a missing end, scale or size. */
export interface DecodedStubs {
  n: number;
  ids: string[];
  kind: Uint8Array;
  row: Int32Array;
  start: Float64Array;
  end: Float64Array;
  prec: Uint8Array;
  basis: Uint8Array;
  scale: Float64Array;
  size: Float64Array;
  flags: Uint16Array;          // STUB_FLAG bits reach 2048 (Slice 4); 8 bits dropped inside_1d and up
  kinds: EventKind[];          // code -> kind
  precs: DatePrecision[];      // code -> precision
}

const nullable = (xs: (number | null)[]) => Float64Array.from(xs, (v) => (v === null ? NaN : v));

function codes<T>(table: Record<string, T>): T[] {
  const out: T[] = [];
  for (const [code, value] of Object.entries(table)) out[Number(code)] = value;
  return out;
}

export function decodeStubs(r: TimelineResponseV2): DecodedStubs {
  const s = r.stubs;
  return {
    n: s.id.length, ids: s.id, kind: Uint8Array.from(s.kind), row: Int32Array.from(s.row), start: Float64Array.from(s.start_ms),
    end: nullable(s.end_ms), prec: Uint8Array.from(s.prec), basis: Uint8Array.from(s.basis), scale: nullable(s.scale),
    size: nullable(s.size_pct), flags: Uint16Array.from(s.flags), kinds: codes(r.kind_codes), precs: codes(r.prec_codes),
  };
}

/** The accessible-name builder behind an object, so a test can count its calls (TT-15, DF-3). */
export const naming = { markName };

/** A day-dated end (month, quarter or day precision) is drawn to the last second of its day; an instant as is. */
function drawnEnd(endMs: number, prec: DatePrecision): number {
  return prec === "instant" ? endMs : endMs + DAY_MS - 1000;
}

export interface TimetableEvents {
  byId: Map<string, TimetableEvent>;
  coinRows: TimetableEvent[][];      // per index of `rows`, stub (date) order
  marketRows: TimetableEvent[][];    // per index of `market_wide_rows`
  order: TimetableEvent[];           // every event, stub order
}

/** One `TimetableEvent` per stub. Each row's label is built once and every event's name once (n calls). */
export function buildEvents(r: TimelineResponseV2, d: DecodedStubs, sourceLabel: (id: string) => string): TimetableEvents {
  const coinIdx: number[][] = r.rows.map(() => []);
  const marketIdx: number[][] = r.market_wide_rows.map(() => []);
  for (let i = 0; i < d.n; i++) (d.flags[i] & STUB_FLAG.market_row ? marketIdx : coinIdx)[d.row[i]]?.push(i);
  const order: TimetableEvent[] = new Array(d.n);
  const byId = new Map<string, TimetableEvent>();
  const makeRow = (row: TimelineRowV2, idx: number[]) => {
    const who = rowLabel(row, sourceLabel);
    return idx.map((i) => {
      const prec = d.precs[d.prec[i]];
      const base = {
        id: d.ids[i], kind: d.kinds[d.kind[i]], startMs: d.start[i],
        endMs: Number.isNaN(d.end[i]) ? null : drawnEnd(d.end[i], prec), exactEnd: prec === "instant", prec,
        basis: d.basis[i], scale: Number.isNaN(d.scale[i]) ? null : d.scale[i],
        sizePct: Number.isNaN(d.size[i]) ? null : d.size[i], flags: d.flags[i],
      };
      const ev: TimetableEvent = { ...base, who, name: naming.markName(base, who) };
      order[i] = ev;
      byId.set(ev.id, ev);
      return ev;
    });
  };
  return {
    coinRows: r.rows.map((row, k) => makeRow(row, coinIdx[k])),
    marketRows: r.market_wide_rows.map((row, k) => makeRow(row, marketIdx[k])),
    order: order.filter(Boolean),
    byId,
  };
}

/** One sub-row per coin inside each shown lane (legs pinned first, as the server orders `rows`); market-wide rows
 *  join the headlines lane. A pinned leg keeps its sub-row even when it has no event in that lane. A both-legs item
 *  (`STUB_FLAG.both_legs`) sits on one leg's row in the stubs; it is also drawn on the other leg's row, as a copy
 *  marked `mirror` (frozen 8.1, TT-33), and stays one item in the ledger. */
export function assembleLanes(r: TimelineResponseV2, ev: TimetableEvents, shown: readonly LaneId[],
                              sourceLabel: (id: string) => string): TimetableLane[] {
  const health = new Map(r.lane_health.map((l) => [l.lane, l]));
  const legRow = (leg: "long" | "short") => r.rows.findIndex((row) => row.pinned === leg);
  const legs = [legRow("long"), legRow("short")];
  const mirrored = r.rows.map(() => [] as TimetableEvent[]);
  if (legs[0] >= 0 && legs[1] >= 0) {
    for (const [from, to] of [[legs[0], legs[1]], [legs[1], legs[0]]]) {
      for (const e of ev.coinRows[from]) {
        if (e.flags & STUB_FLAG.both_legs) mirrored[to].push({ ...e, mirror: true });
      }
    }
  }
  return shown.map((id) => {
    const want: readonly EventKind[] = LANE_KINDS[id];
    const rows: TimetableRow[] = [];
    const add = (row: TimelineRowV2, events: TimetableEvent[]) => {
      const mine = events.filter((e) => want.includes(e.kind));
      if (!mine.length && !row.pinned) return;
      rows.push({ key: `${id}:${row.row_id}`, lane: id, label: rowLabel(row, sourceLabel), pinned: row.pinned, events: mine,
                  coverage: row.coverage.filter((c) => want.includes(c.kind)) });
    };
    if (id !== "conditions") {
      r.rows.forEach((row, k) => add(row, mirrored[k].length
        ? [...ev.coinRows[k], ...mirrored[k]].sort((a, b) => a.startMs - b.startMs) : ev.coinRows[k]));
      if (id === "headlines") r.market_wide_rows.forEach((row, k) => add(row, ev.marketRows[k]));
    }
    return { id, health: health.get(id) ?? null, rows };
  });
}

/** A Phase 07 event (the Pair page's `/evidence` rows) as a drawn event. */
export function eventFromV1(e: TimelineEvent, who: string): TimetableEvent {
  const r = e.record;
  const basis = (e.date_basis.includes("announced") ? BASIS_BIT.announced : 0)
    | (e.date_basis.includes("scheduled") ? BASIS_BIT.scheduled : 0) | (e.date_basis.includes("observed") ? BASIS_BIT.observed : 0);
  const base = {
    id: r.id, kind: r.kind, startMs: toMs(r.start), endMs: r.end ? toMs(r.end, true) : null,
    exactEnd: r.date_precision === "instant", prec: r.date_precision, basis, scale: e.draw_scale,
    sizePct: r.size?.value ?? null,
    flags: (r.revision ? STUB_FLAG.revised : 0) | (r.coin_id === null ? STUB_FLAG.market_row : 0),
  };
  return { ...base, who, name: naming.markName(base, who) };
}

/** Phase 07 lanes (v1 rows) as Timetable lanes. */
export function lanesFromV1(lanes: readonly LaneModel[]): TimetableLane[] {
  return lanes.map((l) => ({
    id: l.id, health: l.health,
    rows: l.rows.map((row) => ({ ...row, events: row.events.map((e) => eventFromV1(e, row.label)) })),
  }));
}
