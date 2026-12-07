import { SOURCE_FACTS, BOARD_FACTS } from "@/lib/__tests__/comparison-facts";
import { describe, expect, it, vi } from "vitest";
import { act, screen, fireEvent, waitFor } from "@testing-library/react";
import { render } from "./comparison-fixture";
import { DrillDownView } from "@/components/screener/DrillDownView";
import type { ChartView, Timeframe } from "@/lib/types/screener";

// T32 / S1 freshness fields (ChartSeries); nulls = no freshness information.
const NO_FRESHNESS = { ...SOURCE_FACTS, last_bar_ts: null, fetched_at: null, is_partial: null, server_time: null, stale: false, rsi: [] };

function makeChartView(timeframe: Timeframe): ChartView {
  return {
    symbol: "BTC",
    timeframe,
    cash_sessions: BOARD_FACTS.cash_sessions,
    chart: { price: [{ timestamp: "2024-01-01T00:00:00Z", close: 100 }], sma: [], available: true, reason: null, ...NO_FRESHNESS },
  };
}

it("shows inclusive UTC daily ranges without a chart and removes a summary-only repair", async () => {
  const view = { ...makeChartView("4h"), chart: { ...makeChartView("4h").chart, available: false } };
  const affected = { ...view, daily_data_gap: { missing_days: 2, ranges: [
    { start: "2026-01-02", end: "2026-01-03" },
  ] } };
  const fetchGap = vi.fn(async () => affected);
  const { rerender } = render(<DrillDownView symbol="BTC" fetchChart={fetchGap} />);
  expect(await screen.findByText("Daily data gap: 2 missing days")).toBeVisible();
  expect(screen.getByText("2026-01-02")).toBeVisible();
  expect(screen.getByText("2026-01-03")).toBeVisible();
  expect(screen.getByText("Missing date ranges (UTC, inclusive):")).toBeVisible();
  const fetchRepaired = vi.fn(async () => ({ ...view, daily_data_gap: { missing_days: 0, ranges: [] } }));
  rerender(<DrillDownView symbol="BTC" fetchChart={fetchRepaired} />);
  await waitFor(() => expect(screen.queryByText(/Daily data gap:/)).not.toBeInTheDocument());
});

