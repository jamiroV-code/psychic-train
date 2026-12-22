"use client";

import { statusSummary } from "@/lib/pair-trading/status-summary";
import { useEffect, useMemo, useRef } from "react";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { AsofNotApplied } from "@/components/pair-trading/shared/AsofNotApplied";
import { subscribeCursor, useEpochSync, type CursorHandle } from "@/components/pair-trading/shared/EpochSyncProvider";
import { useUniverse } from "@/components/pair-trading/coins/UniverseProvider";
import { btcVolLine } from "@/components/pair-trading/co-movement/CoMoveColumns";
import { useCoMove } from "@/components/pair-trading/co-movement/CoMoveProvider";
import { BlockFailed, BlockLoading, BlockRefused, serverWords } from "@/components/pair-trading/shared/BlockState";
import { loadPairTradingIslands } from "@/lib/island-loader";
import { CM_OPTIONS, type Brush, cmCaption, expectedBars, fmt2, fmtVol, statePhrase } from "@/lib/pair-trading/co-movement";
import { formatWhen } from "@/lib/pair-trading/format-value-state";
import { usePairSelection } from "@/lib/pair-trading/selection";
import type { CoMoveResponse } from "@/lib/types/pair-trading/co-movement";

interface Dot {
  key: string;
  symbol: string;
  x: number;
  y: number;
  kind: "long" | "short" | "other";
}

interface ScatterProps {
  dots: Dot[];
  height: number;
  summary: string;
  onBrush: (b: Brush | null) => void;
  brush: Brush | null;
  format: (v: number) => string;
  formatVol: (v: number) => string;
}

type Handle = CursorHandle & { update?: (p: ScatterProps) => void };
type CoMoveIsland = { mountPairTradingCoMovement(t: HTMLElement, p: ScatterProps): Handle };

