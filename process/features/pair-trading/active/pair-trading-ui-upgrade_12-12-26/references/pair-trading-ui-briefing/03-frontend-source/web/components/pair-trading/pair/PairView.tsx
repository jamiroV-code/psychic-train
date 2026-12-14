"use client";

import { useEffect, useState } from "react";
import { useLiveData } from "@/components/screener/LiveProvider";
import { useUniverse } from "@/components/pair-trading/coins/UniverseProvider";
import { ActivityTable } from "@/components/pair-trading/pair/ActivityTable";
import { ContextBlock } from "@/components/pair-trading/pair/ContextBlock";
import { LegsChart, RatioChart, ratioTitle } from "@/components/pair-trading/pair/PairCharts";
import {
  EMPTY_TEXT, EVENTS_SENTENCE, TFS, fmtSignedPctDigits, headerLine, splitText, utc,
} from "@/components/pair-trading/pair/pair-format";
import { SinceAnchorBox } from "@/components/pair-trading/pair/SinceAnchorBox";
import { fetchPair, fetchPairActivity, fetchPairContext } from "@/lib/api/pair-trading/pair";
import { formatWhen } from "@/lib/pair-trading/format-value-state";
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
  error: string | null;
  failedAt: string | null;
}

/** Loads one endpoint for `key`; a failed request keeps the last data and dates the failure. */
function useLoad<T>(key: string | null, load: () => Promise<T>): Loaded<T> {
  const [state, setState] = useState<Loaded<T>>({ data: null, error: null, failedAt: null });
  useEffect(() => {
    if (key === null) return;
    let live = true;
    load()
      .then((data) => live && setState({ data, error: null, failedAt: null }))
      .catch((e: Error) => live && setState((s) => ({ ...s, error: e.message, failedAt: new Date().toISOString() })));
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return state;
}

function ErrorNote({ s, what, testId }: { s: Loaded<unknown>; what: string; testId: string }) {
  if (!s.error) return null;
  return (
    <p role="status" className="pt-meta" data-testid={testId}>
      {what} could not be loaded ({formatWhen(s.failedAt)}): {s.error}
      {s.data ? ". The last loaded data stays shown." : ""}
    </p>
  );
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
      </div>
      <ErrorNote s={pair} what="The pair" testId="pt-pair-error" />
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
      <ErrorNote s={context} what="The leg context" testId="pt-context-error" />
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
      <ErrorNote s={activity} what="Trading activity" testId="pt-activity-error" />
      {activity.data && <ActivityTable data={activity.data} />}
      <section className="pt-pair-box pt-pair-events" data-testid="pt-events" aria-label="Events in this window">
        <h3>Events in this window <span className="pt-pair-tag">Placeholder</span></h3>
        <p className="pt-meta">{EVENTS_SENTENCE}</p>
      </section>
    </div>
  );
}
