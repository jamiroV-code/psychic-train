// PT-UI-2a (PLAN steps 2 to 8): the shared `/conditions` request and the context bar (UI-47), the /pair-trading tabs
// (D-P2-2, D-P2-3, P2a-11), the headline lanes' 20-item cap (UI-58, P2a-7) and the count line (D-P2-7, P2a-6), the
// section-wide "As known on" control, banner and live-only notes (UI-10, P2a-3 to P2a-5), the Conditions market series
// (UI-17, P2a-8), plot stages (UI-62) and the load order (UI-56).
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ScreenTabs } from "@/components/pair-trading/ScreenTabs";
import { UniverseProvider } from "@/components/pair-trading/coins/UniverseProvider";
import { ConditionsProvider } from "@/components/pair-trading/conditions/ConditionsProvider";
import { ConditionsStrip } from "@/components/pair-trading/conditions/ConditionsStrip";
import { MarketSeriesPanel, marketQuery } from "@/components/pair-trading/conditions/MarketSeriesPanel";
import { HeadlineCountLine, countText } from "@/components/pair-trading/headlines/HeadlineCountLine";
import { HeadlineList } from "@/components/pair-trading/headlines/HeadlineList";
import { HeadlinesPanel } from "@/components/pair-trading/headlines/HeadlinesLane";
import { AsofBanner, AsofControl, AsofProvider, useAsofShareShown } from "@/components/pair-trading/shared/AsofControl";
import { AsofNotApplied } from "@/components/pair-trading/shared/AsofNotApplied";
import { SectionDataProvider, SectionStatus, useHoldSection } from "@/components/pair-trading/status/SectionStatus";
import { fetchError, forbiddenIn, sectionResponse, universeResponse } from "@/components/pair-trading/__tests__/fixtures";
import { contextAnswer } from "@/components/pair-trading/timeline/__tests__/context-fixtures";
import { fmtValue, mergeTiles, valueAt } from "@/components/pair-trading/timeline/context-tiles";
import type { ConditionsResponse } from "@/lib/types/pair-trading/conditions";
import type { HeadlineItem, HeadlinesResponse } from "@/lib/types/pair-trading/headlines";
import type { ContextQuery, ContextSeriesResponse } from "@/lib/types/pair-trading/timeline-context";
import type { HeadlineCount, SectionResponse } from "@/lib/types/pair-trading/universe";

const nav = vi.hoisted(() => ({ query: "", path: "/pair-trading", replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(nav.query),
  usePathname: () => nav.path,
  useRouter: () => ({ replace: nav.replace, push: vi.fn() }),
}));
// The coin list (settled at once by default; the load-order test holds it) and a spy on the headline client: the
// count line and the shell make no `/headlines` request.
const api = vi.hoisted(() => ({ universe: null as null | Promise<void>, headlines: vi.fn() }));
vi.mock("@/lib/api/pair-trading/universe", () => ({
  fetchUniverse: () => (api.universe ?? Promise.resolve()).then(() => universeResponse()),
  fetchSection: () => new Promise(() => undefined),
}));
vi.mock("@/lib/api/pair-trading/headlines", () => ({ fetchHeadlines: api.headlines }));

const ASOF = "2026-12-05T00:00:00Z";
const SENTENCE = "As known on 2026-12-05 00:00 UTC. Events and values first seen later are hidden.";
const SHARE = " The share uses today's coin list.";

beforeEach(() => {
  nav.query = "";
  nav.path = "/pair-trading";
  nav.replace.mockReset();
  api.universe = null;
  api.headlines.mockReset();
  api.headlines.mockImplementation(() => new Promise(() => undefined));
});
afterEach(() => vi.useRealTimers());

const sourced = (value: number | null, state = "ok") =>
  ({ value, state, reason: null, prov: null, unavailable_since: null }) as never;
const win = { interval: "1h", bars: 720, start: "2026-11-11T00:00:00Z", end: "2026-12-11T00:00:00Z" } as never;
const coins = { used: 70, left_out: 4, left_out_states: {}, total: 74 };

