import { SOURCE_FACTS, BOARD_FACTS } from "@/lib/__tests__/comparison-facts";
import { describe, expect, it, vi } from "vitest";
import { act, screen, fireEvent, waitFor } from "@testing-library/react";
import { render } from "./comparison-fixture";
import { VariantProvider } from "@/components/screener/VariantProvider";
import { EQUITIES_VARIANT } from "@/lib/screener-variant";
import { ScreenerBoard } from "@/components/screener/ScreenerBoard";
import type { Layout } from "@/lib/types/layout";
import type { GainChip, ScreenerBoardResponse, SpaghettiResponse, Timeframe } from "@/lib/types/screener";

// T32 / S1 freshness fields (ChartSeries); nulls = no freshness information.
const NO_FRESHNESS = { ...SOURCE_FACTS, last_bar_ts: null, fetched_at: null, is_partial: null, server_time: null, stale: false, rsi: [] };

// T34 / S2: a current-candle chip; `pct: null` needs a reason.
function chip(pct: number | null, reason: GainChip["reason"] = null): GainChip {
  return { pct, open_ts: pct === null ? null : "2026-10-03T00:00:00Z", is_partial: true, stale: false, reason };
}

function makeCoin(symbol: string, overrides: Partial<ScreenerBoardResponse["coins"][number]> = {}) {
  return {
    symbol,
    chart: {
      price: [{ timestamp: "2024-01-01T00:00:00Z", close: 100 }],
      sma: [{ timestamp: "2024-01-01T00:00:00Z", close: 95 }],
      available: true,
      reason: null,
      ...NO_FRESHNESS,
    },
    percent_change_by_timeframe: {
      "15m": 1.2,
      "1h": 2.3,
      "4h": 3.4,
      "1d": 4.5,
      "1w": 5.6,
    },
    gain_by_timeframe: {
      "15m": chip(1.2),
      "1h": chip(2.3),
      "4h": chip(3.4),
      "1d": chip(4.5),
      "1w": chip(5.6),
    },
    rsi: { value: 61.3, length: 14, as_of: null, reason: null },
    ...overrides,
  };
}

function makeBoard(timeframe: Timeframe, coins: ReturnType<typeof makeCoin>[]): ScreenerBoardResponse {
  return {
    timeframe,
    coins,
    ...BOARD_FACTS,
    server_time: null,
    clock_skew_seconds: null,
    clock_skew_warning: false,
  };
}

// T37 / S6: the board mounts SpaghettiChart; every render passes this stub so
// no real fetch runs.
const fetchSpaghetti = vi.fn(
  async (tf: Timeframe): Promise<SpaghettiResponse> => ({
    timeframe: tf,
    window_cap_bars: tf === "1w" ? 28 : 200,
    server_time: null,
    series: [],
    references: [],
    ...BOARD_FACTS,
  }),
);

// T41 / S5b: the board also loads the layout; one group, no coins (the
// board appends unplaced coins), so no real fetch runs.
const fetchLayoutStub = async (): Promise<Layout> => ({
  version: 1,
  section: "crypto",
  revision: 0,
  saved_at: null,
  source: "default",
  groups: [{ id: "main", name: "Main", coins: [] }],
  hidden_lines: [],
});

