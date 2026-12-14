/**
 * Series colours for charts drawn to a canvas.
 *
 * SVG charts use the matching `--series-N` slots in globals.css. Canvas marks
 * need literal colours; the plot remains light under both shell palettes.
 */
export const SERIES = {
  /** --series-1 */
  primary: "#2463a0",
  /** --series-2 */
  secondary: "#a34221",
  /** --series-3 */
  green: "#247452",
  /** --series-4 */
  indigo: "#514391",
  /** --series-5 */
  pink: "#a34971",
  /** --series-6 */
  darkGreen: "#355b2b",
  /** --series-7 */
  amber: "#8a6000",
  /** --series-8 */
  red: "#a33438",
} as const;

/** Shared categorical slots, in stable assignment order. */
export const CATEGORICAL = [
  SERIES.primary,
  SERIES.secondary,
  SERIES.green,
  SERIES.indigo,
  SERIES.pink,
  SERIES.darkGreen,
  SERIES.amber,
  SERIES.red,
] as const;

/**
 * CSS-variable series colours for SVG-rendered comparison/compact charts.
 * Automatically adapt to Paper and scoped Dusk `--series-N` tokens without JS listeners.
 */
export const SVG_SERIES = {
  primary: "var(--series-1)",
  secondary: "var(--series-2)",
  green: "var(--series-3)",
  indigo: "var(--series-4)",
  pink: "var(--series-5)",
  darkGreen: "var(--series-6)",
  amber: "var(--series-7)",
  red: "var(--series-8)",
} as const;

export const SVG_CATEGORICAL = [
  SVG_SERIES.primary,
  SVG_SERIES.secondary,
  SVG_SERIES.green,
  SVG_SERIES.indigo,
  SVG_SERIES.pink,
  SVG_SERIES.darkGreen,
  SVG_SERIES.amber,
  SVG_SERIES.red,
] as const;

/**
 * Narrative source identities use the same slots on every shell palette.
 * The two Google Trends windows share a hue and are distinguished by dash:
 * they are the same source over different windows.
 */
export const NARRATIVE_SERIES: Record<string, string> = {
  "pytrends-nightly-7d": SERIES.green,
  "pytrends-backfill-269d": SERIES.green,
  reddit: SERIES.red,
  "coingecko-narrative": SERIES.indigo,
  exchange_volume_share: SERIES.pink,
};

export const NARRATIVE_COMPOSITE_COLOR = SERIES.primary;
/** Backfilled points sit on a different Google Trends scale — a warning, hence the warning hue. */
export const NARRATIVE_MIXED_SCALE_COLOR = SERIES.secondary;
export const NARRATIVE_FALLBACK_COLOR = "#65594d";

/**
 * Floor/ramp markers on /onchain.
 *
 * Deliberately NEUTRAL: every one of the six chain slots is a series hue, so a
 * coloured marker would read as "some other chain". They sit on the light plot
 * and in the light legend strip, which is why they are the plot's ink tokens
 * rather than shell ink.
 */
export const MARKER = {
  /** --an-ink-1 */
  floor: "#27211c",
  /** --an-ink-3 */
  ramp: "#65594d",
} as const;
