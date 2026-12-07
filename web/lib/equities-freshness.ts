import type { GainChip, Timeframe } from "@/lib/types/screener";

/** Date labels apply only to established cash/reference daily or weekly bars. */

const DATE = /^(\d{4}-\d{2}-\d{2})/;

/** The `YYYY-MM-DD` of an ISO timestamp, or null. */
export function barDate(ts: string | null | undefined): string | null {
  if (!ts) return null;
  const match = DATE.exec(ts);
  return match ? match[1] : null;
}

/** The gain-chip tooltip for a chip with a value: `1d candle from 2026-10-09`. */
export function dateOnlyChipTitle(tf: Timeframe, chip: GainChip): string {
  const date = barDate(chip.open_ts) ?? "?";
  return `${tf} candle from ${date}${chip.is_partial ? " (forming)" : ""}`;
}
