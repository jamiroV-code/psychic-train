// The Phase 07 wording on v1 `TimelineEvent`s, kept only while the page, ledger, inspector and lanes still read v1
// events (Timetable v2 Slice 1b steps 8 and 9 remove this file).
import { formatWhen } from "@/lib/pair-trading/format-value-state";
import type { TimelineEvent } from "@/lib/types/pair-trading/timeline";
import { BASIS_PHRASE, KIND_PHRASE, LANE_LABEL, type BasisStyle } from "@/components/pair-trading/timeline/types";

export { BASIS_PHRASE, KIND_PHRASE, LANE_LABEL };
export type { LaneModel, SubRow } from "@/components/pair-trading/timeline/types";

export function basisStyle(ev: TimelineEvent): BasisStyle {
  if (ev.date_basis.includes("observed")) return "filled";
  if (ev.date_basis.includes("scheduled")) return "solid";
  return "dashed";
}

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

export function markName(ev: TimelineEvent, who: string): string {
  const r = ev.record;
  const size = sizeText(ev);
  const revised = r.revision ? `, revised: ${r.revision}` : "";
  return `${KIND_PHRASE[r.kind]}, ${dateText(ev)}, ${who}, ${BASIS_PHRASE[basisStyle(ev)]}${size ? `, ${size}` : ""}${revised}`;
}
