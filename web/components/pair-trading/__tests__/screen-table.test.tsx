// PT-UI-2b2 step 2: the Screen table's groups and pinned columns (UI-11, UI-13, UI-15; P2b2-3 to P2b2-5). Chips and
// keys 1 to 4 write `pt_cols` (the default omitted); the pinned coin and sparkline stay; the sort stays; the since
// cell places the served change on the served distribution; the sparkline breaks at nulls and dots a lone value.
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { Suspense } from "react";
import { CoinTable } from "@/components/pair-trading/coins/CoinTable";
import { UniverseProvider } from "@/components/pair-trading/coins/UniverseProvider";
import { ScreenProvider } from "@/components/pair-trading/screen/ScreenProvider";
import { SectionKeys } from "@/components/pair-trading/shared/SectionKeys";
import { identityResponse, universeResponse } from "@/components/pair-trading/__tests__/fixtures";
import type { ScreenLine, ScreenResponse } from "@/lib/types/pair-trading/screen";

const nav = vi.hoisted(() => ({ query: "", replace: vi.fn(), push: vi.fn() }));
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(nav.query),
  usePathname: () => "/pair-trading",
  useRouter: () => ({ replace: nav.replace, push: nav.push }),
}));
vi.mock("@/lib/api/pair-trading/universe", () => ({
  fetchIdentity: () => Promise.resolve(identityResponse()),
  fetchSection: vi.fn(),
  fetchUniverse: vi.fn(),
}));

const TIMES = ["2026-11-01T00:00:00Z", "2026-11-01T01:00:00Z", "2026-11-01T02:00:00Z", "2026-11-01T03:00:00Z"];
const PROV = { source_id: "binance-usdm", source_label: "Binance USD-M", venue: null, observed_at: TIMES[3],
  fetched_at: null, unit: null, quote: "USDT", fx_source_id: null, fx_observed_at: null };

function ln(symbol: string, values: (number | null)[], extra: Partial<ScreenLine> = {}): ScreenLine {
  return { coin_id: symbol.toLowerCase(), symbol, values, state: "ok", reason: "", quote: "USDT", source_id: "binance-usdm",
    market: `${symbol}USDT`, fx_source_id: null, own_start: null, first_bar: TIMES[0], unavailable_since: null,
    observed_at: TIMES[3], is_btc_reference: false, ...extra };
}

function screenData(): ScreenResponse {
  const lines = [ln("SHIB", [0, 0.05, null, 0.2]), ln("PUMP", [0, null, 0.1, null]), ln("POL", [0, 0.01, 0.02, -0.1]),
    ln("MNT", [0, 0, 0, 0], { is_btc_reference: true }), ln("QZX", [null, null, null, null], { state: "no-market-data-source" })];
  const row = (l: ScreenLine) => {
    const v = [...l.values].reverse().find((x) => x !== null) ?? null;
    return { coin_id: l.coin_id, symbol: l.symbol, at: TIMES[3],
      change: { value: v, state: "ok" as const, reason: "", prov: PROV, unavailable_since: null } };
  };
  return {
    generated_at: "2026-11-18T12:30:00Z", sources: [], tf: "1h", mode: "usd", times: TIMES, lines,
    anchor_resolved: { instant: TIMES[0], kind: "month", requested: "month", rounded: false, tf: "1h" },
    list: lines.slice(0, 4).map(row), own_start_list: [],
    coverage: { shown: 4, hidden: 0, unavailable: 1, total: 5 }, unavailable_by_state: { "no-market-data-source": 1 },
    universe_as_of: "2026-11-16", btc_series: "btc-reference",
    distribution: { change: { min: -0.1, q25: -0.1, median: 0.05, q75: 0.1, max: 0.2, n: 3 } },
  };
}

function tree() {
  return (
    <UniverseProvider fetchData={() => Promise.resolve(universeResponse())}>
      <Suspense fallback={null}>
        <SectionKeys>
          <ScreenProvider fetchData={() => Promise.resolve(screenData())}>
            <CoinTable />
          </ScreenProvider>
        </SectionKeys>
      </Suspense>
    </UniverseProvider>
  );
}

beforeEach(() => {
  nav.query = "";
  nav.replace.mockReset();
  localStorage.clear();
});

