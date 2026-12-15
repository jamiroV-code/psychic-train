"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useUniverse } from "@/components/pair-trading/coins/UniverseProvider";
import { HeadlineList } from "@/components/pair-trading/headlines/HeadlineList";
import { REFRESH_KEY, RefreshControl, readRefreshS } from "@/components/pair-trading/headlines/RefreshControl";
import { AsofNotApplied } from "@/components/pair-trading/shared/AsofNotApplied";
import { BlockLoading, toError } from "@/components/pair-trading/shared/BlockState";
import { fetchHeadlines } from "@/lib/api/pair-trading/headlines";
import { usePairSelection } from "@/lib/pair-trading/selection";
import {
  HEADLINE_LANES,
  type HeadlineCoinState,
  type HeadlineLane,
  type HeadlinesQuery,
  type HeadlinesResponse,
  type PairScope,
} from "@/lib/types/pair-trading/headlines";

const LANE_LABELS: Record<HeadlineLane, string> = {
  "exchange-announcement": "Exchange announcements", official: "Official", publisher: "Publishers",
  protocol: "Protocol", "service-status": "Service status",
};
// Registry family of a source row -> its lane (governance = Snapshot, a protocol source).
const FAMILY_LANE: Record<string, HeadlineLane> = {
  announcements: "exchange-announcement", "service-status": "service-status", official: "official",
  publisher: "publisher", protocol: "protocol", governance: "protocol",
};
const LEG_SCOPES: Record<"long" | "short", readonly PairScope[]> = {
  long: ["long-leg", "both-legs"], short: ["short-leg", "both-legs"],
};

type LegStates = Partial<Record<HeadlineLane, Record<string, HeadlineCoinState>>>;

export interface HeadlinesPanelProps {
  fetchData?: (q: HeadlinesQuery, signal?: AbortSignal) => Promise<HeadlinesResponse>;
  long?: string;
  short?: string;
}

