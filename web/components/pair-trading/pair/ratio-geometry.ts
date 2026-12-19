// Pure mapping from the server's ratio series (`times`, `values`, `gaps`) to drawing data on a UTC time scale
// (Phase 04 Step E2; AC-6). x is a fraction of the plot width, proportional to time, so a gap keeps its real width
// and the bars on either side keep their positions. Lines break at null; nothing is filled or bridged. The right
// axis (change since the anchor) exists only when `values[0]` (R_0) does. Numbers come from the server; this file
// only places and labels them.
import type { GapSpan } from "@/lib/types/pair-trading/pair";

export interface RatioPoint {
  i: number;
  ms: number;
  x: number;
  v: number | null;
}

export interface Tick {
  value: number;
  label: string;
}

export interface RatioGeometry {
  points: RatioPoint[];
  segments: RatioPoint[][];
  bands: { start: string; end: string; x0: number; x1: number }[];
  lo: number;
  hi: number;
  left: Tick[];
  right: Tick[] | null;
  /** `below`: the line rises after the anchor, so its label sits under the point, clear of the line. */
  anchor: { value: number; label: string; below: boolean } | null;
  /** JSON for `data-geometry` (E2E): x of every drawn point and of each band edge, and the per-bar x step. */
  summary: string;
}

/** Ratio level, five significant digits ("0.042356", "2.6613"). */
export function fmtRatio(v: number): string {
  return Number(v.toPrecision(5)).toString();
}

/** Signed percent with two decimals and a true minus sign ("+0.17%", "−28.61%"). */
export function fmtSignedPct(f: number): string {
  const p = f * 100;
  const s = Math.abs(p).toFixed(2);
  if (Number(s) === 0) return "0.00%";
  return `${p > 0 ? "+" : "−"}${s}%`;
}

function niceStep(raw: number): number {
  const mag = 10 ** Math.floor(Math.log10(raw));
  const r = raw / mag;
  return (r <= 1 ? 1 : r <= 2 ? 2 : r <= 2.5 ? 2.5 : r <= 5 ? 5 : 10) * mag;
}

function ticks(lo: number, hi: number, count = 5): number[] {
  if (!(hi > lo)) return [lo];
  const step = niceStep((hi - lo) / (count - 1));
  const out: number[] = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + step * 1e-9; v += step) out.push(Number(v.toPrecision(12)));
  return out;
}

export function ratioGeometry(times: string[], values: (number | null)[], gaps: GapSpan[]): RatioGeometry {
  const ms = times.map((t) => Date.parse(t));
  const t0 = ms[0] ?? 0;
  const span = ms.length > 1 ? ms[ms.length - 1] - t0 : 0;
  const xOf = (m: number) => (span > 0 ? (m - t0) / span : 0);
  const points = ms.map((m, i) => ({ i, ms: m, x: xOf(m), v: values[i] ?? null }));
  const segments: RatioPoint[][] = [];
  if (points.length > 1) {
    let run: RatioPoint[] = [];
    for (const p of points) {
      if (p.v === null) {
        if (run.length) segments.push(run);
        run = [];
      } else run.push(p);
    }
    if (run.length) segments.push(run);
  }
  const drawn = points.filter((p) => p.v !== null).map((p) => p.v as number);
  let lo = drawn.length ? Math.min(...drawn) : 0;
  let hi = drawn.length ? Math.max(...drawn) : 1;
  const pad = hi > lo ? (hi - lo) * 0.05 : Math.abs(hi) * 0.01 || 1;
  lo -= pad;
  hi += pad;
  const left = ticks(lo, hi).map((v) => ({ value: v, label: fmtRatio(v) }));
  const r0 = values[0] ?? null;
  const right = r0 !== null && r0 !== 0 ? left.map((t) => ({ value: t.value / r0 - 1, label: fmtSignedPct(t.value / r0 - 1) }))
    : null;
  const bands = gaps.map((g) => ({ start: g.start, end: g.end, x0: xOf(Date.parse(g.start)), x1: xOf(Date.parse(g.end)) }));
  const step = points.length > 1 ? points[1].x - points[0].x : 0;
  const summary = JSON.stringify({
    points: points.filter((p) => p.v !== null).map((p) => ({ t: times[p.i], x: p.x })),
    bands: bands.map((b) => ({ start: b.start, end: b.end, x0: b.x0, x1: b.x1 })),
    step,
  });
  return { points, segments, bands, lo, hi, left, right,
           anchor: r0 !== null ? { value: r0, label: `anchor ${fmtRatio(r0)}`, below: risesAfter(values, r0) } : null, summary };
}

/** Axis for the legs chart (each leg's change since the anchor): spans both legs and zero, padded 5%. */
export function legsAxis(changes: (number | null)[][]): { lo: number; hi: number } {
  const all = changes.flat().filter((v): v is number => v !== null);
  if (!all.length) return { lo: -0.05, hi: 0.05 };
  const lo = Math.min(0, ...all);
  const hi = Math.max(0, ...all);
  const pad = (hi - lo) * 0.05 || 0.01;
  return { lo: lo - pad, hi: hi + pad };
}

/** Whether the line runs above the anchor over the stretch its label covers (about the first eighth of the chart). */
function risesAfter(values: (number | null)[], r0: number): boolean {
  const near = values.slice(1, Math.max(2, Math.ceil(values.length / 8))).filter((v): v is number => v !== null);
  return near.length > 0 && near.reduce((a, v) => a + v, 0) / near.length > r0;
}
