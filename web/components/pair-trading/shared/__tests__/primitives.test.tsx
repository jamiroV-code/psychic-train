import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { useRef, useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { Drawer } from "@/components/pair-trading/shared/Drawer";
import { HATCH, HatchDefs } from "@/components/pair-trading/shared/HatchDefs";
import { LegEdge, legEdgeClass, legStroke } from "@/components/pair-trading/shared/LegEdge";
import { MarketContextBar } from "@/components/pair-trading/shared/MarketContextBar";
import { MATRIX_RAMP, MatrixCanvas, cellPaint } from "@/components/pair-trading/shared/MatrixCanvas";
import { RangeTrack } from "@/components/pair-trading/shared/RangeTrack";
import { Sparkline, sparkGeometry } from "@/components/pair-trading/shared/Sparkline";
import type { ConditionsResponse } from "@/lib/types/pair-trading/conditions";

describe("LegEdge and HatchDefs (UI-2)", () => {
  it("long is continuous, short dashed 2/2, both a double ring in ink-1; every mark carries its edge", () => {
    expect(legEdgeClass("long")).toBe("pt-edge pt-edge--long");
    expect(legEdgeClass(null)).toBe("");
    expect(legStroke("long")).toEqual({ stroke: "var(--pt-ink-long)", strokeWidth: 3, strokeDasharray: "none" });
    expect(legStroke("short")).toEqual({ stroke: "var(--pt-ink-short)", strokeWidth: 3, strokeDasharray: "2 2" });
    expect(legStroke("both").stroke).toBe("var(--an-ink-1)");
    render(<><LegEdge leg="short" testId="s" /><LegEdge leg={null} testId="n" /></>);
    expect(screen.getByTestId("s").className).toContain("pt-leg-mark--short");
    expect(screen.getByTestId("s").getAttribute("aria-hidden")).toBe("true");
    expect(screen.getByTestId("n").className).toContain("pt-leg-mark--none");
  });

  it("defines the 6 px and 4 px 45° patterns and the 135° 3 px sign hatch once", () => {
    const { container } = render(<HatchDefs />);
    const pats = [...container.querySelectorAll("pattern")];
    expect(pats.map((p) => [p.id, p.getAttribute("width"), p.getAttribute("patternTransform")])).toEqual([
      [HATCH.missing.id, "6", "rotate(45)"], [HATCH.gap.id, "4", "rotate(45)"], [HATCH.sign.id, "3", "rotate(135)"],
    ]);
  });
});

describe("RangeTrack (P1-5)", () => {
  const dist = { min: -2, q25: -0.5, median: 0, q75: 0.5, max: 2, n: 74 };
  const fmt = (x: number) => x.toFixed(2);

  it("places the served value on the served distribution", () => {
    render(<RangeTrack dist={dist} value={1} missing="not enough history" format={fmt} label="z" width={108} testId="r" />);
    // 4 px padding each side: x(v) = 4 + (v + 2) / 4 * 100
    expect(screen.getByTestId("r-dot").getAttribute("cx")).toBe("79");
    expect(screen.getByTestId("r-box").getAttribute("x")).toBe("41.5");
    expect(screen.getByTestId("r-value").textContent).toBe("1.00");
    expect(screen.getByRole("img").getAttribute("aria-label")).toContain("across 74");
  });

  it("a missing value shows its phrase and no dot, never 0; a missing distribution shows the phrase alone", () => {
    render(<RangeTrack dist={dist} value={null} missing="not enough history" format={fmt} label="z" testId="r" />);
    expect(screen.queryByTestId("r-dot")).toBeNull();
    expect(screen.getByTestId("r-value").textContent).toBe("not enough history");
    expect(screen.getByTestId("r").textContent).not.toMatch(/\b0\.00\b/);
    render(<RangeTrack dist={null} value={1} missing="distribution short history" format={fmt} label="z" testId="m" />);
    expect(screen.getByTestId("m").textContent).toBe("distribution short history");
    expect(screen.getByTestId("m").querySelector("svg")).toBeNull();
  });

  it("prints the served share-below sentence as given and no band colour", () => {
    const { container } = render(<RangeTrack dist={dist} value={0.3} missing="" format={fmt} label="z"
      shareBelow="62 % of this pair's z values in the past 365 days were lower" />);
    expect(container.textContent).toContain("62 % of this pair's z values in the past 365 days were lower");
    expect(container.innerHTML).not.toMatch(/fill="#|stroke="#|style="[^"]*(red|green)/);
  });
});

describe("Sparkline (P1-6)", () => {
  it("breaks at null, never drawing it as 0, and draws a lone valid point as a 3 px dot", () => {
    const g = sparkGeometry([1, 2, null, 3, null, 1, 1], 60, 10, [0, 4]);
    expect(g.paths).toEqual(["M0.0,7.5L10.0,5.0", "M50.0,7.5L60.0,7.5"]);
    expect(g.dots).toEqual([{ x: 30, y: 2.5 }]);
    const { container } = render(<Sparkline values={[1, 2, null, 3, null, 1, 1]} domain={[0, 4]} width={60} height={10}
                                            label="ARB" testId="s" />);
    expect(container.querySelectorAll("path")).toHaveLength(2);
    expect(container.querySelector("circle")!.getAttribute("r")).toBe("1.5");
    expect(screen.getByTestId("s").getAttribute("aria-label")).toContain("7 points, 2 without a value");
  });

  it("hatches the part that is not retained", () => {
    render(<Sparkline values={[null, null, 1, 2, 3]} domain={[0, 4]} retainedFrom={2} width={40} label="ARB" testId="s" />);
    const rect = screen.getByTestId("s-not-retained");
    expect(rect.getAttribute("width")).toBe("20");
    expect(rect.getAttribute("fill")).toBe(`url(#${HATCH.missing.id})`);
  });
});

describe("MatrixCanvas (P1-7)", () => {
  const symbols = ["ARB", "OP", "SHIB"];
  const values = [[1, 0.71, -0.45], [0.71, 1, null], [-0.45, null, 1]];

  it("negative cells carry the 135° sign hatch over their fill; missing cells the 45° hatch with no fill", () => {
    expect(cellPaint(-0.45, false, "paper")).toMatchObject({ step: 2, hatch: "sign", fill: "#a09a92" });
    expect(cellPaint(null, false, "paper")).toMatchObject({ step: null, hatch: "missing", fill: null });
    expect(cellPaint(0.71, false, "dusk")).toMatchObject({ step: 3, hatch: null, fill: "#a39a8c" });
    expect(cellPaint(-0.2, true, "paper")).toMatchObject({ step: 1, hatch: "sign" });
  });

  it("arrow keys move the cell focus and the readout; the twin table holds every value", () => {
    const onFocus = vi.fn();
    render(<MatrixCanvas symbols={symbols} values={values} missing={() => "window coverage below 80 %"}
                         legs={{ long: "ARB", short: "OP" }} label="Co-movement" onFocusCell={onFocus} />);
    const stage = screen.getByTestId("pt-matrix-stage");
    fireEvent.focus(stage);
    expect(screen.getByTestId("pt-matrix-readout").textContent).toBe("ARB × ARB · r 1.00");
    fireEvent.keyDown(stage, { key: "ArrowRight" });
    fireEvent.keyDown(stage, { key: "ArrowRight" });
    fireEvent.keyDown(stage, { key: "ArrowDown" });
    fireEvent.keyDown(stage, { key: "ArrowDown" });
    expect(screen.getByTestId("pt-matrix-focus").dataset).toMatchObject({ i: "2", j: "2" });
    fireEvent.keyDown(stage, { key: "ArrowUp" });
    expect(screen.getByTestId("pt-matrix-readout").textContent).toBe("OP × SHIB · r window coverage below 80 %");
    expect(onFocus).toHaveBeenLastCalledWith({ i: 1, j: 2 });
    const cells = [...screen.getByTestId("pt-matrix-table").querySelectorAll("tbody td")];
    expect(cells.map((c) => c.textContent)).toEqual(["1.00", "0.71", "-0.45", "0.71", "1.00", "window coverage below 80 %",
                                                     "-0.45", "window coverage below 80 %", "1.00"]);
    expect(cells[2].getAttribute("data-hatch")).toBe("sign");
    expect(cells[5].getAttribute("data-hatch")).toBe("missing");
    expect(screen.getByTestId("pt-matrix").querySelectorAll("[data-leg]")).toHaveLength(4);
  });

  it("a shrunk matrix drops a focused cell it no longer has", () => {
    const onFocus = vi.fn();
    const { rerender } = render(<MatrixCanvas symbols={symbols} values={values} missing={() => "missing"} label="Co-movement"
                                              onFocusCell={onFocus} />);
    const stage = screen.getByTestId("pt-matrix-stage");
    fireEvent.focus(stage);
    fireEvent.keyDown(stage, { key: "End" });
    fireEvent.keyDown(stage, { key: "ArrowDown" });
    fireEvent.keyDown(stage, { key: "ArrowDown" });
    rerender(<MatrixCanvas symbols={["ARB"]} values={[[1]]} missing={() => "missing"} label="Co-movement" onFocusCell={onFocus} />);
    expect(screen.queryByTestId("pt-matrix-focus")).toBeNull();
    expect(screen.getByTestId("pt-matrix-readout").textContent).toBe("");
    expect(onFocus).toHaveBeenLastCalledWith(null);
  });

  it("redraws in the new theme's ramp when the palette switches", async () => {
    const fills: string[] = [];
    const ctx = { clearRect: vi.fn(), fillRect: vi.fn(), save: vi.fn(), restore: vi.fn(), beginPath: vi.fn(), rect: vi.fn(),
      clip: vi.fn(), moveTo: vi.fn(), lineTo: vi.fn(), stroke: vi.fn(), lineWidth: 1, strokeStyle: "",
      set fillStyle(v: string) { fills.push(v); }, get fillStyle() { return fills.at(-1) ?? ""; } };
    const spy = vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(ctx as unknown as CanvasRenderingContext2D);
    const html = document.documentElement;
    const prevPalette = html.dataset.palette;
    html.dataset.palette = "paper";
    try {
      render(<MatrixCanvas symbols={["ARB"]} values={[[1]]} missing={() => "missing"} label="Co-movement" />);
      expect(fills).toEqual([MATRIX_RAMP.paper[4]]);
      html.dataset.palette = "dusk";
      await waitFor(() => expect(fills.at(-1)).toBe(MATRIX_RAMP.dusk[4]));
    } finally {
      spy.mockRestore();
      if (prevPalette === undefined) delete html.dataset.palette;
      else html.dataset.palette = prevPalette;
    }
  });
});

function DrawerHarness({ modal }: { modal: boolean }) {
  const [open, setOpen] = useState(false);
  const opener = useRef<HTMLButtonElement | null>(null);
  return (
    <>
      <button ref={opener} type="button" onClick={() => setOpen(true)}>Open</button>
      <button type="button">Outside</button>
      <Drawer open={open} onOpenChange={setOpen} title="ARB" modal={modal}>
        <button type="button">Inside</button>
      </Drawer>
    </>
  );
}

describe("Drawer (P1-8)", () => {
  it("modal: opens with focus inside, traps it; Escape closes and returns focus to the opener", async () => {
    render(<DrawerHarness modal />);
    const opener = screen.getByRole("button", { name: "Open" });
    opener.focus();
    fireEvent.click(opener);
    const drawer = await screen.findByTestId("pt-drawer");
    await waitFor(() => expect(drawer.contains(document.activeElement)).toBe(true));
    expect(drawer.getAttribute("role")).toBe("dialog");
    expect(drawer.getAttribute("aria-modal")).toBe("true");
    fireEvent.keyDown(drawer, { key: "Escape" });
    await waitFor(() => expect(screen.queryByTestId("pt-drawer")).toBeNull());
    await waitFor(() => expect(document.activeElement).toBe(opener));
  });

  it("non-modal: no trap, the page behind stays usable", async () => {
    render(<DrawerHarness modal={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Open" }));
    const drawer = await screen.findByTestId("pt-drawer");
    expect(drawer.getAttribute("aria-modal")).not.toBe("true");
    const outside = screen.getByRole("button", { name: "Outside" });
    outside.focus();
    expect(document.activeElement).toBe(outside);
  });
});

const sourced = (value: number | null, state = "ok") =>
  ({ value, state, reason: null, prov: null, unavailable_since: null }) as never;
const win = { interval: "1h", bars: 720, start: "2026-11-11T00:00:00Z", end: "2026-12-11T00:00:00Z" } as never;
const counts = { used: 70, left_out: 4, left_out_states: {}, total: 74 };

function conditions(): ConditionsResponse {
  return {
    tf: "1h",
    btc_vs_average: [{ interval: "1h", length: 20, bars_used: 20, close: sourced(1), average: sourced(1), distance_pct: sourced(1.23),
                       bar_time: null, window: win }],
    share_above_average: { share: sourced(null, "not-enough-history"), above: 0, computable: 0, left_out: 0, length: 20,
                           coins: counts, window: win },
    return_dispersion: { value: sourced(2.5), coins: counts, window: win, pair_count: null },
    co_movement: { value: sourced(0.42), coins: counts, window: win, pair_count: 10 },
    relative_volume: { btc: sourced(1), universe_median: sourced(1), coins: counts, window: win, without_trade_count: null },
    relative_trade_count: { btc: sourced(1), universe_median: sourced(1), coins: counts, window: win, without_trade_count: 0 },
    volatility: { btc: sourced(0.2), universe_median: sourced(0.31), coins: counts, window: win, without_trade_count: null },
    parameters: { length: 20, window: 720, lookback: 0, min_bars: 0, btc_intervals: ["1h"] } as never,
    universe_as_of: null, generated_at: "2026-12-11T00:00:00Z", sources: [],
  };
}

describe("MarketContextBar (P1-9)", () => {
  it("one line: each figure with its window, the phrase where missing, no colour by value, a button to Conditions", () => {
    const open = vi.fn();
    render(<MarketContextBar data={conditions()} onOpenConditions={open} />);
    const bar = screen.getByTestId("pt-context-bar");
    expect(bar.tagName).toBe("P");
    expect(screen.getByTestId("pt-context-btc").textContent).toContain("+1.23%");
    expect(screen.getByTestId("pt-context-btc").textContent).toContain("(720 × 1h)");
    expect(screen.getByTestId("pt-context-share").textContent).toContain("not enough history");
    expect(screen.getByTestId("pt-context-share").textContent).not.toMatch(/\b0(\.0)?%/);
    expect(screen.getByTestId("pt-context-co-movement").textContent).toContain("0.42");
    expect(bar.querySelectorAll("[style]")).toHaveLength(0);
    fireEvent.click(screen.getByTestId("pt-context-open"));
    expect(open).toHaveBeenCalled();
  });
});