function conditions(): ConditionsResponse {
  return {
    tf: "1h",
    btc_vs_average: [{ interval: "1h", length: 20, bars_used: 20, close: sourced(1), average: sourced(1), distance_pct: sourced(1.23),
                       bar_time: null, window: win }],
    share_above_average: { share: sourced(null, "not-enough-history"), above: 0, computable: 0, left_out: 0, length: 20,
                           coins, window: win },
    return_dispersion: { value: sourced(2.5), coins, window: win, pair_count: null },
    co_movement: { value: sourced(0.42), coins, window: win, pair_count: 10 },
    relative_volume: { btc: sourced(1), universe_median: sourced(1), coins, window: win, without_trade_count: null },
    relative_trade_count: { btc: sourced(1), universe_median: sourced(1), coins, window: win, without_trade_count: 0 },
    volatility: { btc: sourced(0.2), universe_median: sourced(0.31), coins, window: win, without_trade_count: null },
    parameters: { length: 20, window: 720, lookback: 0, min_bars: 0, btc_intervals: ["1h"] } as never,
    universe_as_of: null, generated_at: "2026-12-11T00:00:00Z", sources: [],
  };
}

function headlines(n: number): HeadlinesResponse {
  const items = Array.from({ length: n }, (_, i): HeadlineItem => ({
    id: `h${i}`, lane: "publisher", publisher_id: "gdelt-crypto", publisher_label: "GDELT", title: `Item ${i}`,
    source_state: null, url: `https://x.example/${i}`, published_at: "2026-12-10T10:00:00Z", first_seen_at: "2026-12-10T10:00:00Z",
    coins: [], story_id: `h${i}`, other_source_count: 0, is_roundup: false, event_type: null, scope: "market-wide",
    scheduled_for: null, starts_at: null, ends_at: null, pair_scope: null,
  }) as unknown as HeadlineItem);
  return {
    generated_at: "2026-12-10T12:00:00Z", items, hidden_roundups: 0, last_collected_at: "2026-12-10T11:00:00Z",
    coin_state: null, chart_health: null,
    sources: [{ source_id: "gdelt-crypto", label: "GDELT", family: "publisher", state: "ok", last_success_at: null,
                unavailable_since: null, covered: 0, total: 0 }],
  } as unknown as HeadlinesResponse;
}

const pending = <T,>() => new Promise<T>(() => undefined);

describe("PT-UI-2a context bar and the shared /conditions request (UI-47)", () => {
  it("one /conditions request feeds the bar and the Conditions tab's market measures", async () => {
    const fetchConditions = vi.fn((_tf: string | null, _s?: AbortSignal) => Promise.resolve(conditions()));
    nav.query = "pt_tab=conditions&long=PEPE";
    render(
      <UniverseProvider>
        <ConditionsProvider fetchData={fetchConditions}>
          <ScreenTabs screen={<p>screen</p>} />
        </ConditionsProvider>
      </UniverseProvider>,
    );
    await screen.findByTestId("pt-context-bar");
    await waitFor(() => expect(screen.getByTestId("pt-conditions-tf")).toHaveTextContent("1h bars"));
    expect(fetchConditions).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId("pt-context-btc")).toHaveTextContent("+1.23%");
    expect(screen.getByTestId("pt-context-share")).toHaveTextContent("not enough history");
    fireEvent.click(screen.getByTestId("pt-context-open"));
    expect(nav.replace).toHaveBeenCalledWith("/pair-trading?pt_tab=conditions&long=PEPE", { scroll: false });
  });

  it("shows a skeleton line while loading and one failed note with Retry", async () => {
    let fail = true;
    const fetchConditions = vi.fn(() => (fail ? Promise.reject(fetchError("timeout")) : Promise.resolve(conditions())));
    render(<ConditionsProvider fetchData={fetchConditions}><ScreenTabs screen={null} /></ConditionsProvider>, {
      wrapper: ({ children }: { children: ReactNode }) => <UniverseProvider>{children}</UniverseProvider>,
    });
    expect(screen.getByTestId("pt-context-bar-loading")).toBeInTheDocument();
    const note = await screen.findByTestId("pt-context-bar-error");
    expect(note).toHaveTextContent("Market context did not load");
    expect(note.querySelector("p")?.textContent ?? "").not.toMatch(/\/api\/|API request|ms:/);
    fail = false;
    fireEvent.click(within(note).getByRole("button", { name: /retry/i }));
    await screen.findByTestId("pt-context-bar");
  });

  it("the Pair page's ConditionsStrip without the provider still fetches on its own", async () => {
    const fetchData = vi.fn(() => Promise.resolve(conditions()));
    render(<ConditionsStrip fetchData={fetchData} />);
    await waitFor(() => expect(fetchData).toHaveBeenCalledTimes(1));
  });
});

