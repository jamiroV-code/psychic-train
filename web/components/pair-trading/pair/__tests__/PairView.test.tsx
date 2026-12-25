import { readFileSync } from "node:fs";
import path from "node:path";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { Suspense } from "react";
import { fetchError, forbiddenIn, shownText } from "@/components/pair-trading/__tests__/fixtures";
import { ActivityTable } from "@/components/pair-trading/pair/ActivityTable";
import { ContextBlock } from "@/components/pair-trading/pair/ContextBlock";
import { PairView, type PairFetchers } from "@/components/pair-trading/pair/PairView";
import { EpochSyncProvider, useEpochSync } from "@/components/pair-trading/shared/EpochSyncProvider";
import type { EpochSync } from "@/components/pair-trading/shared/epoch-sync";
import { SinceAnchorBox } from "@/components/pair-trading/pair/SinceAnchorBox";
import { headerLine, splitText } from "@/components/pair-trading/pair/pair-format";
import { SectionNav } from "@/components/pair-trading/SectionNav";
import { SelectionBar } from "@/components/pair-trading/SelectionBar";
import { definedTokens, usedTokens } from "@/lib/pair-trading/__tests__/css-tokens";
import { inkVars } from "@/lib/pair-trading/chart-ink";
import { activityResponse, contextResponse, none, pairResponse } from "./pair-fixtures";
import { timelineV2 } from "@/components/pair-trading/timeline/__tests__/fixtures-v2";

const nav = vi.hoisted(() => ({ query: "long=SOL&short=ETH", path: "/pair-trading/pair", replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(nav.query),
  usePathname: () => nav.path,
  useRouter: () => ({ replace: nav.replace }),
}));
vi.mock("@/components/pair-trading/coins/UniverseProvider", () => ({ useUniverse: () => ({ symbols: undefined }) }));
vi.mock("@/lib/island-loader", () => ({ loadPairTradingIslands: () => Promise.reject(new Error("no islands in tests")) }));

function fetchers(over: Partial<PairFetchers> = {}): PairFetchers {
  return {
    pair: vi.fn((q) => Promise.resolve(pairResponse(q.wl, q.n))),
    activity: vi.fn(() => Promise.resolve(activityResponse())),
    context: vi.fn((_l, _s, _cm, wl) => Promise.resolve(contextResponse(wl))),
    evidence: vi.fn(() => new Promise<never>(() => undefined)),
    timeline: vi.fn(() => Promise.resolve(timelineV2())),
    ...over,
  };
}

function renderView(f = fetchers()) {
  return render(<Suspense fallback={null}><PairView fetchers={f} /></Suspense>);
}

beforeEach(() => {
  nav.query = "long=SOL&short=ETH";
  nav.path = "/pair-trading/pair";
  nav.replace.mockReset();
});

describe("SinceAnchorBox", () => {
  it("shows the mockup's three figures, the costs line and the ratio sentence", () => {
    render(<SinceAnchorBox data={pairResponse()} />);
    const box = screen.getByTestId("pt-since-box");
    expect(box.querySelector("h3")!.textContent).toBe("Since anchor (2026-11-01 00:00 UTC → 11-20 20:00 UTC)");
    expect(screen.getByTestId("pt-fig-long").textContent).toBe("Long SOL$95.43 → $68.12 −28.61%");
    expect(screen.getByTestId("pt-fig-short").textContent).toBe("Short ETH$2,252.94 → $1,605.69 −28.73%");
    expect(screen.getByTestId("pt-fig-ratio").textContent).toBe("Ratio SOL/ETH0.042356 → 0.042426 +0.17%");
    expect(screen.getByTestId("pt-fig-fixed").textContent)
      .toBe("Fixed dollar amounts, $1,000 split 50 / 50+$0.59 (+0.059% of $1,000)");
    expect(screen.getByTestId("pt-costs").textContent)
      .toBe("$1,000 × (0.5 × r_SOL − 0.5 × r_ETH); before fees, funding, borrowing and slippage.");
    expect(screen.getByTestId("pt-ratio-sentence").textContent)
      .toBe("The ratio change is a price relation, not the profit or loss of a position.");
  });

  it("echoes another amount and split; the dollar figure moves, the labels stay distinct", () => {
    render(<SinceAnchorBox data={pairResponse(0.7, 2500)} />);
    expect(screen.getByTestId("pt-fig-fixed").textContent).toContain("$2,500 split 70 / 30");
    expect(screen.getByTestId("pt-costs").textContent).toContain("0.7 × r_SOL − 0.3 × r_ETH");
    const labels = [...screen.getByTestId("pt-since-box").querySelectorAll("dt")].map((d) => d.textContent);
    expect(new Set(labels).size).toBe(4);
  });

  it("a figure without a value names its state, never 0", () => {
    const d = pairResponse();
    d.ratio_change = none("anchor-not-covered", "short leg ETH: no bar at the anchor");
    d.ratio.values[0] = null;
    render(<SinceAnchorBox data={d} />);
    expect(screen.getByTestId("pt-ratio-change").textContent).toBe("anchor not covered");
    expect(screen.getByTestId("pt-ratio-change").getAttribute("title")).toContain("short leg ETH");
  });
});

