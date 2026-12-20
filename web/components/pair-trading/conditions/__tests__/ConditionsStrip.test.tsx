import { beforeEach, describe, expect, it, vi } from "vitest";
import { ASK_AGAIN_MS } from "@/lib/pair-trading/use-ask-again";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { Suspense } from "react";
import { AggregatePriceCell } from "@/components/pair-trading/conditions/AggregatePriceCell";
import { ConditionsMarketBlock, ConditionsStrip, Num, usd } from "@/components/pair-trading/conditions/ConditionsStrip";
import { fetchError, forbiddenIn, shownText } from "@/components/pair-trading/__tests__/fixtures";
import type { Provenance, Sourced, ValueState } from "@/lib/types/pair-trading/common";
import type {
  AggregatePricesResponse,
  ConditionsMarketResponse,
  ConditionsResponse,
  ConditionsWindow,
} from "@/lib/types/pair-trading/conditions";

const nav = vi.hoisted(() => ({ query: "" }));
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(nav.query),
  usePathname: () => "/pair-trading",
  useRouter: () => ({ replace: vi.fn() }),
}));

// Step 0.4 list (Phase 08): no state name, no good or bad wording, no timeframe suggestion in the rendered copy.
const STATE_WORDS = ["regime", "risk-on", "risk-off", "trending", "choppy", "favourable", "good", "bad", "strong",
  "weak", "fast", "slow", "recommended", "best timeframe"];

const PROV: Provenance = {
  source_id: "binance-spot", source_label: "Binance spot", venue: null, observed_at: "2026-12-10T12:00:00Z",
  fetched_at: null, unit: "percent", quote: null, fx_source_id: "kraken-spot", fx_observed_at: null,
};
const ok = (value: number, prov: Provenance = PROV): Sourced<number> =>
  ({ value, state: "ok", reason: "", prov, unavailable_since: null });
const gone = (state: ValueState, reason = ""): Sourced<number> =>
  ({ value: null, state, reason, prov: null, unavailable_since: null });
const win = (interval: ConditionsWindow["interval"], bars: number): ConditionsWindow =>
  ({ interval, bars, start: "2026-12-09T06:00:00Z", end: "2026-12-10T12:00:00Z" });
const counts = { used: 7, left_out: 3, left_out_states: { "identity-unverified": 1, "unavailable-input": 2 }, total: 10 };

function conditions(tf: ConditionsResponse["tf"] = "1h", over: Partial<ConditionsResponse> = {}): ConditionsResponse {
  return {
    tf,
    btc_vs_average: [
      { interval: "1h", length: 200, bars_used: 200, close: ok(108, { ...PROV, unit: "USD" }),
        average: ok(104, { ...PROV, unit: "USD" }), distance_pct: ok(3.846), bar_time: "2026-12-10T12:00:00Z",
        window: win("1h", 200) },
      { interval: "4h", length: 200, bars_used: 57, close: gone("not-enough-history", "57 of 200 bars stored"),
        average: gone("not-enough-history"), distance_pct: gone("not-enough-history", "57 of 200 bars stored"),
        bar_time: null, window: win("4h", 200) },
      { interval: "1d", length: 200, bars_used: 0, close: gone("not-collected-yet"), average: gone("not-collected-yet"),
        distance_pct: gone("not-collected-yet"), bar_time: null, window: win("1d", 200) },
    ],
    share_above_average: { share: ok(66.667), above: 2, computable: 3, left_out: 1, length: 200, coins: counts,
                           window: win(tf, 200) },
    return_dispersion: { value: ok(8.16497), coins: counts, window: win(tf, 30), pair_count: null },
    co_movement: { value: ok(-0.3333), coins: counts, window: win(tf, 30), pair_count: 21 },
    relative_volume: { btc: ok(3), universe_median: ok(1), coins: counts, window: win(tf, 21), without_trade_count: null },
    relative_trade_count: { btc: ok(2), universe_median: ok(1.5), coins: counts, window: win(tf, 21),
                            without_trade_count: 9 },
    volatility: { btc: ok(1.155), universe_median: gone("unavailable-input"), coins: counts, window: win(tf, 30),
                  without_trade_count: null },
    parameters: { length: 200, window: 30, lookback: 20, min_bars: 30, btc_intervals: ["1h", "4h", "1d"] },
    universe_as_of: "2026-12-10", generated_at: "2026-12-10T12:30:00Z", sources: [], chart_health: null,
    ...over,
  };
}

