// Display model of the Timeline swim lanes: the drawn event (`TimetableEvent`, Timetable v2), its lanes and sub-rows
// per coin, and the plain-text wording of kinds, dates, date basis and sizes. Wording only; every figure comes from
// the server. The Phase 07 `buildLanes` stays for the Pair page's compact view, which still reads v1 rows.
import { formatWhen } from "@/lib/pair-trading/format-value-state";
import {
  BASIS_BIT, LANE_KINDS, STUB_FLAG, type DatePrecision, type EventKind, type KindCoverage, type LaneHealth, type LaneId,
  type PlannedLine, type TimelineEvent, type TimelineRow,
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
  "official-notice": "official notice",
  news: "news",
  "protocol-release": "protocol release",
  "security-advisory": "security advisory",
  "service-incident": "service incident",
};

/** The kind as the name says it: an unlock names its curated kind when the server flags one (TT-44, TT-43). */
export function kindPhrase(ev: Pick<TimetableEvent, "kind" | "flags">): string {
  if (ev.kind === "unlock" && ev.flags & STUB_FLAG.one_off) return "one-off unlock";
  if (ev.kind === "unlock" && ev.flags & STUB_FLAG.step_change) return "step-change unlock";
  return KIND_PHRASE[ev.kind];
}

/** The drawn shape per kind (frozen 3.5, 3.7; TT-40, TT-44): colour is the leg only, so the shape carries the kind.
 *  A month or quarter date is a bracket whatever its kind. */
export type MarkShape =
  | "diamond" | "diamond-stem" | "circle" | "square" | "tick" | "tick-round" | "dot" | "hexagon" | "ring" | "bar"
  | "bracket";

export function markShape(ev: Pick<TimetableEvent, "kind" | "flags" | "prec">): MarkShape {
  if (ev.prec === "month" || ev.prec === "quarter") return "bracket";
  switch (ev.kind) {
    case "unlock": return ev.flags & STUB_FLAG.one_off ? "diamond-stem" : "diamond";
    case "listing": return "circle";
    case "delisting": return "square";
    case "market-wide": return "tick";
    case "official-notice": return "tick-round";
    case "news": return "dot";
    case "protocol-release": return "hexagon";
    case "security-advisory": return "ring";
    case "service-incident": case "governance-vote": return "bar";
  }
}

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

/** Scheduled lines drawn at once (frozen 3.9, D-C-4); the rest in view read "+N scheduled". */
export const SCHEDULED_MAX = 8;

/** A scheduled line's label (frozen 3.9): "scheduled · unlock · ARB · 2026-12-16". A date, never a countdown (TT-46). */
export function scheduledText(p: Pick<PlannedLine, "kind" | "symbol" | "coin_id" | "at" | "prec">): string {
  const date = p.prec === "month" ? p.at.slice(0, 7)
    : p.prec === "quarter" ? `${p.at.slice(0, 4)}-Q${Math.floor((Number(p.at.slice(5, 7)) - 1) / 3) + 1}` : p.at.slice(0, 10);
  return `scheduled · ${p.kind === "unlock" ? "unlock" : "vote ends"} · ${p.symbol ?? p.coin_id} · ${date}`;
}

/** A running incident (frozen 3.5): its end is not known yet; it is drawn to the range end with an arrow. */
export const isOpenEnd = (ev: Pick<TimetableEvent, "flags">) => (ev.flags & STUB_FLAG.open_end) !== 0;

/** A span event (vote period, service incident, month or quarter date) is drawn across its dates; everything else is
 *  a point. An incident without an end is a span to the range end (open end). */
export function isSpan(ev: TimetableEvent): boolean {
  if (ev.kind === "service-incident") return ev.endMs !== null || isOpenEnd(ev);
  return ev.endMs !== null && (ev.kind === "governance-vote" || ev.prec === "month" || ev.prec === "quarter");
}

const iso = (ms: number) => new Date(ms).toISOString();

export function dateText(ev: TimetableEvent): string {
  const start = iso(ev.startMs);
  if (ev.prec === "month") return `${start.slice(0, 7)} (date: month)`;
  if (ev.prec === "quarter") return `${start.slice(0, 4)}-Q${Math.floor((Number(start.slice(5, 7)) - 1) / 3) + 1} (date: quarter)`;
  if (ev.prec === "day") return start.slice(0, 10);
  if (ev.endMs !== null && ev.exactEnd) return `${formatWhen(start)} to ${formatWhen(iso(ev.endMs))}`;
  if (isOpenEnd(ev)) return `${formatWhen(start)}, no end stated yet`;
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
  return `${kindPhrase(e)}, ${dateText(e)}, ${who}, ${BASIS_PHRASE[basisStyle(e)]}${size ? `, ${size}` : ""}${
    e.flags & STUB_FLAG.both_legs ? ", concerns both legs" : ""}${isRevised(e) ? ", revised" : ""}`;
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
