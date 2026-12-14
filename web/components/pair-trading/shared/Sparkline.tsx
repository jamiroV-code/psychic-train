// Sparkline (UI spec 6.5; P1-6). An SVG path with real breaks at null (never 0), a lone valid point between breaks
// drawn as a 3 px dot, and the 6 px hatch over the part whose history is not retained. The y scale is the column's
// shared domain, passed in and stated by the caller. Served values only (D-2).
import { hatchFill } from "@/components/pair-trading/shared/HatchDefs";

export interface SparklineProps {
  values: readonly (number | null)[];
  /** Shared y domain of the column, [low, high]; values outside sit on its edge. */
  domain: readonly [number, number];
  /** Points before this index are not retained (hatched); null when all are. */
  retainedFrom?: number | null;
  width?: number;
  height?: number;
  /** Accessible name ("ARB since the anchor, 90 days"). */
  label: string;
  testId?: string;
}

export interface SparkGeometry {
  paths: string[];
  dots: { x: number; y: number }[];
}

/** Paths per unbroken run of two or more points, and a dot for each lone point. */
export function sparkGeometry(values: readonly (number | null)[], width: number, height: number,
                              [lo, hi]: readonly [number, number]): SparkGeometry {
  const n = values.length;
  const x = (i: number) => (n <= 1 ? width / 2 : (i / (n - 1)) * width);
  const y = (v: number) => (hi === lo ? height / 2 : height - ((Math.min(hi, Math.max(lo, v)) - lo) / (hi - lo)) * height);
  const paths: string[] = [];
  const dots: { x: number; y: number }[] = [];
  let run: number[] = [];
  const close = () => {
    if (run.length === 1) dots.push({ x: x(run[0]), y: y(values[run[0]] as number) });
    else if (run.length > 1) {
      paths.push(run.map((i, k) => `${k ? "L" : "M"}${x(i).toFixed(1)},${y(values[i] as number).toFixed(1)}`).join(""));
    }
    run = [];
  };
  values.forEach((v, i) => {
    if (v === null || !Number.isFinite(v)) close();
    else run.push(i);
  });
  close();
  return { paths, dots };
}

export function Sparkline({ values, domain, retainedFrom = null, width = 96, height = 24, label, testId }: SparklineProps) {
  const { paths, dots } = sparkGeometry(values, width, height, domain);
  const missing = values.filter((v) => v === null).length;
  const n = values.length;
  const hatchW = retainedFrom !== null && n > 1 ? Math.max(0, (retainedFrom / (n - 1)) * width) : 0;
  return (
    <svg width={width} height={height} role="img" className="pt-sparkline" data-testid={testId}
         aria-label={`${label}; ${n} points, ${missing} without a value${hatchW ? ", earlier history not retained" : ""}`}>
      {hatchW > 0 && (
        <rect x={0} y={0} width={hatchW} height={height} fill={hatchFill("missing")} data-testid={testId ? `${testId}-not-retained` : undefined} />
      )}
      {paths.map((d) => <path key={d} d={d} fill="none" className="pt-sparkline__line" />)}
      {dots.map((p) => <circle key={`${p.x},${p.y}`} cx={p.x} cy={p.y} r={1.5} className="pt-sparkline__dot" />)}
    </svg>
  );
}