const CG: Provenance = { ...PROV, source_id: "coingecko-global", source_label: "CoinGecko global",
                         observed_at: "2026-12-09T11:50:00Z", fx_source_id: null, unit: "USD" };

function market(): ConditionsMarketResponse {
  return {
    global_figures: { total_market_cap_usd: ok(3.1e12, CG), total_volume_usd: ok(1.2e11, CG),
                      market_cap_change_24h_pct: ok(-1.25, CG), active_cryptocurrencies: ok(17000, CG),
                      markets: gone("stale"), market_cap_shares: [{ coin_id: "btc", share_pct: ok(56.1, CG) }] },
    categories: [{ category_id: "layer-1", name: "Weak Strong Good Bad Layer", market_cap_usd: ok(2.5e12, CG),
                   market_cap_change_24h_pct: ok(0.8, CG), volume_24h_usd: gone("source-unavailable") }],
    categories_state: ok(1, CG), generated_at: "2026-12-09T12:00:00Z", sources: [], chart_health: null,
  };
}

function renderStrip(fetchData: (tf: string | null) => Promise<ConditionsResponse>, withMarket = false) {
  return render(
    <Suspense fallback={null}>
      <ConditionsStrip fetchData={fetchData} withMarket={withMarket} fetchMarket={() => Promise.resolve(market())} />
    </Suspense>,
  );
}

beforeEach(() => {
  nav.query = "";
});

