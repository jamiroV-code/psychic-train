"use client";

import { useLiveClock } from "@/components/screener/LiveProvider";
import { chartHealthDetails, chartStatusDetails } from "@/lib/chart-freshness";
import type { ChartHealth, ChartSeries, Timeframe } from "@/lib/types/screener";

export interface ChartStatusProps {
  chart?: ChartSeries;
  timeframe?: Timeframe;
  health?: ChartHealth | null;
  source?: string | null;
  asOf?: string | null;
  fetchedAt?: string | null;
  reason?: string | null;
  serverTime?: string | null;
  testId?: string;
}

/** Native details provides keyboard/touch disclosure; CSS also exposes hover/focus. */
export function ChartStatus({
  chart,
  timeframe,
  health,
  source,
  asOf,
  fetchedAt,
  reason,
  serverTime,
  testId = "chart-status",
}: ChartStatusProps) {
  const nowMs = useLiveClock();
  const state = chart
    ? chart.health?.state ?? (chart.available ? "warning" : "unavailable")
    : health?.state ?? "unavailable";
  const details = chart
    ? chartStatusDetails(chart, timeframe, nowMs)
    : chartHealthDetails(health, { source, asOf, fetchedAt, reason, serverTime }, nowMs);
  return (
    <details className={`chart-status chart-status--${state}`} data-testid={testId}>
      <summary aria-label={`Data ${state}: ${details}`} title={details}>
        <span className="chart-status__dot" aria-hidden="true" />
        <span className="visually-hidden">Data {state}</span>
      </summary>
      <div className="chart-status__detail" role="note">{details}</div>
    </details>
  );
}
