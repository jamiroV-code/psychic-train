import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { CoinDetail } from "@/components/pair-trading/coin/CoinDetail";
import { SectionNav } from "@/components/pair-trading/SectionNav";
import { SectionStatus } from "@/components/pair-trading/status/SectionStatus";
import { ValueCell } from "@/components/pair-trading/ValueCell";
import { forbiddenIn, identityResponse, sectionResponse } from "@/components/pair-trading/__tests__/fixtures";

vi.mock("next/navigation", () => ({ usePathname: () => "/pair-trading", useSearchParams: () => new URLSearchParams("") }));

describe("SectionStatus", () => {
  it("shows count, list date and one row per source with state and dates", async () => {
    const { container } = render(<SectionStatus fetchData={() => Promise.resolve(sectionResponse())} />);
    expect((await screen.findByTestId("pt-count")).textContent).toBe("5");
    expect(screen.getByTestId("pt-list-date").textContent).toBe("2026-11-16");
    const row = screen.getByTestId("pt-status-row-binance-usdm");
    expect(row.textContent).toContain("unavailable");
    expect(row.textContent).toContain("2026-11-17 05:00 UTC");
    expect(row.textContent).toContain("2026-11-17 05:30 UTC");
    expect(screen.getByTestId("pt-status-row-hyperliquid-perp").textContent).toContain("not approved");
    expect(forbiddenIn(container)).toEqual([]);
  });

  it("missing list date and count read the state phrase, never a bare 0", async () => {
    const data = sectionResponse();
    data.universe_as_of = { value: null, state: "missing", reason: "no universe rows", prov: null,
                            unavailable_since: null };
    data.eligible_count = { value: null, state: "missing", reason: "no universe rows", prov: null,
                            unavailable_since: null };
    render(<SectionStatus fetchData={() => Promise.resolve(data)} />);
    expect((await screen.findByTestId("pt-list-date")).textContent).toBe("missing");
    expect(screen.getByTestId("pt-count").textContent).toBe("missing");
  });

  it("a failed request says so", async () => {
    render(<SectionStatus fetchData={() => Promise.reject(new Error("API request failed -> 500"))} />);
    expect((await screen.findByTestId("pt-section-error")).textContent).toContain("500");
  });
});

describe("SectionNav", () => {
  it("renders the built views (Screen and Pair)", () => {
    render(<SectionNav />);
    const links = screen.getByTestId("pt-section-nav").querySelectorAll("a");
    expect([...links].map((a) => a.textContent)).toEqual(["Screen", "Pair", "Timeline"]);
    expect(links[0].getAttribute("aria-current")).toBe("page");
  });

  it("renders links once a second view is built", () => {
    render(<SectionNav views={[{ id: "a", href: "/pair-trading", label: "Coins" },
                               { id: "b", href: "/pair-trading/pair", label: "Pair" }]} />);
    expect(screen.getByTestId("pt-section-nav").querySelectorAll("a")).toHaveLength(2);
  });
});

describe("CoinDetail", () => {
  it("shows evidence, listing-start basis and lineage; closes", async () => {
    const onClose = vi.fn();
    const { container } = render(
      <CoinDetail symbol="POL" onClose={onClose} fetchData={() => Promise.resolve(identityResponse())} />);
    const table = await screen.findByTestId("pt-coin-detail-markets");
    expect(table.textContent).toContain("venue-announcement · fixture notice · 2026-11-17");
    expect(table.textContent).toContain("2024-09-13T10:00:00Z (venue-announcement)");
    expect(table.textContent).toContain("basis unknown");
    expect(screen.getByTestId("pt-coin-detail-row-0").textContent).toContain("POLUSDT");
    const legacy = screen.getByTestId("pt-coin-detail-row-1").textContent ?? "";
    expect(legacy).toContain("legacy");
    expect(legacy).toContain("withheld until verified");
    expect(legacy).not.toContain("MATICUSDT");
    const unverified = screen.getByTestId("pt-coin-detail-row-2").textContent ?? "";
    expect(unverified).toContain("not verified");
    expect(unverified).not.toMatch(/\b1000\b/);
    expect(unverified).toContain("multiplier read from base-asset spelling; needs announcement");
    expect(screen.getByTestId("pt-coin-detail-lineage").textContent).toContain("Renamed from MATIC");
    expect(forbiddenIn(container)).toEqual([]);
    fireEvent.click(screen.getByText("Close"));
    expect(onClose).toHaveBeenCalled();
  });

  it("a coin with no rows says no market data source; a redenomination without ratio says so", async () => {
    const data = identityResponse();
    data.markets = [];
    data.lineage = [{ prior_symbol: "MKR", change: "redenomination", ratio: null, effective_date: null,
                      evidence: { method: null, ref: "fixture", checked_at: null } }];
    render(<CoinDetail symbol="SKY" onClose={() => {}} fetchData={() => Promise.resolve(data)} />);
    expect((await screen.findByTestId("pt-coin-detail-no-rows")).textContent).toContain("no market data source");
    expect(screen.getByTestId("pt-coin-detail-lineage").textContent).toContain(
      "ratio not recorded, earlier history is identity unverified");
  });
});

describe("ValueCell", () => {
  it("shows the value or the state phrase", () => {
    render(<ValueCell testId="v" value={{ value: null, state: "conversion-unavailable", reason: "", prov: null,
                                          unavailable_since: null }} />);
    expect(screen.getByTestId("v").textContent).toBe("conversion unavailable");
  });
});
