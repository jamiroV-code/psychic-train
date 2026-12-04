import { LINE_FACTS, BOARD_FACTS } from "@/lib/__tests__/comparison-facts";
import { describe, expect, it, vi } from "vitest";
import { act, screen, fireEvent, waitFor } from "@testing-library/react";
import { render } from "./comparison-fixture";
import { SpaghettiChart } from "@/components/screener/SpaghettiChart";
import type { SpaghettiLine, SpaghettiResponse, Timeframe } from "@/lib/types/screener";

function line(symbol: string, available = true, reason: SpaghettiLine["reason"] = null): SpaghettiLine {
  return {
    symbol,
    available,
    reason: available ? null : reason ?? "insufficient-history",
    points: available
      ? [
          { timestamp: "2026-03-23T00:00:00Z", close: 0 },
          { timestamp: "2026-09-28T00:00:00Z", close: 12.5 },
        ]
      : [],
    window_start: available ? "2026-03-23T00:00:00Z" : null,
    window_end: available ? "2026-09-28T00:00:00Z" : null,
    bars: available ? 28 : 0,
    last_bar_ts: available ? "2026-09-28T00:00:00Z" : null,
    stale: false,
    ...LINE_FACTS,
  };
}

function makeResponse(timeframe: Timeframe, series = [line("SOL"), line("ETH")]): SpaghettiResponse {
  return {
    timeframe,
    window_cap_bars: timeframe === "1w" ? 28 : 200,
    server_time: "2026-10-03T14:10:00Z",
    series,
    references: [line("BTC"), line("HYPE")],
    ...BOARD_FACTS,
  };
}

describe("SpaghettiChart", () => {
  it("legend names every available coin and both references, one plot", async () => {
    const fetchSpaghetti = vi.fn(async (tf: Timeframe) => makeResponse(tf));
    render(<SpaghettiChart timeframe="1w" fetchSpaghetti={fetchSpaghetti} />);

    await waitFor(() => expect(screen.getByTestId("spaghetti-legend")).toBeInTheDocument());
    for (const sym of ["BTC", "HYPE", "SOL", "ETH"]) {
      expect(screen.getByTestId(`spaghetti-toggle-${sym}`)).toHaveTextContent(sym);
      expect(screen.getByTestId(`spaghetti-toggle-${sym}`)).not.toHaveTextContent(/reference/i);
    }
    expect(screen.getByTestId("spaghetti-toggle-BTC")).toHaveAttribute("data-reference", "true");
    expect(screen.getByTestId("spaghetti-toggle-SOL")).not.toHaveAttribute("data-reference");
    expect(screen.getAllByTestId("spaghetti-chart-container")).toHaveLength(1);
    expect(fetchSpaghetti).toHaveBeenCalledWith("1w");
  });

  it("toggle hides and shows a line, the legend entry stays", async () => {
    const fetchSpaghetti = vi.fn(async (tf: Timeframe) => makeResponse(tf));
    render(<SpaghettiChart timeframe="1d" fetchSpaghetti={fetchSpaghetti} />);

    const sol = await screen.findByTestId("spaghetti-toggle-SOL");
    expect(sol).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(sol);
    expect(screen.getByTestId("spaghetti-toggle-SOL")).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(screen.getByTestId("spaghetti-toggle-SOL"));
    expect(screen.getByTestId("spaghetti-toggle-SOL")).toHaveAttribute("aria-pressed", "true");
  });

  it("span text says the window in Brussels time", async () => {
    const fetchSpaghetti = vi.fn(async (tf: Timeframe) => makeResponse(tf));
    render(<SpaghettiChart timeframe="1w" fetchSpaghetti={fetchSpaghetti} />);
    expect(await screen.findByTestId("spaghetti-span")).toHaveTextContent(
      "Last 28 weeks, 2026-03-23 to 2026-10-04 (Brussels time)",
    );
  });

  it("unavailable note per coin with its reason, and no toggle for it", async () => {
    const fetchSpaghetti = vi.fn(async (tf: Timeframe) =>
      makeResponse(tf, [line("SOL"), line("NEWCOIN", false), line("DEADFEED", false, "source-unavailable")]),
    );
    render(<SpaghettiChart timeframe="1d" fetchSpaghetti={fetchSpaghetti} />);

    expect(await screen.findByTestId("spaghetti-note-NEWCOIN")).toHaveTextContent(
      "NEWCOIN: Not enough history for this window",
    );
    expect(screen.getByTestId("spaghetti-note-DEADFEED")).toHaveTextContent("Data source unavailable");
    expect(screen.queryByTestId("spaghetti-toggle-NEWCOIN")).toBeNull();
  });

  it("error state: spaghetti-error, while the chart container stays mounted", async () => {
    const fetchSpaghetti = vi.fn(async (): Promise<SpaghettiResponse> => {
      throw new Error("API request timed out after 10000ms: /api/screener/spaghetti");
    });
    render(<SpaghettiChart timeframe="1d" fetchSpaghetti={fetchSpaghetti} />);

    expect(await screen.findByTestId("spaghetti-error")).toHaveTextContent("API request timed out after 10000ms");
    expect(screen.queryByTestId("spaghetti-legend")).toBeNull();
    expect(screen.getByTestId("spaghetti-chart-container")).toBeInTheDocument();
  });


  it("a controlled hidden list sets aria-pressed, and an equal list in another order mounts once and never updates", async () => {
    vi.resetModules();
    const update = vi.fn();
    const mountSimpleLines = vi.fn(() => Object.assign(() => undefined, { update }));
    vi.doMock("@/lib/island-loader", () => ({ loadIslands: () => Promise.resolve({ mountSimpleLines }) }));
    try {
      const { SpaghettiChart: Fresh } = await import("@/components/screener/SpaghettiChart");
      const { ChartMarkersProvider } = await import("@/components/chart/ChartMarkersProvider");
      const { render: renderFresh } = await import("@testing-library/react");
      const fetchSpaghetti = vi.fn(async (tf: Timeframe) => makeResponse(tf));
      const { rerender } = renderFresh(<ChartMarkersProvider><Fresh timeframe="1d" fetchSpaghetti={fetchSpaghetti} hidden={["SOL", "BTC"]} /></ChartMarkersProvider>);
      await waitFor(() => expect(mountSimpleLines).toHaveBeenCalledTimes(1));
      await screen.findByTestId("spaghetti-legend");
      await waitFor(() => expect(screen.getByTestId("spaghetti-toggle-SOL")).toHaveAttribute("aria-pressed", "false"));
      expect(screen.getByTestId("spaghetti-toggle-BTC")).toHaveAttribute("aria-pressed", "false");
      expect(screen.getByTestId("spaghetti-toggle-ETH")).toHaveAttribute("aria-pressed", "true");
      const updates = update.mock.calls.length;
      rerender(<ChartMarkersProvider><Fresh timeframe="1d" fetchSpaghetti={fetchSpaghetti} hidden={["BTC", "SOL"]} /></ChartMarkersProvider>);
      await new Promise((r) => setTimeout(r, 0));
      expect(mountSimpleLines).toHaveBeenCalledTimes(1);
      expect(update.mock.calls.length).toBe(updates);
    } finally {
      vi.doUnmock("@/lib/island-loader");
      vi.resetModules();
    }
  });

  it("onToggle gets the symbol and the controlled state is left to the parent", async () => {
    const fetchSpaghetti = vi.fn(async (tf: Timeframe) => makeResponse(tf));
    const onToggle = vi.fn();
    render(<SpaghettiChart timeframe="1d" fetchSpaghetti={fetchSpaghetti} hidden={[]} onToggle={onToggle} />);
    const sol = await screen.findByTestId("spaghetti-toggle-SOL");
    fireEvent.click(sol);
    expect(onToggle).toHaveBeenCalledWith("SOL");
    expect(screen.getByTestId("spaghetti-toggle-SOL")).toHaveAttribute("aria-pressed", "true");
  });

  it("a changed reloadToken refetches", async () => {
    const fetchSpaghetti = vi.fn(async (tf: Timeframe) => makeResponse(tf));
    const { rerender } = render(<SpaghettiChart timeframe="1d" fetchSpaghetti={fetchSpaghetti} reloadToken={0} />);
    await screen.findByTestId("spaghetti-legend");
    expect(fetchSpaghetti).toHaveBeenCalledTimes(1);
    rerender(<SpaghettiChart timeframe="1d" fetchSpaghetti={fetchSpaghetti} reloadToken={1} />);
    await waitFor(() => expect(fetchSpaghetti).toHaveBeenCalledTimes(2));
  });
});

