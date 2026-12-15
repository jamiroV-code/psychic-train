"use client";

import { useCallback, useEffect, useState } from "react";
import { useLiveData } from "@/components/screener/LiveProvider";
import { useUniverse } from "@/components/pair-trading/coins/UniverseProvider";
import { ActivityTable } from "@/components/pair-trading/pair/ActivityTable";
import { ContextBlock } from "@/components/pair-trading/pair/ContextBlock";
import { LegsChart, RatioChart, ratioTitle } from "@/components/pair-trading/pair/PairCharts";
import {
  EMPTY_TEXT, EVENTS_SENTENCE, TFS, fmtSignedPctDigits, headerLine, splitText, utc,
} from "@/components/pair-trading/pair/pair-format";
import { SinceAnchorBox } from "@/components/pair-trading/pair/SinceAnchorBox";
import { BlockFailed, BlockLoading, toError } from "@/components/pair-trading/shared/BlockState";
import { AsofNotApplied } from "@/components/pair-trading/shared/AsofNotApplied";
import { fetchPair, fetchPairActivity, fetchPairContext } from "@/lib/api/pair-trading/pair";
import { usePairSelection } from "@/lib/pair-trading/selection";
import type { PairActivityResponse, PairContextResponse, PairResponse } from "@/lib/types/pair-trading/pair";

export interface PairFetchers {
  pair: typeof fetchPair;
  activity: typeof fetchPairActivity;
  context: typeof fetchPairContext;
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

/** Pair view (Phase 04 Step E3): the chosen legs' ratio with gaps at real width, each leg since the anchor, the
 *  three figures, leg context, the 48-hour inset, per-venue activity and the events placeholder. */
export function PairView({ fetchers = REAL }: { fetchers?: PairFetchers }) {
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
        <AsofNotApplied />
      </div>
      <LoadState s={pair} what="The pair" testId="pt-pair-error" />
      {d && (
        <>
          <p className="pt-meta" data-testid="pt-pair-header">
            {headerLine(d.anchor_resolved, d.legs.long, d.legs.short, d.sources)}
          </p>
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
      <LoadState s={context} what="The leg context" testId="pt-context-error" />
      {context.data && <ContextBlock data={context.data} />}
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
      <LoadState s={activity} what="Trading activity" testId="pt-activity-error" />
      {activity.data && <ActivityTable data={activity.data} />}
      <section className="pt-pair-box pt-pair-events" data-testid="pt-events" aria-label="Events in this window">
        <h3>Events in this window <span className="pt-pair-tag">Placeholder</span></h3>
        <p className="pt-meta">{EVENTS_SENTENCE}</p>
      </section>
    </div>
  );
}
