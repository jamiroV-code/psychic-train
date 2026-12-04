import { describe, expect, it } from "vitest";
import { chartTickFormatter, formatChartTicks } from "@/lib/chart-number-format";

describe("whole-axis compact precision", () => {
  it.each([[999, 1000, 1001], [999999, 1000000, 1000001], [-.000000002, 0, .000000002], [1e-20, 2e-20, 3e-20]])("retains distinct nonzero ticks %j", (...ticks) => {
    const labels = formatChartTicks(ticks);
    expect(new Set(labels).size).toBe(ticks.length);
    labels.forEach((label, i) => {
      expect(label).not.toMatch(/NaN|Infinity/);
      if (ticks[i] !== 0) expect(Number.parseFloat(label)).not.toBe(0);
      expect(label.startsWith("-")).toBe(ticks[i] < 0);
    });
  });
  it("keeps signs and percent units on the entire set, including zero", () => {
    expect(formatChartTicks([-1.25, 0, 1.25], "percent")).toEqual(["-1.25%", "0%", "1.25%"]);
    expect(formatChartTicks([1000, 2000000, 3000000000, 4000000000000])).toEqual(["1k", "2M", "3B", "4T"]);
    expect(formatChartTicks([-0, 0], "rsi")).toEqual(["0", "0"]);
  });
  it("formats registered ticks with shared precision and safely formats intervening ticks", () => {
    const format = chartTickFormatter([1.001, 1.002]);
    expect(format(1.001)).toBe("1.001");
    expect(format(1.002)).toBe("1.002");
    expect(format(0.0000001)).toBe("0.0000001");
    const values = [-1e-20, 1e-20, 999999999, 1000000000, 1000000001];
    for (const [i, label] of formatChartTicks(values).entries()) {
      const suffix = label.at(-1)!;
      const scale = ({ k: 1e3, M: 1e6, B: 1e9, T: 1e12 } as Record<string, number>)[suffix] ?? 1;
      expect(Number.parseFloat(label) * scale / values[i]).toBeCloseTo(1, 9);
    }
  });
});
