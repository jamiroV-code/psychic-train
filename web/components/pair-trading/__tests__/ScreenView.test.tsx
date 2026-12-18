import { beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { Profiler, Suspense } from "react";
import { EpochSyncProvider } from "@/components/pair-trading/shared/EpochSyncProvider";
import { CoinTable } from "@/components/pair-trading/coins/CoinTable";
import { UniverseProvider } from "@/components/pair-trading/coins/UniverseProvider";
import { ScreenProvider } from "@/components/pair-trading/screen/ScreenProvider";
import { ScreenView } from "@/components/pair-trading/screen/ScreenView";
import { fetchError, forbiddenIn, identityResponse, shownText, universeResponse } from "@/components/pair-trading/__tests__/fixtures";
import type { ScreenQuery } from "@/lib/api/pair-trading/screen";
import type { ValueState } from "@/lib/types/pair-trading/common";
import type { ScreenLine, ScreenResponse } from "@/lib/types/pair-trading/screen";

const nav = vi.hoisted(() => ({ query: "", replace: vi.fn() }));
const island = vi.hoisted(() => ({ props: [] as Record<string, unknown>[], cursor: [] as (number | null)[] }));

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(nav.query),
  usePathname: () => "/pair-trading",
  useRouter: () => ({ replace: nav.replace }),
}));
vi.mock("@/lib/api/pair-trading/universe", () => ({
  fetchIdentity: () => Promise.resolve(identityResponse()),
  fetchSection: vi.fn(),
  fetchUniverse: vi.fn(),
}));
vi.mock("@/lib/island-loader", () => ({
  loadPairTradingIslands: () => Promise.resolve({
    mountPairTradingScreen: (_t: HTMLElement, p: Record<string, unknown>) => {
      island.props.push(p);
      return Object.assign(() => undefined, { update: (n: Record<string, unknown>) => island.props.push(n),
                                              setCursor: (ms: number | null) => island.cursor.push(ms) });
    },
  }),
}));

const TIMES = ["2026-11-01T00:00:00Z", "2026-11-01T01:00:00Z", "2026-11-01T02:00:00Z", "2026-11-01T03:00:00Z"];

function ln(symbol: string, state: ValueState, values: (number | null)[], extra: Partial<ScreenLine> = {}): ScreenLine {
  return { coin_id: symbol.toLowerCase(), symbol, values, state, reason: "", quote: "USDT",
    source_id: "binance-usdm", market: `${symbol}USDT`, fx_source_id: "bitstamp-spot", own_start: null,
    first_bar: "2026-10-01T00:00:00Z", unavailable_since: null, observed_at: TIMES[3], is_btc_reference: false,
    ...extra };
}

const NONE = [null, null, null, null];

function resp(lines: ScreenLine[], extra: Partial<ScreenResponse> = {}): ScreenResponse {
  const drawn = lines.filter((l) => ["ok", "stale", "source-unavailable"].includes(l.state));
  const row = (l: ScreenLine) => {
    const vals = l.values.filter((v): v is number => v !== null);
    return { coin_id: l.coin_id, symbol: l.symbol, at: TIMES[3], change: { value: vals[vals.length - 1], state: l.state,
      reason: "", prov: { source_id: "binance-usdm", source_label: "Binance USD-M", venue: null, observed_at: TIMES[3],
        fetched_at: null, unit: null, quote: "USDT", fx_source_id: null, fx_observed_at: null },
      unavailable_since: l.unavailable_since } };
  };
  const byState: Partial<Record<ValueState, number>> = {};
  lines.filter((l) => !drawn.includes(l)).forEach((l) => { byState[l.state] = (byState[l.state] ?? 0) + 1; });
  return {
    generated_at: "2026-11-18T12:30:00Z",
    sources: [{ source_id: "binance-usdm", label: "Binance USD-M", family: "bars", state: "ok", last_success_at: null,
      unavailable_since: null, covered: 1, total: 5 }, { source_id: "bitstamp-spot", label: "Bitstamp (conversion)",
      family: "conversion", state: "ok", last_success_at: null, unavailable_since: null, covered: 0, total: 5 }],
    anchor_resolved: { instant: TIMES[0], kind: "month", requested: "month", rounded: false, tf: "1h" },
    tf: "1h", mode: "usd", times: TIMES, lines,
    list: drawn.filter((l) => !l.own_start).map(row),
    own_start_list: drawn.filter((l) => l.own_start).map((l) => ({ ...row(l), own_start_date: l.own_start!.date,
      note: "started-after-anchor" as const })),
    coverage: { shown: drawn.length, hidden: 5 - lines.length, unavailable: lines.length - drawn.length, total: 5 },
    unavailable_by_state: byState, universe_as_of: "2026-11-16", btc_series: "btc-reference", ...extra,
  };
}

