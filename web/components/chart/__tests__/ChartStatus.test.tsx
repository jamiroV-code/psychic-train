import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { ChartStatus } from "@/components/chart/ChartStatus";
import type { ChartSeries } from "@/lib/types/screener";

const chart: ChartSeries = {
  available: true, reason: null, price: [], sma: [], rsi: [], rsi_reason: "insufficient-history",
  last_bar_ts: "2026-11-27T17:00:00Z", fetched_at: "2026-11-27T17:25:00Z", server_time: "2026-11-27T17:30:00Z", is_partial: true, stale: false,
  source: "hyperliquid", source_info: { kind: "perpetual", asset_class: "equity", clock: "continuous", market_id: "xyz:TEST", supported_timeframes: ["4h"], cash_calendar: null, cache_generation: "equities_hl_continuous_v2" },
  health: { state: "current", reasons: [] },
};
describe("accessible source-independent chart health", () => {
  it("discloses source meaning, actual interval and server-relative instants", () => {
    render(<ChartStatus chart={chart} timeframe="4h" />);
    const summary = screen.getByText("Data current").closest("summary")!;
    expect(summary.getAttribute("aria-label")).toContain("Perpetual prices, not cash-stock trades");
    expect(summary.getAttribute("aria-label")).toContain("Interval: 4h");
    expect(summary.getAttribute("aria-label")).toContain("18:00 CET");
    expect(summary.getAttribute("aria-label")).toContain("30 min ago, server clock");
    fireEvent.click(summary);
    expect(screen.getByRole("note").textContent).toContain("xyz:TEST");
  });
  it("changes quality without changing provider identity and exposes reasons", () => {
    const { rerender } = render(<ChartStatus chart={chart} />);
    expect(screen.getByTestId("chart-status").className).toContain("--current");
    rerender(<ChartStatus chart={{ ...chart, health: { state: "warning", reasons: ["stale-cache"] } }} />);
    expect(screen.getByTestId("chart-status").className).toContain("--warning");
    expect(screen.getByText("Data warning").closest("summary")).toHaveAttribute("aria-label", expect.stringContaining("stale cache"));
    rerender(<ChartStatus chart={{ ...chart, available: false, reason: "unsupported-timeframe", health: { state: "unavailable", reasons: [] } }} />);
    expect(screen.getByTestId("chart-status").className).toContain("--unavailable");
    expect(screen.getByText("Data unavailable").closest("summary")).toHaveAttribute("aria-label", expect.stringContaining("unsupported timeframe"));
  });
  it.each([
    { source: "lse" as const, kind: "spot" as const, clock: "cash-session" as const },
    { source: "reconstructed" as const, kind: "reconstructed" as const, clock: "reference-daily" as const },
  ])("keeps fresh $source green while disclosing its non-native provenance", ({ source, kind, clock }) => {
    render(<ChartStatus chart={{ ...chart, source, source_info: { ...chart.source_info, kind, clock }, is_partial: false }} timeframe="1d" />);
    expect(screen.getByTestId("chart-status")).toHaveClass("chart-status--current");
    const summary = screen.getByText("Data current").closest("summary")!;
    expect(summary).toHaveAttribute("aria-label", expect.stringContaining(`Source: ${source}`));
    expect(summary).toHaveAttribute("aria-label", expect.stringContaining(`Clock: ${clock}`));
    expect(summary).toHaveAttribute("aria-label", expect.stringContaining("Interval: 1d"));
  });
  it("omits equities-only copy on crypto perpetuals", () => {
    render(
      <ChartStatus
        chart={{
          ...chart,
          source_info: { ...chart.source_info, asset_class: "crypto", market_id: null },
        }}
        timeframe="4h"
      />,
    );
    const summary = screen.getByText("Data current").closest("summary")!;
    expect(summary.getAttribute("aria-label")).toContain("Perpetual prices; trades continuously");
    expect(summary.getAttribute("aria-label")).not.toContain("not cash-stock trades");
  });
  it("renders uniform Source, As of, Fetched, Reason, Upstream, and Next attempt details for ChartHealth", () => {
    render(
      <ChartStatus
        health={{
          state: "warning",
          reasons: ["upstream-degraded"],
          upstream_dataset: "macro_fred",
          fetched_at: "2026-10-03T12:00:00Z",
          next_attempt_utc: "2026-10-03T12:30:00Z",
        }}
        source="regime-composite"
        asOf="2026-10-02"
        testId="generic-chart-status"
      />,
    );
    const details = screen.getByTestId("generic-chart-status");
    const note = details.querySelector(".chart-status__detail")!;
    expect(note.textContent).toContain("Source: regime-composite");
    expect(note.textContent).toContain("As of: 2026-10-02");
    expect(note.textContent).toContain("Fetched: 2026-10-03 14:00 CEST");
    expect(note.textContent).toContain("Reason: upstream degraded");
    expect(note.textContent).toContain("Upstream: macro_fred");
    expect(note.textContent).toContain("Next attempt: 2026-10-03 14:30 CEST");
  });

  it("clamps fixed popover coordinates strictly within viewport bounds on narrow mobile edges", () => {
    const origW = window.innerWidth;
    const origH = window.innerHeight;
    Object.defineProperty(window, "innerWidth", { configurable: true, value: 375 });
    Object.defineProperty(window, "innerHeight", { configurable: true, value: 667 });
    try {
      render(<ChartStatus chart={chart} timeframe="4h" testId="edge-chart-status" />);
      const details = screen.getByTestId("edge-chart-status") as HTMLDetailsElement;
      const summary = details.querySelector("summary")!;
      const note = details.querySelector(".chart-status__detail") as HTMLElement;

      vi.spyOn(note, "getBoundingClientRect").mockReturnValue(new DOMRect(0, 0, 290, 140));
      // Near right & bottom edge
      vi.spyOn(summary, "getBoundingClientRect").mockReturnValue(new DOMRect(350, 620, 20, 20));
      fireEvent.mouseEnter(details);

      const left = parseInt(note.style.left, 10);
      const top = parseInt(note.style.top, 10);
      expect(left).toBeGreaterThanOrEqual(8);
      expect(left + 290).toBeLessThanOrEqual(375 - 8);
      expect(top).toBeGreaterThanOrEqual(8);
      expect(top + 140).toBeLessThanOrEqual(667 - 8);

      // Near left & top edge
      vi.spyOn(summary, "getBoundingClientRect").mockReturnValue(new DOMRect(0, 2, 20, 20));
      fireEvent.focus(summary);
      expect(parseInt(note.style.left, 10)).toBeGreaterThanOrEqual(8);
      expect(parseInt(note.style.top, 10)).toBeGreaterThanOrEqual(8);
    } finally {
      Object.defineProperty(window, "innerWidth", { configurable: true, value: origW });
      Object.defineProperty(window, "innerHeight", { configurable: true, value: origH });
    }
  });
});
