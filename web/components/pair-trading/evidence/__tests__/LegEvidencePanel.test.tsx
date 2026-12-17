import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { LegEvidencePanel, type Q4SlotProps } from "@/components/pair-trading/evidence/LegEvidencePanel";
import { forbiddenIn } from "@/components/pair-trading/__tests__/fixtures";
import { LISTING, UNLOCK_DAY, cov, row } from "@/components/pair-trading/timeline/__tests__/fixtures";
import type { EvidenceResponse, LegEvidence } from "@/lib/types/pair-trading/timeline";
import type { BorrowSample, UnlockEvent } from "@/lib/types/pair-trading/supply";
import type { Sourced } from "@/lib/types/pair-trading/common";

const nav = vi.hoisted(() => ({ query: "long=PEPE&short=SHIB", replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(nav.query),
  usePathname: () => "/pair-trading/pair",
  useRouter: () => ({ replace: nav.replace }),
}));

const MISSING: Sourced<number> = { value: null, state: "unavailable-input", reason: "", prov: null, unavailable_since: null };
const UNLOCK = {
  id: "pepe:e1", coin_id: "pepe", event_id: "e1", kind: "one-off", kind_text: "one-off", date: "2026-12-20",
  date_precision: "day", end: null, tokens: "1000000", tokens_per_year: null, tokens_derivation: "stated",
  recipient_label: "Team selling desk", source_url: "https://docs.example/pepe", source_published_on: null,
  checked_at: "2026-12-01", schedule_recorded_on: "2026-12-08", reconstructed_from: null, treasury_transfer: null,
  relocked: null, flag_basis: null, flag_source_url: null,
  pct_circulating: { value: 0.42, state: "ok", reason: "", prov: null, unavailable_since: null },
  pct_max_supply: MISSING, usd_value: MISSING, usd_vs_average_daily_volume: MISSING, inputs: {},
} as unknown as UnlockEvent;
const BORROW: BorrowSample = {
  venue_id: "bybit-margin", label: "Bybit hourly borrow rate (No VIP)", cap_label: "per-account borrow cap", state: "ok",
  reason: null, sample_date: "2026-12-08", fetched_at: "2026-12-08T12:00:00Z", last_good_date: null, borrowable: true,
  hourly_borrow_rate: 0.0000015, per_account_borrow_cap: 3,
};

function leg(side: "long" | "short", over: Partial<LegEvidence> = {}): LegEvidence {
  const id = side === "long" ? "pepe" : "shiba-inu";
  const sym = side === "long" ? "PEPE" : "SHIB";
  return {
    side, coin_id: id, symbol: sym,
    unlocks: { items: side === "long" ? [UNLOCK] : [], state: side === "long" ? "ok" : "not-covered",
               reason: side === "long" ? null : "no-unlock-schedule-in-source", sources: ["curated-unlock-schedules"] },
    headlines: { items: side === "long" ? [{
      id: "h1", lane: "exchange-announcement", publisher_id: "bybit-announcements", publisher_label: "Bybit",
      title: "PEPE bearish listing notice", summary: null, source_state: null, url: "https://b.example/h1",
      published_at: "2026-12-08T10:00:00Z", first_seen_at: "2026-12-08T10:00:00Z", coins: [], story_id: "h1",
      other_source_count: 0, is_roundup: false, event_type: "listing", scope: "coin", scheduled_for: null, starts_at: null,
      ends_at: null, pair_scope: null }] : [],
                 state: "ok", reason: side === "long" ? null : "no-headlines-in-period", period_start: "2026-12-02T12:00:00Z",
                 period_end: "2026-12-09T12:00:00Z", sources: ["bybit-announcements"] },
    supply: { borrow: [side === "long" ? BORROW : { ...BORROW, state: "not-covered", borrowable: null, hourly_borrow_rate: null,
                                                     per_account_borrow_cap: null }],
              treasury: [], not_built: [], state: side === "long" ? "ok" : "not-covered",
              reason: side === "long" ? null : "not-covered", sources: ["bybit-margin"] },
    narrative: { items: side === "long" ? [{ id: "memes", name: "Memes", primary: true }] : [], state: "ok",
                 reason: side === "long" ? null : "unassigned", sources: ["attention-narratives"] },
    dated_events: {
      row: side === "long" ? row(id, sym, [LISTING, UNLOCK_DAY], "long")
        : row(id, sym, [], "short", [cov("unlock", { state: "not-covered", note: "no-unlock-schedule-in-source", covered_from: null, covered_to: null }),
                                    cov("listing", { note: "no-event-in-range" })]),
      window_start: "2026-12-01", window_end: "2027-03-01", state: "ok",
      reason: side === "long" ? null : "no-dated-event-in-window", sources: [],
    },
    ...over,
  };
}

