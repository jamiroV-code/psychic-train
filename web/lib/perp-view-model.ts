import type { PerpAction, PerpModel, PerpSeries } from "./types/perp";
export const NO_CLAIM_DATA_LABELS = ["Long/short account ratio"] as const;
export const seriesKey = (series: Pick<PerpSeries, "venue" | "id">) => `${series.venue}:${series.id}`;
export function readoutIndex(length: number, hover: number | null): number {
  return hover !== null && Number.isInteger(hover) && hover >= 0 && hover < length ? hover : length - 1;
}
export function actionAllowed(model: PerpModel, action: PerpAction, safe: boolean, busy: boolean): boolean {
  if (!safe || busy) return false;
  if (action === "approve" || action === "withdraw") return true;
  return model.state === "pending" && model.suggestion.reading !== null && model.suggestion.data_day !== null;
}
export const DEFAULT_PANES = ["price", "funding", "open-interest", "rv10"];
export function defaultPaneSeries(series: PerpSeries[], id: string): PerpSeries[] {
  if (id === "funding") return series.filter(s => s.id === "funding");
  if (id === "open-interest") return series.filter(s => s.id === "open_interest" && (s.venue === "Bybit" || s.venue === "Binance"));
  return series.filter(s => s.id === id);
}