function base(): ScreenResponse {
  return resp([
    ln("SHIB", "ok", [0, 0.05, null, 0.1988]),
    ln("PUMP", "ok", [null, null, 0, 0.25], { own_start: { date: "2026-11-01", first_bar: TIMES[2] } }),
    ln("POL", "anchor-not-covered", NONE, { reason: "no bar at the anchor; first collected bar 2026-11-01T02:00:00Z" }),
    ln("MNT", "stale", [0, -0.02, -0.05, -0.0991]),
    ln("QZX", "source-unavailable", [0, 0.01, 0.02, 0.03], { unavailable_since: "2026-11-01T02:30:00Z" }),
  ]);
}

function renderScreen(fetchScreen: (q: ScreenQuery) => Promise<ScreenResponse>) {
  return render(
    <UniverseProvider fetchData={() => Promise.resolve(universeResponse())}>
      <Suspense fallback={null}>
        <ScreenProvider fetchData={fetchScreen}>
          <ScreenView />
          <CoinTable />
        </ScreenProvider>
      </Suspense>
    </UniverseProvider>,
  );
}

beforeEach(() => {
  nav.query = "";
  nav.replace.mockReset();
  island.props = [];
});

const lastIsland = () => island.props[island.props.length - 1] as {
  series: { symbol: string; kind: string; values: (number | null)[]; late: boolean }[]; top: unknown[]; dataSeries: string;
};

