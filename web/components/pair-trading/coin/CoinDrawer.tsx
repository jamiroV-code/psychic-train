"use client";

// The coin drawer (UI spec 7.6; Bundle B D-B-1; UI-19, UI-64). Opened from a coin name in the Screen or Coverage
// table, in the `Drawer` primitive (6.9): on the right from 1024 px, a bottom sheet under 768 px. `pt_coin` holds the
// open coin, so the table under it keeps its scroll and sort and focus returns to the name that opened it. Contents
// in the spec's order; every part after the price is a disclosure, closed when the drawer opens, and the parts that
// make their own requests load when first opened. The web app computes nothing; it places served values.
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { statusSummary } from "@/lib/pair-trading/status-summary";
import { CoMoveBlock } from "@/components/pair-trading/co-movement/CoMoveBlock";
import { useCoMove } from "@/components/pair-trading/co-movement/CoMoveProvider";
import { useUniverseOptional } from "@/components/pair-trading/coins/UniverseProvider";
import { useScreen } from "@/components/pair-trading/screen/ScreenProvider";
import { BlockFailed, BlockLoading, toError } from "@/components/pair-trading/shared/BlockState";
import { Drawer } from "@/components/pair-trading/shared/Drawer";
import { Sparkline } from "@/components/pair-trading/shared/Sparkline";
import { SupplyBlock } from "@/components/pair-trading/supply/SupplyBlock";
import { fetchCoMovementGrid } from "@/lib/api/pair-trading/co-movement";
import { fetchHeadlines } from "@/lib/api/pair-trading/headlines";
import { fetchScreen } from "@/lib/api/pair-trading/screen";
import { fetchIdentity } from "@/lib/api/pair-trading/universe";
import { MARKET_STATUS_PHRASE, VALUE_STATE_PHRASE, formatWhen } from "@/lib/pair-trading/format-value-state";
import { linkState, rowHref } from "@/lib/pair-trading/links";
import { extent } from "@/lib/pair-trading/screen-columns";
import { usePairSelection } from "@/lib/pair-trading/selection";
import { useAskAgain } from "@/lib/pair-trading/use-ask-again";
import { parseViewParams, writeViewParams } from "@/lib/pair-trading/view-params";
import type { CoMoveGridResponse } from "@/lib/types/pair-trading/co-movement";
import type { HeadlinesResponse } from "@/lib/types/pair-trading/headlines";
import type { ScreenResponse } from "@/lib/types/pair-trading/screen";
import type { Evidence, IdentityMarket, IdentityResponse } from "@/lib/types/pair-trading/universe";

/** The open coin (`pt_coin`) and its writers. Opening keeps every other key and the scroll position. */
export function useCoinDrawer(): { coin: string | null; open: (symbol: string) => void; close: () => void } {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const coin = parseViewParams(params).coin;
  const write = useCallback((next: string | null) => {
    const q = new URLSearchParams(params.toString());
    const view = parseViewParams(q);
    const qs = writeViewParams(q, { ...view, coin: next }).toString().replace(/%2C/g, ",").replace(/%3A/g, ":");
    router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
  }, [params, router, pathname]);
  return { coin, open: useCallback((s: string) => write(s), [write]), close: useCallback(() => write(null), [write]) };
}

const METHOD_PHRASE: Readonly<Record<NonNullable<Evidence["method"]>, string>> = {
  "venue-field": "venue field",
  "venue-announcement": "venue announcement",
  "third-party-mapping": "third-party mapping",
  "owner-check": "owner check",
  "price-consistency": "price consistency",
};

function host(ref: string): string | null {
  try {
    const u = new URL(ref);
    return u.protocol === "http:" || u.protocol === "https:" ? u.host.replace(/^www\./, "") : null;
  } catch {
    return null;
  }
}

/** Evidence named by host, method and date; the full URL is the link target and the copy text, never shown raw. */
export function EvidenceLink({ ev, testId }: { ev: Evidence; testId?: string }) {
  const h = host(ev.ref);
  const method = ev.method ? METHOD_PHRASE[ev.method] : "no method";
  const checked = ev.checked_at ? `checked ${ev.checked_at}` : "undated";
  if (!h) return <span data-testid={testId}>{ev.ref} · {method} · {checked}</span>;
  return (
    <span data-testid={testId}>
      <a href={ev.ref} target="_blank" rel="noreferrer">{h} · {method} · {checked}</a>{" "}
      <button type="button" className="pt-copy" aria-label={`Copy the evidence link (${h})`}
              onClick={() => void navigator.clipboard?.writeText(ev.ref)}>Copy</button>
    </span>
  );
}