describe("ScreenerBoard", () => {
  it("renders N panels for N mock coins, each panel's values matching its own fixture (AC-5)", async () => {
    const coins = [
      makeCoin("BTC"),
      makeCoin("ETH", {
        gain_by_timeframe: { "15m": chip(-1), "1h": chip(-2), "4h": chip(-3), "1d": chip(-4), "1w": chip(-5) },
      }),
    ];
    const fetchBoard = vi.fn(async (tf: Timeframe = "4h") => makeBoard(tf, coins));

    render(<ScreenerBoard fetchLayout={fetchLayoutStub} fetchBoard={fetchBoard} fetchSpaghetti={fetchSpaghetti} />);

    await waitFor(() => expect(screen.getByTestId("coin-panel-BTC")).toBeInTheDocument());
    expect(screen.getByTestId("coin-panel-ETH")).toBeInTheDocument();

    const btcChip = screen.getByTestId("coin-panel-BTC").querySelector('[data-testid="gain-chip-1d"]');
    const ethChip = screen.getByTestId("coin-panel-ETH").querySelector('[data-testid="gain-chip-1d"]');
    expect(btcChip?.textContent).toContain("+4.5%");
    expect(ethChip?.textContent).toContain("-4.0%");
  });

  it("switches every panel together when the global interval changes", async () => {
    const coins = [makeCoin("BTC"), makeCoin("ETH")];
    const fetchBoard = vi.fn(async (tf: Timeframe = "4h") => makeBoard(tf, coins));

    render(<ScreenerBoard fetchLayout={fetchLayoutStub} fetchBoard={fetchBoard} fetchSpaghetti={fetchSpaghetti} />);
    await waitFor(() => expect(screen.getByTestId("coin-panel-BTC")).toBeInTheDocument());

    fireEvent.click(screen.getByTestId("timeframe-button-1h"));

    await waitFor(() => expect(fetchBoard).toHaveBeenCalledWith("1h"));
    expect(screen.getByTestId("timeframe-button-1h").getAttribute("aria-pressed")).toBe("true");
    expect(screen.getAllByTestId("gain-readout-row")).toHaveLength(2);
  });

  it("renders 'N/A' (not '0%') for an unavailable gain-readout slot (AC-20)", async () => {
    const coins = [
      makeCoin("THIN", {
        percent_change_by_timeframe: { "15m": null, "1h": 1, "4h": 2, "1d": 3, "1w": 4 },
        gain_by_timeframe: {
          "15m": chip(null, "insufficient-history"),
          "1h": chip(1),
          "4h": chip(2),
          "1d": chip(3),
          "1w": chip(4),
        },
      }),
    ];
    const fetchBoard = vi.fn(async (tf: Timeframe = "4h") => makeBoard(tf, coins));

    render(<ScreenerBoard fetchLayout={fetchLayoutStub} fetchBoard={fetchBoard} fetchSpaghetti={fetchSpaghetti} />);
    await waitFor(() => expect(screen.getByTestId("gain-chip-15m")).toBeInTheDocument());

    expect(screen.getByTestId("gain-chip-15m").textContent).toContain("N/A");
    expect(screen.getByTestId("gain-chip-15m").textContent).not.toContain("0%");
    expect(screen.getByTestId("gain-chip-1d").textContent).toContain("+3.0%");
    expect(screen.getByTestId("gain-chip-15m").getAttribute("data-reason")).toBe("insufficient-history");
  });

  it("reads each gain chip from gain_by_timeframe (the current candle), not the legacy map (T34 / S2)", async () => {
    const coins = [
      makeCoin("BTC", {
        // The legacy field disagrees on purpose: the chip must follow the chip.
        percent_change_by_timeframe: { "15m": 9, "1h": 9, "4h": 9, "1d": 9, "1w": 9 },
        gain_by_timeframe: {
          "15m": chip(0),
          "1h": chip(-0.25),
          "4h": chip(null, "source-unavailable"),
          "1d": chip(-1.234),
          "1w": chip(6),
        },
      }),
    ];
    const fetchBoard = vi.fn(async (tf: Timeframe = "4h") => makeBoard(tf, coins));

    render(<ScreenerBoard fetchLayout={fetchLayoutStub} fetchBoard={fetchBoard} fetchSpaghetti={fetchSpaghetti} />);
    await waitFor(() => expect(screen.getByTestId("gain-chip-1d")).toBeInTheDocument());

    expect(screen.getByTestId("gain-chip-1d").textContent).toContain("-1.2%");
    expect(screen.getByTestId("gain-chip-1w").textContent).toContain("+6.0%");
    expect(screen.getByTestId("gain-chip-15m").textContent).toContain("0.0%"); // a real flat candle
    expect(screen.getByTestId("gain-chip-1h").textContent).toContain("-0.3%");
    expect(screen.getByTestId("gain-chip-4h").textContent).toContain("N/A");
    expect(screen.getByTestId("gain-chip-4h").getAttribute("title")).toBe("Data source unavailable");
  });


  it("titles the 1d chip with its candle open in Brussels time and keeps the N/A chip reason", async () => {
    const coins = [
      makeCoin("BTC", {
        gain_by_timeframe: {
          "15m": chip(0),
          "1h": chip(-0.25),
          "4h": chip(null, "source-unavailable"),
          "1d": chip(-1.234),
          "1w": chip(6),
        },
      }),
    ];
    const fetchBoard = vi.fn(async (tf: Timeframe = "4h") => makeBoard(tf, coins));

    render(<ScreenerBoard fetchLayout={fetchLayoutStub} fetchBoard={fetchBoard} fetchSpaghetti={fetchSpaghetti} />);
    await waitFor(() => expect(screen.getByTestId("gain-chip-1d")).toBeInTheDocument());

    // 2026-10-03T00:00:00Z is 02:00 in Brussels summer time.
    expect(screen.getByTestId("gain-chip-1d").getAttribute("title")).toBe("1d candle from 2026-10-03 02:00 CEST (forming)");
    expect(screen.getByTestId("gain-chip-4h").getAttribute("title")).toBe("Data source unavailable");
  });

  it("draws a short price history without substituting unavailable indicators", async () => {
    const short = makeCoin("THIN", {
      chart: { ...makeCoin("THIN").chart, sma: [], rsi: [], rsi_reason: "insufficient-history" },
      rsi: { value: null, length: 14, as_of: null, reason: "insufficient-history" },
    });
    render(<ScreenerBoard fetchLayout={fetchLayoutStub} fetchBoard={async (tf = "4h") => makeBoard(tf, [short])} fetchSpaghetti={fetchSpaghetti} />);
    const panel = await screen.findByTestId("coin-panel-THIN");
    expect(panel.querySelector('[data-testid="mini-chart"]')).toBeInTheDocument();
    expect(screen.queryByTestId("chart-unavailable")).toBeNull();
    expect(screen.getByTestId("rsi-value-THIN")).toHaveTextContent("N/A");
    expect(screen.getByTestId("rsi-value-THIN")).toHaveAttribute("title", expect.stringMatching(/history/i));
  });

  it("distinguishes a bad-symbol chart-unavailable reason from the generic history message", async () => {
    const coins = [
      makeCoin("BADSYM", { chart: { price: [], sma: [], available: false, reason: "bad-symbol" as const, ...NO_FRESHNESS } }),
    ];
    const fetchBoard = vi.fn(async (tf: Timeframe = "4h") => makeBoard(tf, coins));

    render(<ScreenerBoard fetchLayout={fetchLayoutStub} fetchBoard={fetchBoard} fetchSpaghetti={fetchSpaghetti} />);
    await waitFor(() => expect(screen.getByTestId("chart-unavailable")).toBeInTheDocument());

    const el = screen.getByTestId("chart-unavailable");
    expect(el.textContent).toContain("Symbol configuration issue");
    expect(el.getAttribute("data-reason")).toBe("bad-symbol");
  });

  it("opens the drill-down view on demand from a coin panel, not as its own grid tile (AC-7)", async () => {
    const coins = [makeCoin("BTC")];
    const fetchBoard = vi.fn(async (tf: Timeframe = "4h") => makeBoard(tf, coins));
    const fetchChart = vi.fn(async () => ({
      symbol: "BTC",
      timeframe: "4h" as Timeframe,
      cash_sessions: {},
      chart: { price: [], sma: [], available: false, reason: null, ...NO_FRESHNESS },
    }));

    render(<ScreenerBoard fetchLayout={fetchLayoutStub} fetchBoard={fetchBoard} fetchSpaghetti={fetchSpaghetti} fetchChart={fetchChart} />);
    await waitFor(() => expect(screen.getByTestId("open-drilldown-BTC")).toBeInTheDocument());

    expect(screen.queryByTestId("drilldown-view")).not.toBeInTheDocument();
    fireEvent.click(screen.getByTestId("open-drilldown-BTC"));
    await waitFor(() => expect(screen.getByTestId("drilldown-view")).toBeInTheDocument());
  });

  it("hosts the spaghetti chart, which follows the board timeframe (T37 / S6)", async () => {
    const coins = [makeCoin("BTC")];
    const fetchBoard = vi.fn(async (tf: Timeframe = "4h") => makeBoard(tf, coins));
    const spaghetti = vi.fn(fetchSpaghetti);

    render(<ScreenerBoard fetchLayout={fetchLayoutStub} fetchBoard={fetchBoard} fetchSpaghetti={spaghetti} />);
    await waitFor(() => expect(spaghetti).toHaveBeenCalledWith("4h"));
    expect(screen.getByTestId("spaghetti-chart")).toBeInTheDocument();

    fireEvent.click(screen.getByTestId("timeframe-button-1w"));
    await waitFor(() => expect(spaghetti).toHaveBeenLastCalledWith("1w"));
    expect(fetchBoard).toHaveBeenLastCalledWith("1w");
  });
});

