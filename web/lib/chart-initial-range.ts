import type { ChartRange } from "./island-loader";

const calendar = new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Brussels", year: "numeric", month: "2-digit", day: "2-digit" });
const clock = new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Brussels", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" });
function midnight(civil: number): number {
  let instant = civil;
  for (let i = 0; i < 3; i++) {
    const parts = Object.fromEntries(clock.formatToParts(instant).map((p) => [p.type, p.value]));
    const projected = Date.UTC(+parts.year, +parts.month - 1, +parts.day, +parts.hour, +parts.minute, +parts.second);
    instant += civil - projected;
  }
  return instant;
}
/** Exactly 180 Brussels dates, ending on the frozen backend as-of date. */
export function initialDailyRange(asOfIso: string): ChartRange {
  const date = new Date(asOfIso);
  if (!Number.isFinite(date.getTime())) throw new RangeError("Invalid chart as-of instant");
  const parts = Object.fromEntries(calendar.formatToParts(date).map((p) => [p.type, p.value]));
  const civil = Date.UTC(+parts.year, +parts.month - 1, +parts.day);
  return { from: midnight(civil - 179 * 86400000), to: midnight(civil + 86400000) };
}

export function enclosingChartRange(...ranges: (ChartRange | null | undefined)[]): ChartRange | null {
  const valid = ranges.filter((r): r is ChartRange => !!r && Number.isFinite(r.from) && Number.isFinite(r.to) && r.to >= r.from);
  return valid.length ? { from: Math.min(...valid.map((r) => r.from)), to: Math.max(...valid.map((r) => r.to)) } : null;
}
