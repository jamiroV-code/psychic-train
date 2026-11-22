"use client";

import { useEffect, useMemo, useRef } from "react";
import { useUniverse } from "@/components/pair-trading/coins/UniverseProvider";
import { btcVolLine } from "@/components/pair-trading/co-movement/CoMoveColumns";
import { useCoMove } from "@/components/pair-trading/co-movement/CoMoveProvider";
import { loadIslands } from "@/lib/island-loader";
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

type Handle = (() => void) & { update?: (p: ScatterProps) => void };
type CoMoveIsland = { mountPairTradingCoMovement(t: HTMLElement, p: ScatterProps): Handle };

function Scatter({ props }: { props: ScatterProps }) {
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
  return <div ref={ref} data-testid="pt-cm-scatter-host" style={{ width: "100%", minHeight: 360 }} />;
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
      <label data-testid="pt-cm-control" style={{ display: "inline-block", margin: "6px 0" }}>
        <span style={{ marginRight: 8, opacity: 0.75 }}>Bar size and window</span>
        <select data-testid="pt-cm-select" value={selection.cm} onChange={(e) => update({ cm: e.target.value })}
          style={{ background: "transparent", color: "inherit", border: "1px solid #4b5563", padding: "3px 6px" }}>
          {CM_OPTIONS.map((o) => (
            <option key={o} value={o} style={{ color: "#111827" }}>{o.replace("-", " · ")} ({expectedBars(o)} returns)</option>
          ))}
          <option value="1d-7d" disabled style={{ color: "#6b7280" }}>1d · 7d (not shown: daily returns over 7 days)</option>
        </select>
      </label>
      {cm.error && (
        <p role="status" data-testid="pt-cm-error">
          {cm.error.replace(/^.*-> \d{3}: /, "")}
          {data ? ` Showing the values loaded at ${formatWhen(data.generated_at)}.` : ""}
        </p>
      )}
      {!data && !cm.error && <p>{cm.loading ? "Loading co-movement…" : "No co-movement data."}</p>}
      {data && (
        <>
          <p data-testid="pt-cm-span">
            {span
              ? `${data.tf} bars, ${data.window} = ${span.bars_expected} returns ending ${formatWhen(span.end)}`
              : `BTC series: ${statePhrase(data.reference.span)}`}
          </p>
          <p data-testid="pt-cm-btc-vol">{btcVolLine(data)}</p>
          <Scatter props={props} />
          {cm.brush && (
            <p data-testid="pt-cm-brushed">
              Coin list filtered to the brushed rectangle.{" "}
              <button type="button" data-testid="pt-cm-clear" onClick={() => cm.setBrush(null)}>Clear</button>
            </p>
          )}
          {edge.length > 0 && (
            <p data-testid="pt-cm-edge">
              Drawn at the left edge (below −0.2): {edge.map((r) => `${r.symbol} ${fmt2(r.corr_btc.value!.r)}`).join(", ")}
            </p>
          )}
          <p aria-label="Not drawn" data-testid="pt-cm-not-drawn" style={{ margin: "4px 0" }}>
            <strong>Not drawn {notDrawn(data).length}:</strong>{" "}
            {notDrawn(data).length === 0 ? "none" : notDrawn(data).map((r, k) => (
              <span key={r.symbol} data-testid={`pt-cm-not-drawn-${r.symbol}`}>
                {k ? "; " : ""}{r.symbol}: {r.is_btc_reference ? "reference series (ratio volatility vs itself is 0)" : statePhrase(r.corr_btc.value === null ? r.corr_btc : r.ratio_vol_per_day)}
              </span>
            ))}
          </p>
          <p data-testid="pt-cm-caption">{cmCaption(data.tf)}</p>
        </>
      )}
    </section>
  );
}