describe("header and controls", () => {
  it("header line names the anchor, the source, the quote and the conversion", () => {
    const d = pairResponse();
    expect(headerLine(d.anchor_resolved, d.legs.long, d.legs.short, d.sources)).toBe(
      "Anchor This month = 2026-11-01 00:00 UTC · both legs Binance spot, quote USDT → US dollars via Kraken USDT/USD");
  });

  it("split text at 0.5 and 0.7", () => {
    expect(splitText(0.5)).toBe("Long 50% / Short 50%");
    expect(splitText(0.7)).toBe("Long 70% / Short 30%");
  });

  it("interval buttons write tf with 1h selected when tf is absent; split and amount write wl and n", async () => {
    renderView();
    await screen.findByTestId("pt-since-box");
    expect(screen.getByTestId("pt-tf-1h").getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(screen.getByTestId("pt-tf-4h"));
    expect(nav.replace).toHaveBeenLastCalledWith("/pair-trading/pair?long=SOL&short=ETH&tf=4h", { scroll: false });
    fireEvent.change(screen.getByTestId("pt-split"), { target: { value: "70" } });
    expect(nav.replace).toHaveBeenLastCalledWith("/pair-trading/pair?long=SOL&short=ETH&wl=0.7", { scroll: false });
    fireEvent.change(screen.getByTestId("pt-amount"), { target: { value: "2500" } });
    expect(nav.replace).toHaveBeenLastCalledWith("/pair-trading/pair?long=SOL&short=ETH&n=2500", { scroll: false });
    fireEvent.change(screen.getByTestId("pt-amount"), { target: { value: "-1" } });
    expect(nav.replace).toHaveBeenCalledTimes(3);
  });

  it("Anchor here retains the last pointed bar after pointerleave and displays its target date (F27 / PT-22)", async () => {
    const syncFrames = { request: (cb: () => void) => { cb(); return 1; }, cancel: () => undefined };
    let capturedBus: EpochSync | null = null;
    function BusProbe() {
      capturedBus = useEpochSync();
      return null;
    }
    render(
      <EpochSyncProvider frames={syncFrames}>
        <BusProbe />
        <Suspense fallback={null}><PairView fetchers={fetchers()} /></Suspense>
      </EpochSyncProvider>,
    );
    await screen.findByTestId("pt-since-box");
    const targetMs = Date.parse("2026-11-10T12:00:00Z");
    act(() => {
      capturedBus!.set({ cursorMs: targetMs });
      // Simulate pointer leaving the chart on the way to the Anchor here button.
      capturedBus!.set({ cursorMs: null });
    });
    await waitFor(() => {
      expect(screen.getByTestId("pt-anchor-here").textContent).toContain("2026-11-10 12:00 UTC");
    });
    fireEvent.click(screen.getByTestId("pt-anchor-here"));
    expect(nav.replace).toHaveBeenLastCalledWith("/pair-trading/pair?long=SOL&short=ETH&tl_anchor=2026-11-10T12:00Z", { scroll: false });
  });
});

describe("PairView branches", () => {
  it("no legs chosen shows the empty state", () => {
    nav.query = "long=SOL";
    renderView();
    expect(screen.getByTestId("pt-pair-empty").textContent).toBe("Choose a long and a short leg on Screen to see the pair.");
  });

  it("renders the canvas and the Context tab by default; no placeholder box anywhere; copy is clean (UI-57)", async () => {
    const { container } = renderView();
    await screen.findByTestId("pt-context");
    expect(screen.getByTestId("pt-ev-tab-context")).toHaveAttribute("aria-selected", "true");
    expect(screen.queryByTestId("pt-activity-cards")).toBeNull();                 // its own tab
    expect(screen.getByTestId("pt-pair-header").textContent).toContain("Anchor This month");
    expect(screen.getByTestId("pt-ratio-chart-host")).toBeTruthy();
    expect(screen.getByTestId("pt-ratio-inset-host")).toBeTruthy();
    expect(screen.queryByTestId("pt-events")).toBeNull();
    expect(container.textContent).not.toMatch(/Placeholder|nothing is collected for this box yet/);
    expect(forbiddenIn(container)).toEqual([]);
    const text = (container.textContent ?? "").toLowerCase();
    const sentence = "the ratio change is a price relation, not the profit or loss of a position.";
    expect(text.split(sentence).join("")).not.toMatch(/profit|loss/);
    for (const w of ["decoupl", "decorrelat", "alpha", "opportunit", "strong", "weak", "will move", "likely", "neutral"]) {
      expect(text).not.toContain(w);
    }
  });

  it("an API error keeps the last data with a dated note", async () => {
    let fail = false;
    const f = fetchers({ pair: vi.fn((q) => (fail ? Promise.reject(fetchError("http", "/api/pair-trading/pair", 500))
      : Promise.resolve(pairResponse(q.wl, q.n)))) });
    const { rerender } = renderView(f);
    await screen.findByTestId("pt-since-box");
    fail = true;
    nav.query = "long=SOL&short=ETH&n=2000";
    rerender(<Suspense fallback={null}><PairView fetchers={f} /></Suspense>);
    const note = await screen.findByTestId("pt-pair-error");
    expect(shownText(note)).toContain("The pair did not load: the server answered with an error.");
    expect(shownText(note)).toMatch(/Showing the data loaded at \d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC\./);
    expect(note.querySelector("details")?.textContent).toContain("500");
    expect(screen.getByTestId("pt-since-box")).toBeTruthy();
  });

  it("the Events tab lists this pair's events from /timeline with scope=legs and links to the timetable (UI-57)", async () => {
    nav.query = "long=SOL&short=ETH&pt_ev=events";
    const f = fetchers();
    const { container } = renderView(f);
    const events = await screen.findByTestId("pt-events");
    expect(f.timeline).toHaveBeenCalledWith({ long: "SOL", short: "ETH", scope: "legs" });
    expect(events.textContent).not.toMatch(/Placeholder|nothing is collected/);
    // The lists hold the legs' own events; market-wide ones are counted and live on the timetable (20-12-26).
    const legsN = Number(/(\d+) about the legs/.exec(screen.getByTestId("pt-events-count").textContent ?? "")![1]);
    expect(legsN).toBeGreaterThan(0);
    expect(events.querySelectorAll("[data-testid^='pt-events-item-']").length).toBe(Math.min(legsN, 2 * 20));
    expect(screen.getByTestId("pt-events-timetable-link").getAttribute("href"))
      .toBe("/pair-trading/timeline?long=SOL&short=ETH&pt_ev=events&tl_scope=legs");
    expect(screen.getByTestId("pt-events-study-link").getAttribute("href")).toContain("tl_mode=study");
    expect(screen.getByTestId("pt-events-count").textContent).toMatch(/: \d+ about the legs \(listed here\), \d+ market-wide/);
    expect(forbiddenIn(container)).toEqual([]);
  });

  it.each(["ratio", "legs"] as const)("every plot stage of the %s canvas is a comparison surface (UI-62)", async (mode) => {
    nav.query = `long=SOL&short=ETH&pt_canvas=${mode}`;
    const { container } = renderView();
    await screen.findByTestId("pt-since-box");
    const stages = [...container.querySelectorAll(".analytic-plot")];
    expect(stages.length).toBeGreaterThanOrEqual(2);                              // the mode's chart and the inset
    for (const s of stages) expect([s.getAttribute("data-testid"), s.getAttribute("data-board-surface")])
      .toEqual([s.getAttribute("data-testid"), "comparison"]);
  });

  it("a tab click writes pt_ev; Activity and Supply load only when opened", async () => {
    const f = fetchers();
    renderView(f);
    await screen.findByTestId("pt-context");
    expect(f.evidence).not.toHaveBeenCalled();
    expect(f.timeline).not.toHaveBeenCalled();
    fireEvent.click(screen.getByTestId("pt-ev-tab-supply"));
    expect(nav.replace).toHaveBeenLastCalledWith("/pair-trading/pair?long=SOL&short=ETH&pt_ev=supply", { scroll: false });
  });

  it("Retry on a failed activity load fetches once more and shows the table", async () => {
    nav.query = "long=SOL&short=ETH&pt_ev=activity";
    const activity = vi.fn()
      .mockRejectedValueOnce(fetchError("timeout", "/api/pair-trading/pair/activity"))
      .mockResolvedValue(activityResponse());
    renderView(fetchers({ activity }));
    const note = await screen.findByTestId("pt-activity-error");
    expect(activity).toHaveBeenCalledTimes(1);
    fireEvent.click(note.querySelector("button")!);
    await screen.findByTestId("pt-activity-cards");
    expect(activity).toHaveBeenCalledTimes(2);
    expect(screen.queryByTestId("pt-activity-error")).toBeNull();
  });
});

describe("ContextBlock", () => {
  it("shows the mockup numbers, the exposure arithmetic and the scaling line", () => {
    render(<ContextBlock data={contextResponse()} />);
    expect(screen.getByTestId("pt-context").querySelector("h3")!.textContent)
      .toBe("Leg context: co-movement with BTC (1h, 30d)");
    expect(screen.getByTestId("pt-context-long-corr").textContent).toBe("0.88 (0.87–0.90)");
    expect(screen.getByTestId("pt-context-long-beta").textContent).toBe("1.24");
    expect(screen.getByTestId("pt-context-long-resid").textContent).toBe("1.59% per day");
    expect(screen.getByTestId("pt-context-spread").textContent).toBe("Pair spread volatility, 30d 1.58% per day (720/720 returns)");
    expect(screen.getByTestId("pt-context-legs").textContent).toBe("Correlation SOL with ETH, 30d 0.89");
    expect(screen.getByTestId("pt-context-exposure").textContent)
      .toBe("BTC exposure at this split +0.010 = 0.50 × 1.241 (beta SOL) − 0.50 × 1.222 (beta ETH)");
    expect(screen.getByTestId("pt-context-scaling").textContent)
      .toBe("Volatility scaled by √24 (1h bars). Log returns in US dollars.");
    expect(screen.getByTestId("pt-context").textContent).toContain("Past data only; not a forecast.");
  });

  it("the exposure moves with wl; 1d x 7d reads its reason; not enough history is named", () => {
    const d = contextResponse(0.7);
    d.tf = "1d";
    d.legs.long.corr_btc_7d = { value: null, state: "not-covered", reason: "not shown: daily returns over 7 days",
                                prov: null, unavailable_since: null };
    d.legs.short.corr_btc = { value: null, state: "not-enough-history", reason: "575/720 returns (needs 576 = 80%)",
                              prov: null, unavailable_since: null };
    render(<ContextBlock data={d} />);
    expect(screen.getByTestId("pt-context-exposure").textContent).toContain("= 0.70 × 1.241 (beta SOL) − 0.30 × 1.222");
    expect(screen.getByTestId("pt-context-long-7d").textContent).toBe("not shown: daily returns over 7 days");
    expect(screen.getByTestId("pt-context-short-corr").textContent).toBe("not enough history");
    expect(screen.getByTestId("pt-context-scaling").textContent).toContain("1 (1d bars)");
  });
});

describe("ActivityTable", () => {
  it("each via CoinGecko row sits directly under its venue row; no totals row; named states", () => {
    const { container } = render(<ActivityTable data={activityResponse()} />);
    const rows = [...screen.getByTestId("pt-activity-long").querySelectorAll("tbody > tr")].slice(0, 5);
    expect(rows.map((r) => r.querySelector("th")!.textContent)).toEqual([
      "Binance spot", "Binance via CoinGecko", "Bybit spot", "Bybit via CoinGecko", "Binance USD-M perp via CoinGecko"]);
    expect(screen.getByTestId("pt-activity-long-0-volume").textContent).toBe("$259.66 M");
    expect(screen.getByTestId("pt-activity-long-2-volume").textContent).toBe("$47,952.00");
    expect(screen.getByTestId("pt-activity-long-2-buyer").textContent).toBe("missing");
    expect(screen.getByTestId("pt-activity-long-3-spread").getAttribute("title")).toContain("first ticker page");
    expect(screen.getByTestId("pt-activity-long-0-oi").textContent).toBe("not covered");
    expect(container.textContent!.toLowerCase()).not.toMatch(/total|sum|aggregate|combined/);
    expect(screen.getByTestId("pt-activity-long-other").querySelector("summary")!.textContent)
      .toBe("Other venues listed by CoinGecko (1)");
    expect(screen.getByTestId("pt-activity-short-none").textContent).toContain("no verified spot market");
    expect(container.textContent).toContain("Depth +2% / −2% (USD)");
    expect(forbiddenIn(container)).toEqual([]);
  });
});

describe("SectionNav and SelectionBar", () => {
  it("SectionNav keeps the query and marks the current view", () => {
    render(<SectionNav />);
    const links = [...screen.getByTestId("pt-section-nav").querySelectorAll("a")];
    expect(links.map((a) => a.getAttribute("href"))).toEqual(
      ["/pair-trading?long=SOL&short=ETH", "/pair-trading/pair?long=SOL&short=ETH",
       "/pair-trading/timeline?long=SOL&short=ETH"]);
    expect(links[1].getAttribute("aria-current")).toBe("page");
  });

  it("SelectionBar shows Open in Pair view on Screen only with both legs", async () => {
    nav.path = "/pair-trading";
    const { unmount } = render(<SelectionBar />);
    expect(screen.getByTestId("pt-open-pair").getAttribute("href")).toBe("/pair-trading/pair?long=SOL&short=ETH");
    unmount();
    nav.query = "long=SOL";
    const r2 = render(<SelectionBar />);
    expect(screen.queryByTestId("pt-open-pair")).toBeNull();
    r2.unmount();
    nav.query = "long=SOL&short=ETH";
    nav.path = "/pair-trading/pair";
    render(<SelectionBar />);
    await waitFor(() => expect(screen.queryByTestId("pt-open-pair")).toBeNull());
  });
});

describe("pair-view.css tokens", () => {
  const css = readFileSync(path.resolve(__dirname, "../../../../app/pair-trading/pair/pair-view.css"), "utf-8");
  const globals = readFileSync(path.resolve(__dirname, "../../../../app/globals.css"), "utf-8");

  it("every var(--…) is declared in globals.css, set by inkVars or declared here (layout, e.g. --pt-canvas); no colour literal", () => {
    const known = new Set([...definedTokens(globals), ...Object.keys(inkVars()), ...definedTokens(css)]);
    expect(usedTokens(css).filter((n) => !known.has(n))).toEqual([]);
    const body = css.replace(/\/\*[\s\S]*?\*\//g, "");
    expect(body.match(/#[0-9a-f]{3,8}\b|\brgba?\(|\bhsla?\(/gi) ?? []).toEqual([]);
  });
});
