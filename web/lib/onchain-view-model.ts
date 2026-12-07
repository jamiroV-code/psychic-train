import { SERIES } from "./chart-palette";
import type {
  ChainGrowth,
  ComparisonSeries,
  FloorRampState,
  GrowthParams,
  OnchainMetric,
  OnchainGrowthResponse,
} from "@/lib/types/onchain";

/**
 * View model for /onchain (chain-growth RFC-5). Pure mapping from the API
 * response to render props: grid alignment, label copy, colour lookup. Every
 * number shown (values, EMAs, index, % above low, floor/ramp events, state,
 * divergence) comes from Python. Nothing here re-implements an analytic.
 */

/**
 * Fixed categorical order per chain entity. Colour follows the chain, never
 * its rank, current filter or shell palette; every plot remains light.
 */
export const CHAIN_SLOT_ORDER = ["ethereum", "base", "arbitrum", "optimism", "polygon", "robinhood"] as const;
const CHAIN_COLORS = [SERIES.primary, SERIES.secondary, SERIES.green, SERIES.amber, SERIES.pink, SERIES.darkGreen];
/** A chain outside the six slots gets muted ink, never a generated 7th hue. */
export const UNSLOTTED_COLOR = "#65594d";

export function chainColor(id: string): string {
  const slot = (CHAIN_SLOT_ORDER as readonly string[]).indexOf(id);
  if (slot < 0) return UNSLOTTED_COLOR;
  return CHAIN_COLORS[slot];
}

/** Adaptive page text/chrome, and literal context colours for light Canvas plots. */
export const INK = {
  primary: "var(--ink-1)",
  secondary: "var(--ink-2)",
  muted: "var(--ink-3)",
  /** Literal --an-grid for Canvas consumers. */
  gridline: "#ded5c8",
  baseline: "var(--control-rule)",
  /** Pre-launch context stays visible without posing as a chain hue. */
  preLaunch: "#857361",
  preLaunchFill: "rgba(133, 115, 97, 0.15)",
} as const;

export const METRIC_LABELS: Record<OnchainMetric, string> = {
  active_addresses: "Active addresses",
  transactions: "Transactions",
};

export type RangeKey = "1y" | "2y" | "5y" | "all";
export const RANGE_OPTIONS: { key: RangeKey; label: string; days: number | null }[] = [
  { key: "1y", label: "1Y", days: 365 },
  { key: "2y", label: "2Y", days: 730 },
  { key: "5y", label: "5Y", days: 1825 },
  { key: "all", label: "All", days: null },
];
export const DEFAULT_RANGE: RangeKey = "1y";

function isoMinusDays(iso: string, days: number): string {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d) - days * 86_400_000).toISOString().slice(0, 10);
}

/**
 * The `start` query value for a range (calendar arithmetic on the last grid
 * date). "all" = the first grid date. Undefined for an empty grid, which lets
 * the API apply its own default.
 */
export function rangeStart(range: RangeKey, gridDates: string[]): string | undefined {
  if (gridDates.length === 0) return undefined;
  const opt = RANGE_OPTIONS.find((o) => o.key === range);
  if (!opt || opt.days === null) return gridDates[0];
  return isoMinusDays(gridDates[gridDates.length - 1], opt.days);
}

/** Logical grid range from `start` to the last grid date; null for an empty grid. */
export function visibleRangeFrom(gridDates: string[], start: string): { from: number; to: number } | null {
  if (gridDates.length === 0) return null;
  let from = gridDates.findIndex((g) => g >= start);
  if (from < 0) from = 0;
  return { from, to: gridDates.length - 1 };
}

export const STATE_LABELS: Record<FloorRampState, string> = {
  floor: "Near floor",
  ramping: "Ramping",
  declining: "Declining",
  neutral: "Neutral",
  "not-enough-history": "Not enough history",
};

export interface PanelMarker {
  date: string;
  kind: "floor" | "ramp";
}

export interface PanelModel {
  id: string;
  label: string;
  color: string;
  /** All aligned to grid_dates; null = no value on that date. */
  value: (number | null)[];
  preLaunchValue: (number | null)[];
  ema7: (number | null)[];
  ema28: (number | null)[];
  gapBefore: boolean[];
  hasPreLaunch: boolean;
  markers: PanelMarker[];
  yCap: number | null;
  peakValue: number | null;
  peakDate: string | null;
  spikeDates: string[];
}

