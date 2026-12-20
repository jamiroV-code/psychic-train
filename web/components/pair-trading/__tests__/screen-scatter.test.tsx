// PT-UI-2b2 step 6: the Screen scatter (D-P2b2-6; UI-16, P2b2-8). Served values only, a coin with a missing value is
// counted and not drawn; brushing (drag, click, keyboard) filters the table rows; a hovered row outlines its point;
// the readout shows the coin and both values; no fitted line; the plot stage is a comparison surface.
import { beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { Suspense } from "react";
import { CoinTable } from "@/components/pair-trading/coins/CoinTable";
import { UniverseProvider } from "@/components/pair-trading/coins/UniverseProvider";
import { CoMoveProvider } from "@/components/pair-trading/co-movement/CoMoveProvider";
import { ScreenProvider } from "@/components/pair-trading/screen/ScreenProvider";
import { ScreenView } from "@/components/pair-trading/screen/ScreenView";
import { cmResponse, cmRow, gridResponse } from "@/components/pair-trading/__tests__/co-movement-fixtures";
import { identityResponse, universeResponse } from "@/components/pair-trading/__tests__/fixtures";
import type { ScreenLine, ScreenResponse } from "@/lib/types/pair-trading/screen";

const nav = vi.hoisted(() => ({ query: "", replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(nav.query),
  usePathname: () => "/pair-trading",
  useRouter: () => ({ replace: nav.replace }),
}));
vi.mock("@/lib/api/pair-trading/universe", () => ({
  fetchIdentity: () => Promise.resolve(identityResponse()),
  fetchSection: vi.fn(),
  fetchUniverse: vi.fn(),
}));
vi.mock("@/lib/island-loader", () => ({
  loadPairTradingIslands: () => Promise.resolve({
    mountPairTradingScreen: () => Object.assign(() => undefined, { update: () => undefined }),
    mountPairTradingCoMovement: () => Object.assign(() => undefined, { update: () => undefined }),
  }),
}));

// jsdom has no PointerEvent: a MouseEvent with a pointer id carries the coordinates a drag needs.
if (!("PointerEvent" in window)) {
  class TestPointerEvent extends MouseEvent {
    pointerId: number;
    constructor(type: string, init: PointerEventInit = {}) {
      super(type, init);
      this.pointerId = init.pointerId ?? 1;
    }
  }
  Object.assign(window, { PointerEvent: TestPointerEvent });
}

const TIMES = ["2026-11-01T00:00:00Z", "2026-11-01T01:00:00Z"];
const PROV = { source_id: "binance-usdm", source_label: "Binance USD-M", venue: null, observed_at: TIMES[1],
  fetched_at: null, unit: null, quote: "USDT", fx_source_id: null, fx_observed_at: null };

function screenData(): ScreenResponse {
  const change: Record<string, number | null> = { SHIB: 0.2, PUMP: -0.1, POL: 0.05, MNT: 0, QZX: null };
  const lines: ScreenLine[] = Object.entries(change).map(([symbol, v]) => ({
    coin_id: symbol.toLowerCase(), symbol, values: [0, v], state: v === null ? "no-market-data-source" : "ok", reason: "",
    quote: "USDT", source_id: "binance-usdm", market: `${symbol}USDT`, fx_source_id: null, own_start: null,
    first_bar: TIMES[0], unavailable_since: null, observed_at: TIMES[1], is_btc_reference: symbol === "MNT" }));
  return {
    generated_at: "2026-11-18T12:30:00Z", sources: [], tf: "1h", mode: "usd", times: TIMES, lines,
    anchor_resolved: { instant: TIMES[0], kind: "month", requested: "month", rounded: false, tf: "1h" },
    list: lines.filter((l) => l.state === "ok").map((l) => ({ coin_id: l.coin_id, symbol: l.symbol, at: TIMES[1],
      change: { value: l.values[1], state: "ok" as const, reason: "", prov: PROV, unavailable_since: null } })),
    own_start_list: [], coverage: { shown: 4, hidden: 0, unavailable: 1, total: 5 },
    unavailable_by_state: { "no-market-data-source": 1 }, universe_as_of: "2026-11-16", btc_series: "btc-reference",
  };
}

const cm = () => cmResponse([cmRow("SHIB", 0.9, 0.04), cmRow("PUMP", 0.2, 0.05), cmRow("POL", null, null),
  cmRow("MNT", 1, 0, { is_btc_reference: true }), cmRow("QZX", 0.5, 0.05)]);

function page() {
  return render(
    <UniverseProvider fetchData={() => Promise.resolve(universeResponse())}>
      <Suspense fallback={null}>
        <ScreenProvider fetchData={() => Promise.resolve(screenData())}>
          <CoMoveProvider fetchData={() => Promise.resolve(cm())} fetchGrid={(s) => Promise.resolve(gridResponse(s))}>
            <CoinTable chart={<ScreenView />} />
          </CoMoveProvider>
        </ScreenProvider>
      </Suspense>
    </UniverseProvider>,
  );
}

async function openScatter() {
  fireEvent.click(await screen.findByTestId("pt-scatter-toggle"));
  await waitFor(() => expect(screen.getByTestId("pt-scatter-point-SHIB")).toBeInTheDocument());
}

const rows = () => within(screen.getByTestId("pt-coin-table")).getAllByTestId(/^pt-coin-row-/).map((r) => r.dataset.ptSymbol);

beforeEach(() => {
  nav.query = "long=SHIB&short=PUMP";
  nav.replace.mockReset();
});

describe("Screen scatter", () => {
  it("is closed by default; open, it places served values only and counts the coins it cannot draw", async () => {
    page();
    expect(await screen.findByTestId("pt-scatter-toggle")).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByTestId("pt-scatter")).toBeNull();
    await openScatter();
    expect(screen.getByTestId("pt-scatter-x")).toHaveValue("corr");
    expect(screen.getByTestId("pt-scatter-y")).toHaveValue("since");
    // POL has no correlation, QZX no change: neither is drawn; the other three are (MNT, the reference, included)
    expect(screen.queryByTestId("pt-scatter-point-POL")).toBeNull();
    expect(screen.queryByTestId("pt-scatter-point-QZX")).toBeNull();
    expect(screen.getByTestId("pt-scatter-not-drawn").textContent).toBe("2 not drawn");
    const x = (s: string) => Number(screen.getByTestId(`pt-scatter-point-${s}`).getAttribute("cx"));
    expect(x("PUMP")).toBeLessThan(x("SHIB"));                       // 0.2 < 0.9 < 1.0: positions follow the values
    expect(x("SHIB")).toBeLessThan(x("MNT"));
    const plot = screen.getByTestId("pt-scatter-plot");
    expect(plot.querySelectorAll("path, polyline")).toHaveLength(0);  // no fitted line
    expect(plot.querySelectorAll("line:not(.pt-scatter__grid)")).toHaveLength(2);  // the two axes; the rest is the grid
    expect(screen.getByTestId("pt-scatter-host")).toHaveAttribute("data-board-surface", "comparison");
  });

  it("legs carry their inks and edges", async () => {
    page();
    await openScatter();
    const shib = screen.getByTestId("pt-scatter-point-SHIB");
    const pump = screen.getByTestId("pt-scatter-point-PUMP");
    expect([shib.dataset.leg, pump.dataset.leg]).toEqual(["long", "short"]);
    expect(shib.style.fill).toBe("var(--series-1)");
    expect(pump.style.strokeDasharray).toBe("2 2");
    expect(screen.getByTestId("pt-scatter-point-MNT").dataset.leg).toBeUndefined();
  });

  it("clicking points picks them: the table shows only those rows; Clear restores them (UI-16)", async () => {
    page();
    await openScatter();
    fireEvent.click(screen.getByTestId("pt-scatter-point-SHIB"));
    fireEvent.click(screen.getByTestId("pt-scatter-point-MNT"));
    expect(rows()).toEqual(["SHIB", "MNT"]);
    expect(screen.getByTestId("pt-brush-note").textContent).toContain("Showing the 2 coins");
    fireEvent.click(screen.getByTestId("pt-brush-clear"));
    expect(rows()).toHaveLength(5);
  });

  it("a drag picks the points inside the rectangle", async () => {
    page();
    await openScatter();
    const plot = screen.getByTestId("pt-scatter-plot");
    plot.getBoundingClientRect = () => ({ left: 0, top: 0, width: 640, height: 220, right: 640, bottom: 220, x: 0, y: 0,
      toJSON: () => ({}) });
    const pump = screen.getByTestId("pt-scatter-point-PUMP");
    const [cx, cy] = [Number(pump.getAttribute("cx")), Number(pump.getAttribute("cy"))];
    fireEvent.pointerDown(plot, { clientX: cx - 6, clientY: cy - 6, pointerId: 1 });
    fireEvent.pointerMove(plot, { clientX: cx + 6, clientY: cy + 6, pointerId: 1 });
    expect(screen.getByTestId("pt-scatter-brush")).toBeInTheDocument();
    fireEvent.pointerUp(plot, { clientX: cx + 6, clientY: cy + 6, pointerId: 1 });
    expect(rows()).toEqual(["PUMP"]);
  });

  it("the keyboard moves a focus point and Space adds it (single-pointer and keyboard alternative)", async () => {
    page();
    await openScatter();
    const plot = screen.getByTestId("pt-scatter-plot");
    act(() => plot.focus());
    fireEvent.keyDown(plot, { key: "ArrowRight" });                    // from PUMP (lowest x) to SHIB
    fireEvent.keyDown(plot, { key: " " });
    expect(rows()).toEqual(["SHIB"]);
    fireEvent.keyDown(plot, { key: "Escape" });
    expect(rows()).toHaveLength(5);
  });

  it("hovering a row outlines its point and the readout shows the coin and both values; a point hover does the same", async () => {
    page();
    await openScatter();
    fireEvent.mouseEnter(screen.getByTestId("pt-coin-row-SHIB"));
    await waitFor(() => expect(screen.getByTestId("pt-scatter-point-SHIB")).toHaveAttribute("data-hover", "true"));
    expect(screen.getByTestId("pt-scatter-readout-coin").textContent).toBe("SHIB");
    expect(screen.getByTestId("pt-scatter-readout-x").textContent).toBe("Corr. of returns with BTC, 30d (95% range) 0.90");
    expect(screen.getByTestId("pt-scatter-readout-y").textContent).toBe("Since anchor +20.00%");
    fireEvent.pointerEnter(screen.getByTestId("pt-scatter-point-PUMP"));
    await waitFor(() => expect(screen.getByTestId("pt-scatter-readout-coin").textContent).toBe("PUMP"));
    expect(screen.getByTestId("pt-coin-row-PUMP")).toHaveAttribute("data-hover", "true");
  });
});
