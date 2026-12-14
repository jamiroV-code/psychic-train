// Interval tiers with hysteresis (frozen 3.3, D2-13; TT-27) and calendar tiles (frozen 7.2, D2-3).
import { describe, expect, it } from "vitest";
import { contextTiles, isoWeek, lastAt, mergeTiles, tileAt } from "@/components/pair-trading/timeline/context-tiles";
import { plainTier, tierFor } from "@/components/pair-trading/timeline/tiers";
import { contextAnswer, tileBounds } from "./context-fixtures";
import type { ContextQuery } from "@/lib/types/pair-trading/timeline-context";

const DAY = 86_400_000;

describe("tiers (TT-27)", () => {
  it("picks 1h up to 14 days, 4h up to 120 days, 1d beyond", () => {
    expect(plainTier(14 * DAY)).toBe("1h");
    expect(plainTier(15 * DAY)).toBe("4h");
    expect(plainTier(120 * DAY)).toBe("4h");
    expect(plainTier(121 * DAY)).toBe("1d");
  });

  it("does not flap at a threshold: coarser only past 1.25 x, finer only below 0.8 x", () => {
    expect(tierFor(17 * DAY, "1h")).toBe("1h");                       // 17 < 17.5
    expect(tierFor(17.6 * DAY, "1h")).toBe("4h");
    expect(tierFor(12 * DAY, "4h")).toBe("4h");                       // 12 > 11.2
    expect(tierFor(11 * DAY, "4h")).toBe("1h");
    expect(tierFor(140 * DAY, "4h")).toBe("4h");                      // 140 < 150
    expect(tierFor(151 * DAY, "4h")).toBe("1d");
    expect(tierFor(100 * DAY, "1d")).toBe("1d");                      // 100 > 96
    expect(tierFor(95 * DAY, "1d")).toBe("4h");
    expect(tierFor(200 * DAY, "1h")).toBe("1d");
    expect(tierFor(3 * DAY, "1d")).toBe("1h");
  });

  it("a zoom that crosses back and forth near 14 days keeps one tier", () => {
    let tier = tierFor(13 * DAY, null);
    const seen = new Set([tier]);
    for (const d of [13.5, 14.5, 15, 16, 15.5, 14, 13, 12, 14.9, 16.9]) {
      tier = tierFor(d * DAY, tier);
      seen.add(tier);
    }
    expect([...seen]).toEqual(["1h"]);
  });
});

describe("calendar tiles (D2-3)", () => {
  it("names ISO weeks, months and quarters, matching the server's tile bounds", () => {
    expect(isoWeek(Date.UTC(2026, 11, 14))).toEqual([2026, 51]);
    expect(isoWeek(Date.UTC(2027, 0, 1))).toEqual([2026, 53]);       // Friday of 2026's last ISO week
    expect(isoWeek(Date.UTC(2024, 11, 30))).toEqual([2025, 1]);
    for (const [ms, tier] of [[Date.UTC(2026, 11, 14, 5), "1h"], [Date.UTC(2026, 10, 30, 23), "4h"], [Date.UTC(2026, 9, 1), "1d"]] as const) {
      const t = tileAt(ms, tier);
      expect([t.from, t.to]).toEqual(tileBounds(t.id));
      expect(t.from <= ms && ms < t.to).toBe(true);
    }
  });

  it("covers a window with consecutive tiles and nothing outside the range", () => {
    const range = { from: Date.UTC(2026, 8, 10), to: Date.UTC(2027, 2, 9) };
    const tiles = contextTiles(Date.UTC(2026, 10, 20), Date.UTC(2026, 11, 20), range, "1h");
    expect(tiles.map((t) => t.id)).toEqual(["2026-W47", "2026-W48", "2026-W49", "2026-W50", "2026-W51"]);
    for (let i = 1; i < tiles.length; i++) expect(tiles[i].from).toBe(tiles[i - 1].to);
    expect(contextTiles(Date.UTC(2026, 0, 1), Date.UTC(2026, 2, 1), range, "4h")).toEqual([]);
    expect(contextTiles(range.from, range.to, range, "1d").map((t) => t.id)).toEqual(["2026-Q3", "2026-Q4", "2027-Q1"]);
  });

  it("merges tiles in time order, with each line's gaps and the per-point extra columns", () => {
    const q: ContextQuery = { channels: ["spread-standardized"], tf: "4h", anchor: null, long: "A", short: "B", z_l: 60, c_l: 20,
                              hedge: "unit", z_fit: "same", asof: null };
    const merged = mergeTiles([contextAnswer(q, "2026-12"), contextAnswer(q, "2026-11")]);
    const ch = merged.get("spread-standardized")!;
    const t = ch.lines[0].t;
    expect(t.every((x, i) => i === 0 || x > t[i - 1])).toBe(true);
    expect(ch.extra.beta).toHaveLength(t.length);
    expect(ch.scalars.bars_expected).toBe(1440);
    expect(ch.lines[0].gaps[0].code).toBe("context_not_collected");
    expect(lastAt(t, t[5] + 1)).toBe(5);
    expect(lastAt(t, t[0] - 1)).toBe(-1);
  });
});