describe("PT-UI-2a tabs (D-P2-2, D-P2-3, P2a-11)", () => {
  it("every tab, links that keep every key, aria-current on the open one, only the open tab mounted", async () => {
    nav.query = "long=PEPE&short=SHIB&tl_asof=2026-12-05T00:00:00Z&pt_tab=headlines";
    render(
      <UniverseProvider>
        <ConditionsProvider fetchData={() => pending()}>
          <ScreenTabs screen={<p data-testid="screen-body">screen</p>} />
        </ConditionsProvider>
      </UniverseProvider>,
    );
    const tabs = within(screen.getByTestId("pt-screen-tabs")).getAllByRole("link");
    expect(tabs.map((a) => a.textContent)).toEqual(["Screen", "Pairs", "Co-movement", "Conditions", "Headlines", "Coverage"]);
    expect(tabs.map((a) => a.getAttribute("aria-current"))).toEqual([null, null, null, null, "page", null]);
    expect(tabs[0].getAttribute("href")).toBe("/pair-trading?long=PEPE&short=SHIB&tl_asof=2026-12-05T00:00:00Z");
    expect(tabs[3].getAttribute("href")).toBe("/pair-trading?long=PEPE&short=SHIB&tl_asof=2026-12-05T00:00:00Z&pt_tab=conditions");
    expect(screen.queryByTestId("screen-body")).toBeNull();
    expect(screen.getByTestId("pt-tabpanel-headlines")).toBeInTheDocument();
  });

  it("leaving the Headlines tab aborts its request and a late answer sets no state", async () => {
    let signal: AbortSignal | undefined;
    let answer!: (r: HeadlinesResponse) => void;
    const fetchData = vi.fn((_q: unknown, s?: AbortSignal) => {
      signal = s;
      return new Promise<HeadlinesResponse>((r) => { answer = r; });
    });
    const errors = vi.spyOn(console, "error");
    const view = render(<HeadlinesPanel fetchData={fetchData} />);
    expect(fetchData).toHaveBeenCalledTimes(1);
    view.unmount();
    expect(signal?.aborted).toBe(true);
    await act(async () => { answer(headlines(3)); });
    expect(errors).not.toHaveBeenCalled();
    errors.mockRestore();
  });

  it("leaving the Conditions tab aborts the market block's request", async () => {
    let signal: AbortSignal | undefined;
    const view = render(<ConditionsStrip withMarket fetchData={() => pending()}
                                         fetchMarket={(s) => { signal = s; return pending(); }} />);
    expect(signal?.aborted).toBe(false);
    view.unmount();
    expect(signal?.aborted).toBe(true);
  });
});

