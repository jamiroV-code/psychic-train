// UI-32: the distribution strip draws the served bins as served, outlines today's bin, states n and the missing days,
// and carries no band or threshold.
import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { DistributionStrip, STRIP_H, binLabel, servedZHist } from "@/components/pair-trading/pair/DistributionStrip";
import { forbiddenIn } from "@/components/pair-trading/__tests__/fixtures";
import type { ContextSeriesResponse, ZHist } from "@/lib/types/pair-trading/timeline-context";

const EDGES = Array.from({ length: 17 }, (_, k) => -4 + 0.5 * k);
const H: ZHist = { edges: EDGES, counts: [1, 0, 2, 3, 5, 8, 13, 21, 34, 30, 20, 12, 7, 4, 2, 1, 0, 1], today_bin: 11, n: 164,
                   missing: 201, window_days: 365 };

describe("distribution strip (UI-32)", () => {
  it("draws every served count as served, tallest bar at the largest count; today's bin is outlined", () => {
    const { container } = render(<DistributionStrip h={H} width={360} />);
    const bars = [...container.querySelectorAll("rect")];
    expect(bars.map((b) => Number(b.getAttribute("data-count")))).toEqual(H.counts);
    const heights = bars.map((b) => Number(b.getAttribute("height")));
    expect(heights[8]).toBeCloseTo(STRIP_H - 4, 6);                      // 34, the largest
    expect(heights[1]).toBe(0);
    expect(heights[17] / heights[0]).toBeCloseTo(1, 6);
    const today = container.querySelectorAll(".pt-dist__bar--today");
    expect(today).toHaveLength(1);
    expect(today[0].getAttribute("data-testid")).toBe("pt-dist-bin-11");
    expect(screen.getByTestId("pt-dist-caption").textContent)
      .toBe("z of this pair, daily, past 365 days: n = 164, 201 days without a value; today in 1 to 1.5");
    expect(container.querySelectorAll("line, [class*='band'], [class*='threshold']")).toHaveLength(0);
    expect(forbiddenIn(container)).toEqual([]);
  });

  it("names the open tails and a missing today", () => {
    expect([binLabel(H, 0), binLabel(H, 1), binLabel(H, 17)]).toEqual(["below -4", "-4 to -3.5", "4 and above"]);
    render(<DistributionStrip h={{ ...H, today_bin: null }} width={360} />);
    expect(screen.getByTestId("pt-dist-caption").textContent).toContain("today's z is missing");
  });

  it("reads z_hist from the tile that carries it", () => {
    const tile = (extra: object) => ({ channels: [{ key: "spread-standardized", extra }] }) as unknown as ContextSeriesResponse;
    expect(servedZHist([tile({ beta: [1] }), tile({ z_hist: H })])).toBe(H);
    expect(servedZHist([tile({})])).toBeNull();
  });
});
