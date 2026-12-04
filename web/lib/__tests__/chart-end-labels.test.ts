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
  it("keeps signed % tokens atomic on narrow 375px-equivalent rails and handles non-finite measure/width", () => {
    // 73.5px rail -> 53.5px text budget (~8 chars at 6px/char): "NVDA +12.4%" wraps between ticker and %, never mid-number.
    expect(wrapChartLabel("NVDA +12.4%", 53.5, measure)).toEqual(["NVDA", "+12.4%"]);
    expect(wrapChartLabel("BTC -0.5%", 53.5, measure)).toEqual(["BTC", "-0.5%"]);
    expect(wrapChartLabel("HYPE +142.8%", 53.5, measure)).toEqual(["HYPE", "+142.8%"]);
    // Non-finite measure must still terminate with >= 1 glyph progress.
    expect(wrapChartLabel("SOL +4.2%", 10, () => Number.NaN)).toEqual(["SOL +4.2%"]);
    expect(wrapChartLabel("SOL +4.2%", 10, () => Number.POSITIVE_INFINITY)).toEqual(["SOL +4.2%"]);
    // Width <= 20 or non-finite returns empty labels cleanly.
    expect(layoutEndLabels([{ key: "a", text: "BTC +1.0%", y: 10 }], 20, 120, measure)).toEqual({ labels: [], height: 120 });
    expect(layoutEndLabels([{ key: "a", text: "BTC +1.0%", y: 10 }], Number.NaN, 120, measure)).toEqual({ labels: [], height: 120 });
  });
});
