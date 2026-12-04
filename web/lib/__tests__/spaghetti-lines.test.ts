import { LINE_FACTS, BOARD_FACTS } from "./comparison-facts";
import { describe, expect, it } from "vitest";
import {
  buildSpaghettiLines,
  COIN_PALETTE,
  COIN_WIDTH,
  REFERENCE_WIDTH,
  spaghettiLegend,
  spaghettiSpanText,
} from "@/lib/spaghetti-lines";
import { SVG_SERIES } from "@/lib/chart-palette";
import type { SpaghettiLine, SpaghettiResponse } from "@/lib/types/screener";

function line(symbol: string, available = true, closes: number[] = [0, 1.5]): SpaghettiLine {
  return {
    symbol,
    available,
    reason: available ? null : "insufficient-history",
    points: available
      ? closes.map((close, i) => ({ timestamp: `2026-10-0${i + 1}T00:00:00Z`, close }))
      : [],
    window_start: available ? "2026-10-01T00:00:00Z" : null,
    window_end: available ? `2026-10-0${closes.length}T00:00:00Z` : null,
    bars: available ? closes.length : 0,
    last_bar_ts: available ? `2026-10-0${closes.length}T00:00:00Z` : null,
    stale: false,
    ...LINE_FACTS,
  };
}

function response(series: SpaghettiLine[], references = [line("BTC"), line("HYPE")]): SpaghettiResponse {
  return { ...BOARD_FACTS, timeframe: "1d", window_cap_bars: 200, server_time: null, series, references };
}

describe("spaghetti-lines", () => {
  it("one line per available coin, on one plot, values passed through untouched", () => {
    const lines = buildSpaghettiLines(response([line("SOL", true, [0, 2.5, -1]), line("ETH")]));
    expect(lines.map((l) => l.key)).toEqual(["coin:SOL", "coin:ETH", "reference:BTC", "reference:HYPE"]);
    expect(lines[0].points.map((p) => p.value)).toEqual([0, 2.5, -1]);
  });

  it("references thicker and distinct, in the fixed first two palette slots, drawn on top", () => {
    const lines = buildSpaghettiLines(response([line("SOL"), line("ETH")]));
    const byKey = Object.fromEntries(lines.map((l) => [l.key, l]));
    expect(byKey["reference:BTC"].color).toBe(SVG_SERIES.primary);
    expect(byKey["reference:HYPE"].color).toBe(SVG_SERIES.secondary);
    expect(byKey["reference:BTC"].label).toBe("BTC");
    expect(byKey["reference:HYPE"].label).toBe("HYPE");
    expect(byKey["reference:BTC"].width).toBe(REFERENCE_WIDTH);
    expect(byKey["coin:SOL"].width).toBe(COIN_WIDTH);
    expect(REFERENCE_WIDTH).toBeGreaterThan(COIN_WIDTH);
    expect(byKey["coin:SOL"].color).not.toBe(byKey["coin:ETH"].color);
    expect(lines.slice(-2).map((l) => l.key)).toEqual(["reference:BTC", "reference:HYPE"]);
  });

  it("hidden coins leave the lines but stay in the legend, keeping their colour", () => {
    const data = response([line("SOL"), line("ETH"), line("ARB")]);
    const shown = buildSpaghettiLines(data);
    const lines = buildSpaghettiLines(data, new Set(["ETH", "HYPE"]));
    expect(lines.map((l) => l.key)).toEqual(["coin:SOL", "coin:ARB", "reference:BTC"]);
    expect(lines.find((l) => l.key === "coin:ARB")?.color).toBe(shown.find((l) => l.key === "coin:ARB")?.color);
    expect(spaghettiLegend(data).map((e) => e.symbol)).toEqual(["BTC", "HYPE", "SOL", "ETH", "ARB"]);
  });

  it("unavailable coin has a note and no line, never a flat zero", () => {
    const data = response([line("SOL"), line("NEWCOIN", false)], [line("BTC"), line("HYPE", false)]);
    const lines = buildSpaghettiLines(data);
    expect(lines.map((l) => l.key)).toEqual(["coin:SOL", "reference:BTC"]);
    const legend = spaghettiLegend(data);
    const newcoin = legend.find((e) => e.symbol === "NEWCOIN");
    expect(newcoin).toMatchObject({ available: false, reason: "insufficient-history" });
    expect(legend.find((e) => e.symbol === "HYPE")).toMatchObject({ available: false, reference: true });
  });

  it("palette cycles past 8 without the reserved slots", () => {
    const many = Array.from({ length: 10 }, (_, i) => line(`C${i}`));
    const colors = buildSpaghettiLines(response(many), new Set(["BTC", "HYPE"])).map((l) => l.color);
    expect(COIN_PALETTE).toHaveLength(6);
    expect(colors).toHaveLength(10);
    expect(colors[6]).toBe(colors[0]);
    expect(new Set(colors).size).toBe(6);
    expect(colors).not.toContain(SVG_SERIES.primary);
    expect(colors).not.toContain(SVG_SERIES.secondary);
  });

  it("day-level span reads Brussels dates", () => {
    // 01 Oct 00:00 and 03 Oct 00:00 on the data's own clock are 02:00 CEST the same days.
    expect(spaghettiSpanText(response([line("SOL", true, [0, 1, 2])]))).toBe(
      "Last 3 days, 2026-10-01 to 2026-10-03 (Brussels time)",
    );
  });

  it("intraday span carries one zone abbreviation", () => {
    const sol = { ...line("SOL"), window_start: "2026-10-09T12:00:00Z", window_end: "2026-10-10T14:00:00Z", bars: 27 };
    const data: SpaghettiResponse = { ...response([sol], []), timeframe: "1h" };
    expect(spaghettiSpanText(data)).toBe("Last 27 hourly bars, 2026-10-09 14:00 to 2026-10-10 16:00 CEST");
  });

  it("span across the 25 Oct change carries both abbreviations", () => {
    // 00:00Z is 02:00 CEST; 03:00Z is 04:00 CET, after the clock went back at 01:00Z.
    const sol = { ...line("SOL"), window_start: "2026-10-25T00:00:00Z", window_end: "2026-10-25T03:00:00Z", bars: 4 };
    const data: SpaghettiResponse = { ...response([sol], []), timeframe: "1h" };
    expect(spaghettiSpanText(data)).toBe("Last 4 hourly bars, 2026-10-25 02:00 CEST to 2026-10-25 04:00 CET");
  });
});
