"use client";

import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { useLiveData } from "@/components/screener/LiveProvider";
import { useUniverse } from "@/components/pair-trading/coins/UniverseProvider";
import { ActivityTable } from "@/components/pair-trading/pair/ActivityTable";
import { CanvasWidthPresets, useCanvasWidth } from "@/components/pair-trading/pair/CanvasWidth";
import { ContextBlock } from "@/components/pair-trading/pair/ContextBlock";
import { EvidenceColumn, type EvidenceColumnProps } from "@/components/pair-trading/pair/EvidenceColumn";
import { LegsChart, RatioChart, ratioTitle } from "@/components/pair-trading/pair/PairCharts";
import {
  EMPTY_TEXT, TFS, fmtSignedPctDigits, headerLine, splitText, utc,
} from "@/components/pair-trading/pair/pair-format";
import { SinceAnchorBox } from "@/components/pair-trading/pair/SinceAnchorBox";
import { BlockFailed, BlockLoading, toError } from "@/components/pair-trading/shared/BlockState";
import { AsofNotApplied } from "@/components/pair-trading/shared/AsofNotApplied";
import { Splitter } from "@/components/pair-trading/shared/Splitter";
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
  const { long, short, anchor, tf, wl, n, cm } = selection;
  const { dataVersion } = useLiveData();
  const ready = long !== null && short !== null;
  const pair = useLoad<PairResponse>(ready ? `${long}|${short}|${anchor}|${tf}|${wl}|${n}|${dataVersion}` : null,
    () => fetchers.pair({ long: long!, short: short!, anchor, tf, wl, n }));
  const activity = useLoad<PairActivityResponse>(ready ? `${long}|${short}` : null,
    () => fetchers.activity(long!, short!));
  const context = useLoad<PairContextResponse>(ready ? `${long}|${short}|${cm}|${wl}` : null,
    () => fetchers.context(long!, short!, cm, wl));
  const [amount, setAmount] = useState(String(n));
  useEffect(() => setAmount(String(n)), [n]);
  const [width, setWidth] = useCanvasWidth();
  const bench = useRef<HTMLDivElement>(null);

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
        <CanvasWidthPresets value={width} onPick={setWidth} />
        <AsofNotApplied />
      </div>
      <LoadState s={pair} what="The pair" testId="pt-pair-error" />
      {d && (
        <p className="pt-meta" data-testid="pt-pair-header">
          {headerLine(d.anchor_resolved, d.legs.long, d.legs.short, d.sources)}
        </p>
      )}
      <div className="pt-workbench" ref={bench} data-testid="pt-workbench" data-full={width === "full" || undefined}>
      <div className="pt-workbench__canvas" id="pt-canvas" data-testid="pt-canvas">
      {d && (
        <>
          <section className="pt-pair-box" aria-label="Ratio">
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
          </section>
          <section className="pt-pair-box" aria-label="Each leg since anchor">
            <LegsChart data={d} title={`Each leg since anchor, in US dollars (${d.tf})`} />
            <p className="pt-meta" data-testid="pt-legs-end">
              {d.legs.long.symbol} {d.long_change.value !== null ? fmtSignedPctDigits(d.long_change.value, 1) : "no value"} ·{" "}
              {d.legs.short.symbol} {d.short_change.value !== null ? fmtSignedPctDigits(d.short_change.value, 1) : "no value"}
            </p>
          </section>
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
            {activity.data && <ActivityTable data={activity.data} />}
          </>} />
      </div>
      </div>
    </div>
  );
}