describe("ConditionsStrip", () => {
  it("draws the served cross-section of return, volume and volatility as dot strips; none on an older answer", async () => {
    const dist = { min: -1, q25: 0, median: 1, q75: 2, max: 3, n: 3 };
    const cross = { window: win("1h", 30), coin_ids: ["a", "b", "c", "d"], return_pct: [-1, 1, null, 3],
      relative_volume: [0.5, 1, 2, null], volatility: [null, null, null, null],
      distribution: { return_pct: dist, relative_volume: { ...dist, min: 0.5, max: 2 },
        volatility: { min: null, q25: null, median: null, q75: null, max: null, n: 0 } } };
    const { unmount } = renderStrip(() => Promise.resolve(conditions("1h", { cross_section: cross })));
    const strips = await screen.findByTestId("pt-cond-strips");
    expect(within(strips).getAllByRole("img")).toHaveLength(2);
    expect(screen.getByTestId("pt-cond-strip-return_pct").querySelectorAll("circle")).toHaveLength(3);
    expect(screen.getByTestId("pt-cond-strip-return_pct-n").textContent).toBe("of 3 coins · 1 without a value");
    expect(screen.getByTestId("pt-cond-strip-volatility").textContent).toBe("no coin with this number · 4 without a value");
    expect(strips.innerHTML).not.toMatch(/threshold|band/);
    unmount();
    renderStrip(() => Promise.resolve(conditions()));
    await screen.findByTestId("pt-cond-share-value");
    expect(screen.queryByTestId("pt-cond-strips")).toBeNull();
  });

  it("renders each number with its name, value and date", async () => {
    renderStrip((tf) => Promise.resolve(conditions((tf ?? "1h") as ConditionsResponse["tf"])));
    expect(await screen.findByTestId("pt-cond-btc-1h-value")).toHaveTextContent("+3.85%");
    expect(screen.getByTestId("pt-cond-btc-1h")).toHaveTextContent("BTC vs 200-bar average, 1h");
    expect(screen.getByTestId("pt-cond-btc-1h-date")).toHaveTextContent("2026-12-10 12:00 UTC");
    expect(screen.getByTestId("pt-cond-share-value")).toHaveTextContent("66.7%");
    expect(screen.getByTestId("pt-cond-dispersion-value")).toHaveTextContent("8.16 pp");
    expect(screen.getByTestId("pt-cond-co-movement-value")).toHaveTextContent("-0.33");
    expect(screen.getByTestId("pt-cond-volume-btc")).toHaveTextContent("3.00×");
    expect(screen.getByTestId("pt-cond-trades-median")).toHaveTextContent("1.50×");
    expect(screen.getByTestId("pt-cond-volatility-btc")).toHaveTextContent("1.155%");
    for (const id of ["share", "dispersion", "co-movement", "volume", "trades", "volatility"]) {
      expect(screen.getByTestId(`pt-cond-${id}-date`)).toHaveTextContent("2026-12-10 12:00 UTC");
    }
    expect(within(screen.getByTestId("pt-cond-btc-1h-details")).getByText(/source: Binance spot; to USD via kraken-spot/))
      .toBeInTheDocument();
  });

  it("renders each missing state through its phrase", async () => {
    renderStrip(() => Promise.resolve(conditions()));
    expect(await screen.findByTestId("pt-cond-btc-4h-value")).toHaveTextContent("not enough history");
    expect(screen.getByTestId("pt-cond-btc-4h-value")).toHaveAttribute("data-state", "not-enough-history");
    expect(screen.getByTestId("pt-cond-btc-1d-value")).toHaveTextContent("not collected yet");
    expect(screen.getByTestId("pt-cond-btc-4h-date")).toHaveTextContent("no date");
    expect(screen.getByTestId("pt-cond-volatility-median")).toHaveTextContent("input unavailable");
  });

  it("shows the left-out and without-trade-count counts", async () => {
    renderStrip(() => Promise.resolve(conditions()));
    expect(await screen.findByTestId("pt-cond-dispersion-counts"))
      .toHaveTextContent("7 of 10 coins used, 3 left out (1 identity unverified, 2 input unavailable)");
    expect(screen.getByTestId("pt-cond-share-counts")).toHaveTextContent("2 above of 3 computable, 1 left out");
    expect(screen.getByTestId("pt-cond-co-movement-counts")).toHaveTextContent("21 pairs");
    expect(screen.getByTestId("pt-cond-trades-counts")).toHaveTextContent("without trade count at the source: 9");
  });

  it("styles a value cell the same for a positive, a negative and a large value", async () => {
    const data = conditions();
    data.btc_vs_average[1] = { ...data.btc_vs_average[0], interval: "4h", distance_pct: ok(-12.5) };
    data.btc_vs_average[2] = { ...data.btc_vs_average[0], interval: "1d", distance_pct: ok(987654.3) };
    renderStrip(() => Promise.resolve(data));
    const cells = await Promise.all(["1h", "4h", "1d"].map((i) => screen.findByTestId(`pt-cond-btc-${i}-value`)));
    const look = cells.map((c) => [c.className, c.getAttribute("style")]);
    expect(look[1]).toEqual(look[0]);
    expect(look[2]).toEqual(look[0]);
  });

  it("reads tf from the page selection and requests it, offering no control of its own", async () => {
    nav.query = "tf=4h";
    const fetchData = vi.fn((tf: string | null) => Promise.resolve(conditions(tf as ConditionsResponse["tf"])));
    renderStrip(fetchData);
    expect(await screen.findByTestId("pt-conditions-tf")).toHaveTextContent("Market measures, 4h bars");
    expect(fetchData).toHaveBeenCalledWith("4h", expect.any(AbortSignal));
    const strip = screen.getByTestId("pt-conditions");
    expect(within(strip).queryAllByRole("button")).toHaveLength(0);
    expect(within(strip).queryAllByRole("combobox")).toHaveLength(0);
  });

  it("keeps the last data with a dated note when the API fails", async () => {
    const { rerender } = renderStrip(() => Promise.resolve(conditions()));
    await screen.findByTestId("pt-cond-btc-1h-value");
    nav.query = "tf=4h";
    rerender(
      <Suspense fallback={null}>
        <ConditionsStrip fetchData={() => Promise.reject(fetchError("http", "/api/pair-trading/conditions", 500))} />
      </Suspense>,
    );
    const note = await screen.findByTestId("pt-conditions-error");
    expect(shownText(note)).toMatch(
      /Market measures did not load: the server answered with an error\. \(\d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC\)/);
    expect(shownText(note)).toContain("Showing the data loaded at");
    expect(screen.getByTestId("pt-cond-btc-1h-value")).toHaveTextContent("+3.85%");
  });

  it("an API error without earlier data shows only the dated note", async () => {
    renderStrip(() => Promise.reject(fetchError("http", "/api/pair-trading/conditions", 500)));
    expect(await screen.findByTestId("pt-conditions-error")).not.toHaveTextContent("Showing the data");
    expect(screen.queryByTestId("pt-conditions-numbers")).toBeNull();
  });

  it("asks again by itself after a stand-in answer and then shows the current one", async () => {
    vi.useFakeTimers();
    try {
      const fetchData = vi.fn()
        .mockResolvedValueOnce({ ...conditions("1h"), refreshing: true })
        .mockResolvedValue(conditions("1h"));
      renderStrip(fetchData);
      await act(() => vi.advanceTimersByTimeAsync(0));
      await act(() => vi.advanceTimersByTimeAsync(ASK_AGAIN_MS - 100));
      expect(fetchData).toHaveBeenCalledTimes(1);
      await act(() => vi.advanceTimersByTimeAsync(200));
      expect(fetchData).toHaveBeenCalledTimes(2);
      await act(() => vi.advanceTimersByTimeAsync(ASK_AGAIN_MS * 20));
      expect(fetchData).toHaveBeenCalledTimes(2);
    } finally {
      vi.useRealTimers();
    }
  });

  it("Retry on a failed load fetches once more and shows the numbers", async () => {
    const fetchData = vi.fn()
      .mockRejectedValueOnce(fetchError("timeout", "/api/pair-trading/conditions"))
      .mockResolvedValue(conditions());
    renderStrip(fetchData);
    const note = await screen.findByTestId("pt-conditions-error");
    expect(fetchData).toHaveBeenCalledTimes(1);
    fireEvent.click(within(note).getByRole("button", { name: "Retry" }));
    await screen.findByTestId("pt-cond-btc-1h-value");
    expect(fetchData).toHaveBeenCalledTimes(2);
    expect(screen.queryByTestId("pt-conditions-error")).toBeNull();
  });

  it("rendered copy holds no gate word and no Step 0.4 word", async () => {
    const { container } = renderStrip(() => Promise.resolve(conditions()), true);
    await screen.findByTestId("pt-cond-btc-1h-value");
    await screen.findByTestId("pt-cg-global");
    expect(forbiddenIn(container)).toEqual([]);
    const copy = container.cloneNode(true) as HTMLElement;
    copy.querySelectorAll("[data-source-text]").forEach((el) => el.remove());
    const text = (copy.textContent ?? "").toLowerCase();
    expect(STATE_WORDS.filter((w) => text.includes(w))).toEqual([]);
  });

  it("mounts ChartStatus once data is loaded", async () => {
    renderStrip(() => Promise.resolve(conditions()));
    expect(await screen.findByTestId("pt-conditions-chart-status")).toBeInTheDocument();
  });
});

