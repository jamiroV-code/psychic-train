"use client";

import { useEffect, useMemo, useRef } from "react";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { AsofNotApplied } from "@/components/pair-trading/shared/AsofNotApplied";
import { subscribeCursor, useEpochSync, type CursorHandle } from "@/components/pair-trading/shared/EpochSyncProvider";
import { loadPairTradingIslands } from "@/lib/island-loader";
import {
  axisGeometry,
  fmtAxisPct,
  fmtPct,
  fmtUtc,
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
  /** Cursor contract (UI spec 6.3): the bar time under the pointer, at most once per frame; null when it leaves. */
  onCursor: (ms: number | null) => void;
}

type Handle = CursorHandle & { update?: (p: ScreenChartProps) => void };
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
  const bus = useEpochSync();
  // One stable writer for the island's pointer: it sets the bus, never React state or props (9.1).
  const onCursor = useMemo(() => (ms: number | null) => bus?.set({ cursorMs: ms }), [bus]);
  const props = useMemo<ScreenChartProps>(() => {
    const g = axisGeometry(data.lines, legs, hidden);
    const summary =
      `Percent return since ${fmtUtc(data.anchor_resolved.instant)} for ${series.length} coins on ${data.tf} bars ` +
      `(${data.mode === "btc" ? "relative to BTC" : "in US dollars"}); axis ${fmtAxisPct(g.lo)} to ${fmtAxisPct(g.hi)}` +
      `${g.top.length + g.bottom.length ? `; clipped: ${[...g.top, ...g.bottom].map((c) => c.symbol).join(", ")}` : ""}.`;
    return {
      times: data.times, series, lo: g.lo, hi: g.hi, top: g.top, bottom: g.bottom, height: 380, summary,
      dataSeries: JSON.stringify(series.map((s) => ({ coin_id: s.key, symbol: s.symbol, values: s.values }))),
      format: fmtPct, axisFormat: fmtAxisPct, tick: utcTick, labels: LABELS, onCursor,
    };
  }, [data, series, legs, hidden, onCursor]);
  const latest = useRef(props);
  latest.current = props;

  useEffect(() => {
    const target = ref.current;
    if (!target) return;
    let disposed = false;
    loadPairTradingIslands()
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

  useEffect(() => subscribeCursor(bus, handle), [bus]);

  const statusMeta = useMemo(() => {
    const sources = data.sources ?? [];
    const bad = sources.filter((s) => s.state !== "ok");
    const state =
      sources.length === 0 || sources.some((s) => s.state === "ok")
        ? bad.length > 0
          ? ("warning" as const)
          : ("current" as const)
        : ("unavailable" as const);
    return {
      health: { state, reasons: bad.map((s) => `${s.source_id}:${s.state}`) },
      source: sources.map((s) => s.label).filter(Boolean).join(", ") || null,
      asOf: data.times.at(-1) ?? data.anchor_resolved.instant,
      reason: bad[0] ? `${bad[0].source_id}: ${bad[0].state}` : null,
    };
  }, [data]);

  return (
    <div style={{ width: "100%" }}>
      <div className="pt-chart-head">
        <span className="pt-chart-head__title">Returns since anchor ({data.tf})</span>
        <ChartStatus
          health={statusMeta.health}
          source={statusMeta.source}
          asOf={statusMeta.asOf}
          fetchedAt={data.generated_at}
          reason={statusMeta.reason}
          serverTime={data.generated_at}
          testId="pt-screen-chart-status"
        />
        <AsofNotApplied />
      </div>
      <div ref={ref} data-testid="pt-chart-host" className="pt-plot-stage" data-board-surface="comparison"
           style={{ width: "100%", minHeight: 380 }} />
    </div>
  );
}