describe("Screen table: groups and pinned columns", () => {
  it("chips write pt_cols and keep every other key; the default group is not written (P2b2-3)", async () => {
    nav.query = "long=SHIB";
    render(tree());
    await screen.findByTestId("pt-since-SHIB");
    expect(screen.getByTestId("pt-cols-1")).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(screen.getByTestId("pt-cols-3"));
    expect(nav.replace).toHaveBeenLastCalledWith("/pair-trading?long=SHIB&pt_cols=3", { scroll: false });
  });

  it("choosing group 1 from another group clears pt_cols", async () => {
    nav.query = "pt_cols=2";
    render(tree());
    await screen.findByTestId("pt-coin-table");
    fireEvent.click(screen.getByTestId("pt-cols-1"));
    expect(nav.replace).toHaveBeenLastCalledWith("/pair-trading", { scroll: false });
  });

  it("keys 1 to 4 switch the group; they idle in a text field (UI-11)", async () => {
    render(tree());
    await screen.findByTestId("pt-since-SHIB");
    await waitFor(() => {                                   // the key binds in an effect after the first render
      fireEvent.keyDown(document.body, { key: "4" });
      expect(nav.replace).toHaveBeenLastCalledWith("/pair-trading?pt_cols=4", { scroll: false });
    });
    const input = document.createElement("input");
    document.body.appendChild(input);
    nav.replace.mockReset();
    fireEvent.keyDown(input, { key: "2" });
    expect(nav.replace).not.toHaveBeenCalled();
    input.remove();
  });

  it("the pinned coin and sparkline stay in every group, and the sort stays (UI-11)", async () => {
    const view = render(tree());
    await screen.findByTestId("pt-since-SHIB");
    fireEvent.click(screen.getByTestId("pt-sort-since"));
    const order = () => within(screen.getByTestId("pt-coin-table")).getAllByTestId(/^pt-coin-row-/)
      .map((r) => r.dataset.ptSymbol);
    const sorted = order();
    for (const g of ["2", "3", "4"]) {
      nav.query = `pt_cols=${g}`;
      view.rerender(tree());
      expect(screen.getByTestId("pt-detail-SHIB")).toBeInTheDocument();
      expect(screen.getByTestId("pt-spark-SHIB")).toBeInTheDocument();
      expect(screen.getByTestId("pt-choose-long-SHIB")).toBeInTheDocument();
      expect(screen.queryByTestId("pt-since-SHIB")).toBeNull();
      expect(order()).toEqual(sorted);
      expect(screen.getByTestId("pt-list-order").textContent).toContain("sorted by Since anchor");
    }
  });

  it("the since cell places the served change on the served distribution; BTC gets no track (UI-13)", async () => {
    render(tree());
    await screen.findByTestId("pt-track-since-SHIB-dot");
    expect(screen.getByTestId("pt-track-since-SHIB-value").textContent).toBe("+20.00%");
    expect(screen.getByTestId("pt-since-SHIB").textContent).toContain("of 3 coins");
    const label = within(screen.getByTestId("pt-since-SHIB")).getByRole("img").getAttribute("aria-label")!;
    expect(label).toContain("across 3: lowest -10.00%, quarter -10.00%, median +5.00%, three quarters +10.00%, highest +20.00%");
    expect(screen.queryByTestId("pt-track-since-MNT-dot")).toBeNull();
  });

  it("the sparkline breaks at nulls, dots a lone value and states its shared scale (UI-15)", async () => {
    render(tree());
    const shib = await screen.findByTestId("pt-spark-line-SHIB");
    expect(shib.querySelectorAll("path")).toHaveLength(1);             // 0, 0.05 | null | 0.2 alone
    expect(shib.querySelectorAll("circle")).toHaveLength(1);
    const pump = screen.getByTestId("pt-spark-line-PUMP");
    expect(pump.querySelectorAll("path")).toHaveLength(0);              // 0 | null | 0.1 | null: two lone values
    expect(pump.querySelectorAll("circle")).toHaveLength(2);
    expect(screen.getByTestId("pt-spark-head").textContent).toBe("Since anchor, -10% to +20%");
    expect(screen.getByTestId("pt-spark-QZX").textContent).toBe("no market data source");
  });
});