it("ignores same-interval and ABA replies and never renders retained lines beneath a different selected interval", async () => {
  const pending: { resolve: (view: SpaghettiResponse) => void; reject: (error: Error) => void }[] = [];
  const fetchSpaghetti = (_tf: Timeframe) => new Promise<SpaghettiResponse>((resolve, reject) => pending.push({ resolve, reject }));
  const { rerender } = render(<SpaghettiChart timeframe="4h" fetchSpaghetti={fetchSpaghetti} reloadToken={0} />);
  await waitFor(() => expect(pending).toHaveLength(1));
  await act(async () => pending[0].resolve(makeResponse("4h", [line("INITIAL")])));
  await screen.findByTestId("spaghetti-toggle-INITIAL");
  rerender(<SpaghettiChart timeframe="4h" fetchSpaghetti={fetchSpaghetti} reloadToken={1} />);
  await waitFor(() => expect(pending).toHaveLength(2));
  rerender(<SpaghettiChart timeframe="4h" fetchSpaghetti={fetchSpaghetti} reloadToken={2} />);
  await waitFor(() => expect(pending).toHaveLength(3));
  await act(async () => pending[2].resolve(makeResponse("4h", [line("LATEST")])));
  await screen.findByTestId("spaghetti-toggle-LATEST");
  await act(async () => pending[1].resolve(makeResponse("4h", [line("OBSOLETE")])));
  expect(screen.queryByTestId("spaghetti-toggle-OBSOLETE")).toBeNull();
  rerender(<SpaghettiChart timeframe="1d" fetchSpaghetti={fetchSpaghetti} reloadToken={2} />);
  await waitFor(() => expect(pending).toHaveLength(4));
  expect(screen.queryByTestId("spaghetti-toggle-LATEST")).toBeNull();
  rerender(<SpaghettiChart timeframe="4h" fetchSpaghetti={fetchSpaghetti} reloadToken={2} />);
  await waitFor(() => expect(pending).toHaveLength(5));
  await act(async () => pending[4].resolve(makeResponse("4h", [line("WINNER")])));
  await act(async () => pending[3].reject(new Error("obsolete daily failure")));
  await screen.findByTestId("spaghetti-toggle-WINNER");
  expect(screen.queryByTestId("spaghetti-error")).toBeNull();
});
