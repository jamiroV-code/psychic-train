"use client";

import { useMemo, useRef } from "react";
import { SERIES } from "@/lib/chart-palette";
import type { ChartRange, SimpleLinesProps } from "@/lib/island-loader";
import { useSimpleLines } from "@/lib/use-simple-lines";
import type { ChartBar, Timeframe } from "@/lib/types/screener";
import { useUserTimeMarkers } from "@/components/chart/ChartMarkersProvider";
import { cashSessionMarkers } from "@/lib/chart-session-markers";
import type { CashSessionCoverage, ChartSeries } from "@/lib/types/screener";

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
  chart?: ChartSeries;
  cashSessions?: Record<string, CashSessionCoverage>;
}

function points(bars: ChartBar[]) {
  return bars.map((bar) => ({ timestamp: bar.timestamp, value: bar.close }));
}

export function MiniChart({ price, sma, height = 120, timeframe, range, onRangeChange, initialRange, sharedDataExtent, navigationExtent, chart, cashSessions }: MiniChartProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const manual = useUserTimeMarkers();
  const markers = useMemo(() => [...manual, ...cashSessionMarkers(timeframe, [chart?.source_info], cashSessions)], [manual, timeframe, chart?.source_info, cashSessions]);
  const series = useMemo(() => [
    { key: "price", color: SERIES.primary, width: 2, points: points(price) },
    { key: "sma", color: SERIES.secondary, width: 1, points: points(sma) },
  ], [price, sma]);

  const props = useMemo<SimpleLinesProps>(
    () => ({
      profile: "compact",
      axisKind: "price",
      initialRange, sharedDataExtent, navigationExtent, markers,
      series,
      height,
      label: "Close price with its moving average",
      ...(timeframe ? { timeframe } : {}),
      ...(onRangeChange ? { linkedRange: range ?? null, onRangeChange } : {}),
    }),
    [series, height, timeframe, range, onRangeChange, initialRange, sharedDataExtent, navigationExtent, markers],
  );

  useSimpleLines(containerRef, props, "mini");

  return <div ref={containerRef} data-testid="mini-chart" />;
}
