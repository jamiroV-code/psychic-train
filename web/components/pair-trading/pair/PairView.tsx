"use client";

import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useLiveData } from "@/components/screener/LiveProvider";
import { useUniverse } from "@/components/pair-trading/coins/UniverseProvider";
import { ActivityCards } from "@/components/pair-trading/pair/ActivityCards";
import { CanvasWidthPresets, useCanvasWidth } from "@/components/pair-trading/pair/CanvasWidth";
import { ContextBlock } from "@/components/pair-trading/pair/ContextBlock";
import { EvidenceColumn, type EvidenceColumnProps } from "@/components/pair-trading/pair/EvidenceColumn";
import { LegsChart, RatioChart, ratioTitle } from "@/components/pair-trading/pair/PairCharts";
import {
  EMPTY_TEXT, TFS, fmtSignedPctDigits, headerLine, splitText, utc,
} from "@/components/pair-trading/pair/pair-format";
import { SinceAnchorBox } from "@/components/pair-trading/pair/SinceAnchorBox";
import { SpreadCanvas, tierOf } from "@/components/pair-trading/pair/SpreadCanvas";
import { useEpochSync } from "@/components/pair-trading/shared/EpochSyncProvider";
import { readSettings } from "@/components/pair-trading/timeline/TimelineSection";
import { getTimelineContext } from "@/lib/api/pair-trading/timeline";
import { CANVASES, parseViewParams, readAsof, writeViewParams, type Canvas } from "@/lib/pair-trading/view-params";
import { BlockFailed, BlockLoading, toError } from "@/components/pair-trading/shared/BlockState";
import { AsofNotApplied } from "@/components/pair-trading/shared/AsofNotApplied";
import { Splitter } from "@/components/pair-trading/shared/Splitter";
import { useHoldSection } from "@/components/pair-trading/status/SectionStatus";
import { fetchPair, fetchPairActivity, fetchPairContext } from "@/lib/api/pair-trading/pair";
import { usePairSelection } from "@/lib/pair-trading/selection";
import type { PairActivityResponse, PairContextResponse, PairResponse } from "@/lib/types/pair-trading/pair";

export interface PairFetchers {
  pair: typeof fetchPair;
  activity: typeof fetchPairActivity;
  context: typeof fetchPairContext;
  /** The evidence column's own requests (Supply and Events tabs); the real clients when absent. */
  evidence?: EvidenceColumnProps["fetchEvidence"];
  timeline?: EvidenceColumnProps["fetchTimeline"];
  /** The Spread z canvas's tiles (`/timeline/context`). */
  spread?: typeof getTimelineContext;
}

const CANVAS_LABEL: Readonly<Record<Canvas, string>> = { ratio: "Ratio", legs: "Legs", "spread-z": "Spread z" };

/** The canvas mode (`pt_canvas`) and the timetable's anchor key (`tl_anchor`), with their writers. "Anchor here" writes
 *  `tl_anchor`, the key the timetable reads (UI-30); without it the section's anchor (default `month`) applies. */
function useCanvasKeys() {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const write = useCallback((edit: (q: URLSearchParams) => void) => {
    const q = new URLSearchParams(params.toString());
    edit(q);
    const qs = q.toString().replace(/%2C/g, ",").replace(/%3A/g, ":");
    router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
  }, [params, router, pathname]);
  return {
    canvas: parseViewParams(params).canvas,
    tlAnchor: readSettings(params).anchor,
    settings: readSettings(params),
    asof: readAsof(params).asof,
    setCanvas: (c: Canvas) => write((q) => {
      const { notes: _notes, ...view } = parseViewParams(q);
      writeViewParams(q, { ...view, canvas: c });
    }),
    setAnchor: (iso: string | null) => write((q) => { if (iso) q.set("tl_anchor", iso); else q.delete("tl_anchor"); }),
  };
}

const REAL: PairFetchers = { pair: fetchPair, activity: fetchPairActivity, context: fetchPairContext };

interface Loaded<T> {
  data: T | null;
  error: Error | null;
  failedAt: string | null;
  /** When the data shown was loaded (ms), so a later failure note dates it. */
  loadedAt: number | null;
  loading: boolean;
  retry: () => void;
}

