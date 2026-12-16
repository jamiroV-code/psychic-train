// Mirror of the Timetable v2 Slice 2 context models in api/models/pair_trading/timeline.py (frozen 7.2, 7.4).
// Every number is computed by the server; the web picks the tier from the window width and draws.
import type { SourceStatus, ValueState } from "@/lib/types/pair-trading/common";
import type { TimelineTier } from "@/lib/types/pair-trading/timeline";
import type { ChartHealth } from "@/lib/types/screener";

export type ContextKey =
  | "pair-ratio" | "leg-changes" | "spread-standardized" | "btc-vs-average" | "share-above-average"
  | "corr" | "vol-ratio" | "volume-relative" | "hedge-ratio";
/** L1 series (frozen 3.3) and L1b channels (frozen 3.4), in the server's order. */
export const L1_KEYS: readonly ContextKey[] = ["pair-ratio", "leg-changes", "spread-standardized", "btc-vs-average",
  "share-above-average"];
export const L1B_KEYS: readonly ContextKey[] = ["corr", "vol-ratio", "volume-relative", "hedge-ratio"];
/** Keys that need both legs (the rest are BTC and universe series). */
export const LEG_KEYS: readonly ContextKey[] = ["pair-ratio", "leg-changes", "spread-standardized", "corr", "vol-ratio",
  "volume-relative", "hedge-ratio"];

export type ContextCode =
  | "context_short_history" | "context_leg_unpriced" | "context_conversion_gap" | "context_not_collected"
  | "window_coverage_below_80pct" | "bars_not_retained" | "legs_not_chosen" | "zero_variance";

export interface ContextGap {
  start: string;
  end: string;
  reason_code: ContextCode;
  phrase: string;
}

export interface ContextLine {
  key: string;
  label: string;
  times: string[];                 // bar closes (frozen 4.1); the anchor point is the anchor instant
  values: (number | null)[];       // null inside a gap
  gaps: ContextGap[];
  state: ValueState;
  reason: string | null;
  prov: string | null;
  label_note: string | null;       // printed with the legend and the readout in every mode (D2-7)
  sources: string[];               // source ids of every series read (market and conversion)
}

/** The pair's daily z over the trailing 365 days in 18 fixed bins (UI spec 7.7, UI-32): `edges` −4 to +4 by 0.5,
 *  `counts[0]` below −4 and `counts[17]` at 4 and above, `today_bin` null when today's z is missing. Drawn as served. */
export interface ZHist {
  edges: number[];
  counts: number[];
  today_bin: number | null;
  n: number;
  missing: number;
  window_days: number;
}

export type ContextExtra = Record<string, (number | null)[] | (string | null)[] | number | string | ZHist | null>;

export interface ContextChannel {
  key: ContextKey;
  family: "context" | "co-movement";
  unit: string;
  axis: "primary" | "strip";
  scale: "linear" | "log";
  reference: number | null;
  window: string | null;
  lines: ContextLine[];
  extra: ContextExtra;
}

export interface ContextAnchor {
  instant: string;
  kind: "day" | "week" | "month" | "bars" | "custom";
  requested: string;
  rounded: boolean;
  tf: "1h";
  retained: boolean;
}

export interface ContextSeriesResponse {
  tf: TimelineTier;
  tile: string;
  tile_start: string;
  tile_end: string;
  asof: string | null;
  newest_close: string | null;
  anchor_resolved: ContextAnchor;
  channels: ContextChannel[];
  generated_at: string;
  sources: SourceStatus[];
  chart_health: ChartHealth | null;
}

export type ZWindow = 20 | 60 | 90;
/** The `corr` and `vol-ratio` return window in days: 20 by default, 60 as the option (frozen 3.4, PLAN D2-8). */
export type CWindow = 20 | 60;
export type Hedge = "unit" | "ols";
export type ZFit = "same" | "prior";

/** One context tile request (frozen 7.2). Both L1 and L1b channels ride on every tile (D2-15). */
export interface ContextQuery {
  channels: readonly ContextKey[];
  tf: TimelineTier;
  anchor: string | null;
  long: string | null;
  short: string | null;
  z_l: ZWindow;
  c_l: CWindow;
  hedge: Hedge;
  z_fit: ZFit;
  asof: string | null;
}