describe("PT-UI-2a headlines (D-P2-7, D-P2-10)", () => {
  it("a lane shows its 20 newest of N, then 20 more per click, never more than served; focus stays on the button", () => {
    const items = headlines(45).items;                       // served oldest first, as `/headlines` serves a lane
    render(<HeadlineList lane="publisher" label="Publishers" items={items} rows={[]} health={null} collectedAt={null} />);
    const lane = screen.getByTestId("pt-headlines-list-publisher");
    const titles = () => within(lane).getAllByRole("link").map((a) => a.textContent);
    const newestFirst = (from: number) => items.slice(from).map((i) => i.title).reverse();
    expect(titles()).toEqual(newestFirst(25));
    expect(screen.getByTestId("pt-headlines-count-publisher")).toHaveTextContent("Showing 20 of 45");
    const more = screen.getByTestId("pt-headlines-show-more-publisher");
    expect(more).toHaveTextContent("Show 20 more");
    expect(more.getAttribute("aria-controls")).toBe(lane.querySelector("ul")!.id);
    more.focus();
    fireEvent.click(more);
    expect(titles()).toEqual(newestFirst(5));
    expect(document.activeElement).toBe(more);
    fireEvent.click(more);
    expect(titles()).toEqual(newestFirst(0));
    expect(screen.getByTestId("pt-headlines-count-publisher")).toHaveTextContent("Showing 45 of 45");
    expect(screen.queryByTestId("pt-headlines-show-more-publisher")).toBeNull();
    expect(document.activeElement).toBe(within(lane).getAllByRole("link")[40]);
  });

  it("a lane of 20 or fewer prints no count; an empty lane keeps its phrase", () => {
    render(<HeadlineList lane="official" label="Official" items={[]} rows={[]} health={null} collectedAt={null} />);
    expect(screen.queryByTestId("pt-headlines-more-official")).toBeNull();
    expect(screen.getByTestId("pt-headlines-list-official")).toHaveTextContent("No items in this period.");
  });

  it("the count line prints the served value and its named states, never 0 for a failure", () => {
    const c = (over: Partial<HeadlineCount["stored"]>, lanes = [5, 5]): HeadlineCount => ({
      stored: { value: null, state: "ok", reason: "", prov: null, unavailable_since: null, ...over },
      window_start: "", window_end: "", lanes_collected: lanes[0], lanes_approved: lanes[1],
    });
    expect(countText(c({ value: 14 }))).toBe("Headlines: 14 stored in the last 24 h");
    expect(countText(c({ value: 14 }, [3, 5]))).toBe("Headlines: 14 stored in the last 24 h (3 of 5 lanes collected)");
    expect(countText(c({ value: 0 }))).toBe("Headlines: none stored in the last 24 h");
    expect(countText(c({ state: "source-unavailable", unavailable_since: "2026-12-14T09:00:00Z" })))
      .toBe("Headlines: unavailable since 2026-12-14 09:00 UTC");
    expect(countText(c({ state: "not-collected-yet" }))).toBe("Headlines: not collected yet");
    expect(countText(null)).toBe("Headlines");
  });

  it("one /section request feeds the status and the count line; it links to the Headlines tab, on the Pair page to the evidence", async () => {
    const fetchSection = vi.fn(() => Promise.resolve(sectionResponse()));
    nav.query = "long=PEPE&short=SHIB";
    const tree = () => (
      <SectionDataProvider fetchData={fetchSection}>
        <SectionStatus />
        <HeadlineCountLine />
      </SectionDataProvider>
    );
    const view = render(tree());
    await waitFor(() => expect(screen.getByTestId("pt-headline-count")).toHaveTextContent(
      "Headlines: 14 stored in the last 24 h (3 of 5 lanes collected) ›"));
    expect(fetchSection).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId("pt-section-status")).toBeInTheDocument();
    expect(screen.getByTestId("pt-headline-count-link").getAttribute("href")).toBe("/pair-trading?long=PEPE&short=SHIB&pt_tab=headlines");
    nav.path = "/pair-trading/pair";
    view.rerender(tree());
    expect(screen.getByTestId("pt-headline-count-link").getAttribute("href"))
      .toBe("/pair-trading/pair?long=PEPE&short=SHIB#pt-leg-evidence-long-headlines");
    expect(api.headlines).not.toHaveBeenCalled();
  });

  it("while /section is loading or failed the line is the plain link", async () => {
    render(<SectionDataProvider fetchData={() => Promise.reject(fetchError("network"))}><HeadlineCountLine /></SectionDataProvider>);
    expect(screen.getByTestId("pt-headline-count")).toHaveTextContent(/^Headlines ›$/);
    await act(async () => { await Promise.resolve(); });
    expect(screen.getByTestId("pt-headline-count")).toHaveTextContent(/^Headlines ›$/);
  });
});

function Share({ on }: { on: boolean }) {
  useAsofShareShown(on);
  return null;
}