describe("ScreenView", () => {
  it("defaults: This month, 1h, US dollars, nothing written to the URL", async () => {
    const fetch = vi.fn((_q: ScreenQuery) => Promise.resolve(base()));
    renderScreen(fetch);
    await screen.findByTestId("pt-counts");
    expect(screen.getByTestId("pt-anchor-month").getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByTestId("pt-tf-1h").getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByTestId("pt-mode-usd").getAttribute("aria-pressed")).toBe("true");
    expect(fetch).toHaveBeenCalledWith({ anchor: null, tf: null, mode: "usd", narr: [] }, expect.any(AbortSignal));
    expect(nav.replace).not.toHaveBeenCalled();
    expect(screen.getByTestId("pt-anchor-resolved").textContent).toBe("= 2026-11-01 00:00 UTC");
    expect(screen.getByTestId("pt-screen-header").textContent).toBe("Screen · 5 coins · coin list of 2026-11-16");
    expect(screen.queryByText(/Open in Pair view/)).toBeNull();
    expect(document.querySelector("[data-testid^=pt-headline]")).toBeNull();
  });

  it("one deck line above the chart; the facts and lists below it; bars and custom behind More (D-P2b2-5)", async () => {
    renderScreen(() => Promise.resolve(base()));
    await screen.findByTestId("pt-counts");
    const before = (a: string, b: string) =>
      (screen.getByTestId(a).compareDocumentPosition(screen.getByTestId(b)) & Node.DOCUMENT_POSITION_FOLLOWING) !== 0;
    const deck = screen.getByTestId("pt-screen-controls");
    expect(within(deck).getByTestId("pt-chart-tabs")).toBeInTheDocument();
    expect(within(deck).getByTestId("pt-tf-1h")).toBeInTheDocument();
    for (const id of ["pt-chart-tabs", "pt-screen-controls"]) expect(before(id, "pt-chart-host")).toBe(true);
    for (const id of ["pt-anchor-resolved", "pt-counts", "pt-screen-header", "pt-data-span", "pt-own-start-list",
      "pt-unavailable-list", "pt-coin-table", "pt-narr-filter", "pt-col-groups"]) {
      expect(before("pt-chart-host", id)).toBe(true);
    }
    const details = screen.getByTestId("pt-screen-details");
    expect(details.hasAttribute("open")).toBe(false);
    expect(within(details).getByTestId("pt-screen-header")).toBeInTheDocument();
    const more = screen.getByTestId("pt-anchor-more");
    expect(more.hasAttribute("open")).toBe(false);
    expect(within(more).getByTestId("pt-anchor-bars-n")).toBeInTheDocument();
    expect(within(more).getByTestId("pt-anchor-custom-input")).toBeInTheDocument();
  });

  it("a control writes the URL; a stale narrative id is not sent", async () => {
    nav.query = "narr=memecoins,gone";
    const fetch = vi.fn((_q: ScreenQuery) => Promise.resolve(base()));
    renderScreen(fetch);
    await screen.findByTestId("pt-counts");
    expect(fetch).toHaveBeenLastCalledWith({ anchor: null, tf: null, mode: "usd", narr: ["memecoins"] }, expect.any(AbortSignal));
    fireEvent.click(screen.getByTestId("pt-anchor-week"));
    expect(nav.replace).toHaveBeenLastCalledWith("/pair-trading?narr=memecoins,gone&anchor=week", { scroll: false });
    fireEvent.click(screen.getByTestId("pt-mode-btc"));
    expect(nav.replace.mock.calls.at(-1)?.[0]).toContain("mode=btc");
  });

  it("same period, late start and unavailable are three separate lists", async () => {
    renderScreen(() => Promise.resolve(base()));
    await screen.findByTestId("pt-counts");
    const own = screen.getByTestId("pt-own-start-list");
    expect(own.textContent).toContain("PUMP +25.00%");
    expect(own.textContent).toContain("started after anchor: own start date 2026-11-01, not the same period as the other coins");
    expect(own.textContent).not.toContain("SHIB");
    const un = screen.getByTestId("pt-unavailable-list");
    expect(screen.getByTestId("pt-unavailable-POL").textContent).toBe(
      "POL (no bar at the anchor; first collected bar 2026-11-01T02:00:00Z)");
    expect(screen.getByTestId("pt-unavailable-POL").dataset.state).toBe("anchor-not-covered");
    expect(un.textContent).toBe(
      "Unavailable 1 — anchor not covered 1: POL (no bar at the anchor; first collected bar 2026-11-01T02:00:00Z)");
    expect(un.textContent).not.toMatch(/late|listing|started after/i);
    expect(within(un).queryByText(/PUMP|SHIB/)).toBeNull();
    expect(screen.getByTestId("pt-since-SHIB").textContent).toContain("+19.88%");
    expect(screen.getByTestId("pt-since-PUMP").textContent).toContain("(own start 2026-11-01)");
    expect(screen.getByTestId("pt-since-POL").textContent).toBe("anchor not covered");
    expect(screen.getByTestId("pt-counts").textContent).toBe(
      "Drawn 4 · hidden by you 0 · hidden by narrative filter 0 · unavailable 1 (anchor not covered 1) = 5");
  });

  it("stale and source-unavailable lines are drawn and dated", async () => {
    renderScreen(() => Promise.resolve(base()));
    await screen.findByTestId("pt-counts");
    await act(async () => {});
    expect(lastIsland().series.map((s) => s.symbol)).toEqual(["SHIB", "PUMP", "MNT", "QZX"]);
    expect(screen.getByTestId("pt-line-toggle-QZX").parentElement?.textContent).toContain(
      "source unavailable since 2026-11-01 02:30 UTC");
    expect(screen.getByTestId("pt-since-MNT").textContent).toContain("(stale)");
    expect(JSON.parse(lastIsland().dataSeries)[0].values).toEqual([0, 0.05, null, 0.1988]);   // break kept
  });

  it.each<[ValueState, string]>([
    ["conversion-unavailable", "conversion unavailable"],
    ["identity-unverified", "identity unverified"],
    ["no-market-data-source", "no market data source"],
    ["not-collected-yet", "not collected yet"],
    ["unavailable-input", "input unavailable"],
  ])("state %s reads its phrase and draws nothing", async (state, phrase) => {
    renderScreen(() => Promise.resolve(resp([ln("SHIB", "ok", [0, 0.1, 0.1, 0.1]),
      ln("MNT", state, NONE, { reason: state === "unavailable-input" ? "BTC series (btc-reference) has no usable bar" : "" })])));
    await screen.findByTestId("pt-counts");
    expect(screen.getByTestId("pt-unavailable-list").textContent).toContain(`${phrase} 1: MNT`);
    expect(screen.getByTestId("pt-since-MNT").textContent).toBe(phrase);
    await act(async () => {});
    expect(lastIsland().series.map((s) => s.symbol)).toEqual(["SHIB"]);
  });

  const NO_BAR = fetchError("http", "/api/pair-trading/screen", 422, "There is no completed 1d bar since the anchor yet.");

  it("an error after a good load keeps the chart and dates it", async () => {
    const calls = { n: 0 };
    const { rerender } = renderScreen(() => (calls.n++ === 0 ? Promise.resolve(base()) :
      Promise.reject(NO_BAR)));
    await screen.findByTestId("pt-counts");
    nav.query = "tf=1d&anchor=day";
    rerender(
      <UniverseProvider fetchData={() => Promise.resolve(universeResponse())}>
        <Suspense fallback={null}>
          <ScreenProvider fetchData={() => Promise.reject(NO_BAR)}>
            <ScreenView />
          </ScreenProvider>
        </Suspense>
      </UniverseProvider>,
    );
    const note = await screen.findByTestId("pt-screen-error");
    expect(note.textContent).toMatch(/^There is no completed 1d bar since the anchor yet\. \(\d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC\) Showing the data loaded at 2026-11-18 12:30 UTC\.$/);
    expect(screen.getByTestId("pt-counts")).toBeInTheDocument();
  });

  it("the per-coin toggle changes the drawn set and the toggle count only", async () => {
    renderScreen(() => Promise.resolve(base()));
    await screen.findByTestId("pt-counts");
    fireEvent.click(screen.getByTestId("pt-toggle-SHIB"));
    expect(screen.getByTestId("pt-counts").textContent).toBe(
      "Drawn 3 · hidden by you 1 · hidden by narrative filter 0 · unavailable 1 (anchor not covered 1) = 5");
    await act(async () => {});
    expect(lastIsland().series.map((s) => s.symbol)).not.toContain("SHIB");
    expect(JSON.parse(lastIsland().dataSeries).map((s: { symbol: string }) => s.symbol)).not.toContain("SHIB");
    fireEvent.click(screen.getByTestId("pt-toggle-SHIB"));
    expect(screen.getByTestId("pt-counts").textContent).toContain("Drawn 4 · hidden by you 0");
  });

  it("a failed /screen request is one plain note; the Since-anchor cells read 'not loaded', never a filter phrase", async () => {
    renderScreen(() => Promise.reject(fetchError("http", "/api/pair-trading/screen", 500, "boom")));
    const note = await screen.findByTestId("pt-screen-error");
    expect(shownText(note)).toContain("The chart did not load: the server answered with an error.");
    expect(shownText(note)).not.toContain("boom");
    expect(screen.getByTestId("pt-since-SHIB").textContent).toBe("not loaded");
    expect(screen.getByTestId("pt-spark-SHIB").textContent).toBe("not loaded");                // the pinned line too
    expect(screen.getAllByTestId("pt-screen-error")).toHaveLength(1);
    const cells = [...screen.getByTestId("pt-coin-table").querySelectorAll("td")].map((td) => td.textContent ?? "");
    expect(cells.filter((t) => /did not load|failed at/.test(t))).toEqual([]);                 // UI-56
  });

  it("a pending /screen request reads 'loading'", async () => {
    renderScreen(() => new Promise(() => undefined));
    expect((await screen.findByTestId("pt-since-SHIB")).textContent).toBe("loading");
  });

  it("a stale source is announced once in the header; its cells do not repeat it", async () => {
    const r = base();
    r.sources = r.sources.map((x) => (x.source_id === "binance-usdm" ? { ...x, state: "stale" as const } : x));
    renderScreen(() => Promise.resolve(r));
    expect((await screen.findByTestId("pt-screen-sources")).textContent).toContain("Binance USD-M: stale");
    expect(screen.getByTestId("pt-since-MNT").textContent).toContain("-9.91%");
    expect(screen.getByTestId("pt-since-MNT").textContent).not.toContain("stale");
    expect(screen.getByTestId("pt-since-POL").textContent).toBe("anchor not covered");     // missing: named state
    expect(screen.getByTestId("pt-since-QZX").textContent)                                    // differs: shown, dated
      .toContain("(source unavailable since 2026-11-01 02:30 UTC)");
  });

  it("captions are exact per mode", async () => {
    renderScreen(() => Promise.resolve(base()));
    expect((await screen.findByTestId("pt-caption")).textContent).toBe(
      "Each point: close of a 1h bar in US dollars ÷ open of the anchor bar − 1. A gap breaks the line; it is never filled.");
  });

  it("in btc mode the BTC line is the dashed reference at 0% and legs carry leg styles", async () => {
    nav.query = "mode=btc&long=SHIB&short=MNT";
    const r = resp([ln("SHIB", "ok", [0, 0.1, 0.1, 0.1]), ln("MNT", "ok", [0, -0.1, -0.1, -0.1]),
      ln("QZX", "ok", [0, 0, 0, 0], { is_btc_reference: true, symbol: "QZX" })], { mode: "btc" });
    renderScreen(() => Promise.resolve(r));
    expect((await screen.findByTestId("pt-caption")).textContent).toContain("(1 + coin return) ÷ (1 + BTC return) − 1");
    await act(async () => {});
    const s = lastIsland().series;
    expect(s.find((x) => x.symbol === "QZX")).toMatchObject({ kind: "btc", values: [0, 0, 0, 0] });
    expect(s.find((x) => x.symbol === "SHIB")?.kind).toBe("long");
    expect(s.find((x) => x.symbol === "MNT")?.kind).toBe("short");
  });

  it("sorting the Since-anchor column changes order only, rows without a value last", async () => {
    renderScreen(() => Promise.resolve(base()));
    await screen.findByTestId("pt-counts");
    const order = () => within(screen.getByTestId("pt-coin-table")).getAllByTestId(/^pt-coin-row-/)
      .map((r) => r.dataset.testid?.replace("pt-coin-row-", ""));
    expect(order()).toEqual(["SHIB", "PUMP", "POL", "MNT", "QZX"]);
    fireEvent.click(screen.getByTestId("pt-sort-since"));
    expect(order()).toEqual(["PUMP", "SHIB", "QZX", "MNT", "POL"]);
    fireEvent.click(screen.getByTestId("pt-sort-since"));
    expect(order()).toEqual(["MNT", "QZX", "SHIB", "PUMP", "POL"]);
    expect(screen.getByTestId("pt-since-SHIB").textContent).toContain("+19.88%");
  });

  it("rendered copy has no forbidden word", async () => {
    const { container } = renderScreen(() => Promise.resolve(base()));
    await screen.findByTestId("pt-counts");
    expect(forbiddenIn(container)).toEqual([]);
  });
});

