import { describe, expect, it } from "vitest";
import { chartStatusDetails, formatAge } from "@/lib/chart-freshness";
import type { ChartSeries } from "@/lib/types/screener";

function makeChart(assetClass: ChartSeries["source_info"]["asset_class"]): ChartSeries {
  return {
    available: true,
    reason: null,
    price: [],
    sma: [],
    rsi: [],
    rsi_reason: null,
    last_bar_ts: "2026-11-27T17:00:00Z",
    fetched_at: "2026-11-27T17:25:00Z",
    server_time: "2026-11-27T17:30:00Z",
    is_partial: false,
    stale: false,
    source: "hyperliquid",
    source_info: {
      kind: "perpetual",
      asset_class: assetClass,
      clock: "continuous",
      market_id: null,
      supported_timeframes: ["15m", "1h", "4h", "1d", "1w"],
      cash_calendar: null,
      cache_generation: null,
    },
    health: { state: "current", reasons: [] },
  };
}

describe("formatAge", () => {
  it("uses <1 min, N min under 120, N h under 48, else N d", () => {
    expect(formatAge(0)).toBe("<1 min");
    expect(formatAge(59)).toBe("<1 min");
    expect(formatAge(-30)).toBe("<1 min"); // a clock a little ahead never reads negative
    expect(formatAge(60)).toBe("1 min");
    expect(formatAge(119 * 60 + 59)).toBe("119 min");
    expect(formatAge(120 * 60)).toBe("2 h");
    expect(formatAge(47 * 3600 + 3599)).toBe("47 h");
    expect(formatAge(48 * 3600)).toBe("2 d");
    expect(formatAge(10 * 86400)).toBe("10 d");
    expect(formatAge(Number.NaN)).toBe("<1 min");
  });
});

describe("chartStatusDetails perpetual copy", () => {
  it("keeps 'not cash-stock trades' only on equity perpetuals", () => {
    const equityDetails = chartStatusDetails(makeChart("equity"), "4h");
    expect(equityDetails).toContain("Perpetual prices, not cash-stock trades; trades continuously");

    for (const assetClass of ["crypto", "equity-index", "unknown"] as const) {
      const details = chartStatusDetails(makeChart(assetClass), "4h");
      expect(details).toContain("Perpetual prices; trades continuously");
      expect(details).not.toContain("not cash-stock trades");
    }
  });
});

