import { describe, expect, it } from "vitest";
import { fmtRatio, legsAxis, ratioGeometry } from "@/components/pair-trading/pair/ratio-geometry";

// 1h grid, anchor 00:00, ten bars: times[0] = anchor, times[i] = close of grid bar i - 1.
const T = Array.from({ length: 11 }, (_, h) => `2026-11-19T${String(h).padStart(2, "0")}:00:00Z`);
const FULL = [2, 2.01, 2.02, 2.03, 2.04, 2.05, 2.06, 2.07, 2.08, 2.09, 2.1];
// Long leg missing the bars opening 03:00 and 04:00: one gap {03:00, 05:00}, values null at the 04:00 and 05:00 closes.
const GAPPED = FULL.map((v, i) => (i === 4 || i === 5 ? null : v));
const GAPS = [{ start: T[3], end: T[5] }];

describe("ratioGeometry", () => {
  it("gap band width and neighbour x equal the ungapped fixture", () => {
    const full = ratioGeometry(T, FULL, []);
    const g = ratioGeometry(T, GAPPED, GAPS);
    for (const i of [3, 6]) expect(g.points[i].x).toBe(full.points[i].x);     // both sides of the gap
    expect(g.points.map((p) => p.x)).toEqual(full.points.map((p) => p.x));     // x linear in time, unchanged
    const step = full.points[1].x - full.points[0].x;
    expect(g.bands).toHaveLength(1);
    expect(g.bands[0].x1 - g.bands[0].x0).toBeCloseTo(2 * step, 12);          // two bar widths
    expect(g.bands[0].x0).toBeCloseTo(full.points[3].x, 12);
  });

  it("no segment crosses the gap", () => {
    const g = ratioGeometry(T, GAPPED, GAPS);
    expect(g.segments.map((s) => s.map((p) => p.i))).toEqual([[0, 1, 2, 3], [6, 7, 8, 9, 10]]);
  });

  it("right-axis labels are v / R_0 - 1 of the left ticks", () => {
    const g = ratioGeometry(T, FULL, []);
    expect(g.right).not.toBeNull();
    expect(g.left.length).toBeGreaterThan(1);
    g.left.forEach((tick, k) => expect(g.right![k].value).toBeCloseTo(tick.value / 2 - 1, 12));
    expect(g.right![0].label).toMatch(/^[+−]?\d+\.\d{2}%$|^0\.00%$/);
  });

  it("no right axis without R_0", () => {
    const g = ratioGeometry(T, [null, ...FULL.slice(1)], []);
    expect(g.right).toBeNull();
    expect(g.anchor).toBeNull();
  });

  it("the data-geometry summary holds every drawn point and band edge", () => {
    const g = ratioGeometry(T, GAPPED, GAPS);
    const s = JSON.parse(g.summary);
    expect(s.points).toHaveLength(9);
    expect(s.bands).toEqual([{ start: T[3], end: T[5], x0: g.bands[0].x0, x1: g.bands[0].x1 }]);
    expect(s.step).toBeCloseTo(0.1, 12);
  });

  it("an empty or single-point series draws nothing", () => {
    expect(ratioGeometry([], [], []).segments).toEqual([]);
    expect(ratioGeometry([T[0]], [2], []).segments).toEqual([]);
  });
});

describe("format and legs axis", () => {
  it("ratio levels keep five significant digits", () => {
    expect(fmtRatio(0.042356)).toBe("0.042356");
    expect(fmtRatio(2.661339)).toBe("2.6613");
  });

  it("legs axis spans both legs' changes with zero inside", () => {
    const a = legsAxis([[0, -0.2, -0.28], [0, -0.1, -0.29]]);
    expect(a.lo).toBeLessThanOrEqual(-0.29);
    expect(a.hi).toBeGreaterThanOrEqual(0);
    expect(legsAxis([[null], [null]])).toEqual({ lo: -0.05, hi: 0.05 });
  });
});
