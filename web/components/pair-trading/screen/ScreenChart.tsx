"use client";

import { useEffect, useMemo, useRef } from "react";
import { loadIslands } from "@/lib/island-loader";
import {
  axisGeometry,
  fmtAxisPct,
  fmtPct,
  type ChartSeries,
  type Clipped,
  type Legs,
  utcTick,
} from "@/lib/pair-trading/screen-lines";
import type { ScreenResponse } from "@/lib/types/pair-trading/screen";

export interface ScreenChartProps {
  times: string[];
  series: ChartSeries[];
  lo: number;
  hi: number;
  top: Clipped[];
  bottom: Clipped[];
  height: number;
  summary: string;
  dataSeries: string;
  format: (v: number) => string;
  axisFormat: (v: number) => string;
  tick: (ms: number, spanMs: number) => string;
  labels: Record<string, (symbol: string) => string>;
}

type Handle = (() => void) & { update?: (p: ScreenChartProps) => void };
type ScreenIsland = { mountPairTradingScreen(target: HTMLElement, props: ScreenChartProps): Handle };

const LABELS: ScreenChartProps["labels"] = {
  btc: () => "BTC (reference)",
  long: (s) => `${s} long`,
  short: (s) => `${s} short`,
};

/** Island host for the Screen chart (`islands/pair-trading-screen.svelte`), updated in place. */
export function ScreenChart({ data, series, legs, hidden }: {
  data: ScreenResponse; series: ChartSeries[]; legs: Legs; hidden: ReadonlySet<string>;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const handle = useRef<Handle | null>(null);
  const props = useMemo<ScreenChartProps>(() => {
    const g = axisGeometry(data.lines, legs, hidden);
    const summary =
      `Percent return since ${data.anchor_resolved.instant} for ${series.length} coins on ${data.tf} bars ` +
      `(${data.mode === "btc" ? "relative to BTC" : "in US dollars"}); axis ${fmtAxisPct(g.lo)} to ${fmtAxisPct(g.hi)}` +
      `${g.top.length + g.bottom.length ? `; clipped: ${[...g.top, ...g.bottom].map((c) => c.symbol).join(", ")}` : ""}.`;
    return {
      times: data.times, series, lo: g.lo, hi: g.hi, top: g.top, bottom: g.bottom, height: 380, summary,
      dataSeries: JSON.stringify(series.map((s) => ({ coin_id: s.key, symbol: s.symbol, values: s.values }))),
      format: fmtPct, axisFormat: fmtAxisPct, tick: utcTick, labels: LABELS,
    };
  }, [data, series, legs, hidden]);
  const latest = useRef(props);
  latest.current = props;

  useEffect(() => {
    const target = ref.current;
    if (!target) return;
    let disposed = false;
    loadIslands()
      .then((api) => {
        if (disposed) return;
        handle.current = (api as unknown as ScreenIsland).mountPairTradingScreen(target, latest.current);
      })
      .catch(() => {
        // The counts, lists and coin list still carry every number; a chart that cannot load stays silent.
      });
    return () => {
      disposed = true;
      handle.current?.();
      handle.current = null;
    };
  }, []);

  useEffect(() => {
    handle.current?.update?.(props);
  }, [props]);

  return <div ref={ref} data-testid="pt-chart-host" style={{ width: "100%", minHeight: 380 }} />;
}
