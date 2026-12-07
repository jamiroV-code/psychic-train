"use client";

import { useEffect, useRef } from "react";
import { ChartStatus } from "@/components/chart/ChartStatus";
import type { SpreadPoint } from "@/lib/types/pairs";
import type { ChartHealth } from "@/lib/types/screener";
import { loadIslands } from "@/lib/island-loader";

/**
 * The LayerChart pilot (Direction D).
 *
 * LayerChart peers on Svelte 5 and ships no React build, so this chart is
 * rendered by a Svelte island rather than by React. React still owns the DOM
 * node, the props and the lifecycle; the island is mounted into that node and
 * disposed on unmount. Nothing Svelte leaks back across the boundary.
 *
 * `points` is passed through verbatim; the mapping to chart-ready data lives in
 * lib/pairs-spread-series.ts, where it is unit-tested independently of whatever
 * chart library sits underneath.
 */
export function SpreadChart({
  points,
  height = 260,
  title,
  health,
  asOf,
  fetchedAt,
  reason,
  serverTime,
}: {
  points: SpreadPoint[];
  height?: number;
  title?: string;
  health?: ChartHealth | null;
  asOf?: string | null;
  fetchedAt?: string | null;
  reason?: string | null;
  serverTime?: string | null;
}) {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    let disposed = false;
    let unmountIsland: (() => void) | undefined;

    loadIslands()
      .then((api) => {
        // The effect can be torn down before the island finishes loading.
        if (disposed) return;
        unmountIsland = api.mountSpreadChart(container, { points, height });
      })
      .catch(() => {
        // The chart is an aid, not the reading. If the island cannot load, the
        // surrounding panel still shows the plotted range and every statistic,
        // so this stays silent rather than replacing data with an error.
      });

    return () => {
      disposed = true;
      unmountIsland?.();
    };
  }, [points, height]);

  // Direction D: the chart is a LIGHT analytical panel inside the dark shell,
  // so the plot keeps the contrast budget that reading small numbers needs.
  // The testid stays on the chart host, not the panel.
  return (
    <div>
      <div className="chart-head__bar" style={{ padding: "0 0 4px" }}>
        <div className="chart-head__title-group">
          <h3 style={{ margin: 0 }}>{title ?? "Spread"}</h3>
          <ChartStatus
            health={health ?? { state: points.length > 0 ? "current" : "unavailable", reasons: reason ? [reason] : [] }}
            source="pairs-spread"
            asOf={asOf ?? points.at(-1)?.date ?? null}
            fetchedAt={fetchedAt}
            reason={reason}
            serverTime={serverTime}
            testId="pairs-spread-chart-status"
          />
        </div>
      </div>
      <div className="analytic-panel">
        <div data-testid="pairs-spread-chart" ref={containerRef} style={{ width: "100%" }} />
      </div>
    </div>
  );
}
