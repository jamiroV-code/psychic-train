// Footprint and event-view copy (Timetable v2 Slice 6, frozen 5.3, 5.4, 7.4). Python computes every number; these
// helpers only place and label served values. Missing values show their code's phrase, never 0. Changes are served as
// log returns and shown as % (100 x (e^x - 1)); the log value goes to the inspector.
import type { AlignBy, FootprintMeasured, FootprintSort, Orient, StudyPreset, StudySubject } from "@/lib/types/pair-trading/timeline";

/** Frozen 7.4 phrases of the codes the footprint, the event view and the export send. */
export const CODE_PHRASE: Readonly<Record<string, string>> = {
  horizon_not_reached: "this window has not closed yet",
  window_coverage_below_80pct: "fewer than 80 % of the bars in this window",
  bars_not_retained: "hourly bars are kept for 730 days; this window is older",
  date_not_precise_enough: "date known only to the month or quarter",
  legs_not_chosen: "choose both legs to see the pair numbers",
  cohort_too_large: "more than 1,000 events; narrow the filters",
  fewer_than_min_paths: "fewer than 5 paths here",
  export_too_large: "the export would exceed 50 MB; narrow the range or use daily bars",
  zero_variance: "the values do not vary in this window",
  instant_not_stated: "the source states no time for this alignment",
  known_after_alignment: "first seen after the alignment time",
  day_precision_in_hourly_view: "date known only to the day; left out of hourly views",
  event_on_both_legs: "concerns both legs; no single leg to measure from",
  event_market_wide: "market-wide; no single leg to measure from",
  event_not_on_a_leg: "not about either chosen leg",
  context_leg_unpriced: "a leg has no US-dollar close here",
  context_not_collected: "not collected in this window",
  context_conversion_gap: "quote-to-dollar conversion missing here",
};
export const phraseOf = (code: string | null | undefined) => (code ? CODE_PHRASE[code] ?? code.replace(/_/g, " ") : "");

/** UI labels of the footprint fields (frozen 5.3 table). */
export const FIELD_LABEL: Readonly<Record<string, string>> = {
  change_pre_7d: "change over [−7 d, 0]",
  change_pre_24h: "change over [−24 h, 0]",
  change_post_24h: "change over [0, +24 h]",
  change_post_72h: "change over [0, +72 h]",
  change_post_7d: "change over [0, +7 d]",
  change_post_14d: "change over [0, +14 d]",
  vol_ratio_24h_vs_20d: "volatility, first 24 h ÷ prior 20 days",
  corr_change_7d_vs_30d: "correlation, 7 days after minus 30 days before",
  volume_relative_24h_long: "long leg volume, first 24 h ÷ prior 20-day mean",
  volume_relative_24h_short: "short leg volume, first 24 h ÷ prior 20-day mean",
  volume_relative_24h: "volume, first 24 h ÷ prior 20-day mean",
  unlock_days_of_adv: "unlock size in days of 30-day average volume",
};

export const SUBJECT_LABEL: Readonly<Record<StudySubject, string>> = { pair: "Pair", coin: "Event coin" };
export const ALIGN_LABEL: Readonly<Record<AlignBy, string>> = {
  effective_at: "effective time", known_at: "known time", announced_at: "announcement time",
};
export const ORIENT_LABEL: Readonly<Record<Orient, string>> = {
  long_minus_short: "long minus short", event_leg_minus_other: "event leg minus the other leg",
};
export const PRESET_LABEL: Readonly<Record<StudyPreset, string>> = {
  "24h_72h": "−24 h to +72 h", "7d_14d": "−7 d to +14 d", "14d_30d": "−14 d to +30 d",
};

/** Ledger sort label for a footprint column. */
export function sortLabel(sort: FootprintSort): string {
  const [subject, field] = sort.split(".") as [StudySubject, string];
  return `${SUBJECT_LABEL[subject]}: ${FIELD_LABEL[field] ?? field}`;
}

/** A log return as a percent change, 2 decimals; null stays null. */
export function pct(log: number | null): string | null {
  if (log === null || !Number.isFinite(log)) return null;
  const v = 100 * Math.expm1(log);
  return `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(2)} %`;
}

/** One served value in its unit, or its code's phrase. */
export function measuredText(unit: FootprintMeasured["unit"] | "log_return", value: number | null,
                             reason: string | null): string {
  if (value === null) return phraseOf(reason) || "no value";
  if (unit === "log_return") return pct(value)!;
  if (unit === "days") return `${value.toFixed(2)} days`;
  if (unit === "correlation_diff") return `${value > 0 ? "+" : value < 0 ? "−" : ""}${Math.abs(value).toFixed(3)}`;
  return `${value.toFixed(2)}×`;
}

export function fieldUnit(sort: FootprintSort): FootprintMeasured["unit"] {
  const field = sort.split(".")[1];
  if (field.startsWith("change_")) return "log_return";
  if (field === "corr_change_7d_vs_30d") return "correlation_diff";
  if (field === "unlock_days_of_adv") return "days";
  return "ratio";
}