describe("DrillDownView", () => {

  it("retains health detail and exact RSI unavailability when prices are unavailable", async () => {
    const fetchChart = vi.fn(async (_symbol: string, tf: Timeframe) => ({
      ...makeChartView(tf),
      chart: { price: [], sma: [], available: false, reason: "source-unavailable" as const, ...NO_FRESHNESS, rsi_reason: "source-unavailable" as const },
    }));
    render(<DrillDownView symbol="BTC" fetchChart={fetchChart} />);

    await waitFor(() => expect(screen.getByTestId("drilldown-chart-unavailable")).toBeInTheDocument());
    expect(screen.getByTestId("chart-status")).toBeInTheDocument();
    expect(screen.getByTestId("drilldown-rsi-na")).toHaveTextContent("source-unavailable");
  });

  it("re-fetches and re-renders at a newly selected timeframe, independent of any board state (AC-18)", async () => {
    const fetchChart = vi.fn(async (_symbol: string, tf: Timeframe) => makeChartView(tf));
    render(<DrillDownView symbol="BTC" fetchChart={fetchChart} />);

    await waitFor(() => expect(fetchChart).toHaveBeenCalledWith("BTC", "4h"));

    fireEvent.click(screen.getByTestId("drilldown-timeframe-button-1d"));
    await waitFor(() => expect(fetchChart).toHaveBeenCalledWith("BTC", "1d"));
  });

  it("distinguishes a source-unavailable chart reason from the generic history message (drilldown-chart-unavailable)", async () => {
    const fetchChart = vi.fn(async (_symbol: string, tf: Timeframe) => ({
      symbol: "BTC",
      timeframe: tf,
      cash_sessions: BOARD_FACTS.cash_sessions,
      chart: { price: [], sma: [], available: false as const, reason: "source-unavailable" as const, ...NO_FRESHNESS },
    }));
    render(<DrillDownView symbol="BTC" fetchChart={fetchChart} />);

    await waitFor(() => expect(screen.getByTestId("drilldown-chart-unavailable")).toBeInTheDocument());
    const el = screen.getByTestId("drilldown-chart-unavailable");
    expect(el.textContent).toContain("Data source unavailable");
    expect(el.getAttribute("data-reason")).toBe("source-unavailable");
  });

  it("renders drilldown-error and keeps the header/Close/timeframe-toggle rendered when the fetch rejects (AC-2)", async () => {
    const fetchChart = vi.fn(async () => {
      throw new Error("API request timed out after 10000ms: /api/screener/BTC/chart?timeframe=4h");
    });
    const onClose = vi.fn();
    render(<DrillDownView symbol="BTC" onClose={onClose} fetchChart={fetchChart} />);

    await waitFor(() => expect(screen.getByTestId("drilldown-error")).toBeInTheDocument());
    expect(screen.getByTestId("drilldown-error").textContent).toContain(
      "API request timed out after 10000ms"
    );

    // Data-dependent body is replaced, not merely hidden alongside.
    expect(screen.queryByTestId("drilldown-chart-unavailable")).not.toBeInTheDocument();

    // Header + timeframe toggle stay rendered and functional.
    expect(screen.getByTestId("drilldown-timeframe-toggle")).toBeInTheDocument();
    expect(screen.getByTestId("drilldown-timeframe-button-1d")).toBeInTheDocument();

    const close = screen.getByTestId("drilldown-close");
    expect(close).toBeInTheDocument();
    fireEvent.click(close);
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("surfaces an error for a fetch that never resolves only once it rejects, and clears it on the next successful fetch (AC-2)", async () => {
    let calls = 0;
    const fetchChart = vi.fn(async (_symbol: string, tf: Timeframe) => {
      calls += 1;
      if (calls === 1) throw new Error("API request timed out after 10000ms: /api/screener/BTC/chart");
      return makeChartView(tf);
    });
    render(<DrillDownView symbol="BTC" fetchChart={fetchChart} />);

    await waitFor(() => expect(screen.getByTestId("drilldown-error")).toBeInTheDocument());

    // Switching timeframe re-issues the call; error is cleared before it.
    fireEvent.click(screen.getByTestId("drilldown-timeframe-button-1d"));
    await waitFor(() => expect(screen.queryByTestId("drilldown-error")).not.toBeInTheDocument());
    await waitFor(() => expect(fetchChart).toHaveBeenCalledWith("BTC", "1d"));
  });

  it("draws the RSI chart below the price chart with the latest RSI value", async () => {
    const fetchChart = vi.fn(async (_symbol: string, tf: Timeframe) => {
      const view = makeChartView(tf);
      view.chart = {
        ...view.chart,
        rsi: [
          { timestamp: "2024-01-01T00:00:00Z", value: 48.21 },
          { timestamp: "2024-01-02T00:00:00Z", value: 52.06 },
        ],
      };
      return view;
    });
    render(<DrillDownView symbol="BTC" fetchChart={fetchChart} />);
    await waitFor(() => expect(screen.getByTestId("drilldown-rsi-chart")).toBeInTheDocument());
    const price = screen.getByTestId("mini-chart");
    expect(price.compareDocumentPosition(screen.getByTestId("drilldown-rsi-chart")) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.getByTestId("drilldown-rsi-value")).toHaveTextContent("RSI 14 (4h): 52.1");
  });

  it("preserves the empty RSI time layer without inventing a value", async () => {
    const fetchChart = vi.fn(async (_symbol: string, tf: Timeframe) => makeChartView(tf));
    render(<DrillDownView symbol="BTC" fetchChart={fetchChart} />);
    await waitFor(() => expect(screen.getByTestId("drilldown-rsi-na")).toBeInTheDocument());
    expect(screen.getByTestId("drilldown-rsi-chart")).toBeInTheDocument();
    expect(screen.queryByTestId("drilldown-rsi-value")).toBeNull();
  });

  it("the shown RSI value is the last point of the series", async () => {
    const fetchChart = vi.fn(async (_symbol: string, tf: Timeframe) => {
      const view = makeChartView(tf);
      view.chart = {
        ...view.chart,
        rsi: [
          { timestamp: "2024-01-01T00:00:00Z", value: 99 },
          { timestamp: "2024-01-02T00:00:00Z", value: 12.34 },
        ],
      };
      return view;
    });
    render(<DrillDownView symbol="BTC" fetchChart={fetchChart} />);
    await waitFor(() => expect(screen.getByTestId("drilldown-rsi-value")).toBeInTheDocument());
    expect(screen.getByTestId("drilldown-rsi-value").textContent).toMatch(/: 12\.3$/);
  });

  it("mounts as a native modal <dialog> with drag-safe backdrop close, Escape cancel, and no + Time marker button", async () => {
    const onClose = vi.fn();
    const fetchChart = vi.fn(async (_symbol: string, tf: Timeframe) => makeChartView(tf));
    const { unmount } = render(<DrillDownView symbol="BTC" onClose={onClose} fetchChart={fetchChart} />);
    const dialog = screen.getByTestId("drilldown-view") as HTMLDialogElement;
    expect(dialog.tagName).toBe("DIALOG");
    expect(dialog.open).toBe(true);
    expect(dialog).toHaveAttribute("data-board-surface", "comparison");
    expect(screen.queryByRole("button", { name: /add time marker/i })).toBeNull();

    // Drag starting inside the surface and releasing on backdrop must NOT close.
    const surface = dialog.querySelector(".drilldown-dialog__surface") as HTMLElement;
    fireEvent.pointerDown(surface);
    fireEvent.click(dialog);
    expect(onClose).not.toHaveBeenCalled();

    // Clicking interior surface does NOT close.
    fireEvent.pointerDown(surface);
    fireEvent.click(surface);
    expect(onClose).not.toHaveBeenCalled();

    // Clicking backdrop directly (pointerdown on dialog + click on dialog) closes.
    fireEvent.pointerDown(dialog);
    fireEvent.click(dialog);
    expect(onClose).toHaveBeenCalledTimes(1);

    // Native Escape cancel closes.
    const cancelEvent = new Event("cancel", { cancelable: true });
    dialog.dispatchEvent(cancelEvent);
    expect(cancelEvent.defaultPrevented).toBe(true);
    expect(onClose).toHaveBeenCalledTimes(2);

    unmount();
    expect(dialog.open).toBe(false);
  });
});

it("discards superseded same-interval replies and ABA errors without showing another interval's plot", async () => {
  const pending: { timeframe: Timeframe; resolve: (view: ChartView) => void; reject: (error: Error) => void }[] = [];
  const fetchChart = (_symbol: string, timeframe: Timeframe) => new Promise<ChartView>((resolve, reject) => pending.push({ timeframe, resolve, reject }));
  const response = (timeframe: Timeframe, value: number): ChartView => ({
    ...makeChartView(timeframe),
    chart: { ...makeChartView(timeframe).chart, rsi: [{ timestamp: "2026-11-27T12:00:00Z", value }] },
  });
  const { rerender } = render(<DrillDownView symbol="BTC" fetchChart={fetchChart} />);
  await waitFor(() => expect(pending).toHaveLength(1));
  await act(async () => pending[0].resolve(response("4h", 41)));
  expect(await screen.findByTestId("drilldown-rsi-value")).toHaveTextContent("41.0");
  // A consumer replaces its fetch dependency during a same-interval refresh.
  rerender(<DrillDownView symbol="BTC" fetchChart={(symbol, tf) => fetchChart(symbol, tf)} />);
  await waitFor(() => expect(pending).toHaveLength(2));
  rerender(<DrillDownView symbol="BTC" fetchChart={fetchChart} />);
  await waitFor(() => expect(pending).toHaveLength(3));
  await act(async () => pending[2].resolve(response("4h", 63)));
  await act(async () => pending[1].resolve(response("4h", 12)));
  expect(screen.getByTestId("drilldown-rsi-value")).toHaveTextContent("63.0");
  fireEvent.click(screen.getByTestId("drilldown-timeframe-button-1d"));
  await waitFor(() => expect(pending).toHaveLength(4));
  expect(screen.queryByTestId("drilldown-rsi-value")).toBeNull();
  fireEvent.click(screen.getByTestId("drilldown-timeframe-button-4h"));
  await waitFor(() => expect(pending).toHaveLength(5));
  await act(async () => pending[4].resolve(response("4h", 74)));
  await act(async () => pending[3].reject(new Error("obsolete daily request")));
  expect(screen.queryByTestId("drilldown-error")).toBeNull();
  expect(screen.getByTestId("drilldown-rsi-value")).toHaveTextContent("74.0");
});
