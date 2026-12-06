"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { MiniChart } from "@/components/chart/MiniChart";
import { DailyDataGapNotice } from "@/components/screener/DailyDataGapNotice";
import { DeadDataNotice } from "@/components/screener/DeadDataNotice";
import { useLiveData } from "@/components/screener/LiveProvider";
import { RsiChart } from "@/components/screener/RsiChart";
import { useVariant } from "@/components/screener/VariantProvider";
import { fetchChartView } from "@/lib/api/screener";
import { formatRsi } from "@/lib/rsi-format";
import { shareStructure, VOLATILE } from "@/lib/same-data";
import { TIMEFRAMES, type ChartView, type Timeframe } from "@/lib/types/screener";
import { initialDailyRange, enclosingChartRange } from "@/lib/chart-initial-range";
import { chartDataExtent } from "@/lib/chart-session-markers";
import type { ChartRange } from "@/lib/island-loader";

export interface DrillDownViewProps {
  symbol: string;
  onClose?: () => void;
  fetchChart?: (symbol: string, timeframe: Timeframe) => Promise<ChartView>;
}

/** Independent interval and viewport; only same-interval refreshes retain plots. */
export function DrillDownView({ symbol, onClose, fetchChart = fetchChartView }: DrillDownViewProps) {
  const variant = useVariant();
  const [timeframe, setTimeframe] = useState<Timeframe>(variant.drillDownTimeframe);
  const [result, setResult] = useState<{ requested: Timeframe; view: ChartView } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const request = useRef(0);
  const initial = useRef<{ symbol: string; range: ChartRange } | null>(null);
  const { tick, dataVersion } = useLiveData();
  useEffect(() => {
    const id = ++request.current;
    let cancelled = false;
    setError(null);
    fetchChart(symbol, timeframe).then((data) => {
      if (cancelled || id !== request.current) return;
      if (data.timeframe === "1d" && data.chart.server_time && initial.current?.symbol !== symbol) {
        initial.current = { symbol, range: initialDailyRange(data.chart.server_time) };
      }
      setResult((prev) => ({ requested: timeframe, view: shareStructure(prev?.view ?? null, data, VOLATILE) }));
      setError(null);
    }).catch((err: Error) => {
      if (!cancelled && id === request.current) setError(err.message);
    });
    return () => { cancelled = true; };
  }, [symbol, timeframe, fetchChart, tick, dataVersion]);
  const dialogRef = useRef<HTMLDialogElement>(null);
  const backdropDownRef = useRef(false);
  useEffect(() => {
    const node = dialogRef.current;
    if (!node) return;
    if (!node.open) node.showModal();
    return () => {
      if (node.open) node.close();
    };
  }, []);
  const view = result?.requested === timeframe && result.view.symbol === symbol ? result.view : null;
  const chart = view?.chart;
  const actual = view?.timeframe ?? timeframe;
  const initialRange = actual === "1d" && initial.current?.symbol === symbol ? initial.current.range : null;
  const extent = useMemo(() => chart ? chartDataExtent([{ points: chart.price }, { points: chart.sma }, { points: chart.rsi }]) : null, [chart]);
  const navigation = useMemo(() => enclosingChartRange(initialRange, extent), [initialRange, extent]);
  const supported = chart?.source_info.supported_timeframes;
  const intervals = supported ? TIMEFRAMES.filter((tf) => supported.includes(tf) || tf === timeframe) : TIMEFRAMES;
  return (
    <dialog
      ref={dialogRef}
      data-testid="drilldown-view"
      data-board-surface="comparison"
      className="drilldown-dialog"
      aria-label={`${symbol} drill-down`}
      onCancel={(event) => {
        event.preventDefault();
        onClose?.();
      }}
      onPointerDown={(event) => {
        backdropDownRef.current = event.target === dialogRef.current;
      }}
      onPointerCancel={() => {
        backdropDownRef.current = false;
      }}
      onClick={(event) => {
        const shouldClose = backdropDownRef.current && event.target === dialogRef.current;
        backdropDownRef.current = false;
        if (shouldClose) onClose?.();
      }}
    >
      <div className="drilldown-dialog__surface">
        <div className="drilldown-view__header"><span>{symbol}</span>{onClose && <button type="button" onClick={onClose} data-testid="drilldown-close">Close</button>}</div>
        <div role="group" aria-label="Drill-down timeframe" data-testid="drilldown-timeframe-toggle">{intervals.map((tf) => <button key={tf} type="button" data-testid={`drilldown-timeframe-button-${tf}`} aria-pressed={tf === timeframe} onClick={() => { if (tf === timeframe) return; ++request.current; setTimeframe(tf); setError(null); }}>{tf}</button>)}</div>
        {error && <DeadDataNotice testId="drilldown-error" message={error} />}
        {!view && !error && <p role="status">Loading {timeframe}…</p>}
        <DailyDataGapNotice gap={view?.daily_data_gap} showRanges />
        {view && chart && <>
          <MiniChart price={chart.price} sma={chart.sma} height={240} timeframe={actual} initialRange={initialRange} sharedDataExtent={extent} navigationExtent={navigation} />
          <ChartStatus chart={chart} timeframe={actual} />
          {!chart.available && <DeadDataNotice testId="drilldown-chart-unavailable" reason={chart.reason} context="timeframe" />}
          <RsiChart points={chart.rsi} timeframe={actual} initialRange={initialRange} sharedDataExtent={extent} navigationExtent={navigation} chart={chart} />
          {chart.rsi.length > 0 ? <p data-testid="drilldown-rsi-value" className="drilldown-view__rsi-value">RSI 14 ({actual}): {formatRsi(chart.rsi[chart.rsi.length - 1].value)}</p> : <p data-testid="drilldown-rsi-na" className="drilldown-view__rsi-value">RSI 14: N/A ({chart.rsi_reason ?? "reason unavailable"})</p>}
        </>}
      </div>
    </dialog>
  );
}
