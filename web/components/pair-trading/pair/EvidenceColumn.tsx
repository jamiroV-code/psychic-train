"use client";

// The Pair workbench's evidence column (UI spec 7.7): tabs Context, Activity, Supply, Headlines and Events, the open tab
// in `pt_ev`. Each list has one home on the page: the Supply tab holds the legs' unlocks and supply evidence, the
// Headlines tab the lanes for the two legs, the Events tab this pair's events from `/timeline` with `scope=legs`
// (UI-57: no placeholder box). A tab's own request starts when the tab opens (UI-56 request order).
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { useLiveData } from "@/components/screener/LiveProvider";
import { HeadlinesPanel } from "@/components/pair-trading/headlines/HeadlinesLane";
import { BlockFailed, BlockLoading, toError } from "@/components/pair-trading/shared/BlockState";
import { EvidenceBlock } from "@/components/pair-trading/supply/EvidenceBlock";
import { REASON } from "@/components/pair-trading/evidence/LegEvidencePanel";
import { buildEvents, decodeStubs } from "@/components/pair-trading/timeline/stubs";
import { getEvidence, getTimeline } from "@/lib/api/pair-trading/timeline";
import { EVIDENCE_TABS, parseViewParams, writeViewParams, type EvidenceTab } from "@/lib/pair-trading/view-params";
import { STUB_FLAG, type EvidenceResponse, type LegEvidence, type TimelineResponseV2 } from "@/lib/types/pair-trading/timeline";
import type { SupplyEvidenceResponse } from "@/lib/types/pair-trading/supply";

export const EVIDENCE_TAB_LABEL: Readonly<Record<EvidenceTab, string>> = {
  context: "Context", activity: "Activity", supply: "Supply", headlines: "Headlines", events: "Events",
};
/** Supply valuation until PT-Supply-PIT (UI spec 7.7, frozen 5.3.1; UI-34). */
export const priceDateLabel = (day: string) => `valued at the close of ${day} UTC, not as of the event`;

/** The open evidence tab (`pt_ev`) and its writer. */
export function useEvidenceTab(): [EvidenceTab, (t: EvidenceTab) => void] {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const tab = parseViewParams(params).ev;
  const set = useCallback((t: EvidenceTab) => {
    const q = new URLSearchParams(params.toString());
    const { notes: _notes, ...view } = parseViewParams(q);
    const qs = writeViewParams(q, { ...view, ev: t }).toString();
    router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
  }, [params, router, pathname]);
  return [tab, set];
}

/** One request per opened tab and pair; a failure keeps the last data with a dated note. */
function useTabLoad<T>(key: string, load: () => Promise<T>) {
  const [state, setState] = useState<{ data: T | null; error: { error: Error; at: number } | null }>({ data: null, error: null });
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let live = true;
    load().then((data) => live && setState({ data, error: null }),
                (e: unknown) => live && setState((s) => ({ ...s, error: { error: toError(e), at: Date.now() } })));
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the key carries the request identity
  }, [key, attempt]);
  return { ...state, retry: () => setAttempt((n) => n + 1) };
}

function SupplyLeg({ leg }: { leg: LegEvidence }) {
  const doc = useMemo<SupplyEvidenceResponse>(() => ({
    coin_id: leg.coin_id, symbol: leg.symbol, borrow: leg.supply.borrow, treasury: leg.supply.treasury,
    not_built: leg.supply.not_built, generated_at: "", sources: [], chart_health: null,
  }), [leg]);
  const fetchSupply = useCallback(() => Promise.resolve(doc), [doc]);
  const p = `pt-ev-supply-${leg.side}`;
  return (
    <section className="pt-ev-supply__leg" data-testid={p}>
      <h4><span className={`pt-leg__swatch pt-leg__swatch--${leg.side}`} aria-hidden="true" />{leg.side} leg · {leg.symbol}</h4>
      <h5>Next unlocks</h5>
      {leg.unlocks.items.length ? (
        <ul data-testid={`${p}-unlocks`}>
          {leg.unlocks.items.map((u) => (
            <li key={u.id}>
              {u.date}{u.end && u.date_precision !== "day" ? ` to ${u.end} (date: ${u.date_precision})` : ""} ·{" "}
              {u.tokens ? `${u.tokens} tokens` : "token amount not stated"} ·{" "}
              {u.pct_circulating.value !== null ? `${u.pct_circulating.value.toFixed(2)}% of circulating supply` : "size unavailable"}
              {u.recipient_label && <> · <span data-source-text="">{u.recipient_label}</span></>}
            </li>
          ))}
        </ul>
      ) : <p className="pt-meta" data-testid={`${p}-unlocks-reason`}>{REASON[leg.unlocks.reason ?? ""] ?? "no upcoming unlock"}</p>}
      <h5>Other supply evidence</h5>
      <EvidenceBlock symbol={leg.symbol} fetchEvidence={fetchSupply} />
    </section>
  );
}

