// Display geometry for the Timeline swim lanes (Phase 07, CR-P07-6). Pure functions on positions only (C-10):
// no count, coverage, size or `draw_scale` is computed here; those come from the server.
import { scaleUtc, type ScaleTime } from "d3-scale";
import { formatWhen } from "@/lib/pair-trading/format-value-state";
import type { CoverageNote, KindCoverage } from "@/lib/types/pair-trading/timeline";

export const DAY_MS = 86_400_000;
export const CLUSTER_PX = 26;
export const TRACK_GAP_PX = 2;
export const PAN_STEP = 0.25;

export type Preset = "7D" | "30D" | "90D" | "180D" | "All";
export const PRESETS: readonly Preset[] = ["7D", "30D", "90D", "180D", "All"];
const PRESET_DAYS: Readonly<Record<Exclude<Preset, "All">, number>> = { "7D": 7, "30D": 30, "90D": 90, "180D": 180 };

/** A time window in epoch milliseconds, `from` < `to`. */
export interface Win {
  from: number;
  to: number;
}

/** ISO date or date-time to epoch ms (UTC). A bare date is its midnight, or the last second of the day as an end. */
export function toMs(iso: string, end = false): number {
  if (/^\d{4}-\d{2}-\d{2}$/.test(iso)) {
    const t = Date.parse(`${iso}T00:00:00Z`);
    return end ? t + DAY_MS - 1000 : t;
  }
  return Date.parse(iso);
}

export function isoDate(ms: number): string {
  return new Date(ms).toISOString().slice(0, 10);
}

/** The same width, shifted inside the span; a window wider than the span becomes the span. */
export function clampWindow(w: Win, span: Win): Win {
  const width = w.to - w.from;
  if (width >= span.to - span.from) return { ...span };
  if (w.from < span.from) return { from: span.from, to: span.from + width };
  if (w.to > span.to) return { from: span.to - width, to: span.to };
  return { ...w };
}

export function presetWindow(p: Preset, today: number, span: Win): Win {
  if (p === "All") return { ...span };
  const half = (PRESET_DAYS[p] * DAY_MS) / 2;
  return clampWindow({ from: today - half, to: today + half }, span);
}

export function panWindow(w: Win, dir: -1 | 1, span: Win): Win {
  const step = (w.to - w.from) * PAN_STEP * dir;
  return clampWindow({ from: w.from + step, to: w.to + step }, span);
}

export function zoomWindow(w: Win, dir: "in" | "out", span: Win, center = (w.from + w.to) / 2): Win {
  const width = Math.min(span.to - span.from, Math.max(DAY_MS, (w.to - w.from) * (dir === "in" ? 0.5 : 2)));
  return clampWindow({ from: center - width / 2, to: center + width / 2 }, span);
}

export function centerOn(w: Win, ms: number, span: Win): Win {
  const half = (w.to - w.from) / 2;
  return clampWindow({ from: ms - half, to: ms + half }, span);
}

export function makeScale(w: Win, width: number): ScaleTime<number, number> {
  return scaleUtc().domain([new Date(w.from), new Date(w.to)]).range([0, width]);
}

export interface PointMark {
  id: string;
  x: number;
}

export interface Cluster {
  ids: string[];
  xs: number[];
  anchor: number;
  x: number;
}

/** Anchor-bounded 1D clustering: a cluster starts at its leftmost mark and takes the next marks while they lie
 *  within `radius` px of that anchor. No single-linkage chaining: a long run of close marks splits into clusters
 *  no wider than `radius`. The badge sits at the mean of its members. */
export function clusterPoints(points: readonly PointMark[], radius = CLUSTER_PX): Cluster[] {
  const sorted = [...points].sort((a, b) => a.x - b.x || (a.id < b.id ? -1 : 1));
  const out: Cluster[] = [];
  for (const p of sorted) {
    const last = out.at(-1);
    if (last && p.x - last.anchor <= radius) {
      last.ids.push(p.id);
      last.xs.push(p.x);
    } else {
      out.push({ ids: [p.id], xs: [p.x], anchor: p.x, x: p.x });
    }
  }
  for (const c of out) c.x = c.xs.reduce((a, b) => a + b, 0) / c.xs.length;
  return out;
}

export interface Interval {
  id: string;
  x0: number;
  x1: number;
}

/** Sweep-line interval packing: by start, each interval takes the first track whose last end lies at least `gap` px
 *  before it, else a new track. No two intervals on one track overlap. */
export function packIntervals(items: readonly Interval[], gap = TRACK_GAP_PX): { track: Record<string, number>; tracks: number } {
  const sorted = [...items].sort((a, b) => a.x0 - b.x0 || a.x1 - b.x1 || (a.id < b.id ? -1 : 1));
  const ends: number[] = [];
  const track: Record<string, number> = {};
  for (const it of sorted) {
    let t = ends.findIndex((end) => end + gap <= it.x0);
    if (t === -1) {
      t = ends.length;
      ends.push(it.x1);
    } else {
      ends[t] = it.x1;
    }
    track[it.id] = t;
  }
  return { track, tracks: ends.length };
}

export const NOTE_PHRASE: Readonly<Record<CoverageNote, string>> = {
  "events-in-range": "events in range",
  "no-event-in-range": "no event in range",
  "partly-covered": "partly covered",
  "not-covered": "not covered",
  "collection-gap": "collection gap",
  "no-unlock-schedule-in-source": "no unlock schedule in the source",
  "schedule-has-no-events": "schedule has no events",
  "no-governance-source": "no governance source for this coin",
  "governance-space-unverified": "governance space unverified",
  "not-collected-yet": "not collected yet",
  "source-unavailable": "source unavailable",
};