const DATA: EvidenceResponse = { legs: [leg("long"), leg("short")], generated_at: "2026-12-09T12:00:00Z", sources: [],
                                 chart_health: { state: "current", reasons: [] } };

let calls: [string, string][] = [];
const mount = (data: EvidenceResponse = DATA) =>
  render(<LegEvidencePanel fetchEvidence={(l, s) => { calls.push([l, s]); return Promise.resolve(data); }} />);

beforeEach(() => {
  nav.query = "long=PEPE&short=SHIB";
  calls = [];
});

describe("LegEvidencePanel", () => {
  it("shows five blocks per leg; three lists are one line with a count and a link to their tab (one home per list)", async () => {
    mount();
    const long = await screen.findByTestId("pt-leg-evidence-long");
    expect(calls).toEqual([["PEPE", "SHIB"]]);
    for (const b of ["unlocks", "headlines", "supply", "narrative", "dated"]) {
      expect(within(long).getByTestId(`pt-leg-evidence-long-${b}`)).toBeInTheDocument();
    }
    const line = (b: string) => within(long).getByTestId(`pt-leg-evidence-long-${b}-count`);
    expect(line("unlocks").textContent).toBe("1 upcoming unlock · in the Supply tab");
    expect(within(long).getByTestId("pt-leg-evidence-long-unlocks-next")).toHaveTextContent("next 2026-12-20");
    expect(line("headlines").textContent).toMatch(/^\d+ tagged headlines? · in the Headlines tab$/);
    expect(line("supply").textContent).toMatch(/^\d+ supply evidence items? · in the Supply tab$/);
    expect(within(long).getByTestId("pt-leg-evidence-long-headlines-link").getAttribute("href"))
      .toBe("/pair-trading/pair?long=PEPE&short=SHIB&pt_ev=headlines#pt-evidence");
    expect(within(long).getByTestId("pt-leg-evidence-long-supply-link").getAttribute("href"))
      .toBe("/pair-trading/pair?long=PEPE&short=SHIB&pt_ev=supply#pt-evidence");
    // The lists themselves live in their tabs only: no item title, no borrow row here.
    expect(long.querySelectorAll("li")).toHaveLength(0);
    expect(within(long).queryByTestId("pt-evidence-borrow-bybit-margin")).toBeNull();
    expect(within(long).getByTestId("pt-leg-evidence-long-narrative")).toHaveTextContent("Memes (primary)");
  });

  it("reserves the Q4 slot at 260 px and hands a slot component the fixed props (D-C-7)", async () => {
    nav.query = "long=PEPE&short=SHIB&tl_anchor=2026-12-01T00:00Z";
    const seen: Q4SlotProps[] = [];
    const Stub = (p: Q4SlotProps) => { seen.push(p); return <div data-testid="pt-q4-stub" />; };
    render(<LegEvidencePanel fetchEvidence={() => Promise.resolve(DATA)} slot={Stub} />);
    await screen.findByTestId("pt-q4-stub");
    expect(screen.getByTestId("pt-q4-slot").style.minHeight).toBe("260px");
    const p = seen.at(-1)!;
    expect(Object.keys(p).sort()).toEqual(["anchor", "long", "onAnchorChange", "range", "short"]);
    expect([p.long, p.short, p.range, p.anchor]).toEqual(["PEPE", "SHIB", { start: "2026-12-01", end: "2027-03-01" }, "2026-12-01T00:00Z"]);
    p.onAnchorChange("2026-12-05T00:00Z");
    expect(nav.replace).toHaveBeenLastCalledWith(
      "/pair-trading/pair?long=PEPE&short=SHIB&tl_anchor=2026-12-05T00:00Z", { scroll: false });
    expect(screen.queryByTestId("pt-leg-evidence-strip")).toBeNull();
  });

  it("a failed narratives source keeps the last memberships, read source unavailable since <date>", async () => {
    const down = leg("long", { narrative: { items: [{ id: "memes", name: "Memes", primary: true }],
      state: "source-unavailable", reason: "narrative-list-unavailable", unavailable_since: "2026-11-16T20:00:00Z",
      sources: ["attention-narratives"] } });
    mount({ ...DATA, legs: [down, leg("short")] });
    const long = await screen.findByTestId("pt-leg-evidence-long");
    expect(within(long).getByTestId("pt-leg-evidence-long-narrative")).toHaveTextContent("Memes (primary)");
    expect(within(long).getByTestId("pt-leg-evidence-long-narrative-since").textContent)
      .toBe(" (source unavailable since 2026-11-16 20:00 UTC)");
  });

  it("the uncovered leg states every block's reason, never an empty box", async () => {
    mount();
    const short = await screen.findByTestId("pt-leg-evidence-short");
    const reason = (b: string) => within(short).getByTestId(`pt-leg-evidence-short-${b}-reason`).textContent;
    expect(reason("unlocks")).toBe("no unlock schedule in the source");
    expect(reason("headlines")).toBe("no headlines in this period (2026-12-02 12:00 UTC to 2026-12-09 12:00 UTC)");
    expect(reason("supply")).toBe("not covered");
    expect(reason("narrative")).toBe("no narrative assigned");
    expect(reason("dated")).toContain("no dated event in the window 2026-12-01 to 2027-03-01");
    expect(reason("dated")).toContain("unlock: no unlock schedule in the source");
    expect(reason("dated")).toContain("listing: no event in range");
  });

  it("draws both legs' dated events with the same swim-lane component in compact mode, with ledger rows", async () => {
    mount();
    const strip = await screen.findByTestId("pt-leg-evidence-strip");
    expect(within(strip).getByTestId("pt-tl-lanes")).toHaveClass("pt-tl-lanes--compact");
    expect(within(strip).queryByTestId("pt-tl-minimap")).toBeNull();
    expect(within(strip).queryByRole("button", { name: "30D" })).toBeNull();
    const rows = within(strip).getAllByTestId(/^pt-tl-row-[a-z]+:/).map((r) => r.dataset.pinned);
    expect(new Set(rows)).toEqual(new Set(["long", "short"]));
    expect(within(strip).getByTestId("pt-tl-mark-l-pepe")).toBeInTheDocument();
    const ledger = within(strip).getAllByTestId(/^pt-tl-ledger-row-/).map((r) => r.dataset.id);
    expect(ledger).toEqual(["l-pepe", "sui:e1"]);
    fireEvent.click(within(strip).getByTestId("pt-tl-ledger-row-l-pepe"));
    expect(within(strip).getByTestId("pt-tl-mark-l-pepe")).toHaveAttribute("aria-pressed", "true");
  });

  it("links to the Timeline with the same selection", async () => {
    nav.query = "long=PEPE&short=SHIB&narr=memes";
    mount();
    const link = await screen.findByTestId("pt-leg-evidence-timeline-link");
    expect(link).toHaveAttribute("href", "/pair-trading/timeline?long=PEPE&short=SHIB&narr=memes");
  });

  it("asks for two legs before fetching", () => {
    nav.query = "long=PEPE";
    mount();
    expect(screen.getByTestId("pt-leg-evidence-empty")).toHaveTextContent("Choose a long and a short leg");
    expect(calls).toEqual([]);
  });

  it("has ChartStatus, no CoinGecko attribution of its own and no listed word outside source text", async () => {
    const { container } = mount();
    await screen.findByTestId("pt-leg-evidence-long");
    expect(screen.getByTestId("pt-leg-evidence-status")).toBeInTheDocument();
    expect(screen.queryByText(/Powered by CoinGecko/)).toBeNull();
    expect(forbiddenIn(container)).toEqual([]);
  });
});