/** The Supply tab: both legs' unlocks and supply evidence, with the valuation date label (UI-34). */
export function SupplyTab({ data }: { data: EvidenceResponse }) {
  const day = data.generated_at.slice(0, 10);
  return (
    <div className="pt-ev-supply" data-testid="pt-ev-supply">
      <div className="pt-chart-head">
        <p className="pt-meta" data-testid="pt-ev-supply-price-date">Supply in US dollars: {priceDateLabel(day)}.</p>
        <ChartStatus health={data.chart_health} source={`Pair Trading supply evidence, ${priceDateLabel(day)}`}
                     asOf={data.generated_at} testId="pt-ev-supply-status" />
      </div>
      {data.legs.map((l) => <SupplyLeg key={l.side} leg={l} />)}
    </div>
  );
}

/** The Events tab: this pair's dated events from `/timeline` with `scope=legs` (UI-57; amended 19-12-26: one list
 *  oldest first hid the recent ones). Upcoming events soonest first, then past events newest first; the count says how
 *  many are about the legs and how many are market-wide. */
/** Rows a list shows before "Show all". */
export const EVENTS_STEP = 20;

export function EventsTab({ data, timetableHref }: { data: TimelineResponseV2; timetableHref: string }) {
  // The lists hold the legs' own events; the market-wide ones are counted and live on the Timeline (20-12-26, live:
  // 2,439 events in one list some 100,000 px long, 25 of them about the two coins).
  const { upcoming, past, market, total } = useMemo(() => {
    const all = buildEvents(data, decodeStubs(data), (id) => data.sources.find((s) => s.source_id === id)?.label ?? id).order;
    const now = Date.parse(data.generated_at);
    const legs = all.filter((e) => !(e.flags & STUB_FLAG.market_row));
    return { upcoming: legs.filter((e) => e.startMs > now), past: legs.filter((e) => e.startMs <= now).reverse(),
             market: all.length - legs.length, total: all.length };
  }, [data]);
  const [whole, setWhole] = useState<Record<string, boolean>>({});
  const list = (events: typeof past, label: string, testId: string) => events.length > 0 && (
    <>
      <h4 className="pt-ev-events__head" data-testid={testId}>{label} ({events.length})</h4>
      <ol className="pt-ev-events__list">
        {(whole[testId] ? events : events.slice(0, EVENTS_STEP)).map((e) =>
          <li key={e.id} data-testid={`pt-events-item-${e.id}`}>{e.name}</li>)}
      </ol>
      {events.length > EVENTS_STEP && !whole[testId] && (
        <button type="button" className="pt-ev-events__more" data-testid={`${testId}-more`}
                onClick={() => setWhole((w) => ({ ...w, [testId]: true }))}>Show all {events.length}</button>
      )}
    </>
  );
  return (
    <section className="pt-ev-events" data-testid="pt-events" aria-label="This pair's events">
      <p className="pt-meta" data-testid="pt-events-count">
        {total} dated event{total === 1 ? "" : "s"} from {data.range.start} to {data.range.end}: {total - market} about
        the legs (listed here), {market} market-wide (on the timetable).{" "}
        <Link href={timetableHref} data-testid="pt-events-timetable-link">Open in timetable</Link>
      </p>
      {list(upcoming, "Upcoming, soonest first", "pt-events-upcoming")}
      {list(past, "Past, newest first", "pt-events-past")}
      {total - market === 0 && <p className="pt-meta" data-testid="pt-events-none">No dated event about the legs in this period.</p>}
      <p className="pt-meta" data-testid="pt-events-aligned">
        <Link href={`${timetableHref}&tl_mode=study`} data-testid="pt-events-study-link">Event-aligned view of these events</Link>{" "}
        on the Timeline: each event&apos;s move from its own start.
      </p>
    </section>
  );
}