describe("PT-UI-2a as known on (D-P2-4, D-P2-5)", () => {
  it("the banner is T 4.5's sentence, plus the share sentence while a view shows the share; absent while live", () => {
    nav.query = `tl_asof=${ASOF}`;
    const view = render(<AsofProvider><AsofBanner /><Share on={false} /></AsofProvider>);
    expect(screen.getByTestId("pt-asof-banner").textContent).toBe(SENTENCE);
    view.rerender(<AsofProvider><AsofBanner /><Share on /></AsofProvider>);
    expect(screen.getByTestId("pt-asof-banner").textContent).toBe(SENTENCE + SHARE);
    nav.query = "";
    view.rerender(<AsofProvider><AsofBanner /><Share on /></AsofProvider>);
    expect(screen.queryByTestId("pt-asof-banner")).toBeNull();
  });

  it("the control writes tl_asof with router.replace and keeps every other key; Live clears it; a bad value is refused", () => {
    nav.query = "long=PEPE&pt_tab=conditions&tl_from=2026-11-01";
    nav.path = "/pair-trading";
    const view = render(<AsofControl />);
    fireEvent.change(screen.getByTestId("pt-asof-input"), { target: { value: "2026-12-05T00:00" } });
    fireEvent.click(screen.getByTestId("pt-asof-set"));
    expect(nav.replace).toHaveBeenLastCalledWith(
      "/pair-trading?long=PEPE&pt_tab=conditions&tl_from=2026-11-01&tl_asof=2026-12-05T00:00:00Z", { scroll: false });
    nav.query = `long=PEPE&tl_asof=${ASOF}`;
    view.rerender(<AsofControl />);
    fireEvent.click(screen.getByTestId("pt-asof-live"));
    expect(nav.replace).toHaveBeenLastCalledWith("/pair-trading?long=PEPE", { scroll: false });
    nav.replace.mockReset();
    fireEvent.change(screen.getByTestId("pt-asof-input"), { target: { value: "" } });
    fireEvent.click(screen.getByTestId("pt-asof-set"));
    expect(nav.replace).not.toHaveBeenCalled();
    expect(screen.getByTestId("pt-asof-note")).toHaveTextContent("is not a UTC instant");
  });

  it("every live-only block shows the note while tl_asof is set and nothing while live (P2a-5)", async () => {
    nav.query = `tl_asof=${ASOF}`;
    const view = render(
      <UniverseProvider>
        <ConditionsProvider fetchData={() => Promise.resolve(conditions())}>
          <ScreenTabs screen={<AsofNotApplied />} />
        </ConditionsProvider>
        <SectionDataProvider fetchData={() => Promise.resolve(sectionResponse())}><HeadlineCountLine /></SectionDataProvider>
        <HeadlinesPanel fetchData={() => pending()} />
      </UniverseProvider>,
    );
    await screen.findByTestId("pt-context-bar");
    const notes = screen.getAllByTestId("pt-asof-na");
    expect(notes.length).toBeGreaterThanOrEqual(4);                 // bar, screen, count line, headlines
    for (const n of notes) expect(n.textContent).toBe("live values; 'as known on' does not apply here");
    nav.query = "";
    view.rerender(<UniverseProvider><ScreenTabs screen={<AsofNotApplied />} /><HeadlineCountLine /></UniverseProvider>);
    expect(screen.queryAllByTestId("pt-asof-na")).toHaveLength(0);
  });
});

