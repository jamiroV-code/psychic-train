// The Pair evidence column's Supply tab (UI spec 7.7): the legs' unlocks and supply evidence, treasury holders capped
// at 10 then "Show all n" (UI-67), and the price-date label in the header and the ChartStatus (UI-34).
import { describe, expect, it } from "vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { SupplyTab, priceDateLabel } from "@/components/pair-trading/pair/EvidenceColumn";
import { forbiddenIn } from "@/components/pair-trading/__tests__/fixtures";
import type { EvidenceResponse, LegEvidence } from "@/lib/types/pair-trading/timeline";
import type { TreasuryHolding } from "@/lib/types/pair-trading/supply";

const entries = Array.from({ length: 13 }, (_, i) => ({ name: `Holder ${i + 1}`, symbol: null, country: null,
  total_holdings: 100 - i, total_entry_value_usd: null, percentage_of_total_supply: null }));
const TREASURY: TreasuryHolding = { entity: "companies", state: "ok", reason: null, fetched_at: "2026-12-09T12:00:00Z",
  label: "via CoinGecko", page_limit: 250, total_holdings: 1000.5, entries };

function leg(side: "long" | "short", treasury: TreasuryHolding[]): LegEvidence {
  return {
    side, coin_id: side === "long" ? "bitcoin" : "pepe", symbol: side === "long" ? "BTC" : "PEPE",
    unlocks: { items: [], state: "ok", reason: "no-unlock-schedule-in-source", sources: [] },
    headlines: { items: [], state: "ok", reason: "no-headlines-in-period", period_start: "2026-12-02T12:00:00Z",
                 period_end: "2026-12-09T12:00:00Z", sources: [] },
    supply: { borrow: [], treasury, not_built: [], state: "ok", reason: null, sources: ["coingecko-treasury"] },
    narrative: { items: [], state: "ok", reason: "unassigned", sources: [] },
    dated_events: { row: { row_id: "x", coin_id: "x", symbol: "X", source_id: null, pinned: side, coverage: [], events: [] },
                    window_start: "2026-12-01", window_end: "2027-03-01", state: "ok", reason: "no-dated-event-in-window", sources: [] },
  } as unknown as LegEvidence;
}

const DATA = { legs: [leg("long", [TREASURY]), leg("short", [])], generated_at: "2026-12-11T09:30:00Z", sources: [],
               chart_health: { state: "current", reasons: [] } } as unknown as EvidenceResponse;

describe("Supply tab", () => {
  it("treasury holders: the first 10 as served, then 'Show all 13' (UI-67)", async () => {
    render(<SupplyTab data={DATA} />);
    const long = screen.getByTestId("pt-ev-supply-long");
    const block = await within(long).findByTestId("pt-evidence-treasury-companies");
    const names = () => [...block.querySelectorAll("tbody tr td:first-child")].map((td) => td.textContent);
    expect(names()).toEqual(entries.slice(0, 10).map((e) => e.name));
    const all = within(long).getByTestId("pt-evidence-treasury-all-companies");
    expect(all.textContent).toBe("Show all 13");
    fireEvent.click(all);
    expect(names()).toEqual(entries.map((e) => e.name));
  });

  it("states the price date in its header and its ChartStatus until PT-Supply-PIT (UI-34)", () => {
    const { container } = render(<SupplyTab data={DATA} />);
    const label = "valued at the close of 2026-12-11 UTC, not as of the event";
    expect(priceDateLabel("2026-12-11")).toBe(label);
    expect(screen.getByTestId("pt-ev-supply-price-date").textContent).toBe(`Supply in US dollars: ${label}.`);
    const status = screen.getByTestId("pt-ev-supply-status");
    fireEvent.click(status.querySelector("summary")!);
    expect(status.textContent).toContain(label);
    expect(forbiddenIn(container)).toEqual([]);
  });
});
