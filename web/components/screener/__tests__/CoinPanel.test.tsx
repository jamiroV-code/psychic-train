import { SOURCE_FACTS } from "@/lib/__tests__/comparison-facts";
import { screen } from "@testing-library/react";
import { render } from "./comparison-fixture";
import { describe, expect, it } from "vitest";
import { CoinPanel } from "@/components/screener/CoinPanel";
import type { CoinPanel as CoinPanelData, RsiReading } from "@/lib/types/screener";

function panel(symbol: string, rsi: RsiReading, available = true): CoinPanelData {
  return {
    symbol,
    chart: {
      price: available ? [{ timestamp: "2026-10-03T00:00:00Z", close: 100 }] : [],
      sma: [],
      available,
      reason: available ? null : "insufficient-history",
      last_bar_ts: null,
      fetched_at: null,
      is_partial: null,
      server_time: null,
      stale: false,
      ...SOURCE_FACTS,
      rsi: [],
    },
    percent_change_by_timeframe: {} as CoinPanelData["percent_change_by_timeframe"],
    gain_by_timeframe: {} as CoinPanelData["gain_by_timeframe"],
    rsi,
  };
}

const VALUE: RsiReading = { value: 61.34, length: 14, as_of: "2026-10-03T00:00:00Z", reason: null };

describe("CoinPanel RSI row and actions", () => {
  it("shows RSI 14 with its value to one decimal, between the chart and the chips", () => {
    render(<CoinPanel panel={panel("BTC", VALUE)} timeframe="1d" />);
    const row = screen.getByTestId("rsi-readout-BTC");
    expect(row).toHaveTextContent("RSI 14");
    expect(row).toHaveTextContent("61.3");
    const chips = screen.getByTestId("gain-readout-row");
    expect(row.compareDocumentPosition(chips) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("an N/A reading carries its reason as the title", () => {
    render(<CoinPanel panel={panel("THIN", { value: null, length: 14, as_of: null, reason: "insufficient-history" })} />);
    const value = screen.getByTestId("rsi-value-THIN");
    expect(value).toHaveTextContent("N/A");
    expect(value).toHaveAttribute("title", "Not enough history for RSI 14");
  });

  it("the row is there for an unavailable chart too", () => {
    render(<CoinPanel panel={panel("THIN", VALUE, false)} />);
    expect(screen.getByTestId("chart-unavailable")).toBeInTheDocument();
    expect(screen.getByTestId("rsi-readout-THIN")).toHaveTextContent("61.3");
  });

  it("the label names the timeframe", () => {
    render(<CoinPanel panel={panel("BTC", VALUE)} timeframe="4h" />);
    expect(screen.getByTestId("rsi-readout-BTC")).toHaveTextContent("RSI 14 (4h)");
  });

  it("renders an icon-only drill-down button with accessible label and no + Time marker button", () => {
    render(<CoinPanel panel={panel("BTC", VALUE)} onOpenDrillDown={() => undefined} />);
    const btn = screen.getByTestId("open-drilldown-BTC");
    expect(btn).toHaveAttribute("aria-label", "Drill down BTC");
    expect(btn).toHaveAttribute("title", "Drill down BTC");
    expect(btn.textContent?.trim()).toBe("");
    expect(btn.querySelector("svg[aria-hidden='true']")).not.toBeNull();
    expect(screen.queryByRole("button", { name: /add time marker/i })).toBeNull();
  });
});

it("discloses daily gaps without a chart and removes summary-only repairs", () => {
  const original = panel("BTC", VALUE, false);
  const affected = { ...original, daily_data_gap: {
    missing_days: 2, ranges: [{ start: "2026-01-02", end: "2026-01-03" }],
  } };
  const { rerender } = render(<CoinPanel panel={affected} timeframe="15m" />);
  expect(screen.getByText("Daily data gap: 2 missing days")).toBeVisible();
  expect(screen.getByText(/Indicators using daily history may span/)).toBeVisible();
  rerender(<CoinPanel panel={{ ...affected, daily_data_gap: { missing_days: 0, ranges: [] } }} timeframe="15m" />);
  expect(screen.queryByText(/Daily data gap:/)).not.toBeInTheDocument();
  rerender(<CoinPanel panel={original} timeframe="1w" />);
  expect(screen.queryByText(/Daily data gap:/)).not.toBeInTheDocument();
});

it.each([1, 14, 30, 59])("keeps %i real short price bars drawable while preserving indicator unavailability", bars => {
  const data = panel("SHORT", { value: null, length: 14, as_of: null, reason: "insufficient-history" });
  data.chart.price = Array.from({ length: bars }, (_, i) => ({ timestamp: new Date(Date.UTC(2026, 10, 1, i)).toISOString(), close: 100 + i }));
  data.chart.rsi_reason = "insufficient-history";
  render(<CoinPanel panel={data} timeframe="1h" />);
  expect(screen.getByTestId("mini-chart")).toBeInTheDocument();
  expect(screen.queryByTestId("chart-unavailable")).toBeNull();
  expect(screen.getByTestId("rsi-value-SHORT")).toHaveTextContent("N/A");
  expect(data.chart.sma).toEqual([]);
});
