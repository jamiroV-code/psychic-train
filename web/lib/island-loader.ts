import type { SpreadPoint } from "@/lib/types/pairs";
import type { Timeframe } from "@/lib/types/screener";
import type { TimeMarkerGuideStore } from "@/lib/time-marker-guide";

/**
 * Loads the Svelte/LayerChart island bundle, once.
 *
 * The island is built by Vite into public/islands/ (see vite.islands.config.mjs)
 * rather than by Next, so it is fetched at runtime by URL and webpack must not
 * try to resolve it. The promise and the stylesheet link are both cached, so a
 * page with seven panels pays for the bundle exactly once.
 */

const ISLAND_URL = "/islands/spread-chart.js";
/** Pair Trading's own entry (PT-UI-4, UI-69): its charts load without the other islands, and theirs without it. */
const PAIR_TRADING_URL = "/islands/pair-trading.js";
const ISLAND_CSS = "/islands/spread-chart.css";

export interface HoverSyncStore {
  state: { hoverIndex: number | null };
  setHover(index: number | null): void;
}

export interface PanelSyncStore {
  state: { from: number; to: number; hoverIndex: number | null };
  registerElement(id: string, el: HTMLElement): () => void;
  zoomAt(fraction: number, deltaY: number): void;
  setHover(index: number | null): void;
  visibleBounds(): { lo: number; hi: number };
  panBy?(fraction: number): void;
  zoomBy?(fraction: number, factor: number): void;
  setWindow?(fromIndex: number, toIndex: number): void;
  reset?(): void;
}

export interface PerpPaneLine {
  key: string;
  label: string;
  color: string;
  unit: string;
  values: readonly (number | null)[];
  gapBefore: readonly boolean[];
  missing: readonly boolean[];
}

export interface PerpPaneProps {
  id: string;
  store: PanelSyncStore;
  gridDates: readonly string[];
  lines: PerpPaneLine[];
  overlay?: PerpPaneLine | null;
  markerDates?: readonly string[];
  height: number;
  label: string;
  unit: string;
  showXAxis?: boolean;
}

export interface RegimePanelLine {
  color: string;
  values: (number | null)[];
  gapBefore?: boolean[];
}

export interface NarrativePanelLine {
  key: string;
  color: string;
  values: (number | null)[];
  gapBefore?: boolean[];
  dashed?: boolean;
}

export interface OnchainMarker {
  date: string;
  kind: string;
}

export interface OnchainOverlayLine {
  key: string;
  label?: string;
  color: string;
  values: (number | null)[];
  gapBefore?: boolean[];
}

export interface OnchainPanelProps {
  store: PanelSyncStore;
  chainId?: string;
  gridDates: string[];
  value: (number | null)[];
  preLaunchValue: (number | null)[];
  ema7?: (number | null)[];
  ema28: (number | null)[];
  gapBefore: boolean[];
  markers: OnchainMarker[];
  showRaw?: boolean;
  logScale?: boolean;
  yCap?: number | null;
  spikeDates?: string[];
  color: string;
  rawColor: string;
  preLaunchColor: string;
  preLaunchFill: string;
  floorColor: string;
  rampColor: string;
  height: number;
  label: string;
}

export interface OnchainOverlayProps {
  store: PanelSyncStore;
  gridDates: string[];
  lines: OnchainOverlayLine[];
  logScale: boolean;
  format: (v: number) => string;
  height: number;
  label: string;
  hoveredChainId?: string | null;
  onHoverChain?: (id: string | null) => void;
}

export type OnchainPanelHandle = (() => void) & { update?: (props: OnchainPanelProps) => void };
export type OnchainOverlayHandle = (() => void) & { update?: (props: OnchainOverlayProps) => void };

export interface SimpleLineSeries {
  key: string;
  color: string;
  width?: number;
  label?: string;
  points: { timestamp: string; value: number; breakBefore?: boolean; gap_before?: boolean }[];
}

// T38 / S7: shaded time spans (the BTC legs) and dated markers (their
// boundaries) on a simple-lines chart. Timestamps are ISO UTC with a `Z`.
export interface SimpleLineBand {
  from: string;
  to: string;
  tint: 0 | 1;
  current?: boolean;
}

export interface SimpleLineMarker {
  id: string;
  kind: "manual" | "session-open" | "session-close" | "existing-BTC-boundary";
  timestamp: string;
  label: string | null;
}

// A price-anchored point (BTC momentum signal): the close `value` on the
// bar at `timestamp`. Not a vertical marker. Additive; absent means none.
export interface SimpleLineSignalPoint {
  timestamp: string;
  value: number;
  kind: "BUY" | "SELL";
}

