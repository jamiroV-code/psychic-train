// Display model of the Timeline swim lanes: the drawn event (`TimetableEvent`, Timetable v2), its lanes and sub-rows
// per coin, and the plain-text wording of kinds, dates, date basis and sizes. Wording only; every figure comes from
// the server. The Phase 07 `buildLanes` stays for the Pair page's compact view, which still reads v1 rows.
import { formatWhen } from "@/lib/pair-trading/format-value-state";
import {
  BASIS_BIT, LANE_KINDS, STUB_FLAG, type DatePrecision, type EventKind, type KindCoverage, type LaneHealth, type LaneId,
  type TimelineEvent, type TimelineRow,
} from "@/lib/types/pair-trading/timeline";

export const LANE_LABEL: Readonly<Record<LaneId, string>> = {
  conditions: "conditions context",
  headlines: "headlines",
  governance: "governance",
  supply: "supply",
};

export const KIND_PHRASE: Readonly<Record<EventKind, string>> = {
  unlock: "unlock",
  listing: "listing",
  delisting: "delisting",
  "governance-vote": "governance vote",
  "market-wide": "market-wide notice",
};

/** One drawn event: the stub's columns plus its row's label (`who`) and accessible name, both built once per
 *  response (DF-3). `endMs` is the drawn end: a day-dated end runs to the last second of its day. */
export interface TimetableEvent {
  id: string;
  kind: EventKind;
  startMs: number;
  endMs: number | null;
  exactEnd: boolean;          // the end is an instant (a vote period), printed in the date text
  prec: DatePrecision;
  basis: number;              // BASIS_BIT mask
  scale: number | null;       // unlock draw scale, [0, 1]
  sizePct: number | null;     // unlock size, percent of circulating supply
  flags: number;              // STUB_FLAG bits
  who: string;
  name: string;
  /** The copy of a both-legs item drawn on the other leg's row (TT-33); the ledger and the inspector use the id. */
  mirror?: boolean;
}

/** A mark's key: its id, or `<id>#both` for the both-legs copy on the other leg's row (one id, two marks). */
export function markKey(ev: Pick<TimetableEvent, "id" | "mirror">): string {
  return ev.mirror ? `${ev.id}#both` : ev.id;
}

export interface TimetableRow {
  key: string;
  lane: LaneId;
  label: string;
  pinned: "long" | "short" | null;
  events: TimetableEvent[];
  coverage: KindCoverage[];
}

export interface TimetableLane {
  id: LaneId;
  health: LaneHealth | null;
  rows: TimetableRow[];
}

/** Date basis told apart by outline: observed = filled, scheduled = solid outline, announced only = dashed. */
export type BasisStyle = "filled" | "solid" | "dashed";

export function basisStyle(ev: Pick<TimetableEvent, "basis">): BasisStyle {
  if (ev.basis & BASIS_BIT.observed) return "filled";
  if (ev.basis & BASIS_BIT.scheduled) return "solid";
  return "dashed";
}

export const BASIS_PHRASE: Readonly<Record<BasisStyle, string>> = {
  filled: "observed",
  solid: "scheduled",
  dashed: "announced",
};

/** A span event (vote period, month or quarter date) is drawn across its dates; everything else is a point. */
export function isSpan(ev: TimetableEvent): boolean {
  return ev.endMs !== null && (ev.kind === "governance-vote" || ev.prec === "month" || ev.prec === "quarter");
}

const iso = (ms: number) => new Date(ms).toISOString();

export function dateText(ev: TimetableEvent): string {
  const start = iso(ev.startMs);
  if (ev.prec === "month") return `${start.slice(0, 7)} (date: month)`;
  if (ev.prec === "quarter") return `${start.slice(0, 4)}-Q${Math.floor((Number(start.slice(5, 7)) - 1) / 3) + 1} (date: quarter)`;
  if (ev.prec === "day") return start.slice(0, 10);
  if (ev.endMs !== null && ev.exactEnd) return `${formatWhen(start)} to ${formatWhen(iso(ev.endMs))}`;
  return formatWhen(start);
}

export function sizeText(ev: TimetableEvent): string | null {
  if (ev.kind !== "unlock") return null;
  return ev.sizePct === null ? "size unavailable" : `${ev.sizePct.toFixed(2)}% of circulating supply`;
}

export const isRevised = (ev: TimetableEvent) => (ev.flags & STUB_FLAG.revised) !== 0;

export function rowLabel(row: Pick<TimelineRow, "coin_id" | "symbol" | "source_id">, sourceLabel: (id: string) => string): string {
  if (row.coin_id === null) return `market-wide · ${sourceLabel(row.source_id ?? "")}`;
  return row.symbol ?? row.coin_id;
}

/** The accessible name: kind, date, coin, basis, size, and "revised" (the change itself is in the inspector). */
export function markName(ev: Omit<TimetableEvent, "name" | "who">, who: string): string {
  const e = ev as TimetableEvent;
  const size = sizeText(e);
  return `${KIND_PHRASE[e.kind]}, ${dateText(e)}, ${who}, ${BASIS_PHRASE[basisStyle(e)]}${size ? `, ${size}` : ""}${
    isRevised(e) ? ", revised" : ""}`;
}

/** The short text drawn next to a mark: the coarse date, the size and "revised". */
export function markLabel(ev: TimetableEvent): string {
  return [ev.prec === "month" || ev.prec === "quarter" ? `date: ${ev.prec}` : null, sizeText(ev),
          isRevised(ev) ? "revised" : null].filter(Boolean).join(" · ");
}

/** The readout's name of an event: kind, date and coin. */
export function shortName(ev: TimetableEvent): string {
  return `${KIND_PHRASE[ev.kind]}, ${dateText(ev)}, ${ev.who}`;
}

// --- Phase 07 lanes from v1 rows (the Pair page's compact view) -------------------------------------------------

export interface SubRow {
  key: string;
  lane: LaneId;
  label: string;
  pinned: "long" | "short" | null;
  events: TimelineEvent[];
  coverage: KindCoverage[];
}

export interface LaneModel {
  id: LaneId;
  health: LaneHealth | null;
  rows: SubRow[];
}

/** One sub-row per coin inside each lane (legs pinned first, as the server orders them); market-wide rows join
 *  the headlines lane. A pinned leg keeps its sub-row even when it has no event in that lane. */
export function buildLanes(rows: TimelineRow[], marketRows: TimelineRow[], lanes: LaneHealth[], shown: readonly LaneId[],
                           kinds: readonly EventKind[], sourceLabel: (id: string) => string,
                           { legsOnly = false }: { legsOnly?: boolean } = {}): LaneModel[] {
  const health = new Map(lanes.map((l) => [l.lane, l]));
  return shown.filter((id) => id === "conditions" || LANE_KINDS[id].some((k) => kinds.includes(k))).map((id) => {
    const want = LANE_KINDS[id];
    const pool = id === "headlines" && !legsOnly ? [...rows, ...marketRows] : rows;
    const sub: SubRow[] = [];
    for (const row of pool) {
      if (legsOnly && !row.pinned) continue;
      const events = row.events.filter((e) => want.includes(e.record.kind));
      if (!events.length && !row.pinned) continue;
      sub.push({ key: `${id}:${row.row_id}`, lane: id, label: rowLabel(row, sourceLabel), pinned: row.pinned, events,
                 coverage: row.coverage.filter((c) => want.includes(c.kind)) });
    }
    return { id, health: health.get(id) ?? null, rows: sub };
  });
}