it("rejects old same-interval and ABA answers without replacing the authoritative plot", async () => {
  const pending: { tf: Timeframe; resolve: (board: ScreenerBoardResponse) => void; reject: (error: Error) => void }[] = [];
  let first = true;
  const fetchBoard = (tf: Timeframe = "4h") => {
    if (first) { first = false; return Promise.resolve(makeBoard(tf, [makeCoin("INITIAL")])); }
    return new Promise<ScreenerBoardResponse>((resolve, reject) => pending.push({ tf, resolve, reject }));
  };
  render(<ScreenerBoard fetchLayout={fetchLayoutStub} fetchBoard={fetchBoard} fetchSpaghetti={fetchSpaghetti} />);
  await screen.findByTestId("coin-panel-INITIAL");
  fireEvent.click(screen.getByRole("button", { name: /^Refresh board$/ }));
  await waitFor(() => expect(pending).toHaveLength(1));
  fireEvent.click(screen.getByRole("button", { name: /^Refresh board$/ }));
  await waitFor(() => expect(pending).toHaveLength(2));
  await act(async () => pending[1].resolve(makeBoard("4h", [makeCoin("LATEST")])));
  await screen.findByTestId("coin-panel-LATEST");
  fireEvent.click(screen.getByTestId("timeframe-button-1h"));
  await waitFor(() => expect(pending).toHaveLength(3));
  expect(screen.queryByTestId("coin-panel-LATEST")).toBeNull();
  fireEvent.click(screen.getByTestId("timeframe-button-4h"));
  await waitFor(() => expect(pending).toHaveLength(4));
  await act(async () => pending[3].resolve(makeBoard("4h", [makeCoin("ABA-WINNER")])));
  await screen.findByTestId("coin-panel-ABA-WINNER");
  await act(async () => pending[0].resolve(makeBoard("4h", [makeCoin("STALE")])));
  expect(screen.queryByTestId("coin-panel-STALE")).toBeNull();
  await act(async () => pending[2].reject(new Error("old 1h failure")));
  expect(screen.queryByTestId("board-error")).toBeNull();
  expect(screen.getByTestId("coin-panel-ABA-WINNER")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: /^Refresh board$/ }));
  await waitFor(() => expect(pending).toHaveLength(5));
  await act(async () => pending[4].reject(new Error("current refresh failed")));
  await screen.findByTestId("board-error");
  expect(screen.getByTestId("coin-panel-ABA-WINNER")).toBeInTheDocument();
});