export interface SimpleLinesProps {
  series: SimpleLineSeries[];
  height: number;
  profile?: "standard" | "compact" | "comparison";
  axisKind?: "price" | "percent" | "rsi";
  initialRange?: ChartRange | null;
  sharedDataExtent?: ChartRange | null;
  navigationExtent?: ChartRange | null;
  format?: (v: number) => string;
  label: string;
  // T34 / S2: when set, the time axis is Brussels time with labels from
  // chart-time-format; when absent it is exactly the old local axis.
  timeframe?: Timeframe;
  // T37 / S6: emphasise the line nearest the pointer (the spaghetti chart).
  highlight?: boolean;
  // T38 / S7: additive; absent means no bands and no markers.
  bands?: SimpleLineBand[];
  markers?: SimpleLineMarker[];
  signalPoints?: SimpleLineSignalPoint[];
  // undefined = independent; null = full common history; concrete = absolute shared range.
  linkedRange?: ChartRange | null;
  onRangeChange?: (range: ChartRange | null) => void;
  resetSignal?: number;
  onLocalZoomChange?: (zoomed: boolean) => void;
  guideStore?: TimeMarkerGuideStore;
}

/** A visible time range in epoch milliseconds. */
export interface ChartRange {
  from: number;
  to: number;
}

/**
 * T43 / S11b: still a dispose FUNCTION, as before, with an optional `update`
 * that hands the mounted chart new props in place (zoom and scroll kept). A
 * handle without `update` is re-mounted instead.
 */
export type SimpleLinesHandle = (() => void) & { update?: (props: SimpleLinesProps) => void };

export interface MindshareV2Series {
  id: string;
  name: string;
  color: string;
  values: number[];
}

export interface MindshareV2Props {
  dates: string[];
  series: MindshareV2Series[];
  height: number;
  label?: string;
}

export type MindshareV2Handle = (() => void) & {
  update(next: MindshareV2Props): void;
};

export interface IslandApi {
  mountSpreadChart(
    target: HTMLElement,
    props: { points: SpreadPoint[]; height: number },
  ): () => void;
  createHoverSync(options: {
    gridDates: string[];
    onHover?: (index: number | null) => void;
  }): HoverSyncStore;
  createPanelSync(options: {
    gridDates: string[];
    gridTimes: number[];
    initialRange: { from: number; to: number } | null;
    hoverSync?: HoverSyncStore | null;
    onHover?: (index: number | null) => void;
    onRangeChange?: (range: { from: number; to: number }) => void;
  }): PanelSyncStore;
  mountNarrativePanel(
    target: HTMLElement,
    props: {
      dates: string[];
      lines: NarrativePanelLine[];
      composite: { color: string; values: (number | null)[]; gapBefore?: boolean[] };
      mixedScale: { color: string; values: (number | null)[] } | null;
      height: number;
    },
  ): () => void;
  mountOnchainPanel(target: HTMLElement, props: OnchainPanelProps): OnchainPanelHandle;
  mountOnchainOverlay(target: HTMLElement, props: OnchainOverlayProps): OnchainOverlayHandle;
  mountSimpleLines(target: HTMLElement, props: SimpleLinesProps): SimpleLinesHandle;
  mountPerpPane(target: HTMLElement, props: PerpPaneProps): () => void;
  mountMindshareV2?(target: HTMLElement, props: MindshareV2Props): MindshareV2Handle;
  mountRegimePanel(
    target: HTMLElement,
    props: {
      store: PanelSyncStore;
      gridDates: string[];
      lines: RegimePanelLine[];
      unit: string;
      height: number;
      label: string;
    },
  ): () => void;
}

let cached: Promise<IslandApi> | null = null;

function ensureIslandStyles() {
  if (typeof document === "undefined") return;
  if (document.querySelector(`link[href="${ISLAND_CSS}"]`)) return;
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = ISLAND_CSS;
  document.head.appendChild(link);
}

export function loadIslands(): Promise<IslandApi> {
  if (!cached) {
    ensureIslandStyles();
    // A runtime import of a file served from public/, so webpack must not try
    // to resolve or bundle it — the island is built by Vite, not by Next.
    cached = import(/* webpackIgnore: true */ ISLAND_URL) as Promise<IslandApi>;
  }
  return cached;
}

/** The Pair Trading islands: each mount returns a disposer with `update` and the cursor contract's `setCursor`. Props
 *  are each caller's own (`ScreenChartProps`, the scatter's and the ratio's), so they stay typed at the call site. */
export type PairTradingHandle = (() => void) & { update(next: object): void; setCursor(ms: number | null): void };
export interface PairTradingIslandApi {
  mountPairTradingScreen(target: HTMLElement, props: object): PairTradingHandle;
  mountPairTradingCoMovement(target: HTMLElement, props: object): PairTradingHandle;
  mountPairTradingRatio(target: HTMLElement, props: object): PairTradingHandle;
}

let pairTrading: Promise<PairTradingIslandApi> | null = null;

export function loadPairTradingIslands(): Promise<PairTradingIslandApi> {
  if (!pairTrading) {
    ensureIslandStyles();
    pairTrading = import(/* webpackIgnore: true */ PAIR_TRADING_URL) as Promise<PairTradingIslandApi>;
  }
  return pairTrading;
}
