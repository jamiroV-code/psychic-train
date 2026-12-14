import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { SupplyBlock } from "@/components/pair-trading/supply/SupplyBlock";
import { fetchError, forbiddenIn, shownText } from "@/components/pair-trading/__tests__/fixtures";
import type { Provenance, Sourced } from "@/lib/types/pair-trading/common";
import type {
  CurationReason,
  SupplyRevisionsResponse,
  SupplyUnlocksResponse,
  UnlockEvent,
} from "@/lib/types/pair-trading/supply";

const SUPPLY_PROV: Provenance = {
  source_id: "coingecko-supply", source_label: "CoinGecko markets", venue: null,
  observed_at: "2026-11-30T10:00:00Z", fetched_at: null, unit: "percent", quote: null, fx_source_id: null,
  fx_observed_at: null,
};
const PRICE_PROV: Provenance = { ...SUPPLY_PROV, source_id: "binance-spot", source_label: "Binance spot", venue: "Binance spot",
                     observed_at: "2026-12-01T00:00:00Z", unit: "USD", quote: "USDT", fx_source_id: "kraken-spot" };

const ok = (value: number, prov = SUPPLY_PROV): Sourced<number> =>
  ({ value, state: "ok", reason: "", prov, unavailable_since: null });
const gone = (reason: string, state: Sourced<number>["state"] = "unavailable-input"): Sourced<number> =>
  ({ value: null, state, reason, prov: null, unavailable_since: null });

function ev(over: Partial<UnlockEvent> = {}): UnlockEvent {
  return {
    id: "q:team", coin_id: "q", event_id: "team", kind: "one-off", kind_text: "one-off", date: "2026-12-20",
    date_precision: "day", end: null, tokens: "10000000", tokens_per_year: null, tokens_derivation: "stated",
    recipient_label: "Team and advisors", source_url: "https://docs.q.test/tokenomics", source_published_on: null,
    checked_at: "2026-11-20", schedule_recorded_on: "2026-11-28", reconstructed_from: null,
    treasury_transfer: null, relocked: null, flag_basis: null, flag_source_url: null,
    pct_circulating: ok(2.5), pct_max_supply: ok(1), usd_value: ok(19_980_000, PRICE_PROV),
    usd_vs_average_daily_volume: ok(0.33298, PRICE_PROV),
    inputs: { supply_date: "2026-11-30", price_usd: 1.998, price_date: "2026-11-30", venue: "Binance spot",
              window_start: "2026-10-31", window_end: "2026-11-29", days_used: 30 },
    ...over,
  };
}

function unlocks(over: Partial<SupplyUnlocksResponse> = {}): SupplyUnlocksResponse {
  return {
    coin_id: "q", symbol: "QZX", generated_at: "2026-12-01T06:00:00Z", sources: [], chart_health: null,
    curation: { reason: "has-schedule", status: "has-schedule", review_status: "approved", approved_on: "2026-11-26",
                batch: "B01", checked_at: "2026-11-20" },
    coverage: { state: "has-schedule", covered_from: "2026-12-20", covered_to: "2027-03-31", prov: SUPPLY_PROV },
    schedule_recorded_on: "2026-11-28", reconstructed_from: "2026-11-27",
    events: [
      ev(),
      ev({ id: "q:step", event_id: "step", kind: "step-change", kind_text: "step-change", tokens: null,
           tokens_per_year: "5000000", pct_circulating: gone("circulating supply missing"),
           inputs: { ...ev().inputs } }),
      ev({ id: "q:pub", event_id: "pub", kind: null, kind_text: "as-published", treasury_transfer: true,
           flag_basis: "project-statement", flag_source_url: "https://q.test/blog/treasury",
           usd_value: gone("no conversion bar on 2026-11-30"), usd_vs_average_daily_volume: gone("1 day missing") }),
      ev({ id: "q:old", event_id: "old", date: "2026-11-01", reconstructed_from: "2026-11-27", relocked: false,
           flag_basis: "project-statement", flag_source_url: "https://q.test/blog/relock" }),
    ],
    emission_rates: [],
    rate_rows: [],
    unclassified: 1,
    ...over,
  };
}

