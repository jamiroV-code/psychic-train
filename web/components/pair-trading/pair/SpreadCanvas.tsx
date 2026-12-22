"use client";

// The Pair canvas's Spread z mode (UI spec 7.7; UI-29): the spread z, β and the L1b strip read `/timeline/context`
// with the same parameters the timetable sends (`tl_z_l`, `tl_c_l`, `tl_hedge`, `tl_z_fit`, the anchor and `tl_asof`),
// merged by the timetable's own `mergeTiles` and drawn by its own geometry (`contextGeometry`, `ContextPaths`,
// `stripGeometry`): no second computation and no second path, so both pages show identical values. The readout
// prints the served values at the last bar. Under it, the distribution strip draws the served `z_hist` (UI-32), so z
// has one home on the page.
import { useEffect, useMemo, useState } from "react";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { DistributionStrip, servedZHist } from "@/components/pair-trading/pair/DistributionStrip";
import { BlockFailed, BlockLoading, toError } from "@/components/pair-trading/shared/BlockState";
import { contextTiles, lastAt, mergeTiles, valueAt, type MergedChannel } from "@/components/pair-trading/timeline/context-tiles";
import { ContextPaths, contextGeometry } from "@/components/pair-trading/timeline/TimelineContextLayer";
import { STRIP_NAME, StripPaths, TimelineCoMovementStrip, stripGeometry } from "@/components/pair-trading/timeline/TimelineCoMovementStrip";
import { utcTick } from "@/lib/pair-trading/screen-lines";
import { useElementWidth } from "@/components/pair-trading/timeline/TimelineSection";
import { DAY_MS } from "@/components/pair-trading/timeline/layout";
import { getTimelineContext } from "@/lib/api/pair-trading/timeline";
import type { ContextKey, ContextQuery, ContextSeriesResponse } from "@/lib/types/pair-trading/timeline-context";
import type { TimelineTier } from "@/lib/types/pair-trading/timeline";

export const SPREAD_HEIGHT = 220;
/** The channels of the Spread z canvas: z first, then the L1b strip as the timetable stacks it. */
export const SPREAD_CHANNELS: readonly ContextKey[] = ["spread-standardized", "corr", "vol-ratio", "hedge-ratio"];
/** Days of history per tier: the timetable's tier limits (1h 14 d, 4h 120 d), a year at 1d. */
export const SPAN_DAYS: Readonly<Record<TimelineTier, number>> = { "1h": 14, "4h": 120, "1d": 365 };

/** The Pair page's interval as a context tier: 15m bars read at 1h (the finest context tier). */
export const tierOf = (tf: string | null): TimelineTier => (tf === "4h" || tf === "1d" ? tf : "1h");

/** Room for the date row under the canvas. */
const DATE_H = 20;

/** Dates under the canvas: about one per 110 px, at whole UTC days, kept inside the plot. */
export function dateTicks(win: { from: number; to: number }, width: number): { ms: number; x: number; label: string }[] {
  const span = win.to - win.from;
  const n = Math.max(2, Math.floor(width / 110));
  const step = Math.max(DAY_MS, Math.ceil(span / n / DAY_MS) * DAY_MS);
  const out = [];
  for (let ms = Math.ceil(win.from / DAY_MS) * DAY_MS; ms <= win.to; ms += step) {
    const x = ((ms - win.from) / span) * width;
    if (x >= 24 && x <= width - 24) out.push({ ms, x, label: utcTick(ms, span) });
  }
  return out;
}

export interface SpreadCanvasProps {
  query: Omit<ContextQuery, "channels">;
  /** The present (ms): the newest window end; `tl_asof` when set. */
  now: number;
  fetchContext?: typeof getTimelineContext;
}