function Scatter({ props }: { props: ScatterProps }) {
  const ref = useRef<HTMLDivElement>(null);
  const handle = useRef<Handle | null>(null);
  const bus = useEpochSync();
  const latest = useRef(props);
  latest.current = props;
  useEffect(() => {
    const target = ref.current;
    if (!target) return;
    let disposed = false;
    loadPairTradingIslands()
      .then((api) => {
        if (!disposed) handle.current = (api as unknown as CoMoveIsland).mountPairTradingCoMovement(target, latest.current);
      })
      .catch(() => {
        // The coin list columns carry every value; a scatter that cannot load stays silent.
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
  return <div ref={ref} data-testid="pt-cm-scatter-host" className="pt-plot-stage" data-board-surface="comparison"
              style={{ width: "100%", minHeight: 360 }} />;
}

function notDrawn(data: CoMoveResponse) {
  return data.rows.filter((r) => r.corr_btc.value === null || r.ratio_vol_per_day.value === null ||
    r.ratio_vol_per_day.value <= 0);
}

/** The "Co-movement with BTC" chart tab (REF 17.3): bar size and window, scatter, coins not drawn, caption. */
export function CoMoveView() {
  const universe = useUniverse();
  const { selection, update } = usePairSelection(universe.symbols);
  const cm = useCoMove();
  const data = cm?.data ?? null;
  const dots = useMemo<Dot[]>(() => (data ? data.rows.filter((r) => !notDrawn(data).includes(r)).map((r) => ({
    key: r.coin_id ?? r.symbol, symbol: r.symbol, x: r.corr_btc.value!.r, y: r.ratio_vol_per_day.value!,
    kind: r.symbol === selection.long ? "long" : r.symbol === selection.short ? "short" : "other",
  })) : []), [data, selection.long, selection.short]);
  const setBrush = cm?.setBrush;
  const props = useMemo<ScatterProps>(() => ({
    dots, height: 360, brush: cm?.brush ?? null, format: fmt2, formatVol: fmtVol,
    onBrush: (b) => setBrush?.(b),
    summary: `Correlation of returns with BTC against ratio volatility vs BTC per day for ${dots.length} coins` +
      (data ? ` (${data.tf} bars, ${data.window})` : ""),
  }), [dots, cm?.brush, setBrush, data]);
  if (!cm) return null;
  const span = data?.reference.span.value;
  const edge = data ? data.rows.filter((r) => (r.corr_btc.value?.r ?? 0) < -0.2) : [];
  return (
    <section aria-label="Co-movement with BTC" data-testid="pt-cm-view">
      <label data-testid="pt-cm-control" className="pt-cm-control">
        <span className="pt-control__label">Bar size and window</span>
        <select data-testid="pt-cm-select" value={selection.cm} onChange={(e) => update({ cm: e.target.value })}>
          {CM_OPTIONS.map((o) => (
            <option key={o} value={o}>{o.replace("-", " · ")} ({expectedBars(o)} returns)</option>
          ))}
          <option value="1d-7d" disabled>1d · 7d (not shown: daily returns over 7 days)</option>
        </select>
      </label>
      {cm.error && (serverWords(cm.error) ? (
        <BlockRefused words={serverWords(cm.error)!} at={cm.failedAt ?? Date.now()} shownLoadedAt={data?.generated_at ?? null}
                      testId="pt-cm-error" />
      ) : (
        <BlockFailed block="Co-movement" error={cm.error} at={cm.failedAt ?? Date.now()} onRetry={cm.reload}
                     shownLoadedAt={data?.generated_at ?? null} testId="pt-cm-error" />
      ))}
      {!data && !cm.error && (cm.loading ? <BlockLoading block="Co-movement" testId="pt-cm-loading" />
        : <p className="pt-meta">No co-movement data.</p>)}
      {data && (
        <>
          <p data-testid="pt-cm-span" className="pt-meta">
            {span
              ? `${data.tf} bars, ${data.window} = ${span.bars_expected} returns ending ${formatWhen(span.end)}`
              : `BTC series: ${statePhrase(data.reference.span)}`}
          </p>
          <p data-testid="pt-cm-btc-vol" className="pt-meta">{btcVolLine(data)}</p>
          <div className="analytic-plot pt-plot" data-board-surface="comparison">
            <div className="pt-chart-head">
              <span className="pt-chart-head__title">Co-movement with BTC ({data.tf}, {data.window})</span>
              <ChartStatus
                health={{
                  state:
                    cm.error && !data
                      ? "unavailable"
                      : data.sources.some((s) => s.state !== "ok") || cm.error
                        ? "warning"
                        : "current",
                  reasons: cm.error
                    ? ["request-failed"]
                    : data.sources.filter((s) => s.state !== "ok").map((s) => `${s.source_id}:${s.state}`),
                }}
                source={statusSummary(data.sources).source}
                asOf={span?.end ?? data.history_times.at(-1) ?? null}
                fetchedAt={data.generated_at}
                reason={cm.error ? "request-failed" : data.sources.find((s) => s.state !== "ok")?.state ?? null}
                serverTime={data.generated_at}
                testId="pt-cm-chart-status"
              />
              <AsofNotApplied />
            </div>
            <Scatter props={props} />
          </div>
          {cm.brush && (
            <p data-testid="pt-cm-brushed" className="pt-meta">
              Coin list filtered to the brushed rectangle.{" "}
              <button type="button" data-testid="pt-cm-clear" onClick={() => cm.setBrush(null)}>Clear</button>
            </p>
          )}
          {edge.length > 0 && (
            <p data-testid="pt-cm-edge" className="pt-meta">
              Drawn at the left edge (below −0.2): {edge.map((r) => `${r.symbol} ${fmt2(r.corr_btc.value!.r)}`).join(", ")}
            </p>
          )}
          <p aria-label="Not drawn" data-testid="pt-cm-not-drawn" className="pt-meta">
            <strong>Not drawn {notDrawn(data).length}:</strong>{" "}
            {notDrawn(data).length === 0 ? "none" : notDrawn(data).map((r, k) => (
              <span key={r.symbol} data-testid={`pt-cm-not-drawn-${r.symbol}`}>
                {k ? "; " : ""}{r.symbol}: {r.is_btc_reference ? "reference series (ratio volatility vs itself is 0)" : statePhrase(r.corr_btc.value === null ? r.corr_btc : r.ratio_vol_per_day)}
              </span>
            ))}
          </p>
          <p data-testid="pt-cm-caption" className="pt-meta">{cmCaption(data.tf)}</p>
        </>
      )}
    </section>
  );
}
