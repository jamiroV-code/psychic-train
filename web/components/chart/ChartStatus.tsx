"use client";

import { useLiveClock } from "@/components/screener/LiveProvider";
import { chartStatusDetails } from "@/lib/chart-freshness";
import type { ChartSeries, Timeframe } from "@/lib/types/screener";

/** Native details provides keyboard/touch disclosure; CSS also exposes hover/focus. */
export function ChartStatus({ chart, timeframe }: { chart: ChartSeries; timeframe?: Timeframe }) {
  const nowMs = useLiveClock();
  const state = chart.health?.state ?? (chart.available ? "warning" : "unavailable");
  const details = chartStatusDetails(chart, timeframe, nowMs);
  return (
    <details className={`chart-status chart-status--${state}`} data-testid="chart-status">
      <summary aria-label={`Data ${state}: ${details}`} title={details}>
        <span className="chart-status__dot" aria-hidden="true" />
        <span className="visually-hidden">Data {state}</span>
      </summary>
      <div className="chart-status__detail" role="note">{details}</div>
    </details>
  );
}