/** Loads one endpoint for `key`; a failed request keeps the last data and dates the failure. */
function useLoad<T>(key: string | null, load: () => Promise<T>): Loaded<T> {
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<Omit<Loaded<T>, "retry">>(
    { data: null, error: null, failedAt: null, loadedAt: null, loading: false });
  useEffect(() => {
    if (key === null) return;
    let live = true;
    setState((s) => ({ ...s, loading: true }));
    load()
      .then((data) => live && setState({ data, error: null, failedAt: null, loadedAt: Date.now(), loading: false }))
      .catch((e: unknown) => live
        && setState((s) => ({ ...s, error: toError(e), failedAt: new Date().toISOString(), loading: false })));
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, attempt]);
  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  return { ...state, retry };
}

/** A block's failure note (the last data stays under it, dated) or its skeleton while nothing is shown yet. */
function LoadState({ s, what, testId }: { s: Loaded<unknown>; what: string; testId: string }) {
  if (s.error) {
    return <BlockFailed block={what} error={s.error} at={s.failedAt ?? Date.now()} onRetry={s.retry}
                        shownLoadedAt={s.data ? s.loadedAt : null} testId={testId} />;
  }
  return !s.data && s.loading ? <BlockLoading block={what} testId={`${testId}-loading`} /> : null;
}

/** The Pair workbench (UI spec 7.7; Phase 04 Step E3): the deck, then the canvas column (the ratio with gaps at real
 *  width, each leg since the anchor, the three figures, the 48-hour inset and, under them, `canvasFoot`: the leg
 *  evidence with the compact timetable slot), the splitter, and the evidence column (Context, Activity, Supply,
 *  Headlines, Events). The canvas share is `--pt-canvas` on the workbench (6.13). */
