import { describe, expect, it } from "vitest";
import { enclosingChartRange, initialDailyRange } from "@/lib/chart-initial-range";

describe("180 Brussels civil dates", () => {
  it.each([
    ["2026-04-01T12:00:00Z", "2025-10-03T22:00:00Z", "2026-04-01T22:00:00Z", 180],
    ["2026-11-27T17:30:00Z", "2026-05-31T22:00:00Z", "2026-11-27T23:00:00Z", 180 + 1 / 24],
    ["2026-06-01T12:00:00Z", "2025-12-03T23:00:00Z", "2026-06-01T22:00:00Z", 180 - 1 / 24],
  ])("uses civil midnights across DST: %s", (asOf, from, to, days) => {
    const range = initialDailyRange(asOf);
    expect(range).toEqual({ from: Date.parse(from), to: Date.parse(to) });
    expect((range.to - range.from) / 86400000).toBeCloseTo(days, 8);
  });
  it("uses the Brussels date rather than UTC date near midnight", () => {
    expect(initialDailyRange("2026-11-27T23:30:00Z").to).toBe(Date.parse("2026-11-28T23:00:00Z"));
    expect(() => initialDailyRange("invalid")).toThrow(RangeError);
  });
  it("encloses initial view and older history without inventing singleton history", () => {
    expect(enclosingChartRange(null, { from: 5, to: 5 })).toEqual({ from: 5, to: 5 });
    expect(enclosingChartRange({ from: 10, to: 20 }, { from: -30, to: 12 })).toEqual({ from: -30, to: 20 });
    expect(enclosingChartRange(undefined, { from: NaN, to: 1 }, { from: 3, to: 2 })).toBeNull();
  });
});
