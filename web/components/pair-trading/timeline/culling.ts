// DOM budget (frozen 10.4): horizontal culling with an overscan chosen at commit, and vertical virtualisation by
// prefix sums. Pure functions on positions; the Timetable mounts what they return and nothing during a preview.

export const MARK_BUDGET = 2_000;
export const OVERSCAN_FLOOR_PX = 200;

/** First index whose value is ≥ v (`xs` ascending). `probe` counts comparisons when given. */
export function lowerBound(xs: ArrayLike<number>, v: number, probe?: { n: number }): number {
  let lo = 0;
  let hi = xs.length;
  while (lo < hi) {
    const mid = (lo + hi) >>> 1;
    if (probe) probe.n++;
    if (xs[mid] < v) lo = mid + 1;
    else hi = mid;
  }
  return lo;
}

/** First index whose value is > v. */
export function upperBound(xs: ArrayLike<number>, v: number): number {
  let lo = 0;
  let hi = xs.length;
  while (lo < hi) {
    const mid = (lo + hi) >>> 1;
    if (xs[mid] <= v) lo = mid + 1;
    else hi = mid;
  }
  return lo;
}

/** [i0, i1): the entries of `xs` inside [lo, hi], found by two binary searches. */
export function sliceIn(xs: ArrayLike<number>, lo: number, hi: number): [number, number] {
  return [lowerBound(xs, lo), upperBound(xs, hi)];
}

/** One sub-row's mountable things: point targets by centre (ascending) and span bars, in layout px; `shift` is the
 *  layout x of the view's left edge (0 when the values are already screen px). */
export interface RowExtent {
  xs: ArrayLike<number>;
  spans: readonly { x0: number; x1: number }[];
  shift?: number;
}

/** Marks of `rows` inside [−m, width + m]: points by binary search, spans by overlap. */
export function mountedCount(rows: readonly RowExtent[], width: number, m: number): number {
  let n = 0;
  for (const r of rows) {
    const lo = (r.shift ?? 0) - m;
    const hi = (r.shift ?? 0) + width + m;
    const [a, b] = sliceIn(r.xs, lo, hi);
    n += b - a;
    for (const s of r.spans) if (s.x1 >= lo && s.x0 <= hi) n++;
  }
  return n;
}

/** The overscan for this commit: W/2, halved while the mounted count would pass the budget, never under 200 px. */
export function chooseOverscan(rows: readonly RowExtent[], width: number, budget = MARK_BUDGET,
                               floor = OVERSCAN_FLOOR_PX): number {
  let m = Math.max(floor, width / 2);
  while (m > floor && mountedCount(rows, width, m) > budget) m = Math.max(floor, m / 2);
  return m;
}

/** Row tops: `prefix[i]` is where row i starts, `prefix[n]` the total height. */
export function prefixSums(heights: readonly number[], start = 0): Float64Array {
  const out = new Float64Array(heights.length + 1);
  out[0] = start;
  for (let i = 0; i < heights.length; i++) out[i + 1] = out[i] + heights[i];
  return out;
}

/** [first, last): the rows that intersect [top, bottom]. */
export function rowsInView(prefix: Float64Array, top: number, bottom: number): [number, number] {
  const n = prefix.length - 1;
  const first = Math.max(0, upperBound(prefix, top) - 1);
  const last = Math.min(n, lowerBound(prefix, bottom));
  return [Math.min(first, last), last];
}

export interface MountPlan {
  mounted: number[];                     // row indices, ascending
  spacers: { from: number; to: number }[]; // runs of unmounted rows, [from, to)
}

/** The rows to mount: those in view plus `forced` ones (a row keyboard focus moved into); every run of the others
 *  becomes one spacer. */
export function mountPlan(n: number, view: [number, number], forced: ReadonlySet<number> = new Set()): MountPlan {
  const mounted: number[] = [];
  const spacers: { from: number; to: number }[] = [];
  let run = -1;
  for (let i = 0; i < n; i++) {
    if ((i >= view[0] && i < view[1]) || forced.has(i)) {
      if (run !== -1) spacers.push({ from: run, to: i });
      run = -1;
      mounted.push(i);
    } else if (run === -1) {
      run = i;
    }
  }
  if (run !== -1) spacers.push({ from: run, to: n });
  return { mounted, spacers };
}
