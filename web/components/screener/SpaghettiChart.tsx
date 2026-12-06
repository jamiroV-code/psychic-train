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
import type { ChartHealth, SpaghettiLine, SpaghettiResponse, Timeframe } from "@/lib/types/screener";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { useOptionalChartMarkers, useUserTimeMarkers } from "@/components/chart/ChartMarkersProvider";
import { initialDailyRange, enclosingChartRange } from "@/lib/chart-initial-range";
import { chartDataExtent } from "@/lib/chart-session-markers";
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
  const guideStore = useOptionalChartMarkers()?.guideStore;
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
  const legend = useMemo(() => current ? spaghettiLegend(current) : [], [current]);
  const span = current ? spaghettiSpanText(current) : null;
  const chartTimeframe = current?.timeframe ?? timeframe;
  const spaghettiMeta = useMemo<{
    health: ChartHealth | null;
    source: string | null;
    asOf: string | null;
    fetchedAt: string | null;
    reason: string | null;
  }>(() => {
    if (!current) {
      return {
        health: error ? { state: "unavailable", reasons: ["request-failed"] } : null,
        source: null,
        asOf: null,
        fetchedAt: null,
        reason: error ? "request-failed" : null,
      };
    }
    const all: SpaghettiLine[] = [...current.series, ...current.references];
    const reasons = Array.from(new Set(all.flatMap((line) => line.health?.reasons ?? (line.reason ? [line.reason] : []))));
    const anyUnavailable = all.some((line) => line.health?.state === "unavailable" || !line.available);
    const anyWarning = all.some((line) => line.health?.state === "warning" || line.stale);
    const allAvailable = all.some((line) => line.available);
    const state: ChartHealth["state"] = !allAvailable || (anyUnavailable && !all.some((l) => l.health?.state === "current"))
      ? "unavailable"
      : anyUnavailable || anyWarning || reasons.length > 0
        ? "warning"
        : "current";
    const sources = Array.from(new Set(all.map((line) => line.source).filter((s): s is string => Boolean(s))));
    const asOfList = all.map((line) => line.last_bar_ts).filter((t): t is string => Boolean(t)).sort();
    const fetchedList = all.map((line) => line.fetched_at).filter((t): t is string => Boolean(t)).sort();
    return {
      health: { state, reasons },
      source: sources.join(", ") || null,
      asOf: asOfList.at(-1) ?? null,
      fetchedAt: fetchedList.at(-1) ?? null,
      reason: reasons[0] ?? null,
    };
  }, [current, error]);

  const islandProps = useMemo<SimpleLinesProps>(
    () => ({
      series: lines,
      height: 320,
      profile: "comparison",
      axisKind: "percent",
      initialRange: chartTimeframe === "1d" ? initial.current : null,
      sharedDataExtent: extent,
      navigationExtent: navigation,
      markers: manual,
      label: span ? `Percent change from the window start. ${span}` : "Percent change from the window start",
      timeframe: chartTimeframe,
      ...(guideStore ? { guideStore } : {}),
    }),
    [lines, span, chartTimeframe, extent, navigation, manual, guideStore],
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
      <div className="spaghetti-chart__head">
        {span && (
          <p data-testid="spaghetti-span" className="spaghetti-chart__span">
            {span}
          </p>
        )}
        <ChartStatus
          health={spaghettiMeta.health}
          source={spaghettiMeta.source}
          asOf={spaghettiMeta.asOf}
          fetchedAt={spaghettiMeta.fetchedAt}
          reason={spaghettiMeta.reason}
          serverTime={current?.server_time}
          testId="spaghetti-chart-status"
        />
      </div>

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
              <span className="plot-legend__label">{e.symbol}</span>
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
