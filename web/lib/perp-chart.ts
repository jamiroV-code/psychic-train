import type { PerpPaneLine } from "./island-loader";

export type PerpRangePreset = "3m" | "6m" | "1y" | "2y" | "all";
const PRESET_DAYS: Record<Exclude<PerpRangePreset, "all">, number> = {
  "3m": 90, "6m": 180, "1y": 365, "2y": 730,
};
const VALUE_FORMAT = new Intl.NumberFormat("en-US", { maximumSignificantDigits: 8 });

/** Trailing daily observations, inclusive; the default year is 365 grid days. */
export function perpPresetWindow(length: number, preset: PerpRangePreset): { from: number; to: number } {
  return {
    from: preset === "all" ? 0 : Math.max(0, length - PRESET_DAYS[preset]),
    to: Math.max(0, length - 1),
  };
}

/** API units are displayed separately: never silently turn a ratio into percent. */
export function formatPerpValue(value: number | null | undefined): string {
  return typeof value === "number" && Number.isFinite(value) ? VALUE_FORMAT.format(value) : "no data";
}

/** Missing flags, not null/awaiting/not-started days, define the gap attribute. */
export function perpGapDates(gridDates: readonly string[], lines: readonly PerpPaneLine[]): string[] {
  return gridDates.filter((_, index) => lines.some(line => line.missing[index]));
}
