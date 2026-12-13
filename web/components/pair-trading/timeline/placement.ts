// Mark placement (frozen 9.4), ported from `references/prototypes/pava_proto.py` (revision 2.1). Per sub-row, at each
// zoom commit and on new data, over all the row's points in the query range, in pixels of the committed scale:
// bounded-span clustering with radius levels, unconstrained PAVA placement with spacing D, a displacement cap that
// raises the levels of a violating block, and a leader tick for a target moved more than 1 px. Positions depend only
// on the row's points and the zoom, so panning and tile loads never change them (TT-9). Geometry only.

export const D = 30;                          // target 28 px + 2 px gap
export const CAP = D / 2;                     // 15 px displacement cap
export const RADII = [26, 40, 60] as const;   // 60 = 2D is the ceiling (frozen 9.4 step 4)
export const MAX_ROUNDS = 12;
export const LEADER_MIN_PX = 1;
export const SPAN_GAP_PX = 4;
const TOP = RADII.length - 1;
const EPS = 1e-9;

/** One target: the points `first..last` (indices into the sorted input) drawn at `y`, their span midpoint `x`. */
export interface PlacedTarget {
  first: number;
  last: number;
  x: number;
  y: number;
  radius: number;
  displaced: boolean;         // |y − x| > 1 px: a leader tick joins the target to its true x
}

export interface RowLayout {
  targets: PlacedTarget[];
  rounds: number;             // clustering rounds used (1 when no block broke the cap)
}

/** Isotonic (non-decreasing) least-squares fit of `c`, O(n), by the Pool Adjacent Violators Algorithm. Returns the
 *  fitted values and, per fitted block, its first and last index. */
export function pavaBlocks(c: ArrayLike<number>): { z: Float64Array; starts: Int32Array; ends: Int32Array; count: number } {
  const n = c.length;
  const vals = new Float64Array(n);
  const wts = new Float64Array(n);
  const starts = new Int32Array(n);
  const ends = new Int32Array(n);
  let top = 0;
  for (let i = 0; i < n; i++) {
    vals[top] = c[i];
    wts[top] = 1;
    starts[top] = i;
    ends[top] = i;
    top++;
    while (top > 1 && vals[top - 2] > vals[top - 1]) {
      const w = wts[top - 2] + wts[top - 1];
      vals[top - 2] = (vals[top - 2] * wts[top - 2] + vals[top - 1] * wts[top - 1]) / w;
      wts[top - 2] = w;
      ends[top - 2] = ends[top - 1];
      top--;
    }
  }
  const z = new Float64Array(n);
  for (let b = 0; b < top; b++) z.fill(vals[b], starts[b], ends[b] + 1);
  return { z, starts, ends, count: top };
}

/** min Σ (y_i − x_i)² subject to y_i − y_{i−1} ≥ D, no bounds: with z_i = y_i − iD this is isotonic regression of
 *  c_i = x_i − iD. `centres` ascending. */
export function place(centres: ArrayLike<number>): { y: Float64Array; starts: Int32Array; ends: Int32Array; count: number } {
  const n = centres.length;
  const c = new Float64Array(n);
  for (let i = 0; i < n; i++) c[i] = centres[i] - i * D;
  const { z, starts, ends, count } = pavaBlocks(c);
  for (let i = 0; i < n; i++) z[i] += i * D;
  return { y: z, starts, ends, count };
}

export interface Clusters {
  first: Int32Array;
  last: Int32Array;
  centre: Float64Array;
  radius: Float64Array;
  count: number;
}

/** Greedy bounded-span clustering, left to right. A cluster's radius is the largest level radius among its members;
 *  the next point joins when it lies within max(cluster radius, its own radius) of the anchor. Span ≤ radius, so
 *  there is no chaining; points at different levels merge. */
export function cluster(xs: ArrayLike<number>, level: ArrayLike<number>): Clusters {
  const n = xs.length;
  const first = new Int32Array(n);
  const last = new Int32Array(n);
  const centre = new Float64Array(n);
  const radius = new Float64Array(n);
  let k = 0;
  let i = 0;
  while (i < n) {
    const a = xs[i];
    let rc: number = RADII[level[i]];
    let j = i;
    while (j + 1 < n) {
      const next = Math.max(rc, RADII[level[j + 1]]);
      if (xs[j + 1] - a > next) break;
      j++;
      rc = next;
    }
    first[k] = i;
    last[k] = j;
    centre[k] = (a + xs[j]) / 2;
    radius[k] = rc;
    k++;
    i = j + 1;
  }
  return { first, last, centre, radius, count: k };
}

/** The placement of one sub-row's points (`xs` ascending). */
export function layoutRow(xs: ArrayLike<number>): RowLayout {
  const n = xs.length;
  if (!n) return { targets: [], rounds: 1 };
  const level = new Uint8Array(n);
  let cl = cluster(xs, level);
  let placed = place(cl.centre.subarray(0, cl.count));
  let rounds = 1;
  for (; rounds <= MAX_ROUNDS; rounds++) {
    if (rounds > 1) {
      cl = cluster(xs, level);
      placed = place(cl.centre.subarray(0, cl.count));
    }
    let raised = false;
    let broken = false;
    for (let b = 0; b < placed.count; b++) {
      const s = placed.starts[b];
      const e = placed.ends[b];
      let bad = false;
      for (let t = s; t <= e && !bad; t++) bad = Math.abs(placed.y[t] - cl.centre[t]) > CAP + EPS;
      if (!bad) continue;
      broken = true;
      for (let p = cl.first[s]; p <= cl.last[e]; p++) {
        if (level[p] < TOP) {
          level[p]++;
          raised = true;
        }
      }
    }
    if (!broken || !raised) break;     // !raised contradicts frozen 9.4 step 4: keep the last placement
  }
  const targets: PlacedTarget[] = new Array(cl.count);
  for (let t = 0; t < cl.count; t++) {
    const x = cl.centre[t];
    const y = placed.y[t];
    targets[t] = { first: cl.first[t], last: cl.last[t], x, y, radius: cl.radius[t], displaced: Math.abs(y - x) > LEADER_MIN_PX };
  }
  return { targets, rounds: Math.min(rounds, MAX_ROUNDS) };
}

export interface Interval {
  id: string;
  x0: number;
  x1: number;
}

/** Sweep-line interval packing: by start, each interval takes the first track whose last end lies at least `gap` px
 *  before it, else a new track. No two intervals on one track overlap. */
export function packIntervals(items: readonly Interval[], gap = SPAN_GAP_PX): { track: Record<string, number>; tracks: number } {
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
