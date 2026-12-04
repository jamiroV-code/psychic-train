import { describe, expect, it } from "vitest";
import { formatPerpValue, perpGapDates, perpPresetWindow } from "@/lib/perp-chart";
import type { PerpPaneLine } from "@/lib/island-loader";

function line(missing: boolean[]): PerpPaneLine {
  return { key: "fixture", label: "Fixture", color: "#234567", unit: "ratio",
    values: missing.map(value => value ? null : 1), gapBefore: missing, missing };
}

describe("Perp daily range boundaries", () => {
  it("places the default year on indices365..729 of the specified730-day grid", () => {
    const window = perpPresetWindow(730, "1y");
    expect(window).toEqual({ from: 365, to: 729 });
    const dateAt = (index: number) => new Date(Date.UTC(2024, 10, 10) + index * 86_400_000).toISOString().slice(0, 10);
    expect(dateAt(window.from)).toBe("2025-11-10");
    expect(dateAt(window.to)).toBe("2026-11-09");
  });
  it("keeps short and empty histories inside their real index extent", () => {
    expect(perpPresetWindow(45, "3m")).toEqual({ from: 0, to: 44 });
    expect(perpPresetWindow(1, "2y")).toEqual({ from: 0, to: 0 });
    expect(perpPresetWindow(0, "all")).toEqual({ from: 0, to: 0 });
    expect(perpPresetWindow(900, "2y")).toEqual({ from: 170, to: 899 });
  });
});

describe("Perp missing values and gap dates", () => {
  it("unions actual missing flags without double-counting or inventing dates", () => {
    const dates = ["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04"];
    const first = line([false, true, true, false]);
    const second = line([false, false, true, false]);
    // Null before collection starts or while awaiting it is not an API gap.
    second.values = [null, 1, null, null];
    expect(perpGapDates(dates, [first, second])).toEqual(["2026-01-02", "2026-01-03"]);
  });
  it("does not present a missing reading as zero or round a small ratio to zero", () => {
    expect(formatPerpValue(null)).toBe("no data");
    expect(Number(formatPerpValue(0))).toBe(0);
    expect(Number(formatPerpValue(0.00001234))).toBe(0.00001234);
  });
});