/** The headline lanes (AC-10): one named list per lane with an approved source, polled at the chosen interval. */
export function HeadlinesPanel({ fetchData = fetchHeadlines, long, short }: HeadlinesPanelProps) {
  const [data, setData] = useState<HeadlinesResponse | null>(null);
  const [legStates, setLegStates] = useState<LegStates>({});
  const [error, setError] = useState<Error | null>(null);
  const [failedAt, setFailedAt] = useState<string | null>(null);
  const [updatedAt, setUpdatedAt] = useState<string | null>(null);
  const [seconds, setSeconds] = useState(readRefreshS);
  const [scope, setScope] = useState<"all" | "legs">("all");
  const [hideRoundups, setHideRoundups] = useState(false);
  const legs = scope === "legs" && long && short ? { long, short } : null;
  const seq = useRef(0);
  const inFlight = useRef<AbortController | null>(null);

  // A newer load or leaving the Headlines tab aborts the running requests; a late answer sets no state (P2a-11).
  const load = useCallback(async () => {
    const mine = ++seq.current;
    inFlight.current?.abort();
    const ctl = new AbortController();
    inFlight.current = ctl;
    const signal = ctl.signal;
    try {
      const main = await fetchData({ hide_roundups: hideRoundups, ...(legs ?? {}) }, signal);
      const states: LegStates = {};
      if (legs) {
        const lanes = new Set(main.sources.map((r) => FAMILY_LANE[r.family]).filter(Boolean));
        const asks: Promise<void>[] = [];
        for (const lane of lanes) {
          for (const leg of ["long", "short"] as const) {
            const symbol = legs[leg];
            if (main.items.some((i) => i.lane === lane && i.pair_scope && LEG_SCOPES[leg].includes(i.pair_scope))) {
              continue;
            }
            asks.push(fetchData({ coin: symbol, lane, hide_roundups: hideRoundups }, signal).then((r) => {
              if (r.coin_state) (states[lane] ??= {})[symbol] = r.coin_state;
            }));
          }
        }
        await Promise.allSettled(asks);
      }
      if (mine !== seq.current) return;
      setData(main);
      setLegStates(states);
      setUpdatedAt(new Date().toISOString());
      setError(null);
      setFailedAt(null);
    } catch (err) {
      if (mine !== seq.current) return;
      setError(toError(err));
      setFailedAt(new Date().toISOString());
    }
  }, [fetchData, hideRoundups, legs?.long, legs?.short]); // eslint-disable-line react-hooks/exhaustive-deps

  const latest = useRef(load);
  latest.current = load;
  useEffect(() => {
    void load();
  }, [load]);
  useEffect(() => () => {
    seq.current += 1;                                   // unmounted: any answer still on its way is stale
    inFlight.current?.abort();
  }, []);
  useEffect(() => {
    const id = setInterval(() => void latest.current(), seconds * 1000);
    return () => clearInterval(id);
  }, [seconds]);

  const shown = HEADLINE_LANES.filter((lane) =>
    data?.sources.some((r) => FAMILY_LANE[r.family] === lane && r.state !== "not-approved"));
  const legItems = (lane: HeadlineLane) => (data?.items ?? []).filter((i) => i.lane === lane
    && (!legs || (i.pair_scope !== null && [...LEG_SCOPES.long, ...LEG_SCOPES.short].includes(i.pair_scope))));

  return (
    <details open className="pt-headlines" data-testid="pt-headlines">
      <summary>Headlines and announcements</summary>
      <AsofNotApplied />
      <div className="pt-headlines-controls">
        <fieldset className="pt-headlines-scope">
          <legend>Coins</legend>
          <label>
            <input type="radio" name="pt-headlines-scope" data-testid="pt-headlines-scope-all"
                   checked={scope === "all"} onChange={() => setScope("all")} /> All coins
          </label>
          <label>
            <input type="radio" name="pt-headlines-scope" data-testid="pt-headlines-scope-legs"
                   checked={scope === "legs"} disabled={!(long && short)} onChange={() => setScope("legs")} />
            {" "}My two legs{long && short ? ` (${long} / ${short})` : " (choose both legs first)"}
          </label>
        </fieldset>
        <label>
          <input type="checkbox" data-testid="pt-headlines-hide-roundups" checked={hideRoundups}
                 onChange={(e) => setHideRoundups(e.target.checked)} /> Hide round-ups
        </label>
        {hideRoundups && data && (
          <span className="pt-meta" data-testid="pt-headlines-hidden">
            {data.hidden_roundups} round-up{data.hidden_roundups === 1 ? "" : "s"} hidden
          </span>
        )}
        <RefreshControl seconds={seconds} updatedAt={updatedAt} collectedAt={data?.last_collected_at ?? null}
                        error={error} failedAt={failedAt} onRetry={() => void load()}
                        onChange={(s) => {
                          window.localStorage.setItem(REFRESH_KEY, String(s));
                          setSeconds(s);
                        }} />
      </div>
      {!data && !error && <BlockLoading block="Headlines" testId="pt-headlines-loading" />}
      {shown.map((lane) => (
        <HeadlineList key={lane} lane={lane} label={LANE_LABELS[lane]} items={legItems(lane)}
                      rows={(data?.sources ?? []).filter((r) => FAMILY_LANE[r.family] === lane
                        && r.state !== "not-approved")}
                      health={data?.chart_health ?? null} collectedAt={data?.last_collected_at ?? null}
                      states={legs ? legStates[lane] : undefined} />
      ))}
      <p className="pt-meta" data-testid="pt-headlines-attribution">
        Titles and links as published by each source: <a href="https://www.gdeltproject.org/" target="_blank"
        rel="noopener noreferrer">The GDELT Project</a>, the Board of Governors of the Federal Reserve System, the
        European Central Bank, the U.S. SEC, CFTC and Bureau of Labor Statistics, rekt.news, GitHub, Snapshot,
        Bybit and the named status pages.
      </p>
    </details>
  );
}

/** The Headlines tab's content (UI spec 7.9; QU-3): the lanes with the leg selection, mounted only on
 *  `/pair-trading?pt_tab=headlines` (never at the bottom of a route). Reads the URL: render inside `<Suspense>`. */
export function HeadlinesLane() {
  const { symbols } = useUniverse();
  const { selection } = usePairSelection(symbols);
  return <HeadlinesPanel long={selection.long ?? undefined} short={selection.short ?? undefined} />;
}
