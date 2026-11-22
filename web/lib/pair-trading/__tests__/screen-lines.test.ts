import { describe, expect, it } from "vitest";
import {
  axisGeometry,
  captionFor,
  countsLine,
  fmtPct,
  isDrawn,
  percentile,
  sortByValue,
  toSeries,
} from "@/lib/pair-trading/screen-lines";
import type { ScreenLine, ScreenResponse } from "@/lib/types/pair-trading/screen";

function line(symbol: string, values: (number | null)[], extra: Partial<ScreenLine> = {}): ScreenLine {
  return {
    coin_id: symbol.toLowerCase(), symbol, values, state: "ok", reason: "", quote: "USDT", source_id: "binance-spot",
    market: `${symbol}USDT`, fx_source_id: "bitstamp-spot", own_start: null, first_bar: null, unavailable_since: null,
    observed_at: null, is_btc_reference: false, ...extra,
  };
}

const TIMES = ["2026-11-01T00:00:00Z", "2026-11-01T01:00:00Z", "2026-11-01T02:00:00Z", "2026-11-01T03:00:00Z"];

function response(lines: ScreenLine[], extra: Partial<ScreenResponse> = {}): ScreenResponse {
  return {
    generated_at: "2026-11-18T12:30:00Z", sources: [], anchor_resolved: { instant: TIMES[0], kind: "month",
      requested: "month", rounded: false, tf: "1h" }, tf: "1h", mode: "usd", times: TIMES, lines, list: [],
    own_start_list: [], coverage: { shown: lines.filter(isDrawn).length, hidden: 0,
      unavailable: lines.filter((l) => !isDrawn(l)).length, total: lines.length },
    unavailable_by_state: {}, universe_as_of: "2026-11-16", btc_series: "btc-reference", ...extra,
  };
}

describe("percentile", () => {
  it("is linear interpolation between order statistics (numpy default)", () => {
    expect(percentile([1, 2, 3, 4, 5], 90)).toBeCloseTo(4.6);
    expect(percentile([1, 2, 3, 4, 5], 10)).toBeCloseTo(1.4);
    expect(percentile([7], 90)).toBe(7);
  });
});

describe("toSeries", () => {
  it("keeps null as a break, never fills, and starts a late line at its own first time", () => {
    const late = line("LATE", [null, null, 0, 0.1], { own_start: { date: "2026-11-01", first_bar: TIMES[2] } });
    const gap = line("GAP", [0, null, null, 0.05]);
    const off = line("OFF", [null, null, null, null], { state: "anchor-not-covered" });
    const s = toSeries(response([gap, late, off]), { long: null, short: null }, new Set());
    expect(s.map((x) => x.symbol)).toEqual(["GAP", "LATE"]);
    expect(s[0].values).toEqual([0, null, null, 0.05]);
    expect(s[1].late).toBe(true);
    expect(s[1].start).toBe(2);
    expect(s[1].values).toEqual([null, null, 0, 0.1]);
  });

  it("styles BTC and the legs from the payload and drops hidden lines", () => {
    const btc = line("BTC", [0, 0.01, 0.02, 0.03], { is_btc_reference: true });
    const s = toSeries(response([btc, line("SOL", [0, 1, 1, 1]), line("ETH", [0, 1, 1, 1]), line("X", [0, 1, 1, 1])]),
      { long: "SOL", short: "ETH" }, new Set(["x"]));
    expect(s.map((x) => [x.symbol, x.kind])).toEqual([["BTC", "btc"], ["SOL", "long"], ["ETH", "short"]]);
  });

  it("stale and source-unavailable lines are drawn", () => {
    const s = toSeries(response([line("A", [0, 0.1, null, null], { state: "stale" }),
      line("B", [0, 0.1, null, null], { state: "source-unavailable", unavailable_since: "2026-11-01T02:00:00Z" })]),
    { long: null, short: null }, new Set());
    expect(s.length).toBe(2);
  });
});