function revisions(): SupplyRevisionsResponse {
  const v = (tokens: string, date: string) => ({ date, date_precision: "day", end: null, tokens,
    tokens_per_year: null, rate_percent: null, rate_base: null, stated_base_amount: null });
  return {
    coin_id: "q", symbol: "QZX", generated_at: "2026-12-01T06:00:00Z", sources: [], chart_health: null,
    first_effective_on: "2026-11-27", last_archive_on: "2026-12-07",
    revisions: [
      { id: "q:a", event_id: "a", change: "moved", first_seen_on: "2026-11-28", earlier_on: "2026-11-27",
        earlier: v("1", "2026-12-10"), later: v("1", "2026-12-24"), later_checked_at: "2026-11-27", gap_days: 0 },
      { id: "q:b", event_id: "b", change: "resized", first_seen_on: "2026-12-07", earlier_on: "2026-11-28",
        earlier: v("100", "2027-01-01"), later: v("140", "2027-01-01"), later_checked_at: null, gap_days: 8 },
      { id: "q:c", event_id: "c", change: "added", first_seen_on: "2026-11-28", earlier_on: "2026-11-27",
        earlier: null, later: v("5", "2027-02-01"), later_checked_at: "2026-11-27", gap_days: 0 },
      { id: "q:d", event_id: "d", change: "removed", first_seen_on: "2026-11-28", earlier_on: "2026-11-27",
        earlier: v("7", "2027-03-01"), later: null, later_checked_at: null, gap_days: 0 },
    ],
    gaps: [{ kind: "archive_gap", start: "2026-11-29", end: "2026-12-06", days: 8 },
           { kind: "not_effective", start: "2026-12-08", end: "2026-12-08", days: 1 }],
  };
}

async function show(u: SupplyUnlocksResponse, r: SupplyRevisionsResponse = revisions()) {
  const out = render(<SupplyBlock symbol="QZX" fetchUnlocks={() => Promise.resolve(u)}
                                  fetchRevisions={() => Promise.resolve(r)} />);
  await screen.findByTestId("pt-supply-unlocks");
  return out;
}

