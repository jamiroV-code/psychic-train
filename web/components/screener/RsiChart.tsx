"use client";

import { useMemo, useRef } from "react";
import { SERIES } from "@/lib/chart-palette";
import type { SimpleLinesProps } from "@/lib/island-loader";
import { useSimpleLines } from "@/lib/use-simple-lines";
import type { RsiPoint, Timeframe } from "@/lib/types/screener";
import type { ChartRange, SimpleLineMarker } from "@/lib/island-loader";
import { useUserTimeMarkers } from "@/components/chart/ChartMarkersProvider";

export interface RsiChartProps {
  points: RsiPoint[];
  timeframe: Timeframe;
  height?: number;
  initialRange?: ChartRange | null;
  sharedDataExtent?: ChartRange | null;
  navigationExtent?: ChartRange | null;
  sessionMarkers?: SimpleLineMarker[];
}


/** Independent compact RSI viewport, including its empty-y annotation layer. */
export function RsiChart({ points, timeframe, height = 120, initialRange, sharedDataExtent, navigationExtent, sessionMarkers }: RsiChartProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const manual = useUserTimeMarkers();
  const markers = useMemo(() => [...manual, ...(sessionMarkers ?? [])], [manual, sessionMarkers]);
  const series = useMemo(() => [{ key: "rsi", color: SERIES.indigo, width: 1.5, points }], [points]);

  const props = useMemo<SimpleLinesProps>(
    () => ({
      series,
      height,
      profile: "compact",
      axisKind: "rsi",
      initialRange, sharedDataExtent, navigationExtent, markers,
      label: `RSI 14 (${timeframe})`,
      timeframe,
    }),
    [series, height, timeframe, initialRange, sharedDataExtent, navigationExtent, markers],
  );

  useSimpleLines(containerRef, props, "rsi");

  return <div ref={containerRef} data-testid="drilldown-rsi-chart" className="drilldown-view__rsi-chart" />;
}