export function SpreadCanvas({ query, now, fetchContext = getTimelineContext }: SpreadCanvasProps) {
  const q = useMemo<ContextQuery>(() => ({ ...query, channels: SPREAD_CHANNELS }), [query]);
  const win = useMemo(() => ({ from: now - SPAN_DAYS[q.tf] * DAY_MS, to: now }), [now, q.tf]);
  const [tiles, setTiles] = useState<ContextSeriesResponse[] | null>(null);
  const [error, setError] = useState<{ error: Error; at: number } | null>(null);
  const [attempt, setAttempt] = useState(0);
  const key = JSON.stringify([q, win]);
  useEffect(() => {
    const ctl = new AbortController();
    const ids = contextTiles(win.from, win.to, win, q.tf).map((t) => t.id!);
    Promise.all(ids.map((id) => fetchContext(q, id, ctl.signal)))
      .then((r) => { if (!ctl.signal.aborted) { setTiles(r); setError(null); } })
      .catch((e: unknown) => { if (!ctl.signal.aborted) setError({ error: toError(e), at: Date.now() }); });
    return () => ctl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the key carries the request identity
  }, [key, attempt]);
  const [setStage, width] = useElementWidth(720);
  const merged = useMemo(() => mergeTiles(tiles ?? []), [tiles]);
  const z = merged.get("spread-standardized") ?? null;
  const strip = useMemo(() => SPREAD_CHANNELS.slice(1).flatMap((k) => merged.get(k) ?? []), [merged]);
  const zGeom = useMemo(() => (z ? contextGeometry(z, win, width, SPREAD_HEIGHT) : null), [z, win, width]);
  const sGeom = useMemo(() => stripGeometry(strip, win, width), [strip, win, width]);
  const last = tiles?.reduce<string | null>((m, t) => (t.newest_close && (!m || t.newest_close > m) ? t.newest_close : m), null) ?? null;
  const at = last ? Date.parse(last) : now;
  const read = (ch: MergedChannel | null, line = 0) => (ch?.lines[line] ? valueAt(ch.lines[line], at, ch.unit)?.text ?? "no value" : "no value");
  const k = z?.lines[0] ? lastAt(z.lines[0].t, at) : -1;
  const b = k >= 0 ? (z?.extra.beta?.[k] as number | null | undefined) : null;
  const beta = b === null || b === undefined ? "no value" : b.toFixed(3);
  return (
    <section className="pt-pair-box" aria-label="Spread z" data-testid="pt-spread-canvas">
      <div className="pt-chart-head">
        <h3>Spread z {z?.window ? `(${z.window})` : ""}</h3>
        {tiles && <ChartStatus health={tiles.at(-1)?.chart_health ?? null} source="Pair Trading context" asOf={last}
                               testId="pt-spread-status" />}
      </div>
      {error && <BlockFailed block="The spread z" error={error.error} at={error.at} onRetry={() => setAttempt((n) => n + 1)}
                             testId="pt-spread-error" />}
      {!tiles ? (!error && <BlockLoading block="The spread z" testId="pt-spread-loading" />) : (
        <>
          <p className="pt-meta pt-readout" data-testid="pt-spread-readout">
            bar close {last ? `${last.slice(0, 16).replace("T", " ")} UTC` : "none"} ·{" "}
            <span data-testid="pt-spread-readout-z">z {read(z)}</span> · <span data-testid="pt-spread-readout-beta">β {beta}</span>
            {strip.map((c) => <span key={c.key} data-testid={`pt-spread-readout-${c.key}`}> · {STRIP_NAME[c.key] ?? c.key} {read(c)}</span>)}
          </p>
          {/* The z plot with its value axis, the co-movement strip with its row names (as on the Timeline), and the
              dates under both (19-12-26: the canvas had neither numbers, dates nor names). */}
          <div className="analytic-plot pt-plot-stage pt-spread-stage" data-board-surface="comparison" ref={setStage}
               data-testid="pt-spread-stage" style={{ height: SPREAD_HEIGHT + sGeom.height + 8 + DATE_H }}>
            <svg width={width} height={SPREAD_HEIGHT + sGeom.height + 8} role="img" aria-label="Spread z with the co-movement strip">
              {zGeom && <ContextPaths geom={zGeom} top={0} height={SPREAD_HEIGHT} width={width} testId="pt-spread-z" />}
              <StripPaths strip={sGeom} top={SPREAD_HEIGHT + 8} width={width} />
            </svg>
            {zGeom?.ticks.map((t) => (
              <span key={t.label} className="pt-tl-ctx-tick" style={{ top: t.y - 7 }} data-testid="pt-spread-tick">z {t.label}</span>
            ))}
            {sGeom.rows.length > 0 && <TimelineCoMovementStrip strip={sGeom} health={tiles.at(-1)?.chart_health ?? null} asOf={last} top={SPREAD_HEIGHT + 8} />}
            {dateTicks(win, width).map((d) => (
              <span key={d.ms} className="pt-spread-date" style={{ left: d.x, top: SPREAD_HEIGHT + sGeom.height + 10 }}
                    data-testid="pt-spread-date">{d.label}</span>
            ))}
          </div>
          <DistributionStrip h={servedZHist(tiles)} width={width} />
        </>
      )}
    </section>
  );
}