/** The coverage phrase for one kind on one row, with its covered span when part of the range is outside it. */
export function coverageLabel(c: KindCoverage): string {
  const base = NOTE_PHRASE[c.note];
  if (c.note === "partly-covered" && c.covered_from && c.covered_to) {
    return `covered ${formatWhen(c.covered_from).slice(0, 10)} to ${formatWhen(c.covered_to).slice(0, 10)}; not covered outside`;
  }
  if (c.state === "source-unavailable" && c.unavailable_since) return `source unavailable since ${c.unavailable_since.slice(0, 10)}`;
  return base;
}

export interface GapSegment {
  from: number;
  to: number;
  label: string;
  tone: "uncovered" | "gap" | "unavailable";
}

const WHOLE: readonly CoverageNote[] = ["not-covered", "no-unlock-schedule-in-source", "no-governance-source",
  "governance-space-unverified", "not-collected-yet", "source-unavailable"];

/** The parts of `range` this coverage does not speak for, each with its phrase (drawn as a dashed line over a
 *  neutral band, never as 0). */
export function gapSegments(c: KindCoverage, range: Win): GapSegment[] {
  if (!c.covered_from || !c.covered_to) {
    if (!WHOLE.includes(c.note)) return [];
    return [{ from: range.from, to: range.to, label: NOTE_PHRASE[c.note],
              tone: c.note === "source-unavailable" ? "unavailable" : "uncovered" }];
  }
  const a = toMs(c.covered_from);
  const b = toMs(c.covered_to, true);
  const out: GapSegment[] = [];
  if (a > range.to || b < range.from) {
    return [{ from: range.from, to: range.to, label: "not covered", tone: "uncovered" }];
  }
  if (a > range.from) out.push({ from: range.from, to: a, label: "not covered", tone: "uncovered" });
  for (const g of c.gaps) {
    out.push({ from: toMs(g.start), to: toMs(g.end), label: `collection gap ${g.start.slice(0, 10)} to ${g.end.slice(0, 10)}`,
               tone: "gap" });
  }
  if (b < range.to) {
    out.push(c.state === "source-unavailable"
      ? { from: b, to: range.to, label: `source unavailable${c.unavailable_since ? ` since ${c.unavailable_since.slice(0, 10)}` : ""}`,
          tone: "unavailable" }
      : { from: b, to: range.to, label: "not covered", tone: "uncovered" });
  }
  return out;
}

/** Merge segments with the same phrase and tone that overlap or touch, so each contiguous stretch is named once. */
export function mergeGapSegments(segs: readonly GapSegment[]): GapSegment[] {
  const sorted = [...segs].sort((a, b) => a.from - b.from || a.to - b.to);
  const out: GapSegment[] = [];
  for (const s of sorted) {
    const prev = out.findLast((o) => o.label === s.label && o.tone === s.tone);
    if (prev && s.from <= prev.to) prev.to = Math.max(prev.to, s.to);
    else out.push({ ...s });
  }
  return out.sort((a, b) => a.from - b.from || a.to - b.to);
}

/** A pixel box: [x0, x1) by [y0, y1). */
export interface Box {
  x0: number;
  x1: number;
  y0: number;
  y1: number;
}

const LABEL_CHAR_PX = 6.2;
const LABEL_PAD_PX = 10;
const LABEL_GAP_PX = 4;

/** Rendered width estimate of an 11 px label (padding included); generous so a label never runs past its box. */
export function textWidth(text: string): number {
  return Math.ceil(text.length * LABEL_CHAR_PX) + LABEL_PAD_PX;
}

function hits(a: Box, b: Box): boolean {
  return a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;
}

export type LabelSide = "right" | "left" | "hidden";

/** Greedy left-to-right placement of mark labels: right of the mark, else left, else hidden (shown on hover/focus).
 *  A placed label stays inside [0, width] and overlaps no mark (its own excepted) and no other placed label. */
export function placeMarkLabels(asks: readonly { key: string; anchor: Box; w: number }[], marks: readonly Box[], width: number):
  { side: Record<string, LabelSide>; boxes: Box[] } {
  const side: Record<string, LabelSide> = {};
  const boxes: Box[] = [];
  for (const a of [...asks].sort((p, q) => p.anchor.x0 - q.anchor.x0)) {
    const { y0, y1 } = a.anchor;
    const right = { x0: a.anchor.x1 + LABEL_GAP_PX, x1: a.anchor.x1 + LABEL_GAP_PX + a.w, y0, y1 };
    const left = { x0: a.anchor.x0 - LABEL_GAP_PX - a.w, x1: a.anchor.x0 - LABEL_GAP_PX, y0, y1 };
    const free = (b: Box) => b.x0 >= 0 && b.x1 <= width && !marks.some((m) => m !== a.anchor && hits(m, b))
      && !boxes.some((o) => hits(o, b));
    const pick = free(right) ? "right" : free(left) ? "left" : "hidden";
    side[a.key] = pick;
    if (pick !== "hidden") boxes.push(pick === "right" ? right : left);
  }
  return { side, boxes };
}

/** The left edge of the first free stretch of a gap segment that fits a `w` px label at rows y0..y1, or null. */
export function placeGapLabel(seg: { x0: number; x1: number }, w: number, y0: number, y1: number, taken: readonly Box[]):
  number | null {
  const inBand = taken.filter((t) => t.y0 < y1 && y0 < t.y1);
  const starts = [seg.x0 + LABEL_GAP_PX, ...inBand.map((t) => t.x1 + LABEL_GAP_PX)].sort((a, b) => a - b);
  for (const x of starts) {
    if (x < seg.x0 + LABEL_GAP_PX || x + w > seg.x1 - LABEL_GAP_PX) continue;
    const b = { x0: x, x1: x + w, y0, y1 };
    if (!inBand.some((t) => hits(t, b))) return x;
  }
  return null;
}
