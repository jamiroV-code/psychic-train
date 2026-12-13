// DOM budget helpers (frozen 10.4; TT-13 geometry half: the Timetable's dev assertion is in Timetable.test.tsx).
import { describe, expect, it } from "vitest";
import {
  MARK_BUDGET, OVERSCAN_FLOOR_PX, chooseOverscan, lowerBound, mountPlan, mountedCount, prefixSums, rowsInView, sliceIn,
  upperBound, type RowExtent,
} from "@/components/pair-trading/timeline/culling";
import { rng } from "./prng";

describe("binary searches", () => {
  it("lower and upper bounds agree with a linear scan, with log2(n) + 1 comparisons at most", () => {
    const r = rng(5);
    for (let k = 0; k < 500; k++) {
      const xs = Float64Array.from({ length: r.int(0, 300) }, () => r.int(-50, 50)).sort();
      const v = r.int(-60, 60);
      const probe = { n: 0 };
      expect(lowerBound(xs, v, probe)).toBe(xs.findIndex((x) => x >= v) === -1 ? xs.length : xs.findIndex((x) => x >= v));
      expect(upperBound(xs, v)).toBe(xs.findIndex((x) => x > v) === -1 ? xs.length : xs.findIndex((x) => x > v));
      expect(probe.n).toBeLessThanOrEqual(Math.ceil(Math.log2(xs.length + 1)));
    }
  });

  it("slices the entries inside a closed range", () => {
    expect(sliceIn([-300, -10, 0, 500, 960, 1200], -200, 1160)).toEqual([1, 5]);
  });
});

describe("overscan at commit", () => {
  const W = 960;
  const dense = (rows: number, perRow: number): RowExtent[] => Array.from({ length: rows }, () => ({
    xs: Float64Array.from({ length: perRow }, (_, i) => -W + (3 * W * i) / perRow), spans: [] }));

  it("starts at half the width when the budget allows it", () => {
    expect(chooseOverscan(dense(10, 90), W)).toBe(W / 2);
  });

  it("halves while the mounted count would pass the budget, and never goes under 200 px", () => {
    const rows = dense(60, 3 * 64);
    const m = chooseOverscan(rows, W);
    expect(m).toBeLessThan(W / 2);
    expect(m).toBeGreaterThanOrEqual(OVERSCAN_FLOOR_PX);
    expect(m === OVERSCAN_FLOOR_PX || mountedCount(rows, W, m) <= MARK_BUDGET).toBe(true);
    expect(mountedCount(rows, W, m * 2)).toBeGreaterThan(MARK_BUDGET);
  });

  it("counts a span that reaches into the range from outside it", () => {
    expect(mountedCount([{ xs: [], spans: [{ x0: -5_000, x1: 10 }, { x0: 2_000, x1: 3_000 }] }], W, 200)).toBe(1);
  });
});

describe("vertical virtualisation", () => {
  it("mounts the rows that intersect the view and turns each run of the others into one spacer", () => {
    const prefix = prefixSums(Array.from({ length: 74 }, () => 42), 28);
    expect(prefix[74]).toBe(28 + 74 * 42);
    const view = rowsInView(prefix, 1_000, 2_000);
    expect(view).toEqual([23, 47]);
    const plan = mountPlan(74, view, new Set([70]));
    expect(plan.mounted).toEqual([...Array.from({ length: 24 }, (_, i) => 23 + i), 70]);
    expect(plan.spacers).toEqual([{ from: 0, to: 23 }, { from: 47, to: 70 }, { from: 71, to: 74 }]);
  });

  it("a view above or below every row mounts none", () => {
    const prefix = prefixSums([40, 40], 0);
    expect(mountPlan(2, rowsInView(prefix, 500, 900)).mounted).toEqual([]);
    expect(mountPlan(2, rowsInView(prefix, -900, -10)).mounted).toEqual([]);
  });
});
