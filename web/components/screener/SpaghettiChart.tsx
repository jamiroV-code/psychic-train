"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useLiveData } from "@/components/screener/LiveProvider";
import type { SimpleLinesProps } from "@/lib/island-loader";
import { shareStructure, VOLATILE } from "@/lib/same-data";
import { useSimpleLines } from "@/lib/use-simple-lines";
import {
  buildSpaghettiLines,
  spaghettiLegend,
  spaghettiSpanText,
} from "@/lib/spaghetti-lines";
import { DeadDataNotice } from "@/components/screener/DeadDataNotice";
import { fetchSpaghetti as fetchSpaghettiDefault } from "@/lib/api/screener";
import type { SpaghettiResponse, Timeframe } from "@/lib/types/screener";
import { useUserTimeMarkers } from "@/components/chart/ChartMarkersProvider";
import { AddTimeMarkerButton } from "@/components/chart/TimeMarkersControl";
import { initialDailyRange, enclosingChartRange } from "@/lib/chart-initial-range";
import { cashSessionMarkers, chartDataExtent } from "@/lib/chart-session-markers";
import type { ChartRange } from "@/lib/island-loader";

export interface SpaghettiChartProps {
  /** The board's timeframe; the chart follows it and has no control of its own. */
  timeframe: Timeframe;
  // Injectable for tests; defaults to the real API client.
  fetchSpaghetti?: (timeframe: Timeframe) => Promise<SpaghettiResponse>;
  // T41 / S5b: given `hidden`, the toggles are controlled by the parent
  // (the saved layout); without it they stay in memory as before.
  hidden?: readonly string[];
  onToggle?: (symbol: string) => void;
  // A change refetches at once (a coin was added or removed).
  reloadToken?: number;
}

/** Comparison identity belongs to the core rail; legend buttons only change visibility. */
export function SpaghettiChart({
  timeframe,
  fetchSpaghetti = fetchSpaghettiDefault,
  hidden: controlled,
  onToggle,
  reloadToken = 0,
}: SpaghettiChartProps) {
  const [data, setData] = useState<SpaghettiResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [localHidden, setLocalHidden] = useState<ReadonlySet<string>>(() => new Set());
  // Keyed on the SORTED list: an equal list in any order keeps the same Set,
  // so `lines` and the island props stay and the chart is not touched.
  const controlledKey = controlled ? [...controlled].sort().join(",") : null;
  const controlledSet = useMemo<ReadonlySet<string> | null>(
    () => (controlledKey === null ? null : new Set(controlledKey ? controlledKey.split(",") : [])),
    [controlledKey],
  );
  const hidden = controlledSet ?? localHidden;
  const containerRef = useRef<HTMLDivElement>(null);
  const manual = useUserTimeMarkers();
  const initial = useRef<ChartRange | null>(null);
  const request = useRef(0);

  const { dataVersion } = useLiveData();

  useEffect(() => {
    let cancelled = false;
    const id = ++request.current;
    fetchSpaghetti(timeframe)
      .then((res) => {
        if (cancelled || id !== request.current) return;
        if (res.timeframe === "1d" && !initial.current && res.server_time) initial.current = initialDailyRange(res.server_time);
        setData((prev) => shareStructure(prev, res, VOLATILE));
        setError(null);
      })
      .catch((err: Error) => {
        if (!cancelled && id === request.current) setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [timeframe, fetchSpaghetti, dataVersion, reloadToken]);

  const current = data?.timeframe === timeframe ? data : null;
  const allLines = useMemo(() => current ? buildSpaghettiLines(current) : [], [current]);
  const lines = useMemo(() => allLines.filter((line) => !hidden.has(line.key.slice(line.key.indexOf(":") + 1))), [allLines, hidden]);
  const extent = useMemo(() => chartDataExtent(allLines), [allLines]);
  const navigation = useMemo(() => enclosingChartRange(timeframe === "1d" ? initial.current : null, extent), [extent, timeframe]);
  const markers = useMemo(() => [...manual, ...cashSessionMarkers(timeframe, current ? [...current.series, ...current.references].map((line) => line.source_info) : [], current?.cash_sessions)], [manual, timeframe, current]);
  const legend = useMemo(() => current ? spaghettiLegend(current) : [], [current]);
  const span = current ? spaghettiSpanText(current) : null;
  const chartTimeframe = current?.timeframe ?? timeframe;

  const islandProps = useMemo<SimpleLinesProps>(
    () => ({
      series: lines,
      height: 320,
      profile: "comparison",
      axisKind: "percent",
      initialRange: chartTimeframe === "1d" ? initial.current : null,
      sharedDataExtent: extent,
      navigationExtent: navigation,
      markers,
      label: span ? `Percent change from the window start. ${span}` : "Percent change from the window start",
      timeframe: chartTimeframe,
    }),
    [lines, span, chartTimeframe, extent, navigation, markers],
  );
  useSimpleLines(containerRef, islandProps, "spaghetti");

  const toggle = (symbol: string) => {
    onToggle?.(symbol);
    if (controlledSet) return;
    setLocalHidden((prev) => {
      const next = new Set(prev);
      if (next.has(symbol)) next.delete(symbol);
      else next.add(symbol);
      return next;
    });
  };

  const available = legend.filter((e) => e.available);
  const unavailable = legend.filter((e) => !e.available);

  return (
    <section data-testid="spaghetti-chart" aria-label="Percent change from the window start" className="spaghetti-chart">
      <AddTimeMarkerButton title="Comparison" />
      {span && (
        <p data-testid="spaghetti-span" className="spaghetti-chart__span">
          {span}
        </p>
      )}

      {error && <DeadDataNotice testId="spaghetti-error" message={error} />}

      {/* Which line is which, and a switch for each. On the light strip
          because the glyph colours are plot colours. */}
      {available.length > 0 && (
        <div className="plot-legend" data-testid="spaghetti-legend" role="group" aria-label="Lines shown">
          {available.map((e) => (
            <button
              key={`${e.reference ? "reference" : "coin"}:${e.symbol}`}
              type="button"
              className="spaghetti-chart__toggle"
              data-testid={`spaghetti-toggle-${e.symbol}`}
              data-reference={e.reference ? "true" : undefined}
              aria-pressed={!hidden.has(e.symbol)}
              onClick={() => toggle(e.symbol)}
            >
              <span className="legend-glyph" style={{ color: e.color }} aria-hidden="true">
                {e.reference ? "▬" : "―"}
              </span>{" "}
              <span className="plot-legend__label">{e.symbol}{e.reference ? " reference" : ""}</span>
            </button>
          ))}
        </div>
      )}

      <div ref={containerRef} data-testid="spaghetti-chart-container" />

      {unavailable.length > 0 && (
        <div className="spaghetti-chart__note">
          {unavailable.map((e) => (
            <span key={e.symbol} data-testid={`spaghetti-note-${e.symbol}`}>
              {e.symbol}: <DeadDataNotice testId={`spaghetti-reason-${e.symbol}`} reason={e.reason} context="window" />
            </span>
          ))}
        </div>
      )}
    </section>
  );
}
