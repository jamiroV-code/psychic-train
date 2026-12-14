"use client";

import { useEffect, useMemo, useRef } from "react";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { loadIslands } from "@/lib/island-loader";
import { fmtAxisPct, fmtPct, utcTick, type ChartSeries } from "@/lib/pair-trading/screen-lines";
import { legsAxis, ratioGeometry } from "@/components/pair-trading/pair/ratio-geometry";
import type { ChartHealth } from "@/lib/types/screener";
import type { GapSpan, PairResponse } from "@/lib/types/pair-trading/pair";

type Handle = (() => void) & { update?: (p: object) => void };
type Islands = Record<string, (target: HTMLElement, props: object) => Handle>;

/** Mounts one island export once and hands it new props in place. A chart that cannot load stays silent: the
 *  figures and tables carry every number. */
function useIsland(mount: string, props: object) {
  const ref = useRef<HTMLDivElement>(null);
  const handle = useRef<Handle | null>(null);
  const latest = useRef(props);
  latest.current = props;
  useEffect(() => {
    const target = ref.current;
    if (!target) return;
    let disposed = false;
    loadIslands()
      .then((api) => {
        if (!disposed) handle.current = (api as unknown as Islands)[mount](target, latest.current);
      })
      .catch(() => {});
    return () => {
      disposed = true;
      handle.current?.();
      handle.current = null;
    };
  }, [mount]);
  useEffect(() => {
    handle.current?.update?.(props);
  }, [props]);
  return ref;
}

/** The ratio with gap bands at real width (main chart and 48-hour inset). */
export function RatioChart({
  times,
  values,
  gaps,
  height,
  testId,
  title,
  ylabel,
  summary,
  health,
  source,
  fetchedAt,
  reason,
}: {
  times: string[];
  values: (number | null)[];
  gaps: GapSpan[];
  height: number;
  testId: string;
  title?: string;
  ylabel: string;
  summary: string;
  health?: ChartHealth | null;
  source?: string | null;
  fetchedAt?: string | null;
  reason?: string | null;
}) {
  const props = useMemo(() => {
    const g = ratioGeometry(times, values, gaps);
    return { points: g.points, lo: g.lo, hi: g.hi, left: g.left, right: g.right, bands: g.bands, anchor: g.anchor,
             height, summary, geometry: g.summary, ylabel, tick: utcTick, testid: testId };
  }, [times, values, gaps, height, testId, ylabel, summary]);
  const ref = useIsland("mountPairTradingRatio", props);
  const validCount = values.filter((v) => v !== null).length;
  return (
    <div style={{ width: "100%" }}>
      <div className="pt-chart-head">
        {title && <h3>{title}</h3>}
        <ChartStatus
          health={health ?? { state: validCount > 0 ? "current" : "unavailable", reasons: reason ? [reason] : [] }}
          source={source ?? "pair-trading"}
          asOf={times.at(-1) ?? null}
          fetchedAt={fetchedAt}
          reason={reason}
          serverTime={fetchedAt}
          testId={`${testId}-status`}
        />
      </div>
      <div ref={ref} className="analytic-plot" data-testid={`${testId}-host`} style={{ width: "100%", minHeight: height }} />
    </div>
  );
}

const LABELS = { long: (s: string) => s, short: (s: string) => s };

/** Each leg's change since the anchor in US dollars, two lines in the leg colours (the Screen's island). */
export function LegsChart({ data, title }: { data: PairResponse; title?: string }) {
  const props = useMemo(() => {
    const { long, short } = data.legs;
    const series: ChartSeries[] = [
      { key: "long", symbol: long.symbol, kind: "long", late: false, start: 0, values: long.changes },
      { key: "short", symbol: short.symbol, kind: "short", late: false, start: 0, values: short.changes },
    ];
    const a = legsAxis([long.changes, short.changes]);
    return {
      times: data.ratio.times, series, lo: a.lo, hi: a.hi, top: [], bottom: [], height: 240,
      summary: `Each leg since the anchor in US dollars (${data.tf}): ${long.symbol} and ${short.symbol}.`,
      dataSeries: JSON.stringify(series.map((s) => ({ symbol: s.symbol, values: s.values }))),
      format: fmtPct, axisFormat: fmtAxisPct, tick: utcTick, labels: LABELS,
    };
  }, [data]);
  const ref = useIsland("mountPairTradingScreen", props);
  const badSources = (data.sources ?? []).filter((s) => s.state !== "ok");
  return (
    <div style={{ width: "100%" }}>
      <div className="pt-chart-head">
        {title && <h3>{title}</h3>}
        <ChartStatus
          health={{
            state: badSources.length > 0 ? "warning" : "current",
            reasons: badSources.map((s) => `${s.source_id}:${s.state}`),
          }}
          source={[data.legs.long.source_label, data.legs.short.source_label].filter(Boolean).join(", ") || "pair-trading"}
          asOf={data.ratio.times.at(-1) ?? null}
          fetchedAt={data.generated_at}
          reason={badSources[0] ? `${badSources[0].source_id}: ${badSources[0].state}` : null}
          serverTime={data.generated_at}
          testId="pt-legs-chart-status"
        />
      </div>
      <div ref={ref} className="analytic-plot" data-testid="pt-legs-chart" style={{ width: "100%", minHeight: 240 }} />
    </div>
  );
}

export function ratioTitle(d: PairResponse): string {
  return `Ratio ${d.legs.long.symbol} / ${d.legs.short.symbol} (${d.legs.long.symbol} price in ${d.legs.short.symbol}), ${d.tf}`;
}
