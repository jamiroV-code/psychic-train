import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { BitcoinContext } from "../BitcoinContext";
import * as api from "@/lib/api/bitcoin-context";
import type { BitcoinContextResponse, ComparisonHistory, ComparisonPoint, EvidenceHistoryPoint } from "@/lib/types/bitcoin-context";
vi.mock("@/lib/api/bitcoin-context", () => ({ fetchBitcoinContext: vi.fn() }));
afterEach(() => { cleanup(); vi.clearAllMocks(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

function primaryPoint(data_day: string, score: number | null, profile = "full-16"): EvidenceHistoryPoint {
  return { data_day, score, profile, status: score === null ? "unavailable" : "ok", reason: score === null ? "Missing session" : null, expected_weight: 9.16, available_weight: score === null ? 8.11 : 9.16, availability_basis: "modeled_lag" };
}

function comparisonPoint(data_day: string, score: number | null, btc_price_usd: number | null): ComparisonPoint {
  return { data_day, score, btc_price_usd, status: score === null ? "unavailable" : "ok", reason: score === null ? "Warmup incomplete" : null, missing_factors: score === null ? ["core_1"] : [], primary_missing_factors: [] };
}

function retainedResponse(history: EvidenceHistoryPoint[], comparisonRows: ComparisonPoint[] | null): BitcoinContextResponse {
  const comparison: ComparisonHistory | null = comparisonRows === null ? null : {
    schema: 1, profile: "core-13", label: "Fixed research comparison", expected_weight: 7.71, availability_basis: "modeled_lag", method_hash: "fixed-core-method",
    included_factors: Array.from({ length: 13 }, (_, index) => ({ id: `core_${index + 1}`, label: `Core factor ${index + 1}`, weight: index === 0 ? .51 : .6 })),
    excluded_factors: [
      { id: "financial_stress_ofr", label: "OFR financial stress", weight: .45 },
      { id: "etf_flow_proxy", label: "ETF flow proxy", weight: .55 },
      { id: "etf_flow_price_proxy", label: "ETF price proxy", weight: .45 },
    ],
    price_source: { provider: "Coin Metrics", unit: "USD", description: "Retained PriceUSD at D+1 00:00 UTC for data day D" }, rows: comparisonRows,
  };
  return { status: "unavailable", reason: null, collected_at: null, evidence: null, last_valid: null, history, comparison };
}

function seriesEdges(container: HTMLElement, series: string): number[][] {
  const edges: number[][] = [];
  for (const path of container.querySelectorAll(`path[data-series="${series}"]`)) {
    let previous: number | null = null;
    for (const match of path.getAttribute("d")!.matchAll(/([ML])([\d.-]+),([\d.-]+)/g)) {
      const x = Number(match[2]);
      if (match[1] === "L" && previous !== null) edges.push([previous, x]);
      previous = x;
    }
  }
  return edges;
}

it("keeps an empty retained store unavailable without offering an invented reading", async () => {
  vi.mocked(api.fetchBitcoinContext).mockResolvedValue({ status: "unavailable", reason: "No retained generation", evidence: null, history: [], comparison: null, last_valid: null, collected_at: null });
  render(<BitcoinContext />);
  expect(await screen.findByText("No retained generation")).toBeVisible();
  expect(screen.getByTestId("context-score")).toHaveTextContent("—");
  expect(screen.queryByRole("button", { name: /confirm|approve/i })).toBeNull();
  expect(screen.getByRole("heading", { name: "Bitcoin Context" })).toBeVisible();
});

it("shows valid zero as a score and never bridges a missing historical day", async () => {
  const response: BitcoinContextResponse = { status: "ok", reason: null, collected_at: "2026-11-26T17:00:00Z", last_valid: null, comparison: null,
    evidence: { source_id: "test", algorithm: "test", method_hash: "method", semantic_digest: "evidence", data_day: "2026-11-25", evaluated_at: "2026-11-26T17:00:00Z", availability_basis: "first_seen", profile: "full-16", status: "ok", reason: null, score: 0, expected_weight: 9.16, available_weight: 9.16, provenance: [],
      components: [
        { id: "lth", label: "Long-term-holder loss share · 150d", description: "150-day cohort, not 155", weight: .4, value: 0, raw_value: 45.5, unit: "% of 150d cohort", status: "ok", reason: null, data_day: "2026-11-24", measurement_dates: {}, lag_days: 1, contribution: 0, availability_basis: "first_seen" },
        { id: "technical", label: "Technical structure", description: "Closed weekly and monthly features", weight: .85, value: 0, raw_value: null, unit: "normalized evidence", status: "ok", reason: null, data_day: "2026-10-31", measurement_dates: { weekly: "2026-11-22", monthly: "2026-10-31" }, lag_days: 25, contribution: 0, availability_basis: "first_seen" },
      ] },
    history: [{ data_day: "2026-11-23", score: 20, status: "ok", reason: null, profile: "full-16", expected_weight: 9.16, available_weight: 9.16, availability_basis: "modeled_lag" }, { data_day: "2026-11-24", score: null, status: "unavailable", reason: "Missing session", profile: "full-16", expected_weight: 9.16, available_weight: 8.11, availability_basis: "modeled_lag" }, { data_day: "2026-11-25", score: 0, status: "ok", reason: null, profile: "full-16", expected_weight: 9.16, available_weight: 9.16, availability_basis: "modeled_lag" }] };
  vi.mocked(api.fetchBitcoinContext).mockResolvedValue(response);
  const { container } = render(<BitcoinContext />);
  expect(await screen.findByText("Actually first seen")).toBeVisible();
  expect(screen.getByTestId("context-score")).toHaveTextContent("0.0/ 100");
  expect(screen.getByTestId("context-factor-technical")).toHaveTextContent("weekly: 2026-11-22");
  expect(screen.getByTestId("context-factor-technical")).toHaveTextContent("monthly: 2026-10-31");
  expect(seriesEdges(container, "full-16")).toEqual([]);
  fireEvent.change(screen.getByRole("slider"), { target: { value: "1" } });
  expect(screen.getByTestId("history-date")).toHaveTextContent("2026-11-24");
  expect(screen.getByTestId("history-primary")).toHaveTextContent("Unavailable");
  expect(screen.getByTestId("history-primary")).toHaveTextContent("Missing session");
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "not matching" } });
  expect(screen.getByText("No factors match this filter.")).toBeVisible();
});

