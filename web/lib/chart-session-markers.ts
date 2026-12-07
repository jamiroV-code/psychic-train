import type { ChartRange, SimpleLineMarker } from "@/lib/island-loader";
import type { CashSessionCoverage, SourceInfo, Timeframe } from "@/lib/types/screener";

/** Only established equity calendars apply; never derive sessions from candle dates. */
export function cashSessionMarkers(timeframe: Timeframe | undefined, sources: readonly (SourceInfo | undefined)[], coverage: Record<string, CashSessionCoverage> = {}): SimpleLineMarker[] {
  if (!timeframe || timeframe === "1d" || timeframe === "1w") return [];
  const calendars = new Set(sources.filter((s) => s && (s.asset_class === "equity" || s.asset_class === "equity-index")).map((s) => s!.cash_calendar).filter((c): c is string => !!c));
  const markers: SimpleLineMarker[] = [];
  for (const calendar of [...calendars].sort()) {
    const schedule = coverage[calendar];
    if (schedule?.status !== "ok") continue;
    for (const session of schedule.sessions) {
      for (const side of ["open", "close"] as const) {
        markers.push({ id: `session:${calendar}:${session.session_date}:${side}`, kind: side === "open" ? "session-open" : "session-close", timestamp: session[side], label: `${calendar} cash ${side}` });
      }
    }
  }
  return markers;
}

/** Actual history, including hidden lines; singleton extents remain honest. */
export function chartDataExtent(series: readonly { points: readonly { timestamp: string }[] }[]): ChartRange | null {
  let from = Infinity;
  let to = -Infinity;
  for (const line of series) for (const point of line.points) {
    const time = Date.parse(point.timestamp);
    if (Number.isFinite(time)) { from = Math.min(from, time); to = Math.max(to, time); }
  }
  return Number.isFinite(from) ? { from, to } : null;
}

