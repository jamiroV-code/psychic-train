import { beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { Suspense } from "react";
import { CoinTable } from "@/components/pair-trading/coins/CoinTable";
import { UniverseProvider } from "@/components/pair-trading/coins/UniverseProvider";
import { CoMoveProvider } from "@/components/pair-trading/co-movement/CoMoveProvider";
import { ScreenProvider } from "@/components/pair-trading/screen/ScreenProvider";
import { ScreenView } from "@/components/pair-trading/screen/ScreenView";
import { cmResponse, cmRow, gridResponse, none } from "@/components/pair-trading/__tests__/co-movement-fixtures";
import {
  FORBIDDEN_WORDS, fetchError, forbiddenIn, identityResponse, shownText, universeResponse,
} from "@/components/pair-trading/__tests__/fixtures";
import type { CoMoveQuery } from "@/lib/api/pair-trading/co-movement";
import type { CoMoveResponse } from "@/lib/types/pair-trading/co-movement";
import type { ScreenResponse } from "@/lib/types/pair-trading/screen";

const nav = vi.hoisted(() => ({ query: "", replace: vi.fn() }));
const island = vi.hoisted(() => ({ props: [] as Record<string, unknown>[] }));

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
    mountPairTradingScreen: () => Object.assign(() => undefined, { update: () => undefined }),
    mountPairTradingCoMovement: (_t: HTMLElement, p: Record<string, unknown>) => {
      island.props.push(p);
      return Object.assign(() => undefined, { update: (n: Record<string, unknown>) => island.props.push(n) });
    },
  }),
}));

const COMOVE_WORDS = ["decoupl", "decorrelat", "alpha", "opportunit", "strong", "weak", "will move", "likely"];

function data(extra: Partial<CoMoveResponse> = {}) {
  return cmResponse([
    cmRow("SHIB", 0.8812, 0.042, { corr_btc: { value: { r: 0.8812, low: 0.8703, high: 0.9049 }, state: "ok", reason: "",
      prov: null, unavailable_since: null } }),
    cmRow("PUMP", null, null, { corr_btc: none("not-enough-history",
      "1376/2160 returns (needs 1,728 = 80%); first stored 1h bar 2026-09-24T11:00:00Z") }),
    cmRow("POL", 0.3, 0.09),
    cmRow("MNT", 1, 0, { is_btc_reference: true }),
    cmRow("QZX", 0.6, 0.05),
  ], extra);
}

/** Open a coin-drawer part (a closed disclosure when the drawer opens; Bundle B D-B-1). */
function openPart(d: HTMLElement) {
  (d as HTMLDetailsElement).open = true;
  fireEvent(d, new Event("toggle"));
}

const emptyScreen = (): Promise<ScreenResponse> => new Promise(() => undefined);

function renderPage(fetchCm: (q: CoMoveQuery) => Promise<CoMoveResponse>) {
  return render(
    <UniverseProvider fetchData={() => Promise.resolve(universeResponse())}>
      <Suspense fallback={null}>
        <ScreenProvider fetchData={emptyScreen}>
          <CoMoveProvider fetchData={fetchCm} fetchGrid={(s) => Promise.resolve(gridResponse(s))}>
            <ScreenView />
            <CoinTable />
          </CoMoveProvider>
        </ScreenProvider>
      </Suspense>
    </UniverseProvider>,
  );
}

beforeEach(() => {
  nav.query = "pt_cols=2";                       // PT-UI-2b2: the co-movement columns are group 2
  nav.replace.mockReset();
  island.props = [];
});

