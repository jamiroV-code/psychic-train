import { describe, expect, it } from "vitest";
import { clipChartGeometry, geometryPath, normalizeChartPoints, paddedYDomain } from "@/lib/chart-geometry";

const view = { from: 10, to: 20 };
describe("shared visible geometry", () => {
  it("clips a crossing even with no sample inside the viewport", () => {
    const g = clipChartGeometry([{ time: 0, value: 0 }, { time: 30, value: 60 }], view);
    expect(g.segments).toEqual([[{ time: 10, value: 20 }, { time: 20, value: 40 }]]);
    expect(g.endpoint).toEqual({ time: 20, value: 40 });
    expect(geometryPath(g, t => t - 10, v => 100 - v)).toBe("M0,80 L10,60");
  });
  it("never extends an early endpoint or fabricates an offscreen endpoint", () => {
    expect(clipChartGeometry([{ time: 12, value: 4 }], view).endpoint).toEqual({ time: 12, value: 4 });
    expect(clipChartGeometry([{ time: 21, value: 4 }], view)).toEqual({ segments: [], endpoint: null });
    expect(clipChartGeometry([{ time: 10, value: 4 }], view).segments).toHaveLength(1);
    expect(clipChartGeometry([{ time: 20, value: 4 }], view).endpoint?.time).toBe(20);
  });
  it("does not bridge declared breaks or invalid observations", () => {
    const points = normalizeChartPoints([
      { timestamp: new Date(10).toISOString(), value: 1 },
      { timestamp: new Date(12).toISOString(), value: NaN },
      { timestamp: new Date(14).toISOString(), value: 3 },
      { timestamp: new Date(16).toISOString(), value: 5, gap_before: true },
    ]);
    const g = clipChartGeometry(points, view);
    expect(g.segments.map(s => s.map(p => p.time))).toEqual([[10], [14], [16]]);
    expect(geometryPath(g, t => t, v => v)).toBe("M10,1 M14,3 M16,5");
  });
  it("uses relative padding for flat micro prices, with honest empty y", () => {
    expect(paddedYDomain([])).toBeNull();
    const domain = paddedYDomain([clipChartGeometry([{ time: 12, value: 1e-12 }], view)])!;
    expect(domain[0]).toBeCloseTo(.98e-12, 24);
    expect(domain[1]).toBeCloseTo(1.02e-12, 24);
    expect(domain[1] - domain[0]).toBeLessThan(1e-12);
  });
  it("does not emit nonfinite SVG coordinates", () => {
    const g = clipChartGeometry([{ time: 10, value: 1 }, { time: 20, value: 2 }], view);
    expect(geometryPath(g, () => Infinity, v => v)).toBe("");
  });
});
