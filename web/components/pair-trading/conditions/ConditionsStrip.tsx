"use client";

import { useCallback, useEffect, useState, type ReactNode } from "react";
import { useConditions } from "@/components/pair-trading/conditions/ConditionsProvider";
import { DotStrip } from "@/components/pair-trading/conditions/DotStrip";
import { useUniverseOptional } from "@/components/pair-trading/coins/UniverseProvider";
import { AsofNotApplied } from "@/components/pair-trading/shared/AsofNotApplied";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { BlockFailed, BlockLoading, toError } from "@/components/pair-trading/shared/BlockState";
import { ValueCell } from "@/components/pair-trading/ValueCell";
import { useLiveData } from "@/components/screener/LiveProvider";
import { fetchConditions, fetchConditionsMarket } from "@/lib/api/pair-trading/conditions";
import { VALUE_STATE_PHRASE, formatWhen, unavailableSince, valueReason } from "@/lib/pair-trading/format-value-state";
import { usePairSelection } from "@/lib/pair-trading/selection";
import { statusSummary } from "@/lib/pair-trading/status-summary";
import { useAskAgain } from "@/lib/pair-trading/use-ask-again";
import type { SourceStatus, Sourced } from "@/lib/types/pair-trading/common";
import type { ChartHealth } from "@/lib/types/screener";
import type {
  CoinCounts,
  ConditionsMarketResponse,
  ConditionsResponse,
  ConditionsWindow,
} from "@/lib/types/pair-trading/conditions";

// Every value renders with one neutral style: no colour, arrow, icon or highlight that depends on the value.
const ITEM = { padding: "4px 10px", borderRight: "1px solid var(--sh-rule-soft)", minWidth: 150 } as const;
const NAME = { display: "block", fontSize: 12 } as const;
const COMPACT = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 2 });
const MARKET_SOURCES = ["coingecko-global", "coingecko-categories"];


/** CoinGecko's market-share keys are its lower-case tickers ("btc", "figr_heloc"): shown as tickers. */
export const shareName = (key: string) => key.replace(/_/g, " ").toUpperCase();

export const pct = (x: number) => `${x >= 0 ? "+" : ""}${x.toFixed(2)}%`;
export const share = (x: number) => `${x.toFixed(1)}%`;
export const ratio = (x: number) => `${x.toFixed(2)}×`;
export const usd = (x: number) => `$${COMPACT.format(x)}`;

/** The value when there is one (formatted), otherwise the missing state's phrase through `ValueCell`. */
export function Num({ v, fmt, testId }: { v: Sourced<number>; fmt: (x: number) => string; testId?: string }) {
  if (v.value === null) return <ValueCell value={v} testId={testId} />;
  const title = [valueReason(v.reason), v.prov ? `${v.prov.source_label}, ${v.prov.observed_at ?? "undated"}` : ""]
    .filter(Boolean).join(" · ");
  const note = unavailableSince(v);
  return (
    <span className="pt-cond-value" data-testid={testId} data-state={v.state} title={title || undefined}>
      {fmt(v.value)}
      {note ? <span className="pt-muted"> ({note})</span> : null}
    </span>
  );
}

function counts(c: CoinCounts): string {
  const why = Object.entries(c.left_out_states).map(([s, n]) => `${n} ${VALUE_STATE_PHRASE[s as keyof typeof VALUE_STATE_PHRASE] ?? s.replace(/-/g, " ")}`).join(", ");
  return `${c.used} of ${c.total} coins used, ${c.left_out} left out${why ? ` (${why})` : ""}`;
}

function windowText(w: ConditionsWindow): string {
  return `${w.bars} bars of ${w.interval}, ${formatWhen(w.start)} to ${formatWhen(w.end)}`;
}

function sourceText(v: Sourced<number>): string {
  if (!v.prov) return "no source value";
  const fx = v.prov.fx_source_id ? `; to USD via ${v.prov.fx_source_id}` : "";
  return `${v.prov.source_label}${fx}`;
}

function Item({ id, name, date, line, details, children }: {
  id: string; name: string; date: string | null; line?: string; details: string[]; children: ReactNode;
}) {
  return (
    <div style={ITEM} data-testid={`pt-cond-${id}`}>
      <span style={NAME} className="pt-muted">{name}</span>
      {children}
      <span className="pt-muted" data-testid={`pt-cond-${id}-date`} style={{ display: "block", fontSize: 12 }}>
        {date ? formatWhen(date) : "no date"}
      </span>
      {line && <span className="pt-muted" data-testid={`pt-cond-${id}-counts`} style={{ display: "block", fontSize: 12 }}>{line}</span>}
      <details>
        <summary style={{ fontSize: 12 }}>Window and source</summary>
        <ul data-testid={`pt-cond-${id}-details`} style={{ margin: 0, paddingLeft: 16, fontSize: 12 }}>
          {details.map((d) => <li key={d}>{d}</li>)}
        </ul>
      </details>
    </div>
  );
}