function listingStart(m: IdentityMarket): string {
  if (m.listing_start.basis === "unknown") return "basis unknown";
  return `${m.listing_start.at ?? m.listing_start.date ?? "undated"} (${m.listing_start.basis})`;
}

function IdentityRow({ m, i }: { m: IdentityMarket; i: number }) {
  return (
    <dl className="pt-dl" data-testid={`pt-coin-detail-row-${i}`} data-state={m.state}>
      <dt>Source</dt><dd>{m.label}</dd>
      <dt>Market</dt><dd>{m.market ?? "withheld until verified"} ({m.kind}, {m.quote})</dd>
      <dt>Registry status</dt><dd>{MARKET_STATUS_PHRASE[m.registry_status]}</dd>
      <dt>State</dt><dd>{VALUE_STATE_PHRASE[m.state]}</dd>
      <dt>Unit factor</dt><dd>{m.multiplier ?? "not verified"}</dd>
      <dt>Listing start</dt><dd>{listingStart(m)}</dd>
      <dt>Valid</dt><dd>{m.valid_from ?? "open"} to {m.valid_to ?? "now"}</dd>
      {m.flags.length > 0 && <><dt>Notes</dt><dd>{m.flags.join("; ")}</dd></>}
      <dt>Evidence</dt><dd><EvidenceLink ev={m.evidence} /></dd>
    </dl>
  );
}

function Identity({ symbol, fetchData }: { symbol: string; fetchData: (s: string) => Promise<IdentityResponse> }) {
  const [data, setData] = useState<IdentityResponse | null>(null);
  const [failure, setFailure] = useState<{ error: Error; at: number } | null>(null);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let live = true;
    setData(null);
    setFailure(null);
    fetchData(symbol)
      .then((d) => live && setData(d))
      .catch((err: unknown) => live && setFailure({ error: toError(err), at: Date.now() }));
    return () => {
      live = false;
    };
  }, [symbol, fetchData, attempt]);
  if (failure) {
    return <BlockFailed block="Identity" error={failure.error} at={failure.at} onRetry={() => setAttempt((n) => n + 1)}
                        testId="pt-coin-detail-error" />;
  }
  if (!data) return <BlockLoading block="Identity" rows={2} testId="pt-coin-detail-loading" />;
  return (
    <>
      <p>
        CoinGecko id {data.coin_id ?? "not recorded"}
        {data.alt_ids.length > 0 && <> (also {data.alt_ids.join(", ")})</>} · registry {data.identity_status}
      </p>
      {data.markets.length === 0 ? (
        <p data-testid="pt-coin-detail-no-rows">No market rows recorded for this coin: no market data source.</p>
      ) : (
        <div data-testid="pt-coin-detail-markets">
          {data.markets.map((m, i) => <IdentityRow key={`${m.source_id}-${i}`} m={m} i={i} />)}
        </div>
      )}
      {data.lineage.length > 0 && (
        <ul data-testid="pt-coin-detail-lineage">
          {data.lineage.map((l) => (
            <li key={`${l.prior_symbol}-${l.change}`}>
              {l.change === "rename" ? "Renamed" : "Redenominated"} from {l.prior_symbol}
              {l.effective_date ? ` on ${l.effective_date}` : ", date not recorded"}
              {l.change === "redenomination" &&
                (l.ratio === null ? "; ratio not recorded, earlier history is identity unverified" : `; ratio ${l.ratio}`)}
              {" · "}
              <EvidenceLink ev={l.evidence} />
            </li>
          ))}
        </ul>
      )}
      <p className="pt-meta">Loaded {formatWhen(data.generated_at)}</p>
    </>
  );
}

/** A part of the drawer: a disclosure, closed when the drawer opens; `lazy` parts mount (and load) when first opened. */
function Part({ title, testId, lazy = false, children }: {
  title: string; testId: string; lazy?: boolean; children: ReactNode;
}) {
  const [seen, setSeen] = useState(!lazy);
  return (
    <details className="pt-drawer-part" data-testid={testId}
             onToggle={(e) => { if (e.currentTarget.open) setSeen(true); }}>
      <summary>{title}</summary>
      {seen && <div className="pt-drawer-part__body">{children}</div>}
    </details>
  );
}

/** The Screen answer for the price line: the page's own when the Screen tab is open, else one request with the same
 *  anchor, interval and mode (no narrative filter, so every coin's line is there). */