export function PairView({ fetchers = REAL, canvasFoot = null }: { fetchers?: PairFetchers; canvasFoot?: ReactNode }) {
  const { symbols } = useUniverse();
  const { selection, update } = usePairSelection(symbols);
  const { long, short, tf, wl, n, cm } = selection;
  const { dataVersion } = useLiveData();
  const keys = useCanvasKeys();
  const bus = useEpochSync();
  // One anchor for the canvas: the timetable's `tl_anchor` when set, else the section's (server default `month`).
  const anchor = keys.tlAnchor ?? selection.anchor;
  const ready = long !== null && short !== null;
  const pair = useLoad<PairResponse>(ready ? `${long}|${short}|${anchor}|${tf}|${wl}|${n}|${dataVersion}` : null,
    () => fetchers.pair({ long: long!, short: short!, anchor, tf, wl, n }));
  // Load order (UI-56): the section status sources wait for this view's own first request, `/pair`.
  useHoldSection(!ready || pair.data !== null || pair.error !== null);
  const activity = useLoad<PairActivityResponse>(ready ? `${long}|${short}` : null,
    () => fetchers.activity(long!, short!));
  const context = useLoad<PairContextResponse>(ready ? `${long}|${short}|${cm}|${wl}` : null,
    () => fetchers.context(long!, short!, cm, wl));
  const [amount, setAmount] = useState(String(n));
  useEffect(() => setAmount(String(n)), [n]);
  const [width, setWidth] = useCanvasWidth();
  const bench = useRef<HTMLDivElement>(null);
  const tier = tierOf(tf);
  const s = keys.settings;
  const spreadQuery = useMemo(() => ({ tf: tier, anchor, long, short, z_l: s.zL, c_l: s.cL, hedge: s.hedge, z_fit: s.zFit,
                                       asof: keys.asof }),
  [tier, anchor, long, short, s.zL, s.cL, s.hedge, s.zFit, keys.asof]);
  // The present for the Spread z window: `tl_asof` when set (the Pair page applies it there), else the load time.
  const now = useMemo(() => (keys.asof ? Date.parse(keys.asof) : Date.now()),
  // eslint-disable-next-line react-hooks/exhaustive-deps -- a data version moves the present
  [keys.asof, dataVersion]);
  const [lastCursorMs, setLastCursorMs] = useState<number | null>(null);
  useEffect(() => setLastCursorMs(null), [long, short]);
  useEffect(() => {
    if (!bus) return;
    const initial = bus.get().cursorMs;
    if (initial !== null) setLastCursorMs(initial);
    return bus.subscribe((state) => {
      if (state.cursorMs !== null) {
        setLastCursorMs((prev) => (prev === state.cursorMs ? prev : state.cursorMs));
      }
    });
  }, [bus]);
  const anchorHere = () => {
    const t = bus?.get().cursorMs ?? lastCursorMs;
    if (t !== null) keys.setAnchor(`${new Date(t).toISOString().slice(0, 16)}Z`);
  };
  const anchorTargetLabel = lastCursorMs !== null ? utc(new Date(lastCursorMs).toISOString()) : null;

  if (!ready) {
    return <p className="pt-pair-empty" data-testid="pt-pair-empty">{EMPTY_TEXT}</p>;
  }
  const d = pair.data;
  const current = tf ?? "1h";
  return (
    <div className="pt-pair" data-testid="pt-pair">
      <div className="pt-pair-controls">
        <label>
          Amount (USD){" "}
          <input data-testid="pt-amount" type="number" min="0" step="any" value={amount}
            onChange={(e) => {
              setAmount(e.target.value);
              const v = Number(e.target.value);
              if (e.target.value !== "" && Number.isFinite(v) && v > 0) update({ n: v });
            }} />
        </label>
        <label>
          Split{" "}
          <input data-testid="pt-split" type="range" min="5" max="95" step="5" value={Math.round(wl * 100)}
            aria-valuetext={splitText(wl)} onChange={(e) => update({ wl: Number(e.target.value) / 100 })} />
          <span data-testid="pt-split-text"> {splitText(wl)}</span>
        </label>
        <span role="group" aria-label="Interval" className="pt-pair-tfs">
          {TFS.map((t) => (
            <button key={t} type="button" data-testid={`pt-tf-${t}`} aria-pressed={current === t}
              onClick={() => update({ tf: t === "1h" ? null : t })}>{t}</button>
          ))}
        </span>
        <span role="group" aria-label="Canvas" className="pt-pair-tfs" data-testid="pt-canvas-modes">
          {CANVASES.map((c) => (
            <button key={c} type="button" data-testid={`pt-canvas-${c}`} aria-pressed={keys.canvas === c}
              onClick={() => keys.setCanvas(c)}>{CANVAS_LABEL[c]}</button>
          ))}
        </span>
        <span className="pt-pair-anchor" data-testid="pt-canvas-anchor">
          anchor {anchor ?? "month (default)"}{" "}
          <button type="button" data-testid="pt-anchor-here" title="Anchor at the bar under the pointer"
            onClick={anchorHere}>
            {anchorTargetLabel ? `Anchor here (${anchorTargetLabel})` : "Anchor here"}
          </button>
          {keys.tlAnchor && <button type="button" data-testid="pt-anchor-reset" onClick={() => keys.setAnchor(null)}>default</button>}
        </span>
        <AsofNotApplied />
      </div>
      <LoadState s={pair} what="The pair" testId="pt-pair-error" />
      {/* The first chart starts right under the controls (UI-59): the anchor line and the width presets sit under it. */}
      <div className="pt-workbench" ref={bench} data-testid="pt-workbench" data-full={width === "full" || undefined}>
      <div className="pt-workbench__canvas" id="pt-canvas" data-testid="pt-canvas" data-mode={keys.canvas}>
      {keys.canvas === "spread-z" && <SpreadCanvas query={spreadQuery} now={now} fetchContext={fetchers.spread} />}
      {d && (
        <>
          {keys.canvas === "ratio" && <section className="pt-pair-box" aria-label="Ratio">
            <RatioChart
              times={d.ratio.times}
              values={d.ratio.values}
              gaps={d.ratio.gaps}
              height={320}
              testId="pt-ratio-chart"
              title={ratioTitle(d)}
              ylabel={`Ratio ${d.legs.long.symbol} / ${d.legs.short.symbol}`}
              summary={`${ratioTitle(d)} since ${utc(d.anchor_resolved.instant)}; ${d.ratio.gaps.length} gaps`}
              source={[d.legs.long.source_label, d.legs.short.source_label].filter(Boolean).join(", ") || "pair-trading"}
              fetchedAt={d.generated_at}
              health={{
                state: (d.sources ?? []).some((s) => s.state !== "ok") ? "warning" : "current",
                reasons: (d.sources ?? []).filter((s) => s.state !== "ok").map((s) => `${s.source_id}:${s.state}`),
              }}
              reason={(d.sources ?? []).find((s) => s.state !== "ok")?.state ?? null}
            />
            <p className="pt-meta" data-testid="pt-ratio-span">
              {[d.legs.long, d.legs.short].map((l) => `${l.source_label ?? "no source"} ${l.market ?? ""}`).join(", ")}{" "}
              {d.tf} · {utc(d.anchor_resolved.instant)} → {d.legs.long.last_at ? utc(d.legs.long.last_at) : "no joined bar"}.
              Right axis: change since the anchor. Shaded spans: no price on both legs.
            </p>
          </section>}
          {keys.canvas === "legs" && <section className="pt-pair-box" aria-label="Each leg since anchor">
            <LegsChart data={d} title={`Each leg since anchor, in US dollars (${d.tf})`} />
            {/* The line ends carry each leg's own newest bar; this line states the pair's last joined bar, with the
                Since anchor box's rounding (19-12-26: the same figures twice, rounded differently). */}
            <p className="pt-meta" data-testid="pt-legs-end">
              At the last bar of both legs{d.legs.long.last_at ? ` (${utc(d.legs.long.last_at)})` : ""}:{" "}
              {d.legs.long.symbol} {d.long_change.value !== null ? fmtSignedPctDigits(d.long_change.value, 2) : "no value"} ·{" "}
              {d.legs.short.symbol} {d.short_change.value !== null ? fmtSignedPctDigits(d.short_change.value, 2) : "no value"}
            </p>
          </section>}
          <div className="pt-canvas-meta">
            <p className="pt-meta" data-testid="pt-pair-header">
              {headerLine(d.anchor_resolved, d.legs.long, d.legs.short, d.sources)}
            </p>
            <CanvasWidthPresets value={width} onPick={setWidth} />
          </div>
          <SinceAnchorBox data={d} />
        </>
      )}
      {d && (
        <section className="pt-pair-box" aria-label="Ratio, last 48 hours">
          <RatioChart
            times={d.inset.times}
            values={d.inset.values}
            gaps={d.inset.gaps}
            height={160}
            testId="pt-ratio-inset"
            title={`Ratio ${d.legs.long.symbol} / ${d.legs.short.symbol}, 15m bars, last 48 hours`}
            ylabel="Ratio"
            summary="Ratio on 15m bars over the last 48 hours"
            source={[d.legs.long.source_label, d.legs.short.source_label].filter(Boolean).join(", ") || "pair-trading"}
            fetchedAt={d.generated_at}
            health={{
              state: (d.sources ?? []).some((s) => s.state !== "ok") ? "warning" : "current",
              reasons: (d.sources ?? []).filter((s) => s.state !== "ok").map((s) => `${s.source_id}:${s.state}`),
            }}
            reason={(d.sources ?? []).find((s) => s.state !== "ok")?.state ?? null}
          />
          {d.inset.times.length > 0 && (
            <p className="pt-meta">{utc(d.inset.times[0])} → {utc(d.inset.times[d.inset.times.length - 1])}</p>
          )}
        </section>
      )}
      {canvasFoot}
      </div>
      <Splitter value={width} container={bench} controls="pt-canvas" onCommit={setWidth} />
      <div className="pt-workbench__evidence">
        <EvidenceColumn long={long!} short={short!} fetchEvidence={fetchers.evidence} fetchTimeline={fetchers.timeline}
          context={<>
            <LoadState s={context} what="The leg context" testId="pt-context-error" />
            {context.data && <ContextBlock data={context.data} />}
          </>}
          activity={<>
            <LoadState s={activity} what="Trading activity" testId="pt-activity-error" />
            {activity.data && <ActivityCards data={activity.data} />}
          </>} />
      </div>
      </div>
    </div>
  );
}