describe("ConditionsMarketBlock", () => {
  it("shows dated CoinGecko figures, category names as source text, and missing states", async () => {
    render(<ConditionsMarketBlock fetchData={() => Promise.resolve(market())} />);
    expect(await screen.findByTestId("pt-cg-total-mcap")).toHaveTextContent("$3.1T");
    expect(screen.getByTestId("pt-cg-global")).toHaveTextContent("2026-12-09 11:50 UTC via CoinGecko");
    expect(screen.getByTestId("pt-cg-global")).toHaveTextContent("stale");
    expect(screen.getByTestId("pt-cg-mcap-change")).toHaveTextContent("-1.25%");
    const row = screen.getByTestId("pt-cg-category-layer-1");
    expect(within(row).getByText("Weak Strong Good Bad Layer")).toHaveAttribute("data-source-text");
    expect(row).toHaveTextContent("source unavailable");
    expect(screen.getByTestId("pt-cg-market-chart-status")).toBeInTheDocument();
  });

  it("a failed request shows a dated note", async () => {
    render(<ConditionsMarketBlock fetchData={() => Promise.reject(fetchError("network"))} />);
    expect(shownText(await screen.findByTestId("pt-cg-market-error"))).toMatch(
      /CoinGecko figures did not load: the server could not be reached\. \(.* UTC\)/);
  });
});

