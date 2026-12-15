// PT-UI-2b2 step 1: the Screen table's column records (D-P2b2-2, D-P2b2-3; UI-13). Every column served today has a
// group; a track places the served value on the served distribution; rows outside the cross-section (the BTC
// reference, the leg's own row) and n = 0 get no track; no band colour exists.
import { describe, expect, it } from "vitest";
import { render, screen, within } from "@testing-library/react";
import { cmColumns } from "@/components/pair-trading/co-movement/CoMoveColumns";
import { screenColumns, type TableCtx } from "@/components/pair-trading/screen/ScreenColumns";
import { cmResponse, cmRow } from "@/components/pair-trading/__tests__/co-movement-fixtures";
import { universeResponse } from "@/components/pair-trading/__tests__/fixtures";
import type { CoMoveResponse } from "@/lib/types/pair-trading/co-movement";

const DIST = { min: 0.1, q25: 0.3, median: 0.5, q75: 0.7, max: 0.9, n: 4 };

function cm(extra: Partial<CoMoveResponse> = {}) {
  return cmResponse([
    cmRow("SHIB", 0.5, 0.04), cmRow("PUMP", 0.9, 0.05), cmRow("POL", 0.1, 0.06),
    cmRow("MNT", 1, 0, { is_btc_reference: true }), cmRow("QZX", 0.7, 0.05),
  ], {
    distribution: { corr_btc: DIST, corr_btc_7d: DIST, corr_btc_90d: DIST, corr_btc_change_vs_90d: { ...DIST, min: -0.1 },
      beta_btc: { ...DIST, min: 0.5, max: 2 }, residual_vol_per_day: { ...DIST, min: 0.01, max: 0.05 },
      ratio_vol_per_day: { min: null, q25: null, median: null, q75: null, max: null, n: 0 } },
    ...extra,
  });
}

function ctx(data: CoMoveResponse | null, leg: string | null = null): TableCtx {
  return {
    universe: universeResponse(), screen: null,
    cm: data ? { data, error: null } : null, cmCols: data ? cmColumns(data, leg) : [],
    events: { data: null, error: null, loading: false },
  };
}

function cellOf(c: TableCtx, key: string, symbol: string) {
  const col = screenColumns(c).find((x) => x.key === key)!;
  const coin = c.universe.coins.find((x) => x.symbol === symbol)!;
  render(<table><tbody><tr>{col.cell(coin)}</tr></tbody></table>);
}

describe("Screen columns", () => {
  it("every column has one group, in the spec's order", () => {
    const cols = screenColumns(ctx(cm()));
    const by = (g: string) => cols.filter((c) => c.group === g).map((c) => c.key);
    expect(by("1")).toEqual(["narr"]);                                   // no ScreenProvider: no Since anchor column
    expect(by("2")).toEqual(["corr", "c7", "c90", "chg", "beta", "resid", "series"]);
    const markets = universeResponse().coins[0].markets.map((m) => `market-${m.source_id}`);
    expect(by("3")).toEqual([...markets, "ratio", "used", "position", "price"]);   // venue cells first, never summed
    expect(by("4")).toEqual(["exchange", "official", "news", "protocol", "service-status", "unlock", "size"]);
  });

  it("a track places the served value on the served distribution, with n beside it (UI-13)", () => {
    cellOf(ctx(cm()), "corr", "SHIB");
    const cell = screen.getByTestId("pt-cm-corr-SHIB");
    expect(screen.getByTestId("pt-track-corr-SHIB-dot")).toBeInTheDocument();
    expect(screen.getByTestId("pt-track-corr-SHIB-value").textContent).toBe("0.50");
    expect(cell.textContent).toBe("0.50 (0.48–0.51) · of 4 coins");
    const label = within(cell).getByRole("img").getAttribute("aria-label")!;
    expect(label).toContain("across 4: lowest 0.10, quarter 0.30, median 0.50, three quarters 0.70, highest 0.90");
    // dot at the median of a 0.1..0.9 track: halfway along the line
    const dot = screen.getByTestId("pt-track-corr-SHIB-dot");
    const box = screen.getByTestId("pt-track-corr-SHIB-box");
    expect(Number(dot.getAttribute("cx"))).toBe(42);
    expect(Number(box.getAttribute("x"))).toBeCloseTo(4 + (0.2 / 0.8) * 76, 6);
    expect(cell.innerHTML).not.toMatch(/fill="(?!none)|class="[^"]*(band|zone|high|low)/);
  });

  it("the BTC reference row and the leg's own row get no track", () => {
    cellOf(ctx(cm()), "corr", "MNT");
    expect(screen.getByTestId("pt-cm-corr-MNT").textContent).toBe("reference (1.00)");
    expect(screen.queryByTestId("pt-track-corr-MNT-dot")).toBeNull();
  });

  it("the leg's own row in 'Co-movement with <LEG>' has no track; the others have one", () => {
    const data = cm({ with_leg: "SHIB", rows: cm().rows.map((r) => ({ ...r, corr_with_leg: { value: { r: r.symbol === "SHIB" ? 1 : 0.4, low: null, high: null },
      state: "ok" as const, reason: "", prov: null, unavailable_since: null } })),
      distribution: { ...cm().distribution, corr_with_leg: DIST } });
    const c = ctx(data, "SHIB");
    cellOf(c, "leg", "SHIB");
    expect(screen.queryByTestId("pt-track-leg-SHIB-dot")).toBeNull();
    expect(screen.getByTestId("pt-cm-leg-SHIB").textContent).toBe("1.00");
  });

  it("n = 0 draws no track and no dot; the value stays as text", () => {
    cellOf(ctx(cm()), "ratio", "SHIB");
    expect(screen.getByTestId("pt-cm-ratio-SHIB").textContent).toBe("4.00%");
    expect(screen.queryByTestId("pt-track-ratio-SHIB-dot")).toBeNull();
  });

  it("an answer without the block reads 'not loaded' once in the header, never in the cells", () => {
    const c = ctx(cm({ distribution: undefined }));
    const col = screenColumns(c).find((x) => x.key === "corr")!;
    render(<>{col.headNote}</>);
    expect(screen.getByText("not loaded")).toBeInTheDocument();
    cellOf(c, "corr", "SHIB");
    expect(screen.getByTestId("pt-cm-corr-SHIB").textContent).toBe("0.50 (0.48–0.51)");
  });

  it("bar coverage is a native meter with the served count", () => {
    cellOf(ctx(cm()), "used", "SHIB");
    const meter = screen.getByTestId("pt-cm-used-SHIB").querySelector("meter")!;
    expect([meter.getAttribute("value"), meter.getAttribute("max")]).toEqual(["720", "720"]);
    expect(screen.getByTestId("pt-cm-used-SHIB").textContent).toBe("720/720");
  });
});
