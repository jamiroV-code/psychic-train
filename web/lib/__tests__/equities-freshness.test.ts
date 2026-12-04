import { describe, expect, it } from "vitest";
import { barDate, dateOnlyChipTitle } from "@/lib/equities-freshness";
import type { GainChip } from "@/lib/types/screener";

function chip(over: Partial<GainChip>): GainChip {
  return { pct: 1.2, open_ts: "2026-10-09T00:00:00Z", is_partial: false, stale: false, reason: null, ...over };
}

describe("date-only bar captions (T47 / S9C)", () => {
  it("no last bar means no caption", () => {
    expect(barDate("not a date")).toBeNull();
    expect(barDate(undefined)).toBeNull();
  });

  it("the 1d chip title is the candle's date", () => {
    expect(dateOnlyChipTitle("1d", chip({}))).toBe("1d candle from 2026-10-09");
  });

  it("the 1w chip title is its Monday, plus (forming) while open", () => {
    expect(dateOnlyChipTitle("1w", chip({ open_ts: "2026-10-05T00:00:00Z", is_partial: true }))).toBe(
      "1w candle from 2026-10-05 (forming)",
    );
  });
});