function useScreenAnswer(): { data: ScreenResponse | null; error: Error | null } {
  const ctx = useScreen();
  const { selection } = usePairSelection();
  const [own, setOwn] = useState<{ key: string; data: ScreenResponse | null; error: Error | null }>(
    { key: "", data: null, error: null });
  const need = ctx === null;
  const key = JSON.stringify([selection.anchor, selection.tf, selection.mode]);
  const [attempt, setAttempt] = useState(0);
  const ask = useAskAgain(setAttempt);
  useEffect(() => {
    if (!need) return;
    const ctl = new AbortController();
    const [anchor, tf, mode] = JSON.parse(key) as [string | null, string | null, string];
    fetchScreen({ anchor, tf, mode, narr: [] }, ctl.signal)
      .then((d) => {
        if (ctl.signal.aborted) return;
        setOwn({ key, data: d, error: null });
        ask.answered(key, d);
      })
      .catch((err: unknown) => {
        if (ctl.signal.aborted) return;
        setOwn((o) => ({ key, data: o.key === key ? o.data : null, error: toError(err) }));   // same selection: keep its line
        ask.failed(key, err);
      });
    return () => {
      ctl.abort();
      ask.stop();
    };
  }, [need, key, attempt, ask]);
  return ctx ? { data: ctx.data, error: ctx.error } : own;
}

function PriceLine({ symbol }: { symbol: string }) {
  const { data, error } = useScreenAnswer();
  if (error && !data) return <p className="pt-muted" data-testid="pt-coin-drawer-price">Price line not loaded</p>;
  if (!data) return <p className="pt-muted" data-testid="pt-coin-drawer-price" aria-busy="true">Price line loading…</p>;
  const line = data.lines.find((l) => l.symbol === symbol);
  const domain = line ? extent(line.values) : null;
  const status = (
    // The coin's own line decides the dot (no health given read as "unavailable": a red dot over "Reason: none").
    <ChartStatus health={{ state: !line ? "unavailable" : line.state === "ok" ? "current" : line.state === "stale" ? "warning" : "unavailable",
                           reasons: line && line.state !== "ok" ? [VALUE_STATE_PHRASE[line.state] ?? line.state] : [] }}
                 source={statusSummary(data.sources ?? []).source} asOf={data.times.at(-1) ?? null}
                 fetchedAt={data.generated_at} serverTime={data.generated_at}
                 reason={line && line.state !== "ok" ? VALUE_STATE_PHRASE[line.state] ?? line.state : null}
                 testId="pt-coin-drawer-chart-status" />
  );
  if (!line || !domain) {
    return (
      <div data-testid="pt-coin-drawer-price">
        <p className="pt-muted">{line ? VALUE_STATE_PHRASE[line.state] : "not in the Screen answer"}</p>
        {status}
      </div>
    );
  }
  const last = [...line.values].reverse().find((v) => v !== null);
  return (
    <div data-testid="pt-coin-drawer-price" className="pt-coin-drawer__price">
      <p className="pt-meta">
        Since the anchor ({data.anchor_resolved.instant.slice(0, 16).replace("T", " ")} UTC, {data.tf}
        {data.mode === "btc" ? ", relative to BTC" : ", US dollars"}):{" "}
        {typeof last === "number" ? `${last >= 0 ? "+" : ""}${(last * 100).toFixed(2)}%` : "no value"}
        {line.source_id ? ` · ${line.source_id} ${line.market ?? ""}` : ""}
      </p>
      <Sparkline values={line.values} domain={domain} width={300} height={48} label={`${symbol} since the anchor`}
                 testId="pt-coin-drawer-spark" />
      {status}
    </div>
  );
}

function Markets({ symbol }: { symbol: string }) {
  const coin = useUniverseOptional()?.data?.coins.find((c) => c.symbol === symbol);
  if (!coin) return <p className="pt-muted">not in the coin list</p>;
  return (
    <ul className="pt-drawer-list" data-testid="pt-coin-drawer-markets">
      {coin.markets.map((m) => (
        <li key={m.source_id} data-state={m.state}>
          {m.label}: {m.state === "ok" && m.market ? `${m.market} (${m.kind}, ${m.quote})` : VALUE_STATE_PHRASE[m.state]}
        </li>
      ))}
    </ul>
  );
}