describe("axisGeometry", () => {
  it("scales to the bulk, clips a far line and lists it with peak and end", () => {
    const bulk = Array.from({ length: 20 }, (_, i) => line(`C${i}`, [0, -0.1 + i * 0.01, 0.1 - i * 0.01, 0.0]));
    const far = line("FAR", [0, 2.4, 1.5, 1.2]);
    const g = axisGeometry([...bulk, far], { long: null, short: null }, new Set());
    // maxima: C0 0.10, C19 0.09 ... ; the 90th percentile of the 21 maxima is 0.09 (hand-sorted), rounded out to 0.10
    expect(g.hi).toBeCloseTo(0.1);
    expect(g.hi).toBeLessThan(2.4);
    expect(g.top).toEqual([{ symbol: "FAR", coinId: "far", extreme: 2.4, end: 1.2 }]);
    expect(g.bottom).toEqual([]);
  });

  it("a chosen leg outside the bulk widens the axis instead of being clipped", () => {
    const bulk = Array.from({ length: 20 }, (_, i) => line(`C${i}`, [0, 0.05, -0.05, 0.01 * (i % 3)]));
    const g = axisGeometry([...bulk, line("FAR", [0, 2.4, 1.5, 1.2])], { long: "FAR", short: null }, new Set());
    expect(g.hi).toBeCloseTo(2.4);
    expect(g.top).toEqual([]);
  });

  it("0 and the whole BTC line are always inside; nothing listed when all lines fit", () => {
    const g = axisGeometry([line("A", [0.2, 0.3, 0.25, 0.3]), line("BTC", [0, -0.31, 0.1, 0], { is_btc_reference: true })],
      { long: null, short: null }, new Set());
    expect(g.lo).toBeLessThanOrEqual(-0.31);
    expect(g.lo).toBeCloseTo(-0.35);
    expect(g.top).toEqual([]);
    expect(g.bottom).toEqual([]);
  });

  it("a line whose extreme equals the axis bound is inside", () => {
    const ls = Array.from({ length: 12 }, (_, i) => line(`C${i}`, [0, 0.1, 0.05, 0.1]));
    const g = axisGeometry(ls, { long: null, short: null }, new Set());
    expect(g.hi).toBeCloseTo(0.1);
    expect(g.top).toEqual([]);
  });

  it("11 bulk lines clip one far line; with 5 lines the same far line widens the axis", () => {
    const mk = (n: number) => Array.from({ length: n }, (_, i) => line(`C${i}`, [0, 0.05, 0.02, 0.03]));
    const far = line("FAR", [0, 0.9, 0.8, 0.7]);
    expect(axisGeometry([...mk(11), far], { long: null, short: null }, new Set()).top.map((c) => c.symbol))
      .toEqual(["FAR"]);
    const g5 = axisGeometry([...mk(5), far], { long: null, short: null }, new Set());
    expect(g5.top).toEqual([]);
    expect(g5.hi).toBeGreaterThanOrEqual(0.9);
  });

  it("clipped lines are listed in universe order, not by value", () => {
    const bulk = Array.from({ length: 20 }, (_, i) => line(`C${i}`, [0, 0.01, 0.02, 0.01]));
    const g = axisGeometry([line("Z1", [0, 0.5, 0.5, 0.5]), ...bulk, line("Z2", [0, 3, 3, 3])],
      { long: null, short: null }, new Set());
    expect(g.top.map((c) => c.symbol)).toEqual(["Z1", "Z2"]);
  });
});

describe("copy", () => {
  it("captions per mode and bar size, exact text", () => {
    expect(captionFor("usd", "1h")).toBe(
      "Each point: close of a 1h bar in US dollars ÷ open of the anchor bar − 1. A gap breaks the line; it is never filled.");
    expect(captionFor("btc", "15m")).toBe(
      "Each point: (1 + coin return) ÷ (1 + BTC return) − 1, both in US dollars from the open of the anchor bar to the close of each 15m bar. A gap breaks the line; it is never filled.");
  });

  it("formats percent with a sign and two decimals", () => {
    expect(fmtPct(0.1988)).toBe("+19.88%");
    expect(fmtPct(-0.0991)).toBe("-9.91%");
    expect(fmtPct(0)).toBe("0.00%");
  });

  it("counts line adds up and names the per-coin hidden count apart from the narrative filter", () => {
    const r = response([line("A", [0, 1, 1, 1]), line("B", [0, 1, 1, 1]),
      line("C", [null, null, null, null], { state: "anchor-not-covered" })],
    { coverage: { shown: 2, hidden: 3, unavailable: 1, total: 6 }, unavailable_by_state: { "anchor-not-covered": 1 } });
    expect(countsLine(r, new Set(["a"]))).toBe(
      "Drawn 1 · hidden by you 1 · hidden by narrative filter 3 · unavailable 1 (anchor not covered 1) = 6");
  });
});