function aggregate(state: ValueState = "ok"): AggregatePricesResponse {
  const prov = { ...CG, source_id: "coingecko-market-chart", source_label: "CoinGecko aggregate" };
  return {
    series_kind: "coingecko-aggregate-daily", generated_at: "2026-12-09T12:00:00Z", sources: [], chart_health: null,
    coins: [{ coin_id: "monero", symbol: "XMR", history_days: 365, history_first: "2025-12-10",
              history_last: "2026-12-09",
              price_usd: state === "ok" || state === "stale"
                ? { value: 412.5, state, reason: state === "stale" ? "CoinGecko value older than 24 h" : "", prov,
                    unavailable_since: null }
                : gone(state, "stored CoinGecko file unreadable") }],
  };
}

describe("AggregatePriceCell", () => {
  it("labels the aggregate price with its date for a no-market coin only", async () => {
    const f = () => Promise.resolve(aggregate());
    render(<AggregatePriceCell symbol="XMR" fetchData={f} />);
    const { container: btc } = render(<AggregatePriceCell symbol="BTC" fetchData={f} />);
    const cell = await screen.findByTestId("pt-cg-aggregate-XMR");
    expect(cell).toHaveTextContent("CoinGecko aggregate: $412.500, 2026-12-09 11:50 UTC");
    expect(cell).toHaveTextContent("365 dated days via CoinGecko");
    expect(btc).toBeEmptyDOMElement();                // a coin with a market gets no aggregate line at all
  });

  it("shows the stale state past 24 h and an unreadable file as its phrase", async () => {
    const stale = () => Promise.resolve(aggregate("stale"));
    render(<AggregatePriceCell symbol="XMR" fetchData={stale} />);
    expect(await screen.findByTestId("pt-cg-aggregate-XMR")).toHaveTextContent("(stale)");
    const gone_ = () => Promise.resolve(aggregate("source-unavailable"));
    render(<AggregatePriceCell symbol="XMR" fetchData={gone_} />);
    await waitFor(() => expect(screen.getAllByTestId("pt-cg-aggregate-XMR").at(-1)).toHaveTextContent("source unavailable"));
  });
});

describe("a value of a failed source (REF 4, AC-20)", () => {
  const SINCE = "2026-12-10T09:00:00Z";

  it("a strip number shows its last good value with the dated source-unavailable note", () => {
    const v: Sourced<number> = { value: 3.1e12, state: "source-unavailable", reason: "source failed", prov: PROV,
      unavailable_since: SINCE };
    render(<Num v={v} fmt={usd} testId="pt-num" />);
    const cell = screen.getByTestId("pt-num");
    expect(cell).toHaveTextContent("$3.1T");
    expect(cell).toHaveTextContent("source unavailable since 2026-12-10 09:00 UTC");
    expect(forbiddenIn(cell)).toEqual([]);
  });

  it("the aggregate price shows its last good value with the dated source-unavailable note", async () => {
    const body = aggregate();
    body.coins[0].price_usd = { ...body.coins[0].price_usd, state: "source-unavailable", reason: "source failed",
      unavailable_since: SINCE };
    render(<AggregatePriceCell symbol="XMR" fetchData={() => Promise.resolve(body)} />);
    await waitFor(() => expect(screen.getAllByTestId("pt-cg-aggregate-XMR").at(-1))
      .toHaveTextContent("$412.500 (source unavailable since 2026-12-10 09:00 UTC)"));
    expect(forbiddenIn(screen.getAllByTestId("pt-cg-aggregate-XMR").at(-1)!)).toEqual([]);
  });
});