it("does not display a previous success after the reload fails", async () => {
  vi.mocked(api.fetchBitcoinContext).mockResolvedValueOnce({ status: "unavailable", reason: "Initial empty", evidence: null, history: [], comparison: null, last_valid: null, collected_at: null }).mockRejectedValueOnce(new Error("Read failed"));
  render(<BitcoinContext />);
  await screen.findByText("Initial empty");
  fireEvent.click(screen.getByRole("button", { name: "Reload retained data" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Read failed");
  expect(screen.queryByText("Initial empty")).toBeNull();
});

it("joins by UTC day and synchronizes distinct primary, fixed-core and price readouts", async () => {
  const middle = comparisonPoint("2026-11-24", 0, 125);
  middle.primary_missing_factors = ["financial_stress_ofr"];
  vi.mocked(api.fetchBitcoinContext).mockResolvedValue(retainedResponse(
    [primaryPoint("2026-11-25", 30), primaryPoint("2026-11-23", 15, "pre-ETF-14"), primaryPoint("2026-11-24", null)],
    [comparisonPoint("2026-11-25", 75, 200), middle, comparisonPoint("2026-11-23", 60, 100)],
  ));
  render(<BitcoinContext />);
  await screen.findByRole("slider");
  expect(screen.getByTestId("history-primary")).toHaveTextContent("30 / 100");
  expect(screen.getByTestId("history-core-13")).toHaveTextContent("75 / 100");
  expect(screen.getByTestId("history-btc-price").querySelector("data")).toHaveAttribute("value", "200");
  fireEvent.change(screen.getByRole("slider"), { target: { value: "1" } });
  expect(screen.getByTestId("history-date")).toHaveTextContent("2026-11-24");
  expect(screen.getByTestId("history-primary")).toHaveTextContent("Unavailable");
  expect(screen.getByTestId("history-primary")).toHaveTextContent("full-16");
  expect(screen.getByTestId("history-primary")).toHaveTextContent("OFR financial stress");
  expect(screen.getByTestId("history-core-13")).toHaveTextContent("0 / 100");
  expect(screen.getByTestId("history-btc-price").querySelector("data")).toHaveAttribute("value", "125");
  expect(screen.getByTestId("context-score")).toHaveTextContent("—");
  const chart = screen.getByRole("img");
  vi.spyOn(chart, "getBoundingClientRect").mockReturnValue({ x: 0, y: 0, left: 0, right: 900, top: 0, bottom: 260, width: 900, height: 260, toJSON: () => ({}) });
  fireEvent.click(chart, { clientX: 0 });
  expect(screen.getByTestId("history-date")).toHaveTextContent("2026-11-23");
  expect(screen.getByTestId("history-primary")).toHaveTextContent("pre-ETF-14");
  expect(screen.getByTestId("history-core-13")).toHaveTextContent("60 / 100");
  expect(screen.getByTestId("history-btc-price").querySelector("data")).toHaveAttribute("value", "100");
  vi.stubGlobal("PointerEvent", MouseEvent);
  fireEvent.pointerMove(chart, { clientX: 900 });
  expect(screen.getByTestId("history-date")).toHaveTextContent("2026-11-25");
  expect(screen.getByRole("slider")).toHaveValue("2");
  expect(screen.getByTestId("history-btc-price").querySelector("data")).toHaveAttribute("value", "200");
});

it("breaks each series at nulls, absent calendar days and primary profile boundaries", async () => {
  vi.mocked(api.fetchBitcoinContext).mockResolvedValue(retainedResponse(
    [primaryPoint("2026-11-19", 10, "pre-ETF-14"), primaryPoint("2026-11-20", 20, "pre-ETF-14"), primaryPoint("2026-11-21", 30), primaryPoint("2026-11-22", null), primaryPoint("2026-11-23", 50), primaryPoint("2026-11-25", 70)],
    [comparisonPoint("2026-11-19", 40, 10), comparisonPoint("2026-11-20", 41, null), comparisonPoint("2026-11-21", null, 30), comparisonPoint("2026-11-22", 42, 40), comparisonPoint("2026-11-23", 43, 45), comparisonPoint("2026-11-25", 44, 47)],
  ));
  const { container } = render(<BitcoinContext />);
  await screen.findByRole("slider");
  expect(seriesEdges(container, "pre-ETF-14")).toEqual([[0, 150]]);
  expect(seriesEdges(container, "full-16")).toEqual([]);
  expect(seriesEdges(container, "core-13")).toEqual([[0, 150], [450, 600]]);
  expect(seriesEdges(container, "price")).toEqual([[300, 450], [450, 600]]);
});

it("keeps fixed-core history beyond primary rows without manufacturing primary availability", async () => {
  vi.mocked(api.fetchBitcoinContext).mockResolvedValue(retainedResponse(
    [primaryPoint("2026-11-23", 15)],
    [comparisonPoint("2026-11-23", 20, 100), comparisonPoint("2026-11-24", 25, 110)],
  ));
  const { container } = render(<BitcoinContext />);
  await screen.findByRole("slider");
  expect(screen.getByTestId("history-date")).toHaveTextContent("2026-11-24");
  expect(screen.getByTestId("history-primary")).toHaveTextContent("Unavailable");
  expect(screen.getByTestId("history-core-13")).toHaveTextContent("25 / 100");
  expect(screen.getByTestId("history-btc-price").querySelector("data")).toHaveAttribute("value", "110");
  expect(seriesEdges(container, "full-16")).toEqual([]);
  expect(seriesEdges(container, "core-13")).toEqual([[0, 900]]);
});

it("defaults to log USD and changes only the price scale or requested series visibility", async () => {
  vi.mocked(api.fetchBitcoinContext).mockResolvedValue(retainedResponse(
    [primaryPoint("2026-11-23", 0), primaryPoint("2026-11-24", 50), primaryPoint("2026-11-25", 100)],
    [comparisonPoint("2026-11-23", 0, 10), comparisonPoint("2026-11-24", 50, 100), comparisonPoint("2026-11-25", 100, 1000)],
  ));
  const { container } = render(<BitcoinContext />);
  await screen.findByRole("slider");
  expect(screen.getByRole("button", { name: "Log USD" })).toHaveAttribute("aria-pressed", "true");
  fireEvent.change(screen.getByRole("slider"), { target: { value: "0" } });
  const primaryPath = container.querySelector('path[data-series="full-16"]')?.getAttribute("d");
  const logPricePath = container.querySelector('path[data-series="price"]')?.getAttribute("d");
  fireEvent.click(screen.getByRole("button", { name: "Linear USD" }));
  expect(screen.getByRole("button", { name: "Linear USD" })).toHaveAttribute("aria-pressed", "true");
  expect(container.querySelector('path[data-series="price"]')?.getAttribute("d")).not.toEqual(logPricePath);
  expect(container.querySelector('path[data-series="full-16"]')?.getAttribute("d")).toEqual(primaryPath);
  expect(screen.getByTestId("history-date")).toHaveTextContent("2026-11-23");
  expect(screen.getByTestId("history-btc-price").querySelector("data")).toHaveAttribute("value", "10");
  fireEvent.click(screen.getByRole("button", { name: "Core13 · research" }));
  expect(container.querySelector('path[data-series="core-13"]')).toBeNull();
  expect(screen.getByTestId("history-core-13")).toHaveTextContent("0 / 100");
  fireEvent.click(screen.getByRole("button", { name: "Core13 · research" }));
  expect(container.querySelector('path[data-series="core-13"]')).not.toBeNull();
});

it("defaults to all retained dates and resets the inspection when a range excludes it", async () => {
  vi.mocked(api.fetchBitcoinContext).mockResolvedValue(retainedResponse(
    [primaryPoint("2020-01-01", 10), primaryPoint("2026-11-24", 20), primaryPoint("2026-11-25", 30)],
    [comparisonPoint("2020-01-01", 15, 100), comparisonPoint("2026-11-24", 25, 200), comparisonPoint("2026-11-25", 35, 300)],
  ));
  render(<BitcoinContext />);
  await screen.findByRole("slider");
  expect(screen.getByRole("button", { name: "All retained" })).toHaveAttribute("aria-pressed", "true");
  fireEvent.change(screen.getByRole("slider"), { target: { value: "0" } });
  expect(screen.getByTestId("history-date")).toHaveTextContent("2020-01-01");
  fireEvent.click(screen.getByRole("button", { name: "1 year" }));
  expect(screen.getByRole("slider")).toHaveAttribute("max", "1");
  expect(screen.getByRole("slider")).toHaveValue("1");
  expect(screen.getByTestId("history-date")).toHaveTextContent("2026-11-25");
  expect(screen.getByTestId("history-primary")).toHaveTextContent("30 / 100");
  expect(screen.getByTestId("history-core-13")).toHaveTextContent("35 / 100");
  expect(screen.getByTestId("history-btc-price").querySelector("data")).toHaveAttribute("value", "300");
  fireEvent.click(screen.getByRole("button", { name: "All retained" }));
  expect(screen.getByRole("slider")).toHaveAttribute("max", "2");
  expect(screen.getByTestId("history-date")).toHaveTextContent("2026-11-25");
});

it.each([
  { name: "one positive fixing", prices: [25] },
  { name: "constant sparse fixings", prices: [25, null, 25] },
  { name: "no usable fixing", prices: [null] },
])("handles $name without invalid plot coordinates", async ({ prices }) => {
  const points = prices.map((value, index) => comparisonPoint(`2026-11-${23 + index}`, 0, value));
  vi.mocked(api.fetchBitcoinContext).mockResolvedValue(retainedResponse([], points));
  const { container } = render(<BitcoinContext />);
  await screen.findByRole("slider");
  expect(screen.getByTestId("history-core-13")).toHaveTextContent("0 / 100");
  for (const scale of ["Log USD", "Linear USD"]) {
    fireEvent.click(screen.getByRole("button", { name: scale }));
    for (const path of container.querySelectorAll("path")) expect(path.getAttribute("d")).not.toMatch(/NaN|Infinity/);
    for (const circle of container.querySelectorAll("circle")) {
      expect(Number.isFinite(Number(circle.getAttribute("cx")))).toBe(true);
      expect(Number.isFinite(Number(circle.getAttribute("cy")))).toBe(true);
    }
  }
});

it("places USD labels at the same coordinates as their prices in both scale modes", async () => {
  vi.mocked(api.fetchBitcoinContext).mockResolvedValue(retainedResponse(
    [primaryPoint("2026-11-23", 20), primaryPoint("2026-11-24", 40), primaryPoint("2026-11-25", 60)],
    [comparisonPoint("2026-11-23", 30, 100), comparisonPoint("2026-11-24", 50, 200), comparisonPoint("2026-11-25", 70, 400)],
  ));
  const { container } = render(<BitcoinContext />);
  await screen.findByRole("slider");
  fireEvent.change(screen.getByRole("slider"), { target: { value: "1" } });
  for (const mode of ["Log USD", "Linear USD"]) {
    fireEvent.click(screen.getByRole("button", { name: mode }));
    const label = screen.getByLabelText("BTC price axis in USD").querySelector<HTMLDataElement>('data[value="200"]')!;
    const labelY = parseFloat(label.parentElement!.style.top) * 260 / 100;
    const priceY = Number(container.querySelector('circle[data-series="price"]')!.getAttribute("cy"));
    expect(labelY).toBeCloseTo(priceY, 8);
    expect(screen.getByTestId("history-btc-price").querySelector("data")).toHaveAttribute("value", "200");
  }
});