function Loaded<T>({ s, what, testId, children }: {
  s: { data: T | null; error: { error: Error; at: number } | null; retry: () => void }; what: string; testId: string;
  children: (d: T) => ReactNode;
}) {
  return (
    <>
      {s.error && <BlockFailed block={what} error={s.error.error} at={s.error.at} onRetry={s.retry} testId={`${testId}-error`} />}
      {s.data ? children(s.data) : !s.error && <BlockLoading block={what} testId={`${testId}-loading`} />}
    </>
  );
}

function SupplyPanel({ long, short, fetchEvidence }: { long: string; short: string; fetchEvidence: typeof getEvidence }) {
  const { dataVersion } = useLiveData();
  const s = useTabLoad(`${long}|${short}|${dataVersion}`, () => fetchEvidence(long, short));
  return <Loaded s={s} what="Supply evidence" testId="pt-ev-supply">{(d) => <SupplyTab data={d} />}</Loaded>;
}

function EventsPanel({ long, short, fetchTimeline }: { long: string; short: string; fetchTimeline: typeof getTimeline }) {
  const params = useSearchParams();
  const { dataVersion } = useLiveData();
  const s = useTabLoad(`${long}|${short}|${dataVersion}`, () => fetchTimeline({ long, short, scope: "legs" }));
  const q = new URLSearchParams(params.toString());
  q.set("tl_scope", "legs");
  return <Loaded s={s} what="This pair's events" testId="pt-events">
    {(d) => <EventsTab data={d} timetableHref={`/pair-trading/timeline?${q.toString()}`} />}
  </Loaded>;
}

export interface EvidenceColumnProps {
  long: string;
  short: string;
  /** The Context and Activity tabs' content (the Pair view already loads both). */
  context: ReactNode;
  activity: ReactNode;
  fetchEvidence?: typeof getEvidence;
  fetchTimeline?: typeof getTimeline;
}

export function EvidenceColumn({ long, short, context, activity, fetchEvidence = getEvidence,
                                 fetchTimeline = getTimeline }: EvidenceColumnProps) {
  const [tab, setTab] = useEvidenceTab();
  return (
    <section className="pt-ev" data-testid="pt-evidence-column" aria-label="Evidence" id="pt-evidence">
      <div role="tablist" aria-label="Evidence" className="pt-ev__tabs">
        {EVIDENCE_TABS.map((t) => (
          <button key={t} type="button" role="tab" id={`pt-ev-tab-${t}`} aria-selected={tab === t}
                  aria-controls="pt-ev-panel" data-testid={`pt-ev-tab-${t}`} tabIndex={tab === t ? 0 : -1}
                  onClick={() => setTab(t)}>{EVIDENCE_TAB_LABEL[t]}</button>
        ))}
      </div>
      <div role="tabpanel" id="pt-ev-panel" aria-labelledby={`pt-ev-tab-${tab}`} className="pt-ev__panel" data-tab={tab}>
        {tab === "context" && context}
        {tab === "activity" && activity}
        {tab === "supply" && <SupplyPanel long={long} short={short} fetchEvidence={fetchEvidence} />}
        {tab === "headlines" && <HeadlinesPanel long={long} short={short} />}
        {tab === "events" && <EventsPanel long={long} short={short} fetchTimeline={fetchTimeline} />}
      </div>
    </section>
  );
}