describe("PT-UI-2a Conditions market series (UI-17, P2a-8)", () => {
  const answer = (q: ContextQuery, tile: string): ContextSeriesResponse => contextAnswer(q, tile, Date.parse(q.asof ?? "2026-12-09T12:00:00Z"));

  it("asks quarter tiles of the two market channels with no legs at tf=1d, and draws both with the Timeline's numbers", async () => {
    const calls: { q: ContextQuery; tile: string }[] = [];
    nav.query = "";
    render(<AsofProvider><MarketSeriesPanel now={() => Date.parse("2026-12-09T12:00:00Z")}
                                            fetchContext={(q, tile) => { calls.push({ q, tile }); return Promise.resolve(answer(q, tile)); }} /></AsofProvider>);
    await screen.findByTestId("pt-market-series-btc-vs-average");
    expect(calls.length).toBeGreaterThanOrEqual(4);
    for (const c of calls) {
      expect(c.q).toEqual(marketQuery(null));
      expect(c.q.long).toBeNull();
      expect(c.tile).toMatch(/^\d{4}-Q[1-4]$/);
    }
    expect(screen.getByTestId("pt-market-series-share-above-average-note")).toHaveTextContent("today's coin list");
    // UI-17: the panel and the Timeline read the same channel through the same merge and formatter.
    const merged = mergeTiles(calls.map((c) => answer(c.q, c.tile)));
    const line = merged.get("btc-vs-average")!.lines[0];
    const k = line.v.findIndex((v) => v !== null);
    expect(valueAt(line, line.t[k], merged.get("btc-vs-average")!.unit)?.text).toBe(fmtValue(line.v[k]!, merged.get("btc-vs-average")!.unit));
    expect(forbiddenIn(screen.getByTestId("pt-market-series"))).toEqual([]);
  });

  it("carries asof when tl_asof is set, draws no point after it, and reports the share to the banner", async () => {
    const calls: ContextQuery[] = [];
    nav.query = `tl_asof=${ASOF}`;
    render(<AsofProvider><AsofBanner /><MarketSeriesPanel fetchContext={(q, tile) => { calls.push(q); return Promise.resolve(answer(q, tile)); }} /></AsofProvider>);
    await screen.findByTestId("pt-market-series-share-above-average");
    expect(calls.every((q) => q.asof === ASOF)).toBe(true);
    const merged = mergeTiles(calls.map((q, i) => answer(q, ["2025-Q4", "2026-Q1", "2026-Q2", "2026-Q3", "2026-Q4"][i % 5])));
    for (const ch of merged.values()) for (const l of ch.lines) expect(Math.max(...l.t)).toBeLessThanOrEqual(Date.parse(ASOF));
    expect(screen.getByTestId("pt-asof-banner").textContent).toBe(SENTENCE + SHARE);
  });

  it("the stage is a comparison surface (UI-62)", async () => {
    render(<AsofProvider><MarketSeriesPanel fetchContext={() => pending()} /></AsofProvider>);
    const stage = screen.getByTestId("pt-market-series").querySelector(".pt-plot-stage");
    expect(stage?.getAttribute("data-board-surface")).toBe("comparison");
    expect(screen.getByTestId("pt-market-series-loading")).toBeInTheDocument();
  });
});

describe("PT-UI-2a load order (UI-56)", () => {
  it("/section starts only after the coin list settles", async () => {
    let settle!: () => void;
    const universe = new Promise<void>((r) => { settle = r; });
    api.universe = universe;
    const fetchSection = vi.fn((): Promise<SectionResponse> => pending());
    render(<UniverseProvider><SectionDataProvider fetchData={fetchSection}><HeadlineCountLine /></SectionDataProvider></UniverseProvider>);
    await act(async () => { await Promise.resolve(); });
    expect(fetchSection).not.toHaveBeenCalled();
    await act(async () => { settle(); await universe; });
    await waitFor(() => expect(fetchSection).toHaveBeenCalledTimes(1));
  });

  it("on the Pair page /section waits for /pair to settle too, and starts once (PT-UI-4)", async () => {
    api.universe = Promise.resolve();
    const fetchSection = vi.fn((): Promise<SectionResponse> => pending());
    function PairLike({ settled }: { settled: boolean }) {
      useHoldSection(settled);
      return null;
    }
    const tree = (settled: boolean) => (
      <UniverseProvider><SectionDataProvider fetchData={fetchSection}><PairLike settled={settled} /></SectionDataProvider></UniverseProvider>
    );
    const { rerender } = render(tree(false));
    await act(async () => { await api.universe; await Promise.resolve(); });
    expect(fetchSection).not.toHaveBeenCalled();
    rerender(tree(true));                                                              // /pair answered (or failed)
    await waitFor(() => expect(fetchSection).toHaveBeenCalledTimes(1));
    rerender(tree(false));                                                             // a later leg change: no second start
    rerender(tree(true));
    await act(async () => { await Promise.resolve(); });
    expect(fetchSection).toHaveBeenCalledTimes(1);
  });
});