describe("sortByValue", () => {
  it("changes order only and keeps rows without a value last in both directions", () => {
    const rows = [{ k: "a", v: 2 }, { k: "b", v: null }, { k: "c", v: -1 }, { k: "d", v: 5 }];
    expect(sortByValue(rows, (r) => r.v, "desc").map((r) => r.k)).toEqual(["d", "a", "c", "b"]);
    expect(sortByValue(rows, (r) => r.v, "asc").map((r) => r.k)).toEqual(["c", "a", "d", "b"]);
    expect(rows.map((r) => r.k)).toEqual(["a", "b", "c", "d"]);
  });
});

describe("utcTick", () => {
  it("reads like the mockup", async () => {
    const { utcTick } = await import("@/lib/pair-trading/screen-lines");
    expect(utcTick(Date.parse("2026-11-01T00:00:00Z"), 20 * 86_400_000)).toBe("Nov 01");
    expect(utcTick(Date.parse("2026-11-01T06:00:00Z"), 86_400_000)).toBe("Nov 01 06:00");
  });
});

describe("state shown once (Phase 02 rule: a cell shows its state only when it differs from its source's)", () => {
  it("a stale line on a stale source carries no note; a different state does", async () => {
    const { sourceStates, stateNote } = await import("@/lib/pair-trading/screen-lines");
    const r = response([line("A", [0, 0.1, null, null], { state: "stale" }),
      line("B", [0, 0.1, null, null], { state: "stale", source_id: "bybit-spot" })], {
      sources: [
        { source_id: "binance-spot", label: "Binance spot", family: "bars", state: "stale", last_success_at: null,
          unavailable_since: null, covered: 1, total: 2 },
        { source_id: "bybit-spot", label: "Bybit spot", family: "bars", state: "ok", last_success_at: null,
          unavailable_since: null, covered: 1, total: 2 },
      ] });
    expect(stateNote(r.lines[0], r)).toBeNull();
    expect(stateNote(r.lines[1], r)).toBe("stale");
    expect(stateNote(line("C", [0, 0.1, 0.1, 0.1]), r)).toBeNull();
    expect(sourceStates(r)).toBe("Binance spot: stale; Bybit spot: ok");
  });

  it("N1: the header dates each source (unavailable since, its own newest bar); a line's own date shows when it differs", async () => {
    const { sinceNote, sourceStates } = await import("@/lib/pair-trading/screen-lines");
    const r = response([
      line("A", [0, 0.1, null, null], { state: "source-unavailable", unavailable_since: "2026-11-01T02:30:00Z",
        observed_at: "2026-11-01T02:00:00Z" }),
      line("B", [0, 0.1, 0.2, null], { state: "source-unavailable", unavailable_since: "2026-11-01T01:30:00Z",
        observed_at: "2026-11-01T01:00:00Z" }),
      line("C", [0, 0.1, 0.2, 0.3], { source_id: "bybit-spot", observed_at: "2026-11-01T03:00:00Z" }),
    ], { sources: [
      { source_id: "binance-spot", label: "Binance spot", family: "bars", state: "unavailable", last_success_at: null,
        unavailable_since: "2026-11-01T02:30:00Z", covered: 2, total: 3 },
      { source_id: "bybit-spot", label: "Bybit spot", family: "bars", state: "ok", last_success_at: null,
        unavailable_since: null, covered: 1, total: 3 },
    ] });
    expect(sourceStates(r)).toBe(
      "Binance spot: unavailable since 2026-11-01 02:30 UTC · newest bar 2026-11-01 02:00 UTC; "
      + "Bybit spot: ok · newest bar 2026-11-01 03:00 UTC");
    expect(sinceNote(r.lines[0], r)).toBeNull();                                // same as its source's
    expect(sinceNote(r.lines[1], r)).toBe("since 2026-11-01 01:30 UTC");       // differs: shown on the line
  });
});
