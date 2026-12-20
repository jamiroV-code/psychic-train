"use client";

// Conditions tab market series (UI spec 7.4, UI-17; PT-UI-2a D-P2-9): the timetable's `btc-vs-average` and
// `share-above-average` channels over the 365 days ending at `tl_asof` or now, in the timetable's own language. The
// requests are the Timeline's tile requests (`/timeline/context`, no legs, `tf=1d`, calendar quarter tiles through
// `contextTiles`, `useTileLoader`, `mergeTiles`), drawn with the Timeline's own geometry and printed with its `fmtValue`,
// so both pages show the same numbers. One line per channel with its served unit, window and reference, gaps hatched
// with their served phrase, a readout at the last bar closed at or before the pointer, and a `ChartStatus` from the
// tiles' `chart_health`. The share's served note ("today's coin list") shows in both modes, and under `tl_asof` the
// panel tells the shell banner that the share is shown. The web computes no figure.
import { useCallback, useMemo, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { useAsofShareShown } from "@/components/pair-trading/shared/AsofControl";
import { BlockFailed, BlockLoading } from "@/components/pair-trading/shared/BlockState";
import { ReadoutStrip, useReadout } from "@/components/pair-trading/shared/ReadoutStrip";
import { useCrosshair } from "@/components/pair-trading/shared/useCrosshair";
import { CONTEXT_NAME } from "@/components/pair-trading/timeline/TimelineContextControls";
import { ContextPaths, contextGeometry, gapLabels } from "@/components/pair-trading/timeline/TimelineContextLayer";
import { useElementWidth } from "@/components/pair-trading/timeline/TimelineSection";
import { contextTiles, mergeTiles, valueAt, type MergedChannel } from "@/components/pair-trading/timeline/context-tiles";
import { useTileLoader, type Tile } from "@/components/pair-trading/timeline/useTileLoader";
import { getTimelineContext } from "@/lib/api/pair-trading/timeline";
import { formatWhen } from "@/lib/pair-trading/format-value-state";
import { readAsof } from "@/lib/pair-trading/view-params";
import type { ContextKey, ContextQuery, ContextSeriesResponse } from "@/lib/types/pair-trading/timeline-context";
import type { ChartHealth } from "@/lib/types/screener";

export const MARKET_CHANNELS: readonly ContextKey[] = ["btc-vs-average", "share-above-average"];
const DAY_MS = 86_400_000;
const SPAN_MS = 365 * DAY_MS;
const BAND_H = 120;

/** The request of the panel: the two market channels, 1d tiles, no legs, the default spread and window settings. */
export function marketQuery(asof: string | null): ContextQuery {
  return { channels: MARKET_CHANNELS, tf: "1d", anchor: null, long: null, short: null, z_l: 60, c_l: 20, hedge: "unit",
           z_fit: "same", asof };
}

function worst(tiles: readonly ContextSeriesResponse[]): ChartHealth | null {
  const order = ["unavailable", "stale", "warning", "insufficient", "current"];
  let w: ChartHealth | null = null;
  for (const t of tiles) {
    const h = t.chart_health;
    if (h && (!w || order.indexOf(String(h.state)) < order.indexOf(String(w.state)))) w = h;
  }
  return w;
}

function Band({ ch, win, width }: { ch: MergedChannel; win: { from: number; to: number }; width: number }) {
  const geom = contextGeometry(ch, win, width, BAND_H);
  const line = ch.lines[0];
  return (
    <figure className="pt-market-series__band" data-testid={`pt-market-series-${ch.key}`}>
      <figcaption className="pt-market-series__legend">
        <span>{CONTEXT_NAME[ch.key]}</span>
        <span className="pt-muted"> · {ch.unit}{ch.window ? ` · ${ch.window}` : ""}</span>
        {/* The served window can already name the note ("… · today's coin list"): printed once, not twice. */}
        {line?.note && !ch.window?.includes(line.note) && (
          <span className="pt-muted" data-testid={`pt-market-series-${ch.key}-note`}> · {line.note}</span>
        )}
      </figcaption>
      <div className="pt-market-series__plot">
      <svg width={width} height={BAND_H} role="img" aria-label={`${CONTEXT_NAME[ch.key]}, ${ch.unit}`}>
        <ContextPaths geom={geom} top={0} height={BAND_H} width={width} testId={`pt-market-series-${ch.key}-paths`} />
      </svg>
      {geom.ticks.map((t) => (
        <span key={t.label} className="pt-tl-ctx-tick" style={{ top: t.y - 7 }}>{t.label}</span>
      ))}
      {gapLabels(geom.gaps).map((g) => (
        <span key={`${g.left}-${g.phrase}`} className={g.drawn ? "pt-tl-gap pt-tl-ctx-gap-label" : "visually-hidden"}
              data-testid={`pt-market-series-${ch.key}-gap`} style={g.drawn ? { left: g.left } : undefined}>{g.phrase}</span>
      ))}
      </div>
    </figure>
  );
}

export function MarketSeriesPanel({ fetchContext = getTimelineContext, now = () => Date.now() }: {
  fetchContext?: (q: ContextQuery, tile: string, signal?: AbortSignal) => Promise<ContextSeriesResponse>;
  now?: () => number;
}) {
  const { asof } = readAsof(useSearchParams());
  const end = useMemo(() => (asof ? Date.parse(asof) : now()), [asof]); // eslint-disable-line react-hooks/exhaustive-deps
  const win = useMemo(() => ({ from: end - SPAN_MS, to: end }), [end]);
  const q = useMemo(() => marketQuery(asof), [asof]);
  const tiles = useRef(new Map<string, ContextSeriesResponse>());
  const tilesKey = useRef<string | null>(null);
  const [tick, setTick] = useState(0);
  const [failure, setFailure] = useState<{ error: Error; at: number } | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [setStage, width] = useElementWidth(900);
  const plot = useRef<HTMLDivElement | null>(null);
  const line = useRef<HTMLDivElement | null>(null);
  const readout = useReadout();
  const dataKey = `${asof ?? "live"}:${attempt}`;      // Retry asks for every tile again
  if (tilesKey.current !== dataKey) {                   // a new "as known on" time drops the tiles of the old one
    tiles.current.clear();
    tilesKey.current = dataKey;
  }

  useTileLoader<ContextSeriesResponse>({
    window: win, range: win, dataKey, enabled: true,
    tilesFor: (from, to, range) => contextTiles(from, to, range, "1d"),
    load: (tile: Tile, signal) => fetchContext(q, tile.id!, signal).catch((err: unknown) => {
      if (!signal.aborted) setFailure({ error: err instanceof Error ? err : new Error(String(err)), at: Date.now() });
      throw err;
    }),
    onLoad: (tile, r) => {
      tiles.current.set(tile.id!, r);
      setFailure(null);
      setTick((n) => n + 1);
    },
  });

  const loaded = useMemo(() => [...tiles.current.values()],
  // eslint-disable-next-line react-hooks/exhaustive-deps -- the tick marks a new tile
  [tick, dataKey]);
  const merged = useMemo(() => mergeTiles(loaded), [loaded]);
  const channels = MARKET_CHANNELS.flatMap((k) => merged.get(k) ?? []);
  useAsofShareShown(channels.some((c) => c.key === "share-above-average"));

  const onFrame = useCallback((x: number | null) => {
    if (x === null) {
      readout.write({ date: "", ...Object.fromEntries(channels.map((c) => [c.key, ""])) }, false);
      return;
    }
    const t = win.from + (x / width) * (win.to - win.from);
    const values: Record<string, string> = {};
    let close: number | null = null;
    for (const c of channels) {
      const v = c.lines[0] ? valueAt(c.lines[0], t, c.unit) : null;
      values[c.key] = v ? v.text : "no bar closed yet";
      if (v) close = close === null ? v.close : Math.max(close, v.close);
    }
    values.date = close === null ? "no bar closed yet" : formatWhen(new Date(close).toISOString());
    readout.write(values, true);
  }, [channels, readout, win, width]);
  useCrosshair({ plot, line, width, enabled: channels.length > 0, onFrame });

  const health = worst(loaded);
  return (
    <section className="pt-market-series" data-testid="pt-market-series" aria-label="Market series">
      <div className="pt-chart-head">
        <span className="pt-chart-head__title">Market series, 1d bars, {formatWhen(new Date(win.from).toISOString()).slice(0, 10)} to {formatWhen(new Date(win.to).toISOString())}</span>
        {loaded.length > 0 && (
          <ChartStatus health={health} source="Pair Trading timeline context" asOf={loaded.at(-1)?.generated_at ?? null}
                       testId="pt-market-series-status" />
        )}
      </div>
      {failure && (
        <BlockFailed block="Market series" error={failure.error} at={failure.at} testId="pt-market-series-error"
                     onRetry={() => { setFailure(null); setAttempt((n) => n + 1); }} />
      )}
      {!loaded.length && !failure && <BlockLoading block="Market series" rows={2} testId="pt-market-series-loading" />}
      <div className="pt-market-series__stage pt-plot-stage" data-board-surface="comparison" ref={(el) => { plot.current = el; setStage(el); }}>
        <div className="pt-market-series__crosshair" ref={line} style={{ display: "none" }} aria-hidden="true" />
        {channels.map((c) => <Band key={c.key} ch={c} win={win} width={width} />)}
      </div>
      <ReadoutStrip readout={readout} testId="pt-market-series-readout"
                    slots={[{ key: "date", label: "bar close" }, ...channels.map((c) => ({ key: c.key, label: CONTEXT_NAME[c.key] }))]} />
    </section>
  );
}
