// Interval tiers of the context layers (frozen 3.3, PLAN D2-13): 1h for windows up to 14 days, 4h up to 120 days,
// 1d beyond, with hysteresis so a zoom near a threshold does not flap: a tier turns coarser only past 1.25 x its
// upper threshold and finer only below 0.8 x the threshold under it. Choosing the tier is display geometry; every
// value comes from the server at the tier sent.
import type { TimelineTier } from "@/lib/types/pair-trading/timeline";

const DAY_MS = 86_400_000;
export const TIERS: readonly TimelineTier[] = ["1h", "4h", "1d"];
/** Upper window width of each tier but the last, in days. */
export const TIER_MAX_DAYS: Readonly<Record<"1h" | "4h", number>> = { "1h": 14, "4h": 120 };
export const COARSER_AT = 1.25;
export const FINER_AT = 0.8;
export const BAR_MS: Readonly<Record<TimelineTier, number>> = { "1h": 3_600_000, "4h": 14_400_000, "1d": DAY_MS };

/** The tier for a window of `widthMs` without history. */
export function plainTier(widthMs: number): TimelineTier {
  const days = widthMs / DAY_MS;
  return days <= TIER_MAX_DAYS["1h"] ? "1h" : days <= TIER_MAX_DAYS["4h"] ? "4h" : "1d";
}

/** The tier for a committed window of `widthMs`, given the tier shown before (hysteresis). */
export function tierFor(widthMs: number, prev: TimelineTier | null = null): TimelineTier {
  if (prev === null) return plainTier(widthMs);
  const days = widthMs / DAY_MS;
  let i = TIERS.indexOf(prev);
  while (i < TIERS.length - 1 && days > TIER_MAX_DAYS[TIERS[i] as "1h" | "4h"] * COARSER_AT) i++;
  while (i > 0 && days < TIER_MAX_DAYS[TIERS[i - 1] as "1h" | "4h"] * FINER_AT) i--;
  return TIERS[i];
}