function Headlines({ symbol, fetchData }: {
  symbol: string; fetchData: (q: { coin: string }, signal?: AbortSignal) => Promise<HeadlinesResponse>;
}) {
  const [data, setData] = useState<HeadlinesResponse | null>(null);
  const [failure, setFailure] = useState<{ error: Error; at: number } | null>(null);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const ctl = new AbortController();
    setFailure(null);
    fetchData({ coin: symbol }, ctl.signal)
      .then(setData)
      .catch((err: unknown) => { if (!ctl.signal.aborted) setFailure({ error: toError(err), at: Date.now() }); });
    return () => ctl.abort();
  }, [symbol, fetchData, attempt]);
  if (failure) {
    return <BlockFailed block="Headlines" error={failure.error} at={failure.at} onRetry={() => setAttempt((n) => n + 1)}
                        testId="pt-coin-drawer-headlines-error" />;
  }
  if (!data) return <BlockLoading block="Headlines" rows={2} testId="pt-coin-drawer-headlines-loading" />;
  const five = data.items.slice(0, 5);
  if (!five.length) {
    return <p className="pt-muted" data-testid="pt-coin-drawer-headlines">
      {data.coin_state ? data.coin_state.reason : "no stored headline for this coin"}</p>;
  }
  return (
    <ul className="pt-drawer-list" data-testid="pt-coin-drawer-headlines">
      {five.map((h) => (
        <li key={h.id}>
          <a href={h.url} target="_blank" rel="noreferrer" data-source-text="">{h.title}</a>{" "}
          <span className="pt-muted">{h.publisher_label} · {formatWhen(h.published_at)}</span>
        </li>
      ))}
    </ul>
  );
}

export interface CoinDrawerBodyProps {
  symbol: string;
  fetchIdentityData?: (symbol: string) => Promise<IdentityResponse>;
  fetchGrid?: (symbol: string) => Promise<CoMoveGridResponse>;
  fetchHeadlineData?: (q: { coin: string }, signal?: AbortSignal) => Promise<HeadlinesResponse>;
}

export function CoinDrawerBody({ symbol, fetchIdentityData = fetchIdentity, fetchGrid,
                                 fetchHeadlineData = fetchHeadlines }: CoinDrawerBodyProps) {
  const params = useSearchParams();
  const universe = useUniverseOptional();
  const { selection, update } = usePairSelection(universe?.symbols);
  const coMove = useCoMove();
  const grid = fetchGrid ?? coMove?.fetchGrid ?? fetchCoMovementGrid;
  return (
    <div className="pt-coin-drawer" data-testid="pt-coin-drawer-body">
      <div className="pt-coin-drawer__actions">
        <button type="button" data-testid="pt-coin-drawer-long" aria-pressed={selection.long === symbol}
                onClick={() => update((s) => ({ long: symbol, short: s.short === symbol ? null : s.short }))}>
          Set as long
        </button>
        <button type="button" data-testid="pt-coin-drawer-short" aria-pressed={selection.short === symbol}
                onClick={() => update((s) => ({ short: symbol, long: s.long === symbol ? null : s.long }))}>
          Set as short
        </button>
        <Link href={rowHref("timeline", linkState(params), symbol, "long")} data-testid="pt-coin-drawer-timeline">
          Open in timetable
        </Link>
      </div>
      <PriceLine symbol={symbol} />
      <Part title="Identity" testId="pt-coin-drawer-identity">
        <Identity symbol={symbol} fetchData={fetchIdentityData} />
      </Part>
      <Part title="Markets per venue" testId="pt-coin-drawer-venues"><Markets symbol={symbol} /></Part>
      <Part title="Co-movement with BTC" testId="pt-coin-drawer-comove" lazy>
        <CoMoveBlock symbol={symbol} fetchGrid={grid} />
      </Part>
      <Part title="Supply and unlocks" testId="pt-coin-drawer-supply" lazy>
        <SupplyBlock symbol={symbol} />
      </Part>
      <Part title="Newest headlines" testId="pt-coin-drawer-news" lazy>
        <Headlines symbol={symbol} fetchData={fetchHeadlineData} />
      </Part>
    </div>
  );
}

/** The drawer for the `pt_coin` coin; mounted once per table view. Focus returns to the name that opened it. */
export function CoinDrawerHost(props: Omit<CoinDrawerBodyProps, "symbol">) {
  const { coin, close } = useCoinDrawer();
  const last = useRef<string | null>(coin);
  if (coin) last.current = coin;
  return (
    <Drawer open={coin !== null} onOpenChange={(o) => { if (!o) close(); }} title={coin ?? last.current ?? ""}
            testId="pt-coin-drawer"
            finalFocus={() => document.querySelector<HTMLElement>(`[data-pt-coin-opener="${last.current}"]`)}>
      {coin && <CoinDrawerBody key={coin} symbol={coin} {...props} />}
    </Drawer>
  );
}
