import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { EvidenceBlock } from "@/components/pair-trading/supply/EvidenceBlock";
import { fetchError, forbiddenIn, shownText } from "@/components/pair-trading/__tests__/fixtures";
import type { BorrowSample, SupplyEvidenceResponse, TreasuryHolding } from "@/lib/types/pair-trading/supply";

function borrow(over: Partial<BorrowSample> = {}): BorrowSample {
  return {
    venue_id: "bybit-margin", label: "Bybit hourly borrow rate (No VIP)", cap_label: "per-account borrow cap",
    state: "ok", reason: null, sample_date: "2026-12-09", fetched_at: "2026-12-09T12:00:05Z", last_good_date: null,
    borrowable: true, hourly_borrow_rate: 0.0000015021, per_account_borrow_cap: 3, ...over,
  };
}

function holding(over: Partial<TreasuryHolding> = {}): TreasuryHolding {
  return {
    entity: "companies", state: "ok", reason: null, fetched_at: "2026-12-09T12:00:00Z", label: "via CoinGecko",
    page_limit: 250, total_holdings: 1000.5,
    entries: [{ name: "Holder A", symbol: "HA", country: "US", total_holdings: 500, total_entry_value_usd: 1e9,
                percentage_of_total_supply: 2.4 }],
    ...over,
  };
}

function evidence(over: Partial<SupplyEvidenceResponse> = {}): SupplyEvidenceResponse {
  return {
    coin_id: "bitcoin", symbol: "BTC", generated_at: "2026-12-09T13:00:00Z", sources: [], chart_health: null,
    borrow: [borrow()],
    treasury: [holding(), holding({ entity: "governments", state: "not-covered", fetched_at: "2026-12-09T12:00:00Z",
                                    total_holdings: null, entries: [] })],
    not_built: (["staking", "exchange-balances", "labelled-transfers", "buyback-burn"] as const).map(
      (family) => ({ family, state: "not-built" as const, reason: "no-approved-source" as const })),
    ...over,
  };
}

const mount = (e: SupplyEvidenceResponse) =>
  render(<EvidenceBlock symbol="BTC" fetchEvidence={() => Promise.resolve(e)} />);

