import { describe, expect, it } from "vitest";
import {
  barsUsed,
  brushFilter,
  cmCaption,
  expectedBars,
  fmtCorr,
  fmtVol,
  sparklinePaths,
  statePhrase,
} from "@/lib/pair-trading/co-movement";
import { sortByValue } from "@/lib/pair-trading/screen-lines";
import type { Sourced } from "@/lib/types/pair-trading/common";
import type { CoMoveRow } from "@/lib/types/pair-trading/co-movement";
import { cmRow, none } from "@/components/pair-trading/__tests__/co-movement-fixtures";

describe("co-movement helpers", () => {
  it("formats the correlation with its 95% range, volatility and bars used", () => {
    expect(fmtCorr({ r: 0.8812, low: 0.8703, high: 0.9049 })).toBe("0.88 (0.87–0.90)");
    expect(fmtCorr({ r: 0.5, low: null, high: null })).toBe("0.50");
    expect(fmtVol(0.03884)).toBe("3.88%");
    expect(barsUsed(cmRow("A", 0.5, 0.1).span)).toBe("720/720");
    expect(expectedBars("1h-30d")).toBe(720);
    expect(expectedBars("4h-90d")).toBe(540);
    expect(expectedBars("1d-30d")).toBe(30);
  });

  it("states read their phrase with the counts and a plain first-bar time", () => {
    expect(statePhrase(none("not-enough-history", "1376/2160 returns (needs 1,728 = 80%); first stored 1h bar 2026-09-24T11:00:00Z")))
      .toBe("not enough history, 1376/2160 returns (needs 1,728 = 80%); first stored 1h bar 2026-09-24 11:00 UTC");
    expect(statePhrase(none("unavailable-input"))).toBe("input unavailable");
  });

  it("sort changes order only; rows without a value stay last in both directions", () => {
    const rows = [cmRow("A", 0.5, 0.1), cmRow("B", null, null), cmRow("C", 0.9, 0.05), cmRow("D", 0.1, 0.2)];
    const v = (r: CoMoveRow) => r.corr_btc.value?.r;
    expect(sortByValue(rows, v, "desc").map((r) => r.symbol)).toEqual(["C", "A", "D", "B"]);
    expect(sortByValue(rows, v, "asc").map((r) => r.symbol)).toEqual(["D", "A", "C", "B"]);
    expect(rows.map((r) => r.symbol)).toEqual(["A", "B", "C", "D"]);
  });

  it("brushing keeps the dots inside the rectangle; clear restores the list", () => {
    const rows = [cmRow("A", 0.5, 0.1), cmRow("B", null, null), cmRow("C", 0.9, 0.05), cmRow("D", 0.1, 0.2)];
    expect(brushFilter(rows, { x0: 0.95, x1: 0.4, y0: 0.04, y1: 0.12 }).map((r) => r.symbol)).toEqual(["A", "C"]);
    expect(brushFilter(rows, null).map((r) => r.symbol)).toEqual(["A", "B", "C", "D"]);
  });

  it("the sparkline breaks at null and never draws 0 for it", () => {
    const paths = sparklinePaths([1.0, 0.4, null, null, -0.2, 0.4], 50, 12);
    expect(paths).toEqual(["M0.0,0.0L10.0,6.0", "M40.0,12.0L50.0,6.0"]);
    expect(sparklinePaths([null, null], 50, 12)).toEqual([]);
  });

  it("caption names the scale factor and the one allowed 'forecast'", () => {
    expect(cmCaption("1h")).toBe("Scaled by √24 for 1h bars. Past data only; not a forecast.");
    expect(cmCaption("4h")).toBe("Scaled by √6 for 4h bars. Past data only; not a forecast.");
  });
});