describe("SupplyBlock", () => {
  it("tells each kind apart, the as-published case counted as unclassified", async () => {
    await show(unlocks());
    expect(screen.getByTestId("pt-supply-kind-q:team").textContent).toBe("one-off release");
    expect(screen.getByTestId("pt-supply-kind-q:step").textContent).toBe("step change");
    expect(screen.getByTestId("pt-supply-kind-q:pub").textContent).toBe("as published");
    expect(screen.getByTestId("pt-supply-unclassified").textContent).toContain("1 event shown as published");
    expect(screen.getByTestId("pt-supply-tokens-q:step").textContent).toBe("5,000,000 per year");
  });

  it("shows each measure under its own name, ok with source and date, missing with its state", async () => {
    await show(unlocks());
    expect(screen.getByTestId("pt-supply-m-q:team-pct_circulating").textContent).toContain("2.500%");
    expect(screen.getByTestId("pt-supply-m-q:team-pct_circulating").textContent).toContain("via CoinGecko 2026-11-30");
    expect(screen.getByTestId("pt-supply-m-q:team-usd_value").textContent).toContain("US$19,980,000");
    expect(screen.getByTestId("pt-supply-m-q:team-usd_value").textContent).toContain("Binance spot close 2026-11-30");
    expect(screen.getByTestId("pt-supply-m-q:team-usd_vs_average_daily_volume").textContent)
      .toContain("0.333 × 30-day average daily volume");
    const step = screen.getByTestId("pt-supply-m-q:step-pct_circulating");
    expect(step.getAttribute("data-state")).toBe("unavailable-input");
    expect(step.textContent).toBe("input unavailable: circulating supply missing");
    expect(screen.getByTestId("pt-supply-m-q:pub-usd_vs_average_daily_volume").textContent).toContain("1 day missing");
    expect(screen.getByTestId("pt-supply-m-q:step-pct_max_supply").textContent).toContain("1.000%");
  });

  it("shows flags with their basis and link and the reconstructed label", async () => {
    await show(unlocks());
    expect(screen.getByTestId("pt-supply-flags-q:pub").textContent).toContain("treasury transfer: yes");
    expect(screen.getByTestId("pt-supply-flags-q:old").textContent).toContain("re-locked: no");
    expect(screen.getByTestId("pt-supply-flags-q:team").textContent).toBe("none stated");
    expect(screen.getByTestId("pt-supply-reconstructed-q:old").textContent)
      .toBe("reconstructed from the schedule as published on 2026-11-27");
    expect(screen.queryByTestId("pt-supply-reconstructed-q:team")).toBeNull();
    expect(screen.getByTestId("pt-supply-recipient-q:team").hasAttribute("data-source-text")).toBe(true);
  });

  it.each<[CurationReason, string]>([
    ["no-schedule-published", "no unlock schedule published by the project (checked 2026-11-20)"],
    ["not-yet-researched", "not yet researched"],
    ["awaiting-review", "awaiting review"],
    ["no-file", "no schedule file for this coin"],
  ])("reads no unlock schedule in the source with the reason %s", async (reason, phrase) => {
    await show(unlocks({ events: [], unclassified: 0, schedule_recorded_on: null, reconstructed_from: null,
                         curation: { ...unlocks().curation, reason },
                         coverage: { ...unlocks().coverage, state: "no-schedule-in-source" } }));
    const line = screen.getByTestId("pt-supply-curation");
    expect(line.textContent).toBe(`no unlock schedule in the source: ${phrase}`);
    expect(screen.queryByTestId("pt-supply-events")).toBeNull();
  });

  it("states a zero-event entry and shows its yearly rows labelled per year", async () => {
    const base = ev();
    await show(unlocks({
      events: [], unclassified: 0, coverage: { ...unlocks().coverage, state: "zero-events" },
      curation: { ...unlocks().curation, reason: "continuous-emission" },
      emission_rates: [{ id: "q:iss", coin_id: "q", event_id: "iss", tokens_per_year: "1000000", start: "2020-01-01",
                         end: null, rate_basis: "block reward", recipient_label: "Miners",
                         source_url: "https://q.test/iss", checked_at: "2026-11-20", schedule_recorded_on: "2026-11-28",
                         pct_circulating: base.pct_circulating, pct_max_supply: base.pct_max_supply,
                         usd_value: base.usd_value, usd_vs_average_daily_volume: base.usd_vs_average_daily_volume,
                         inputs: base.inputs }],
    }));
    expect(screen.getByTestId("pt-supply-curation").textContent).toContain("no dated unlock event");
    expect(screen.getByTestId("pt-supply-rate-q:iss").textContent).toContain("1,000,000 per year");
    expect(screen.getByTestId("pt-supply-rate-q:iss").textContent).toContain("2.500% per year");
  });

  it("lists each revision kind with earlier and later value and the archive gap by name", async () => {
    const { container } = await show(unlocks());
    await screen.findByTestId("pt-supply-revisions");
    expect(screen.getByTestId("pt-supply-rev-q:a-moved").textContent)
      .toContain("date changed · first seen 2026-11-28 · 2026-12-10 → 2026-12-24");
    expect(screen.getByTestId("pt-supply-rev-q:b-resized").textContent).toContain("100 → 140");
    expect(screen.getByTestId("pt-supply-rev-q:b-resized").textContent).toContain("after 8 days without archive");
    expect(screen.getByTestId("pt-supply-rev-q:c-added").textContent).toContain("added");
    expect(screen.getByTestId("pt-supply-rev-q:d-removed").textContent).toContain("removed");
    const gap = screen.getByTestId("pt-supply-gap-2026-11-29");
    expect(gap.getAttribute("data-kind")).toBe("archive_gap");
    expect(gap.textContent).toBe("archive gap: 2026-11-29 to 2026-12-06 (8 days, not filled)");
    expect(screen.getByTestId("pt-supply-gap-2026-12-08").textContent).toContain("entry not effective");
    expect(screen.getByTestId("pt-supply-last-archive").textContent).toBe("Archive read through 2026-12-07; later days are not compared.");
    expect(container.textContent).not.toMatch(/countdown|expected move/i);
  });

  it("keeps the last data with a dated note when an update fails", async () => {
    let calls = 0;
    const fetchUnlocks = () => (calls++ === 0 ? Promise.resolve(unlocks())
      : Promise.reject(fetchError("http", "/api/pair-trading/supply/unlocks", 500)));
    const { rerender } = render(<SupplyBlock symbol="QZX" fetchUnlocks={fetchUnlocks}
                                             fetchRevisions={() => Promise.resolve(revisions())} />);
    await screen.findByTestId("pt-supply-unlocks");
    rerender(<SupplyBlock symbol="QZX" fetchUnlocks={fetchUnlocks} fetchRevisions={() => Promise.resolve(revisions())}
                          reloadKey={1} />);
    const note = await screen.findByTestId("pt-supply-error");
    expect(shownText(note)).toContain("Unlock data did not load: the server answered with an error.");
    expect(shownText(note)).toContain("Showing the data loaded at 2026-12-01 06:00 UTC.");
    expect(screen.getByTestId("pt-supply-unlocks")).toBeTruthy();
  });

  it("shows the error alone when nothing was loaded", async () => {
    render(<SupplyBlock symbol="QZX" fetchUnlocks={() => Promise.reject(fetchError("http", "/x", 404))}
                        fetchRevisions={() => Promise.reject(fetchError("http", "/x", 404))} />);
    await waitFor(() => expect(screen.getByTestId("pt-supply-error").querySelector("details")?.textContent).toContain("404"));
  });

  it("Retry on a failed load fetches once more and shows the unlocks", async () => {
    const fetchUnlocks = vi.fn()
      .mockRejectedValueOnce(fetchError("network", "/api/pair-trading/supply/unlocks"))
      .mockResolvedValue(unlocks());
    render(<SupplyBlock symbol="QZX" fetchUnlocks={fetchUnlocks}
                        fetchRevisions={() => Promise.resolve(revisions())} />);
    const note = await screen.findByTestId("pt-supply-error");
    expect(fetchUnlocks).toHaveBeenCalledTimes(1);
    fireEvent.click(note.querySelector("button")!);
    await screen.findByTestId("pt-supply-unlocks");
    expect(fetchUnlocks).toHaveBeenCalledTimes(2);
    expect(screen.queryByTestId("pt-supply-error")).toBeNull();
  });

  it("renders no listed word outside source-text elements", async () => {
    const u = unlocks();
    u.events[0].recipient_label = "Reserve for selling programs";
    const { container } = await show(u);
    await screen.findByTestId("pt-supply-revisions");
    expect(screen.getByTestId("pt-supply-recipient-q:team").textContent).toContain("selling");
    expect(forbiddenIn(container)).toEqual([]);
  });

  it("mounts the supply evidence block for the same coin (Phase 06 Stage 2b)", async () => {
    const asked: string[] = [];
    render(<SupplyBlock symbol="QZX" fetchUnlocks={() => Promise.resolve(unlocks())}
                        fetchRevisions={() => Promise.resolve(revisions())}
                        fetchEvidence={(s) => { asked.push(s); return Promise.reject(new Error("API -> 503")); }} />);
    expect(await screen.findByTestId("pt-evidence-block")).toBeTruthy();
    expect(asked).toEqual(["QZX"]);
  });
});
