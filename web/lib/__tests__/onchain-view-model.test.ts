import { describe, expect, it } from "vitest";
import { formatOnchainReason } from "@/lib/format-unavailable-reason";
import {
  CHAIN_SLOT_ORDER,
  UNSLOTTED_COLOR,
  buildPanelModel,
  chainColor,
  comparisonValues,
  filterSeriesByCohort,
  formatComparison,
  latestValue,
  limitedHistoryText,
  methodNote,
  rangeStart,
  staleDays,
  visibleRangeFrom,
} from "@/lib/onchain-view-model";
import { GRID, makeResponse } from "@/components/onchain/__tests__/fixtures";

const resp = makeResponse();
const chain = (id: string) => resp.chains.find((c) => c.id === id)!;

describe("onchain view model", () => {
  it("keeps chain colours stable across response order and unknown chains neutral", () => {
    const original = resp.chains.map((c) => buildPanelModel(c, GRID));
    const reordered = [...resp.chains].reverse().map((c) => buildPanelModel(c, GRID));
    for (const panel of reordered) {
      expect(panel.color).toBe(original.find((p) => p.id === panel.id)!.color);
    }
    expect(new Set(CHAIN_SLOT_ORDER.map(chainColor)).size).toBe(CHAIN_SLOT_ORDER.length);
    expect(chainColor("solana")).toBe(UNSLOTTED_COLOR);
  });

  it("aligns points to the grid, breaks at gap_before, and splits pre-launch points (D2)", () => {
    const eth = buildPanelModel(chain("ethereum"), GRID);
    expect(eth.value).toEqual([1000, 1100, 1200, 1300, 1400, 1500]);
    expect(eth.gapBefore).toEqual([false, false, false, true, false, false]);
    expect(eth.hasPreLaunch).toBe(false);

    const poly = buildPanelModel(chain("polygon"), GRID);
    expect(poly.preLaunchValue.slice(0, 3)).toEqual([500, 501, null]);
    expect(poly.value.slice(0, 3)).toEqual([null, null, 502]);
    expect(poly.ema28[0]).toBeNull();
    expect(poly.hasPreLaunch).toBe(true);

    const rh = buildPanelModel(chain("robinhood"), GRID);
    expect(rh.value).toEqual([null, null, null, null, 10, 11]);
  });

  it("maps markers straight from the API's floor/ramp events", () => {
    expect(buildPanelModel(chain("ethereum"), GRID).markers).toEqual([
      { date: GRID[1], kind: "floor" },
      { date: GRID[4], kind: "ramp" },
    ]);
  });

  it("computes the ?start= value per range from the last grid date", () => {
    expect(rangeStart("1y", GRID)).toBe("2025-09-20");
    expect(rangeStart("2y", GRID)).toBe("2024-09-20");
    expect(rangeStart("5y", GRID)).toBe("2021-09-21");
    expect(rangeStart("all", GRID)).toBe(GRID[0]);
    expect(rangeStart("1y", [])).toBeUndefined();
  });

  it("visible range starts at the first grid date on/after start", () => {
    expect(visibleRangeFrom(GRID, "2025-09-23")).toEqual({ from: 3, to: 5 });
    expect(visibleRangeFrom(GRID, "2010-01-01")).toEqual({ from: 0, to: 5 });
    expect(visibleRangeFrom([], "2025-01-01")).toBeNull();
  });

  it("stale days, limited-history copy and latest value", () => {
    expect(staleDays("2026-09-15T23:10:00Z", "2026-09-21T06:00:00Z")).toBe(5);
    expect(staleDays(null, "2026-09-21T06:00:00Z")).toBeNull();
    expect(limitedHistoryText(chain("robinhood"))).toBe("Limited history — floor/ramp markers from 2027-01-10");
    expect(limitedHistoryText(chain("ethereum"))).toBeNull();
    expect(latestValue([1, null, 3, null])).toEqual({ index: 2, value: 3 });
    expect(latestValue([null])).toBeNull();
  });

  it("supports z mode formatting, cohort filtering, and spike metadata on PanelModel", () => {
    expect(formatComparison(1.423, "z")).toBe("+1.42σ");
    expect(formatComparison(-0.851, "z")).toBe("-0.85σ");
    expect(formatComparison(null, "z")).toBe("—");

    const rhSeries = resp.comparison.series.find((s) => s.chain_id === "robinhood")!;
    expect(comparisonValues(rhSeries, "z")).toEqual(rhSeries.rolling_z_values);

    const core = filterSeriesByCohort(resp.comparison.series, resp.chains, "core");
    expect(core.map((s) => s.chain_id)).not.toContain("robinhood");
    const late = filterSeriesByCohort(resp.comparison.series, resp.chains, "late");
    expect(late.map((s) => s.chain_id)).toEqual(["robinhood"]);

    const panel = buildPanelModel(chain("ethereum"), GRID);
    expect(panel.peakValue).toBe(1500);
    expect(panel.peakDate).toBe(GRID[5]);
    expect(panel.yCap).toBeNull();
    expect(panel.spikeDates).toEqual([]);
  });

  it("methodNote keeps key analytical copy and contains zero FORBIDDEN_WORDS", () => {
    const note = methodNote(resp.params);
    expect(note).toContain("28-day EMA");
    expect(note).toContain("180-day low");
    expect(note).toContain("25% above that floor held for 14 days");
    expect(note).toContain("194 days of history");

    const lower = note.toLowerCase();
    for (const word of [
      "sentiment", "score", "rank", "signal", "verdict", "rating", "confidence",
      "bullish", "bearish", "recommend", "suggest", "pick", "leader", "laggard", "outperform",
    ]) {
      expect(lower).not.toContain(word);
    }
  });
});

describe("formatOnchainReason", () => {
  it("maps known codes and shows unknown ones verbatim", () => {
    expect(formatOnchainReason("source-unavailable")).toMatch(/^Source unavailable/);
    expect(formatOnchainReason("no-archived-data")).toMatch(/no archived data/);
    expect(formatOnchainReason("weird-code")).toBe("Unavailable (weird-code)");
    expect(formatOnchainReason(null)).toBeNull();
  });
});
