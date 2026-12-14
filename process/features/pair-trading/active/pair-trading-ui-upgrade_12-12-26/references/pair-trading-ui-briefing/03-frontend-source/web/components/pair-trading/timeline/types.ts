// Display model of the Timeline swim lanes (Phase 07, CR-P07-6): lanes, sub-rows per coin and the plain-text
// wording of kinds, dates, date basis and sizes. Wording only; every figure comes from the server.
import { formatWhen } from "@/lib/pair-trading/format-value-state";
import {
  LANE_KINDS, type EventKind, type KindCoverage, type LaneHealth, type LaneId, type TimelineEvent, type TimelineRow,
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

/** Date basis told apart by outline: observed = filled, scheduled = solid outline, announced only = dashed. */
export type BasisStyle = "filled" | "solid" | "dashed";

export function basisStyle(ev: TimelineEvent): BasisStyle {
  if (ev.date_basis.includes("observed")) return "filled";
  if (ev.date_basis.includes("scheduled")) return "solid";
  return "dashed";
}

export const BASIS_PHRASE: Readonly<Record<BasisStyle, string>> = {
  filled: "observed",
  solid: "scheduled",
  dashed: "announced",
};

/** A span event (vote period, month or quarter date) is drawn across its dates; everything else is a point. */
export function isSpan(ev: TimelineEvent): boolean {
  const r = ev.record;
  return r.end !== null && (r.kind === "governance-vote" || r.date_precision === "month" || r.date_precision === "quarter");
}

function quarter(iso: string): string {
  const m = Number(iso.slice(5, 7));
  return `${iso.slice(0, 4)}-Q${Math.floor((m - 1) / 3) + 1}`;
}

export function dateText(ev: TimelineEvent): string {
  const r = ev.record;
  if (r.date_precision === "month") return `${r.start.slice(0, 7)} (date: month)`;
  if (r.date_precision === "quarter") return `${quarter(r.start)} (date: quarter)`;
  if (r.date_precision === "day") return r.start.slice(0, 10);
  if (r.end) return `${formatWhen(r.start)} to ${formatWhen(r.end)}`;
  return formatWhen(r.start);
}

export function sizeText(ev: TimelineEvent): string | null {
  const r = ev.record;
  if (r.kind !== "unlock") return null;
  const s = r.size;
  if (!s || s.value === null) return "size unavailable";
  return `${s.value.toFixed(2)}% of circulating supply`;
}

export function rowLabel(row: TimelineRow, sourceLabel: (id: string) => string): string {
  if (row.coin_id === null) return `market-wide · ${sourceLabel(row.source_id ?? "")}`;
  return row.symbol ?? row.coin_id;
}

export function markName(ev: TimelineEvent, who: string): string {
  const r = ev.record;
  const size = sizeText(ev);
  const revised = r.revision ? `, revised: ${r.revision}` : "";
  return `${KIND_PHRASE[r.kind]}, ${dateText(ev)}, ${who}, ${BASIS_PHRASE[basisStyle(ev)]}${size ? `, ${size}` : ""}${revised}`;
}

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
