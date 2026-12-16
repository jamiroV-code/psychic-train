// Pairs tab scan and Co-movement matrix (PT-UI-3; UI spec 7.2, 7.3): mirror of `api/models/pair_trading/screen.py`.
import type { Distribution } from "@/components/pair-trading/shared/RangeTrack";
import type { SourceStatus } from "@/lib/types/pair-trading/common";
import type { AnchorOut } from "@/lib/types/pair-trading/screen";

export type ScanTf = "1d" | "4h";
export type ScanHedge = "unit" | "ols";
export type ScanZFit = "same" | "prior";
export const SCAN_SORTS = ["pair", "corr_20d", "corr_60d", "corr_90d", "corr_change_20d_vs_90d", "spread_vol_per_day",
  "spread_standardized", "share_below", "hedge_ratio", "ratio_change_since_anchor", "coverage"] as const;
export type ScanSort = (typeof SCAN_SORTS)[number];

export interface ScanCorr {
  r: number | null;
  low: number | null;
  high: number | null;
  bars_used: number;
  bars_expected: number;
  code: string | null;
}

export interface ScanValue {
  value: number | null;
  code: string | null;
}

export interface ScanShare {
  value: number | null;
  code: string | null;
  z_latest: number | null;
  days_with_z: number;
  days: number;
  dist: { min: number | null; q25: number | null; median: number | null; q75: number | null; max: number | null; n: number };
}

export interface PairScanRow {
  long: string;
  short: string;
  sources: string[];
  corr_20d: ScanCorr;
  corr_60d: ScanCorr;
  corr_90d: ScanCorr;
  corr_change_20d_vs_90d: ScanValue;
  spread_vol_per_day: ScanValue;
  spread_standardized: ScanValue;
  share_below: ScanShare;
  hedge_ratio: ScanValue;
  ratio_change_since_anchor: ScanValue;
  coverage: ScanCorr;
  ratio_spark: (number | null)[];
}

export interface PairScanResponse {
  generated_at: string;
  sources: SourceStatus[];
  tf: ScanTf;
  z_l: number;
  hedge: ScanHedge;
  z_fit: ScanZFit;
  asof: string | null;
  newest_close: string;
  newest_daily_close: string;
  anchor_resolved: AnchorOut;
  symbols: string[];
  unknown: string[];
  sort: ScanSort;
  dir: "asc" | "desc";
  page: number;
  pages: number;
  total: number;
  rows: PairScanRow[];
  codes: Record<string, string>;
}

export interface PairScanQuery {
  set: readonly string[];
  tf: ScanTf;
  zL: number;
  hedge: ScanHedge;
  zFit: ScanZFit;
  anchor: string | null;
  sort: ScanSort;
  dir: "asc" | "desc";
  page: number;
  asof: string | null;
}

export type MatrixOrderName = "aoe" | "cluster" | "symbol";

export interface CoMoveMatrixResponse {
  generated_at: string;
  sources: SourceStatus[];
  tf: string;
  window: string;
  diff: boolean;
  order_name: MatrixOrderName;
  asof: string | null;
  end: string;
  end_earlier: string | null;
  coverage_rule: string;
  symbols: string[];
  unknown: string[];
  order: number[];
  r: (number | null)[][];
  low: (number | null)[][];
  high: (number | null)[][];
  bars_used: number[][];
  bars_expected: number;
  states: (string | null)[][];
  codes: Record<string, string>;
}

/** A served five-point distribution with every point present, as the range track takes it; null when it has none. */
export function trackDist(d: ScanShare["dist"]): Distribution | null {
  return d.n && d.min !== null && d.q25 !== null && d.median !== null && d.q75 !== null && d.max !== null
    ? { min: d.min, q25: d.q25, median: d.median, q75: d.q75, max: d.max, n: d.n } : null;
}
