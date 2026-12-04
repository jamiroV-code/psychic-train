import type { ChartRange } from "./island-loader";

export interface GeometryPoint { time: number; value: number; breakBefore?: boolean }
export interface ClippedGeometry { segments: GeometryPoint[][]; endpoint: GeometryPoint | null }

/** Invalid readings and explicit breaks separate paths; never bridge them. */
export function normalizeChartPoints(points: { timestamp: string; value: number; breakBefore?: boolean; gap_before?: boolean }[]): GeometryPoint[] {
  let broken = false;
  return points.map((p) => {
    const time = Date.parse(p.timestamp);
    const valid = Number.isFinite(time) && Number.isFinite(p.value);
    const result = { time, value: p.value, breakBefore: broken || p.breakBefore || p.gap_before };
    broken = !valid;
    return result;
  }).filter((p) => Number.isFinite(p.time) && Number.isFinite(p.value)).sort((a, b) => a.time - b.time);
}

export function clipChartGeometry(points: GeometryPoint[], range: ChartRange): ClippedGeometry {
  const segments: GeometryPoint[][] = [];
  let active: GeometryPoint[] | null = null;
  const append = (a: GeometryPoint, b?: GeometryPoint) => {
    const last = active?.[active.length - 1];
    if (!last || last.time !== a.time || last.value !== a.value) { active = [a]; segments.push(active); }
    if (b && (a.time !== b.time || a.value !== b.value)) active!.push(b);
  };
  for (let i = 0; i < points.length; i++) {
    const b = points[i];
    const a = i > 0 && !b.breakBefore ? points[i - 1] : null;
    if (!a) active = null;
    if (a && b.time >= range.from && a.time <= range.to) {
      const interpolate = (time: number): GeometryPoint => ({ time, value: a.value + (b.value - a.value) * ((time - a.time) / (b.time - a.time)) });
      const left = a.time < range.from && b.time !== a.time ? interpolate(range.from) : a;
      const right = b.time > range.to && b.time !== a.time ? interpolate(range.to) : b;
      append(left, right);
    } else if (b.time >= range.from && b.time <= range.to) append(b);
    else active = null;
  }
  return { segments, endpoint: segments.length ? segments[segments.length - 1].at(-1)! : null };
}

export function paddedYDomain(geometries: ClippedGeometry[]): [number, number] | null {
  let lo = Infinity, hi = -Infinity;
  for (const g of geometries) for (const segment of g.segments) for (const p of segment) { lo = Math.min(lo, p.value); hi = Math.max(hi, p.value); }
  if (!Number.isFinite(lo)) return null;
  const padding = hi > lo ? Math.max((hi - lo) * .08, Math.max(Math.abs(lo), Math.abs(hi)) * Number.EPSILON) : Math.max(Math.abs(lo) * .02, lo === 0 ? Number.EPSILON : Number.MIN_VALUE * 1024);
  return [lo - padding, hi + padding];
}

export function geometryPath(geometry: ClippedGeometry, x: (time: number) => number, y: (value: number) => number): string {
  return geometry.segments.map((segment) => {
    let drawing = false;
    return segment.map((point) => {
      const px = x(point.time), py = y(point.value);
      if (!Number.isFinite(px) || !Number.isFinite(py)) { drawing = false; return ""; }
      const command = `${drawing ? "L" : "M"}${px},${py}`;
      drawing = true;
      return command;
    }).filter(Boolean).join(" ");
  }).filter(Boolean).join(" ");
}
