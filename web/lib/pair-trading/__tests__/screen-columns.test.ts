// PT-UI-2b2 step 1: the Screen table's pure helpers (D-P2b2-2 to D-P2b2-4). Served values are placed as served; a
// missing value reads its phrase, never 0.
import { describe, expect, it } from "vitest";
import {
  NO_COIN, countsSince, extent, familyCount, familySources, trackCount, trackDist, unlockDate, unlockSize,
} from "@/lib/pair-trading/screen-columns";
import type { ScreenEventsResponse, ScreenEventsRow } from "@/lib/types/pair-trading/screen";

const block = { min: -0.2, q25: 0.1, median: 0.3, q75: 0.5, max: 0.9, n: 12 };
const empty = { min: null, q25: null, median: null, q75: null, max: null, n: 0 };

function events(extra: Partial<ScreenEventsResponse> = {}): ScreenEventsResponse {
  return {
    snapshot_gen: 3, index_as_of: "2026-12-10T00:00:00Z", asof: null, start: "2026-12-01T00:00:00Z",
    end: "2026-12-10T00:00:00Z", counted_from: null, headlines_reason: null,
    families: [
      { family: "exchange", sources: ["bybit-announcements", "bybit-instrument-changes"], states: ["ok", "stale"], counted: true },
      { family: "official", sources: ["sec-press"], states: ["not-collected-yet"], counted: false },
    ],
    rows: [], generated_at: "2026-12-10T00:00:00Z", sources: [], chart_health: { state: "current", reasons: [] }, ...extra,
  };
}

const row = (headlines: ScreenEventsRow["headlines"]): ScreenEventsRow => ({
  coin_id: "pepe", symbol: "PEPE", headlines, next_unlock: null, unlock_note: "no-unlock-schedule-in-source",
});

describe("screen-columns helpers", () => {
  it("a served block maps as served; n = 0 maps to null with its phrase; an absent block stays undefined", () => {
    expect(trackDist(block)).toEqual(block);
    expect(trackDist(empty)).toBeNull();
    expect(trackDist(undefined)).toBeUndefined();
    expect(trackCount(block)).toBe("of 12 coins");
    expect(trackCount({ ...block, n: 1 })).toBe("of 1 coin");
    expect(trackCount(empty)).toBe(NO_COIN);
    expect(trackCount(undefined)).toBe("");
  });

  it("an unlock date follows its precision; never a countdown", () => {
    expect(unlockDate("2026-12-20", "day")).toBe("2026-12-20");
    expect(unlockDate("2026-12-01", "month")).toBe("Dec 2026");
    expect(unlockDate("2026-10-01", "quarter")).toBe("Q4 2026");
    expect(unlockDate("2027-02-15", "quarter")).toBe("Q1 2027");
  });

  it("the unlock size names its supply date, or its state phrase (never 0)", () => {
    const prov = { source_id: "coingecko-supply", source_label: "CoinGecko supply", venue: null,
      observed_at: "2026-11-27T10:00:00Z", fetched_at: null, unit: "percent", quote: null, fx_source_id: null,
      fx_observed_at: null };
    expect(unlockSize({ value: 0.25, state: "ok", reason: "", prov, unavailable_since: null }))
      .toBe("0.25 % of circulating, supply of 2026-11-27");
    expect(unlockSize({ value: 0.25, state: "stale", reason: "", prov, unavailable_since: null }))
      .toBe("0.25 % of circulating, supply of 2026-11-27 (stale)");
    expect(unlockSize({ value: null, state: "missing", reason: "", prov: null, unavailable_since: null })).toBe("missing");
  });

  it("a null count reads why: the family's sources failed, or the window is not retained; a 0 stays 0", () => {
    const e = events();
    expect(familyCount(e, row({ exchange: 0, official: null }), "exchange")).toBe("0");
    expect(familyCount(e, row({ exchange: 4, official: null }), "official")).toBe("source unavailable");
    expect(familyCount(e, row(null), "exchange")).toBe("not retained");
    expect(familySources(e.families[0])).toBe("bybit-announcements: ok · bybit-instrument-changes: stale");
  });

  it("a window starting before the cutoff reads 'since <date>'", () => {
    expect(countsSince(events())).toBeNull();
    expect(countsSince(events({ counted_from: "2026-09-16T12:00:00Z", headlines_reason: "headlines_not_retained" })))
      .toBe("since 2026-09-16");
  });

  it("the extent covers served finite numbers only", () => {
    expect(extent([0.2, null, -0.1, undefined, Number.NaN, 0.4])).toEqual([-0.1, 0.4]);
    expect(extent([null, undefined])).toBeNull();
  });
});