it.each(["fallback", "unknown"] as const)("resolves omitted equity entry from authority and does not invent %s capabilities", async kind => {
  const chart = { ...makeCoin("NVDA").chart, source_info: kind === "fallback" ? {
    kind: "spot" as const, asset_class: "equity" as const, clock: "cash-session" as const, market_id: "NVDA",
    supported_timeframes: ["1d", "1w"] as Timeframe[], cash_calendar: "XNYS", cache_generation: null,
  } : SOURCE_FACTS.source_info };
  const fetchBoard = vi.fn(async (tf?: Timeframe) => ({
    ...makeBoard(tf ?? (kind === "fallback" ? "1d" : "4h"), [makeCoin("NVDA", { chart })]),
    available_timeframes: kind === "fallback" ? ["1d", "1w"] as Timeframe[] : [],
  }));
  render(<VariantProvider variant={EQUITIES_VARIANT}><ScreenerBoard fetchBoard={fetchBoard} fetchLayout={fetchLayoutStub} fetchSpaghetti={fetchSpaghetti} /></VariantProvider>);
  await screen.findByTestId("coin-panel-NVDA");
  expect(fetchBoard.mock.calls[0]).toEqual([undefined]);
  expect(screen.getByTestId(`timeframe-button-${kind === "fallback" ? "1d" : "4h"}`)).toHaveAttribute("aria-pressed", "true");
  if (kind === "unknown") {
    expect(screen.getByTestId("timeframe-button-15m")).toBeEnabled();
    expect(screen.queryByRole("button", { name: "Switch board to 1d" })).toBeNull();
  } else {
    fireEvent.click(screen.getByTestId("timeframe-button-1w"));
    await waitFor(() => expect(fetchBoard).toHaveBeenLastCalledWith("1w"));
    expect(screen.getByTestId("timeframe-button-1w")).toHaveAttribute("aria-pressed", "true");
  }
});
