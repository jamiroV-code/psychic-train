"use client";

import { useMemo, useRef } from "react";
import { SVG_SERIES } from "@/lib/chart-palette";
import type { ChartRange, SimpleLinesProps } from "@/lib/island-loader";
import { useSimpleLines } from "@/lib/use-simple-lines";
import type { ChartBar, Timeframe } from "@/lib/types/screener";
import { useOptionalChartMarkers, useUserTimeMarkers } from "@/components/chart/ChartMarkersProvider";

/** Compact close/SMA surface. Board domains are forwarded without per-series clamping. */

export interface MiniChartProps {
  price: ChartBar[];
  sma: ChartBar[];
  height?: number;
  // T34 / S2: optional; when given the time axis is Brussels time for that timeframe.
  timeframe?: Timeframe;
  // T44: linked zoom (the board's small charts). Both or neither.
  range?: ChartRange | null;
  onRangeChange?: (range: ChartRange | null) => void;
  initialRange?: ChartRange | null;
  sharedDataExtent?: ChartRange | null;
  navigationExtent?: ChartRange | null;
  resetSignal?: number;
  onLocalZoomChange?: (zoomed: boolean) => void;
}

function points(bars: ChartBar[]) {
  return bars.map((bar) => ({ timestamp: bar.timestamp, value: bar.close }));
}

export function MiniChart({ price, sma, height = 120, timeframe, range, onRangeChange, initialRange, sharedDataExtent, navigationExtent, resetSignal, onLocalZoomChange }: MiniChartProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const manual = useUserTimeMarkers();
  const guideStore = useOptionalChartMarkers()?.guideStore;
  const series = useMemo(() => [
    { key: "sma", color: SVG_SERIES.secondary, width: 1.25, points: points(sma) },
    { key: "price", color: SVG_SERIES.primary, width: 1.9, points: points(price) },
  ], [price, sma]);

  const props = useMemo<SimpleLinesProps>(
    () => ({
      profile: "compact",
      axisKind: "price",
      initialRange, sharedDataExtent, navigationExtent, markers: manual,
      series,
      height,
      label: "Close price with its moving average",
      ...(timeframe ? { timeframe } : {}),
      ...(onRangeChange ? { linkedRange: range ?? null, onRangeChange } : {}),
      ...(resetSignal !== undefined ? { resetSignal } : {}),
      ...(onLocalZoomChange ? { onLocalZoomChange } : {}),
      ...(guideStore ? { guideStore } : {}),
    }),
    [series, height, timeframe, range, onRangeChange, initialRange, sharedDataExtent, navigationExtent, manual, resetSignal, onLocalZoomChange, guideStore],
  );

  useSimpleLines(containerRef, props, "mini");

  return <div ref={containerRef} data-testid="mini-chart" />;
}
