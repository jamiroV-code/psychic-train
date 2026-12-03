import { describe, expect, it } from "vitest";
import { layoutEndLabels, wrapChartLabel } from "@/lib/chart-end-labels";
const measure = (s: string) => Array.from(s).reduce((n, c) => n + (c === "W" ? 12 : 6), 0);
describe("measured uncapped endpoint rail", () => {
  it("wraps using glyph measurements and preserves Unicode and explicit newlines", () => {
    expect(wrapChartLabel("WWii", 24, measure)).toEqual(["WW", "ii"]);
    expect(wrapChartLabel("😀😀\nx", 6, measure)).toEqual(["😀", "😀", "x"]);
  });
  it("packs thirty coins and references without overlap or height truncation", () => {
    const inputs = Array.from({ length: 32 }, (_, i) => ({ key: String(i).padStart(2, "0"), text: `WW instrument ${i}`, y: i % 2 ? 0 : 200 }));
    const result = layoutEndLabels(inputs, 70, 200, measure);
    expect(result.labels).toHaveLength(32);
    expect(result.height).toBeGreaterThan(1000);
    result.labels.forEach((label, i) => {
      expect(label.top).toBeGreaterThanOrEqual(0);
      expect(label.top + label.height).toBeLessThanOrEqual(result.height);
      expect(label.center).toBe(label.top + label.height / 2);
      label.rows.forEach(row => expect(measure(row)).toBeLessThanOrEqual(50));
      if (i) expect(label.top - (result.labels[i - 1].top + result.labels[i - 1].height)).toBeGreaterThanOrEqual(4);
    });
    expect(layoutEndLabels([...inputs].reverse(), 70, 200, measure)).toEqual(result);
    expect(layoutEndLabels(inputs, 140, 200, measure).height).toBeLessThan(result.height);
  });
});
