// Pure helpers for the co-movement tab, columns and drawer (Phase 03 Step CM7; REF 17.3). Every figure is the
// server's; this file sorts on server numbers, filters by a rectangle in data space and lays out the sparkline.
import { VALUE_STATE_PHRASE, formatWhen } from "@/lib/pair-trading/format-value-state";
import type { Sourced } from "@/lib/types/pair-trading/common";
import type { CoMoveRow, CorrValue, WindowSpan } from "@/lib/types/pair-trading/co-movement";

export const CM_OPTIONS = ["1h-7d", "1h-30d", "1h-90d", "4h-7d", "4h-30d", "4h-90d", "1d-30d", "1d-90d"] as const;
const BARS_PER_DAY: Record<string, number> = { "1h": 24, "4h": 6, "1d": 1 };
const DAYS: Record<string, number> = { "7d": 7, "30d": 30, "90d": 90 };
/** Shared x scale of the scatter and the sparkline (REF 17.3). */
export const CORR_DOMAIN: readonly [number, number] = [-0.2, 1.0];

/** Expected returns of a `cm` option ("1h-30d" -> 720), shown beside each option. */
export function expectedBars(cm: string): number {
  const [tf, w] = cm.split("-");
  return BARS_PER_DAY[tf] * DAYS[w];
}

export const fmt2 = (v: number): string => v.toFixed(2);

/** "0.88 (0.87–0.90)"; without a range only the value. */
export function fmtCorr(c: CorrValue): string {
  return c.low === null || c.high === null ? fmt2(c.r) : `${fmt2(c.r)} (${fmt2(c.low)}–${fmt2(c.high)})`;
}

/** Volatility per day as a percent ("3.88%"). */
export function fmtVol(v: number): string {
  return `${(v * 100).toFixed(2)}%`;
}

/** The phrase of a missing value with its reason, ISO times in plain UTC. */
export function statePhrase(v: Sourced<unknown>): string {
  const reason = v.reason.replace(/\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z/g, (iso) => formatWhen(iso));
  return reason ? `${VALUE_STATE_PHRASE[v.state]}, ${reason}` : VALUE_STATE_PHRASE[v.state];
}

export function barsUsed(span: WindowSpan): string {
  return `${span.bars_used}/${span.bars_expected}`;
}

export interface Brush {
  /** Correlation range. */
  x0: number;
  x1: number;
  /** Ratio volatility range. */
  y0: number;
  y1: number;
}

/** Rows whose dot lies inside the brushed rectangle (data space). Rows without both values are never inside. */
export function brushFilter(rows: readonly CoMoveRow[], b: Brush | null): CoMoveRow[] {
  if (!b) return [...rows];
  const [xl, xh] = [Math.min(b.x0, b.x1), Math.max(b.x0, b.x1)];
  const [yl, yh] = [Math.min(b.y0, b.y1), Math.max(b.y0, b.y1)];
  return rows.filter((r) => {
    const x = r.corr_btc.value?.r;
    const y = r.ratio_vol_per_day.value;
    return typeof x === "number" && typeof y === "number" && x >= xl && x <= xh && y >= yl && y <= yh;
  });
}

/**
 * Sparkline paths on the shared -0.2..1.0 scale (or `domain`): one "M..L.." path per unbroken run, a null is a
 * break (never 0). Values outside the domain sit on its edge.
 */
export function sparklinePaths(values: readonly (number | null)[], width: number, height: number,
  domain: readonly [number, number] = CORR_DOMAIN): string[] {
  const n = values.length;
  const [lo, hi] = domain;
  const x = (i: number) => (n <= 1 ? 0 : (i / (n - 1)) * width);
  const y = (v: number) => height - ((Math.min(hi, Math.max(lo, v)) - lo) / (hi - lo)) * height;
  const out: string[] = [];
  let cur = "";
  values.forEach((v, i) => {
    if (v === null) {
      if (cur) out.push(cur);
      cur = "";
      return;
    }
    cur += `${cur ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`;
  });
  if (cur) out.push(cur);
  return out;
}

/** "Scaled by √24 for 1h bars. Past data only; not a forecast." */
export function cmCaption(tf: string): string {
  return `Scaled by √${BARS_PER_DAY[tf]} for ${tf} bars. Past data only; not a forecast.`;
}