describe("EvidenceBlock", () => {
  it("shows the dated borrow rate and the per-account cap with their labels", async () => {
    mount(evidence());
    const row = await screen.findByTestId("pt-evidence-borrow-bybit-margin");
    expect(row.textContent).toContain("Bybit hourly borrow rate (No VIP)");
    expect(row.textContent).toContain("0.00000150");
    expect(row.textContent).toContain("per-account borrow cap");
    expect(row.textContent).toContain("2026-12-09");
    expect(row.textContent).toContain("borrowable: yes");
  });

  it("keeps borrowable=false as stated and names missing states, never 0", async () => {
    mount(evidence({ borrow: [borrow({ borrowable: false })] }));
    expect((await screen.findByTestId("pt-evidence-borrow-bybit-margin")).textContent).toContain("borrowable: no");
  });

  it.each([
    ["not-covered", "not covered"],
    ["not-collected-yet", "not collected yet"],
  ] as const)("borrow %s reads as text", async (state, text) => {
    mount(evidence({ borrow: [borrow({ state, hourly_borrow_rate: null, per_account_borrow_cap: null,
                                       borrowable: null })] }));
    const row = await screen.findByTestId("pt-evidence-borrow-bybit-margin");
    expect(row.textContent).toContain(text);
    expect(row.textContent).not.toMatch(/\b0\b/);
  });

  it("shows an outage with the last good date", async () => {
    mount(evidence({ borrow: [borrow({ state: "source-unavailable", reason: "halted", last_good_date: "2026-12-08",
                                       hourly_borrow_rate: null, per_account_borrow_cap: null, borrowable: null })] }));
    const row = await screen.findByTestId("pt-evidence-borrow-bybit-margin");
    expect(row.textContent).toContain("last sample 2026-12-08");
  });

  it("dates the treasury rows via CoinGecko text without a second attribution component", async () => {
    const { container } = mount(evidence());
    const comp = await screen.findByTestId("pt-evidence-treasury-companies");
    expect(comp.textContent).toContain("via CoinGecko");
    expect(comp.textContent).toContain("2026-12-09");
    expect(comp.textContent).toContain("largest 250");
    expect(comp.textContent).toContain("Holder A");
    expect(screen.getByTestId("pt-evidence-treasury-governments").textContent).toContain("not covered");
    expect(container.querySelector("[data-testid='pt-coingecko-attribution']")).toBeNull();
  });

  it("names the families that are not built and uses no verdict word", async () => {
    const { container } = mount(evidence());
    const nb = await screen.findByTestId("pt-evidence-not-built");
    for (const t of ["staking", "exchange balances", "labelled wallet transfers", "buyback and burn"]) {
      expect(nb.textContent).toContain(t);
    }
    expect(nb.textContent).toContain("not built: no approved source");
    await waitFor(() => expect(forbiddenIn(container)).toEqual([]));
    expect(container.textContent?.toLowerCase()).not.toMatch(/short interest|supply shock|available supply/);
  });

  it("marks stale rows and says not stated for missing values, never 0", async () => {
    mount(evidence({
      borrow: [borrow({ state: "stale", hourly_borrow_rate: null, per_account_borrow_cap: null, borrowable: null })],
      treasury: [holding({ state: "stale", total_holdings: null,
                           entries: [{ name: "Holder B", symbol: null, country: null, total_holdings: null,
                                       total_entry_value_usd: null, percentage_of_total_supply: null }] })],
    }));
    const row = await screen.findByTestId("pt-evidence-borrow-bybit-margin");
    expect(row.textContent).toBe(
      "Bybit hourly borrow rate (No VIP): not stated · per-account borrow cap: not stated · borrowable: not stated" +
      " · sample of 2026-12-09 · older than the source's update interval");
    const comp = screen.getByTestId("pt-evidence-treasury-companies");
    expect(comp.dataset.state).toBe("stale");
    expect(comp.textContent).toContain("total not stated");
    expect(comp.textContent).toContain("older than the source's update interval");
    expect(comp.querySelectorAll("td")[1].textContent).toBe("not stated");
    expect(comp.querySelectorAll("td")[3].textContent).toBe("not stated");
    expect(comp.textContent).not.toMatch(/\b0\b/);
  });

  it("says when an outage has no earlier sample", async () => {
    mount(evidence({ borrow: [borrow({ state: "source-unavailable", reason: null, sample_date: null,
                                       hourly_borrow_rate: null, per_account_borrow_cap: null, borrowable: null })] }));
    const row = await screen.findByTestId("pt-evidence-borrow-bybit-margin");
    expect(row.textContent).toContain("source unavailable · no earlier sample");
  });

  it("a failed request reads in plain words; the status only in the technical details", async () => {
    render(<EvidenceBlock symbol="BTC" fetchEvidence={() => Promise.reject(fetchError("http", "/api/pair-trading/supply/evidence", 503))} />);
    const note = await screen.findByTestId("pt-evidence-error");
    expect(shownText(note)).toContain("Supply evidence did not load: the server answered with an error.");
    expect(shownText(note)).not.toContain("/api/");
    expect(note.querySelector("details")?.textContent).toContain("503");
  });

  it("Retry on a failed load fetches once more and shows the evidence", async () => {
    const fetchEvidence = vi.fn()
      .mockRejectedValueOnce(fetchError("timeout", "/api/pair-trading/supply/evidence"))
      .mockResolvedValue(evidence());
    render(<EvidenceBlock symbol="BTC" fetchEvidence={fetchEvidence} />);
    const note = await screen.findByTestId("pt-evidence-error");
    expect(fetchEvidence).toHaveBeenCalledTimes(1);
    fireEvent.click(note.querySelector("button")!);
    await screen.findByTestId("pt-evidence-borrow-bybit-margin");
    expect(fetchEvidence).toHaveBeenCalledTimes(2);
    expect(screen.queryByTestId("pt-evidence-error")).toBeNull();
  });

  it("treasury holders: the first 10 as served, then 'Show all n' with the right n (UI-67)", async () => {
    const entries = Array.from({ length: 12 }, (_, i) => ({ name: `Holder ${i + 1}`, symbol: null, country: null,
      total_holdings: 100 - i, total_entry_value_usd: null, percentage_of_total_supply: null }));
    mount(evidence({ treasury: [holding({ entries })] }));
    const block = await screen.findByTestId("pt-evidence-treasury-companies");
    const names = () => [...block.querySelectorAll("tbody tr td:first-child")].map((td) => td.textContent);
    expect(names()).toEqual(entries.slice(0, 10).map((e) => e.name));
    const all = screen.getByTestId("pt-evidence-treasury-all-companies");
    expect(all.textContent).toBe("Show all 12");
    fireEvent.click(all);
    expect(names()).toEqual(entries.map((e) => e.name));
    expect(screen.queryByTestId("pt-evidence-treasury-all-companies")).toBeNull();
  });

  it("ten or fewer holders show no 'Show all'", async () => {
    mount(evidence());
    await screen.findByTestId("pt-evidence-treasury-companies");
    expect(screen.queryByTestId("pt-evidence-treasury-all-companies")).toBeNull();
  });
});