describe("island cursor contract (UI spec 6.3; UI-51)", () => {
  it("onCursor moves the cursor through the bus: zero React renders and zero prop updates per pointer move", async () => {
    const frames: (() => void)[] = [];
    const sched = { request: (cb: () => void) => frames.push(cb), cancel: () => undefined };
    let renders = 0;
    island.cursor = [];
    island.props = [];
    render(
      <Profiler id="screen" onRender={() => { renders += 1; }}>
        <EpochSyncProvider frames={sched}>
          <UniverseProvider fetchData={() => Promise.resolve(universeResponse())}>
            <Suspense fallback={null}>
              <ScreenProvider fetchData={() => Promise.resolve(base())}>
                <ScreenView />
              </ScreenProvider>
            </Suspense>
          </UniverseProvider>
        </EpochSyncProvider>
      </Profiler>,
    );
    await waitFor(() => expect(island.props.length).toBeGreaterThan(0));
    await act(async () => undefined);
    const onCursor = island.props[0].onCursor as (ms: number | null) => void;
    const rendersBefore = renders;
    const propsBefore = island.props.length;
    const ms = Date.parse(TIMES[2]);
    for (let i = 0; i < 50; i += 1) onCursor(ms - (50 - i) * 1000);
    onCursor(ms);
    expect(frames).toHaveLength(1);                                   // one frame for 51 moves
    frames.shift()!();
    expect(island.cursor).toEqual([ms]);                              // the handle hears the last cursor once
    onCursor(null);
    frames.shift()!();
    expect(island.cursor).toEqual([ms, null]);
    expect(renders).toBe(rendersBefore);
    expect(island.props.length).toBe(propsBefore);
  });
});