describe("co-movement columns, tab and drawer", () => {
  it("columns read the mockup format with no colour by value", async () => {
    renderPage(() => Promise.resolve(data()));
    const cell = await screen.findByTestId("pt-cm-corr-SHIB");
    expect(cell.textContent).toBe("0.88 (0.87–0.90)");
    expect(screen.queryByTestId("pt-cm-used-SHIB")).toBeNull();              // bar coverage is in group 3
    const series = screen.getByTestId("pt-cm-series-SHIB");
    expect(series.textContent).toBe("Binance SHIBUSDT");                  // the usual conversion is not repeated
    expect(series.querySelector("span")?.getAttribute("title")).toBe("Binance spot SHIBUSDT → Bitstamp (conversion) USDT/USD");
    const styles = ["SHIB", "POL", "QZX"].map((s) => screen.getByTestId(`pt-cm-corr-${s}`).getAttribute("style") +
      (screen.getByTestId(`pt-cm-corr-${s}`).className ?? ""));
    expect(new Set(styles).size).toBe(1);
    expect(screen.getByText("Corr. of returns with BTC, 30d (95% range)")).toBeInTheDocument();
  });

  it("the Series cell names a conversion only when it differs from the usual one; a USD market reads (USD)", async () => {
    renderPage(() => Promise.resolve(data({ rows: [
      cmRow("SHIB", 0.8, 0.04), cmRow("POL", 0.3, 0.09), cmRow("QZX", 0.6, 0.05, { fx_source_id: "kraken-spot" }),
      cmRow("MNT", 0.5, 0.05, { quote: "USD", fx_source_id: null, market: "MNTUSD" }),
    ] })));
    expect((await screen.findByTestId("pt-cm-series-SHIB")).textContent).toBe("Binance SHIBUSDT");
    expect(screen.getByTestId("pt-cm-series-QZX").textContent).toBe("Binance QZXUSDT → kraken-spot");
    expect(screen.getByTestId("pt-cm-series-MNT").textContent).toBe("Binance MNTUSD (USD)");
  });

  it("N2: a row whose BTC input is missing keeps its leg column and Series; only no-series rows merge", async () => {
    nav.query = "long=SHIB&pt_cols=2";
    const btcMissing = none("unavailable-input", "BTC series (btc-reference): not-collected-yet");
    renderPage(() => Promise.resolve(data({ with_leg: "SHIB", rows: [
      cmRow("SHIB", 0.8, 0.04),
      cmRow("POL", null, null, { state: "unavailable-input", corr_btc: btcMissing, corr_btc_7d: btcMissing,
        corr_btc_90d: btcMissing, span: { start: "x", end: "x", bars_expected: 720, bars_used: 0, first_bar: null },
        corr_with_leg: { value: { r: 0.42, low: 0.4, high: 0.44 }, state: "ok", reason: "", prov: null, unavailable_since: null } }),
      cmRow("QZX", null, null, { state: "no-market-data-source", corr_btc: none("no-market-data-source"),
        source_id: null, market: null, span: { start: "x", end: "x", bars_expected: 720, bars_used: 0, first_bar: null } }),
    ] })));
    await screen.findByTestId("pt-cm-corr-SHIB");
    expect(screen.queryByTestId("pt-cm-none-POL")).toBeNull();
    expect(screen.getByTestId("pt-cm-leg-POL").textContent).toBe("0.42 (0.40–0.44)");
    expect(screen.getByTestId("pt-cm-series-POL").textContent).toBe("Binance POLUSDT");
    expect(screen.getByTestId("pt-cm-none-QZX")).toBeInTheDocument();
    expect(screen.getByTestId("pt-cm-series-QZX").textContent).toBe("no series");
    expect(screen.getByTestId("pt-cm-leg-QZX")).toBeInTheDocument();
  });

  it("the chosen legs' buttons are filled in the leg colours (palette tokens)", async () => {
    nav.query = "long=SHIB&short=POL&pt_cols=2";
    renderPage(() => Promise.resolve(data()));
    await screen.findByTestId("pt-cm-corr-SHIB");
    expect(screen.getByTestId("pt-choose-long-SHIB").style.background).toBe("var(--series-1)");
    expect(screen.getByTestId("pt-choose-short-POL").style.background).toBe("var(--series-7)");
    expect(screen.getByTestId("pt-choose-long-SHIB").style.color).toBe("var(--an-bg)");
    expect(screen.getByTestId("pt-choose-long-POL").style.background).toBe("");
    expect(screen.getByTestId("pt-choose-long-SHIB").getAttribute("aria-pressed")).toBe("true");
  });

  it("the BTC row reads reference (1.00) and reference series", async () => {
    renderPage(() => Promise.resolve(data()));
    expect((await screen.findByTestId("pt-cm-corr-MNT")).textContent).toBe("reference (1.00)");
    expect(screen.getByTestId("pt-cm-resid-MNT").textContent).toBe("reference series");
  });

  it("group 3 holds the volatility ratio and the bar coverage; the BTC row reads reference series", async () => {
    nav.query = "pt_cols=3";
    renderPage(() => Promise.resolve(data()));
    expect((await screen.findByTestId("pt-cm-ratio-MNT")).textContent).toBe("reference series");
    expect(screen.getByTestId("pt-cm-used-SHIB").textContent).toBe("720/720");
    expect(screen.queryByTestId("pt-cm-corr-SHIB")).toBeNull();
  });

  it("a state cell reads its phrase with bars used and needed and the first stored bar", async () => {
    renderPage(() => Promise.resolve(data()));
    expect((await screen.findByTestId("pt-cm-corr-PUMP")).textContent).toBe("not enough history");
    expect(screen.getByTestId("pt-cm-footnotes").textContent).toContain(
      "PUMP 30d: not enough history, 1376/2160 returns (needs 1,728 = 80%); first stored 1h bar 2026-09-24 11:00 UTC");
  });

  it("BTC's own volatility is shown once, or its missing state (never 0)", async () => {
    const { unmount } = renderPage(() => Promise.resolve(data()));
    expect((await screen.findByTestId("pt-btc-vol")).textContent).toBe("BTC vol 7d 1.82%/day · 90d 2.41%/day");
    expect(screen.getAllByText(/BTC vol 7d/)).toHaveLength(1);
    unmount();
    renderPage(() => Promise.resolve(data({ reference: { span: none("unavailable-input", "BTC series (btc-reference): not-collected-yet"),
      btc_vol_per_day: { "7d": none("unavailable-input"), "90d": none("unavailable-input") } } })));
    expect((await screen.findByTestId("pt-btc-vol")).textContent).toBe("BTC vol 7d input unavailable · 90d input unavailable");
  });

  it("sorting keeps rows without a value last in both directions and says how many", async () => {
    renderPage(() => Promise.resolve(data()));
    await screen.findByTestId("pt-cm-corr-SHIB");
    const order = () => within(screen.getByTestId("pt-coin-table")).getAllByTestId(/^pt-coin-row-/)
      .map((r) => r.dataset.testid?.replace("pt-coin-row-", ""));
    fireEvent.click(screen.getByTestId("pt-sort-corr"));
    expect(order()).toEqual(["MNT", "SHIB", "QZX", "POL", "PUMP"]);
    fireEvent.click(screen.getByTestId("pt-sort-corr"));
    expect(order()).toEqual(["POL", "QZX", "SHIB", "MNT", "PUMP"]);
    expect(screen.getByTestId("pt-list-order").textContent).toContain("1 rows without a value last");
  });

  it("choosing a leg adds the 'Co-movement with <LEG>' column", async () => {
    nav.query = "long=SHIB&pt_cols=2";
    const fetch = vi.fn((_q: CoMoveQuery) => Promise.resolve(data({ with_leg: "SHIB" })));
    renderPage(fetch);
    await screen.findByTestId("pt-cm-corr-SHIB");
    expect(fetch).toHaveBeenLastCalledWith({ cm: "1h-30d", narr: [], with: "SHIB" }, expect.any(AbortSignal));
    expect(screen.getByText("Co-movement with SHIB")).toBeInTheDocument();
  });

  it("the tab switch and the cm control write the URL; the scatter colours only the legs", async () => {
    nav.query = "chart=co-movement&short=POL";
    renderPage(() => Promise.resolve(data()));
    expect((await screen.findByTestId("pt-cm-caption")).textContent).toBe(
      "Scaled by √24 for 1h bars. Past data only; not a forecast.");
    fireEvent.change(screen.getByTestId("pt-cm-select"), { target: { value: "4h-90d" } });
    expect(nav.replace.mock.calls.at(-1)?.[0]).toBe("/pair-trading?short=POL&chart=co-movement&cm=4h-90d");
    const opts = [...screen.getByTestId("pt-cm-select").querySelectorAll("option")];
    expect(opts.find((o) => o.value === "1h-30d")?.textContent).toBe("1h · 30d (720 returns)");
    expect(opts.find((o) => o.value === "1d-7d")?.disabled).toBe(true);
    fireEvent.click(screen.getByTestId("pt-chart-tab-returns"));
    expect(nav.replace.mock.calls.at(-1)?.[0]).toBe("/pair-trading?short=POL");
    await act(async () => {});
    const dots = (island.props.at(-1) as { dots: { symbol: string; kind: string }[] }).dots;
    expect(dots.filter((d) => d.kind !== "other").map((d) => [d.symbol, d.kind])).toEqual([["POL", "short"]]);
    expect(dots.map((d) => d.symbol)).not.toContain("PUMP");
    expect(screen.getByTestId("pt-cm-not-drawn-PUMP").textContent).toContain("not enough history");
    expect(screen.getByTestId("pt-cm-not-drawn-MNT").textContent).toContain("reference series");
  });

  it("brushing filters the list and Clear restores it", async () => {
    nav.query = "chart=co-movement";
    renderPage(() => Promise.resolve(data()));
    await screen.findByTestId("pt-cm-caption");
    await act(async () => {});
    const onBrush = (island.props.at(-1) as { onBrush: (b: unknown) => void }).onBrush;
    act(() => onBrush({ x0: 0.5, x1: 0.95, y0: 0.01, y1: 0.06 }));
    const rows = () => within(screen.getByTestId("pt-coin-table")).getAllByTestId(/^pt-coin-row-/).length;
    expect(rows()).toBe(2);
    fireEvent.click(screen.getByTestId("pt-brush-clear"));
    expect(rows()).toBe(5);
  });

  it("the drawer shows the 3 x 3 grid, the sparkline with its break and the change vs 90d", async () => {
    nav.query = "pt_cols=2&pt_coin=SHIB";                                 // Bundle B D-B-1: the coin drawer
    renderPage(() => Promise.resolve(data()));
    openPart(await screen.findByTestId("pt-coin-drawer-comove"));
    expect((await screen.findByTestId("pt-cm-cell-1h-30d")).textContent).toBe("0.80 (0.75–0.85)");
    expect(screen.getByTestId("pt-cm-used-1h-30d").textContent).toBe("700/720");
    expect(screen.getByTestId("pt-cm-cell-1d-7d").textContent).toBe("not covered, not shown: daily returns over 7 days");
    expect(screen.getByTestId("pt-cm-spark-range").textContent).toBe("1.00−0.2");
    expect(screen.getByTestId("pt-cm-sparkline").querySelectorAll("path")).toHaveLength(2);
    expect(screen.getByTestId("pt-cm-change").textContent).toContain("-0.04");
    expect(screen.getByTestId("pt-cm-vols").textContent).toContain("BTC vol 7d 1.82%/day · 90d 2.41%/day");
  });

  it("a refused co-movement request shows the server's own words with the UTC time next to the list span", async () => {
    renderPage(() => Promise.reject(fetchError("http", "/api/pair-trading/screen/co-movement", 422,
      "Not shown: daily returns over 7 days.")));
    expect((await screen.findByTestId("pt-cm-list-error")).textContent).toMatch(
      /^Not shown: daily returns over 7 days\. \(\d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC\)$/);
  });

  it("a failed co-movement request is one plain note above the table", async () => {
    renderPage(() => Promise.reject(fetchError("timeout", "/api/pair-trading/screen/co-movement")));
    const note = await screen.findByTestId("pt-cm-list-error");
    expect(shownText(note)).toContain("Co-movement did not load: the server did not answer within 10 s.");
    expect(shownText(note)).not.toContain("/api/");
    expect(screen.getAllByTestId("pt-cm-list-error")).toHaveLength(1);                         // UI-56: one note
    expect(screen.getByTestId("pt-cm-pending-SHIB").textContent).toBe("not loaded");           // the stand-in cell
    const cells = [...screen.getByTestId("pt-coin-table").querySelectorAll("td")].map((td) => td.textContent ?? "");
    expect(cells.filter((t) => /did not load|failed at/.test(t))).toEqual([]);
  });

  it("rendered copy has no forbidden or co-movement word", async () => {
    nav.query = "chart=co-movement&pt_coin=SHIB";
    renderPage(() => Promise.resolve(data()));
    await screen.findByTestId("pt-cm-caption");
    openPart(await screen.findByTestId("pt-coin-drawer-comove"));
    await screen.findByTestId("pt-cm-grid");
    const container = document.body;                                       // the drawer sits in a portal
    expect(forbiddenIn(container)).toEqual([]);
    const text = (container.textContent ?? "").toLowerCase().replace("past data only; not a forecast.", "");
    expect(COMOVE_WORDS.filter((w) => text.includes(w))).toEqual([]);
    expect(FORBIDDEN_WORDS.length).toBeGreaterThan(0);
  });
});