function health(sources: SourceStatus[]): ChartHealth {
  const bad = sources.filter((s) => s.state !== "ok" && s.state !== "not-approved");
  return { state: bad.length ? "warning" : "current", reasons: statusSummary(bad).health.reasons };
}

/** One request per `key`, data version and retry; aborted when superseded or unmounted (a closed tab), and a late
 *  answer sets no state. `enabled` false makes no request (the page's shared load serves the block). */
function useLoad<T extends object>(load: (signal: AbortSignal) => Promise<T>, key: string, enabled = true) {
  const { dataVersion } = useLiveData();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [failedAt, setFailedAt] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const ask = useAskAgain(setAttempt);
  useEffect(() => {
    if (!enabled) return;
    let live = true;
    const ctl = new AbortController();
    load(ctl.signal)
      .then((d) => {
        if (!live) return;
        setData(d);
        setError(null);
        ask.answered(key, d);
      })
      .catch((err: unknown) => {
        if (!live) return;
        setError(toError(err));
        setFailedAt(new Date().toISOString());
        ask.failed(key, err);
      });
    return () => {
      live = false;
      ctl.abort();
      ask.stop();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `key` carries the request identity
  }, [key, dataVersion, attempt, enabled, ask]);
  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  return { data, error, failedAt, retry };
}

/** The numbers of `/conditions` at the page's own `tf`; the strip offers no control of its own. */
function Numbers({ data }: { data: ConditionsResponse }) {
  const s = data.share_above_average;
  const d = data.return_dispersion;
  const c = data.co_movement;
  const rv = data.relative_volume;
  const tc = data.relative_trade_count;
  const vol = data.volatility;
  return (
    <div style={{ display: "flex", flexWrap: "wrap" }} data-testid="pt-conditions-numbers">
      {data.btc_vs_average.map((b) => (
        <Item key={b.interval} id={`btc-${b.interval}`} name={`BTC vs ${b.length}-bar average, ${b.interval}`}
          date={b.bar_time} details={[
            `close ${b.close.value !== null ? usd(b.close.value) : "none"}, average ${b.average.value !== null ? usd(b.average.value) : "none"}`,
            `${b.bars_used} of ${b.length} bars present`, windowText(b.window), `source: ${sourceText(b.distance_pct)}`]}>
          <Num v={b.distance_pct} fmt={pct} testId={`pt-cond-btc-${b.interval}-value`} />
        </Item>
      ))}
      <Item id="share" name="Share of coins above own average" date={s.window.end}
        line={`${s.above} above of ${s.computable} computable, ${s.left_out} left out`}
        details={[counts(s.coins), `average of ${s.length} bars`, windowText(s.window), `source: ${sourceText(s.share)}`]}>
        <Num v={s.share} fmt={share} testId="pt-cond-share-value" />
      </Item>
      <Item id="dispersion" name="Return spread across coins" date={d.window.end} line={counts(d.coins)}
        details={[windowText(d.window), "population standard deviation of window returns", `source: ${sourceText(d.value)}`]}>
        <Num v={d.value} fmt={(x) => `${x.toFixed(2)} pp`} testId="pt-cond-dispersion-value" />
      </Item>
      <Item id="co-movement" name="Co-movement (mean pair correlation)" date={c.window.end}
        line={`${counts(c.coins)}; ${c.pair_count ?? 0} pair${c.pair_count === 1 ? "" : "s"}`}
        details={[windowText(c.window), "mean Pearson correlation of bar returns", `source: ${sourceText(c.value)}`]}>
        <Num v={c.value} fmt={(x) => x.toFixed(2)} testId="pt-cond-co-movement-value" />
      </Item>
      <Item id="volume" name="Volume vs own recent average" date={rv.window.end} line={counts(rv.coins)}
        details={[windowText(rv.window), "newest bar over the mean of the bars before it", `source: ${sourceText(rv.universe_median)}`]}>
        BTC <Num v={rv.btc} fmt={ratio} testId="pt-cond-volume-btc" /> · median{" "}
        <Num v={rv.universe_median} fmt={ratio} testId="pt-cond-volume-median" />
      </Item>
      <Item id="trades" name="Trade count vs own recent average" date={tc.window.end}
        line={`${counts(tc.coins)}; without trade count at the source: ${tc.without_trade_count ?? 0}`}
        details={[windowText(tc.window), "newest bar over the mean of the bars before it", `source: ${sourceText(tc.universe_median)}`]}>
        BTC <Num v={tc.btc} fmt={ratio} testId="pt-cond-trades-btc" /> · median{" "}
        <Num v={tc.universe_median} fmt={ratio} testId="pt-cond-trades-median" />
      </Item>
      <Item id="volatility" name="Volatility per bar" date={vol.window.end} line={counts(vol.coins)}
        details={[windowText(vol.window), "sample standard deviation of bar returns, not annualised", `source: ${sourceText(vol.universe_median)}`]}>
        BTC <Num v={vol.btc} fmt={(x) => `${x.toFixed(3)}%`} testId="pt-cond-volatility-btc" /> · median{" "}
        <Num v={vol.universe_median} fmt={(x) => `${x.toFixed(3)}%`} testId="pt-cond-volatility-median" />
      </Item>
    </div>
  );
}

/** The per-coin values behind return spread, relative volume and volatility as dot strips (UI spec 7.4; PT-UI-2b2
 *  D-P2b2-8): served `cross_section` arrays only; the legs in their inks. Absent on an older answer. */
function CrossSection({ data }: { data: ConditionsResponse }) {
  const universe = useUniverseOptional();
  const { selection } = usePairSelection();
  const cs = data.cross_section;
  if (!cs) return null;
  const coins = universe?.data?.coins ?? [];
  const symbols = new Map(coins.filter((c) => c.coin_id).map((c) => [c.coin_id!, c.symbol]));
  const idOf = (s: string | null) => (s ? coins.find((c) => c.symbol === s)?.coin_id ?? null : null);
  const legs = { long: idOf(selection.long), short: idOf(selection.short) };
  const strip = (key: "return_pct" | "relative_volume" | "volatility", label: string, f: (x: number) => string) => (
    <div className="pt-cond-strip" key={key}>
      <span className="pt-muted pt-cond-strip__name">{label}</span>
      <DotStrip values={cs[key]} coinIds={cs.coin_ids} dist={cs.distribution[key]} symbols={symbols} legs={legs}
                format={f} label={label} testId={`pt-cond-strip-${key}`} />
    </div>
  );
  return (
    <div className="pt-cond-strips" data-testid="pt-cond-strips" aria-label="Per-coin values across the coins">
      {strip("return_pct", `Window return per coin, ${cs.window.bars} bars of ${cs.window.interval}`, pct)}
      {strip("relative_volume", "Volume vs own recent average per coin", ratio)}
      {strip("volatility", "Volatility per bar per coin", (x) => `${x.toFixed(3)}%`)}
    </div>
  );
}

/** CoinGecko global figures (row 6) and category figures (row 7), dated and labelled. */
export function ConditionsMarketBlock({ fetchData = fetchConditionsMarket }: {
  fetchData?: (signal?: AbortSignal) => Promise<ConditionsMarketResponse>;
}) {
  const { data, error, failedAt, retry } = useLoad((signal) => fetchData(signal), "market");
  const g = data?.global_figures;
  const when = (v: Sourced<number>) => (v.prov?.observed_at ? ` (${formatWhen(v.prov.observed_at)} via CoinGecko)` : "");
  return (
    <section aria-label="CoinGecko market figures" data-testid="pt-cg-market" style={{ marginTop: 6 }}>
      <div className="pt-chart-head">
        <span className="pt-chart-head__title">CoinGecko market figures</span>
        {data && (
          <ChartStatus health={data.chart_health ?? health(data.sources.filter((s) => MARKET_SOURCES.includes(s.source_id)))}
            source="CoinGecko" asOf={g?.total_market_cap_usd.prov?.observed_at ?? null} fetchedAt={data.generated_at}
            serverTime={data.generated_at} testId="pt-cg-market-chart-status" />
        )}
      </div>
      {error && (
        <BlockFailed block="CoinGecko figures" error={error} at={failedAt ?? Date.now()} onRetry={retry}
                     shownLoadedAt={data?.generated_at ?? null} testId="pt-cg-market-error" />
      )}
      {!data && !error && <BlockLoading block="CoinGecko figures" rows={2} testId="pt-cg-market-loading" />}
      {g && data && (
        <>
          <p className="pt-meta" data-testid="pt-cg-global">
            Total market value <Num v={g.total_market_cap_usd} fmt={usd} testId="pt-cg-total-mcap" />{when(g.total_market_cap_usd)} ·
            24 h volume <Num v={g.total_volume_usd} fmt={usd} testId="pt-cg-total-volume" /> ·
            market value change 24 h <Num v={g.market_cap_change_24h_pct} fmt={pct} testId="pt-cg-mcap-change" /> ·
            coins listed <Num v={g.active_cryptocurrencies} fmt={(x) => x.toFixed(0)} /> ·
            markets listed <Num v={g.markets} fmt={(x) => x.toFixed(0)} />
          </p>
          {g.market_cap_shares.length > 0 && (
            <p className="pt-meta" data-testid="pt-cg-shares">
              Market value share:{" "}
              {g.market_cap_shares.map((s, i) => (
                <span key={s.coin_id}>{i ? ", " : ""}{shareName(s.coin_id)} <Num v={s.share_pct} fmt={share} /></span>
              ))}
            </p>
          )}
          <details data-testid="pt-cg-categories">
            <summary>CoinGecko categories (<Num v={data.categories_state} fmt={(x) => x.toFixed(0)} />)</summary>
            <table className="pt-table" style={{ borderCollapse: "collapse" }}>
              <thead>
                <tr><th>Category</th><th>Market value</th><th>Change 24 h</th><th>Volume 24 h</th><th>Date</th></tr>
              </thead>
              <tbody>
                {data.categories.map((c) => (
                  <tr key={c.category_id} data-testid={`pt-cg-category-${c.category_id}`}>
                    <td data-source-text>{c.name ?? c.category_id}</td>
                    <td><Num v={c.market_cap_usd} fmt={usd} /></td>
                    <td><Num v={c.market_cap_change_24h_pct} fmt={pct} /></td>
                    <td><Num v={c.volume_24h_usd} fmt={usd} /></td>
                    <td>{formatWhen(c.market_cap_usd.prov?.observed_at ?? null)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </details>
        </>
      )}
    </section>
  );
}

/**
 * Market measures at the page's `tf` (from the URL; the strip changes nothing in the selection). Each number shows
 * its name, value, date and, on demand, its window, counts and source. `withMarket` adds the CoinGecko block (Screen).
 * Must render inside `<Suspense>` (reads the selection from the URL).
 */
export function ConditionsStrip({ withMarket = false, fetchData = fetchConditions, fetchMarket }: {
  withMarket?: boolean;
  fetchData?: (tf: string | null, signal?: AbortSignal) => Promise<ConditionsResponse>;
  fetchMarket?: (signal?: AbortSignal) => Promise<ConditionsMarketResponse>;
}) {
  const { selection } = usePairSelection();
  const shared = useConditions();                   // the page's one `/conditions` request (UI-47), when there is one
  const tf = shared?.tf ?? selection.tf ?? "1h";
  const own = useLoad((signal) => fetchData(tf, signal), tf, shared === null);
  const { data, error, failedAt, retry } = shared ?? own;
  return (
    <section aria-label="Market measures" data-testid="pt-conditions" className="pt-conditions"
      style={{ border: "1px solid var(--sh-rule-soft)", margin: "6px 0", padding: "4px 0" }}>
      <div className="pt-chart-head" style={{ padding: "0 10px" }}>
        <span className="pt-chart-head__title" data-testid="pt-conditions-tf">Market measures, {data?.tf ?? tf} bars</span>
        <AsofNotApplied />
        {data && (
          <ChartStatus health={data.chart_health ?? health(data.sources.filter((s) => s.covered > 0))}
            source={statusSummary(data.sources.filter((s) => s.covered > 0), ["not-approved"]).source}
            asOf={data.return_dispersion.window.end} fetchedAt={data.generated_at} serverTime={data.generated_at}
            testId="pt-conditions-chart-status" />
        )}
      </div>
      {error && (
        <div style={{ padding: "0 10px" }}>
          <BlockFailed block="Market measures" error={error} at={failedAt ?? Date.now()} onRetry={retry}
                       shownLoadedAt={data?.generated_at ?? null} testId="pt-conditions-error" />
        </div>
      )}
      {!data && !error && (
        <div style={{ padding: "0 10px" }}><BlockLoading block="Market measures" rows={2} testId="pt-conditions-loading" /></div>
      )}
      {data && <Numbers data={data} />}
      {data && <CrossSection data={data} />}
      {withMarket && <div style={{ padding: "0 10px" }}><ConditionsMarketBlock fetchData={fetchMarket} /></div>}
    </section>
  );
}