/** Grid-aligned arrays for one live chain. Pre-launch points are split out (D2). */
export function buildPanelModel(chain: ChainGrowth, gridDates: string[]): PanelModel {
  const n = gridDates.length;
  const indexOf = new Map(gridDates.map((d, i) => [d, i]));
  const value: (number | null)[] = new Array(n).fill(null);
  const preLaunchValue: (number | null)[] = new Array(n).fill(null);
  const ema7: (number | null)[] = new Array(n).fill(null);
  const ema28: (number | null)[] = new Array(n).fill(null);
  const gapBefore: boolean[] = new Array(n).fill(false);
  let hasPreLaunch = false;
  for (const p of chain.series?.points ?? []) {
    const i = indexOf.get(p.date);
    if (i === undefined) continue;
    if (p.pre_launch) {
      preLaunchValue[i] = p.value;
      hasPreLaunch = true;
    } else {
      value[i] = p.value;
    }
    ema7[i] = p.ema7;
    ema28[i] = p.ema28;
    gapBefore[i] = p.gap_before;
  }
  const markers: PanelMarker[] = [];
  for (const e of chain.floor_ramp?.events ?? []) {
    markers.push({ date: e.floor_date, kind: "floor" }, { date: e.ramp_date, kind: "ramp" });
  }
  markers.sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));
  return {
    id: chain.id,
    label: chain.label,
    color: chainColor(chain.id),
    value,
    preLaunchValue,
    ema7,
    ema28,
    gapBefore,
    hasPreLaunch,
    markers,
    yCap: chain.series?.y_cap ?? null,
    peakValue: chain.series?.peak_value ?? null,
    peakDate: chain.series?.peak_date ?? null,
    spikeDates: chain.series?.spike_dates ?? [],
  };
}

export function isLive(chain: ChainGrowth): boolean {
  return chain.status !== "unavailable" && chain.series !== null;
}

/** Whole days between the last fetch and the response time (display arithmetic only). */
export function staleDays(lastAsOfUtc: string | null, generatedUtc: string): number | null {
  if (lastAsOfUtc === null) return null;
  const last = Date.parse(lastAsOfUtc.endsWith("Z") || lastAsOfUtc.includes("+") ? lastAsOfUtc : `${lastAsOfUtc}Z`);
  const gen = Date.parse(generatedUtc);
  if (Number.isNaN(last) || Number.isNaN(gen)) return null;
  return Math.max(0, Math.floor((gen - last) / 86_400_000));
}

export function limitedHistoryText(chain: ChainGrowth): string | null {
  if (!chain.limited_history) return null;
  const gate = chain.floor_ramp?.gate_met_on;
  return gate
    ? `Limited history — floor/ramp markers from ${gate}`
    : "Limited history — floor/ramp markers once enough history exists";
}

/** Visible method note, built from the API's own params (AC-2). */
export function methodNote(params: GrowthParams): string {
  const pct = (x: number) => `${Math.round(x * 100)}%`;
  return (
    `Daily values per chain from growthepie. Panels default to ${params.ema_fast_span}-day and ${params.ema_span}-day EMAs (daily raw values toggleable); extreme single-day spikes are capped visually with ceiling markers while the true peak stays disclosed. ` +
    `A floor is a ${params.window_days}-day low of the ${params.ema_span}-day EMA; a ramp is a recovery of ${pct(params.recovery_pct)} above that floor held for ${params.sustain_days} days. ` +
    `"Near floor" means within ${pct(params.floor_state_pct)} of the ${params.window_days}-day low. ` +
    `Markers need ${params.min_history_days} days of history. Raw counts are not comparable across chains — use the normalised comparison.`
  );
}

export type ComparisonMode = "index" | "pct" | "z";
export type CohortFilter = "all" | "core" | "late";

export function filterSeriesByCohort(
  series: readonly ComparisonSeries[],
  chains: readonly ChainGrowth[],
  cohort: CohortFilter,
): ComparisonSeries[] {
  if (cohort === "all") return [...series];
  const limitedByChain = new Map(chains.map((c) => [c.id, Boolean(c.limited_history)]));
  return series.filter((s) => {
    const isLimited = limitedByChain.get(s.chain_id) ?? false;
    return cohort === "late" ? isLimited : !isLimited;
  });
}

export function comparisonValues(s: ComparisonSeries, mode: ComparisonMode): (number | null)[] {
  if (mode === "index") return s.index_values;
  if (mode === "pct") return s.pct_above_low_values;
  return s.rolling_z_values;
}

/** Last non-null value in a grid-aligned array (the direct endpoint label). */
export function latestValue(values: (number | null)[]): { index: number; value: number } | null {
  for (let i = values.length - 1; i >= 0; i--) {
    const v = values[i];
    if (v !== null && v !== undefined) return { index: i, value: v };
  }
  return null;
}

const compact = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 2 });
const whole = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });

export function formatCount(v: number | null): string {
  return v === null ? "—" : v >= 10_000 ? compact.format(v) : whole.format(v);
}

export function formatComparison(v: number | null, mode: ComparisonMode): string {
  if (v === null) return "—";
  if (mode === "index") return v.toFixed(1);
  if (mode === "z") return `${v >= 0 ? "+" : ""}${v.toFixed(2)}σ`;
  return `${v >= 0 ? "+" : ""}${v.toFixed(1)}%`;
}

export function formatSignedPct(v: number | null, digits = 2): string {
  if (v === null) return "—";
  return `${v >= 0 ? "+" : ""}${v.toFixed(digits)}%`;
}

/** True when any displayed chain is served from growthepie (drives the CC BY footer). */
export function usesGrowthepie(resp: OnchainGrowthResponse): boolean {
  return resp.chains.some((c) => c.series?.source === "growthepie");
}
