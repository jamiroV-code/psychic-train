"use client";

import { useMemo, useRef } from "react";
import { SVG_SERIES } from "@/lib/chart-palette";
import type { ChartRange, SimpleLinesProps } from "@/lib/island-loader";
import { useSimpleLines } from "@/lib/use-simple-lines";
import type { RsiPoint, Timeframe } from "@/lib/types/screener";
import { useOptionalChartMarkers, useUserTimeMarkers } from "@/components/chart/ChartMarkersProvider";

export interface RsiChartProps {
  points: RsiPoint[];
  timeframe: Timeframe;
  height?: number;
  initialRange?: ChartRange | null;
  sharedDataExtent?: ChartRange | null;
  navigationExtent?: ChartRange | null;
}


/** Independent compact RSI viewport, including its empty-y annotation layer. */
export function RsiChart({ points, timeframe, height = 120, initialRange, sharedDataExtent, navigationExtent }: RsiChartProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const manual = useUserTimeMarkers();
  const guideStore = useOptionalChartMarkers()?.guideStore;
  const series = useMemo(() => [{ key: "rsi", color: SVG_SERIES.indigo, width: 1.75, points }], [points]);

  const props = useMemo<SimpleLinesProps>(
    () => ({
      series,
      height,
      profile: "compact",
      axisKind: "rsi",
      initialRange, sharedDataExtent, navigationExtent, markers: manual,
      label: `RSI 14 (${timeframe})`,
      timeframe,
      ...(guideStore ? { guideStore } : {}),
    }),
    [series, height, timeframe, initialRange, sharedDataExtent, navigationExtent, manual, guideStore],
  );

  useSimpleLines(containerRef, props, "rsi");

  return <div ref={containerRef} data-testid="drilldown-rsi-chart" className="drilldown-view__rsi-chart" />;
}
