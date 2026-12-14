import { describe, expect, it } from "vitest";
import { DEFAULT_SELECTION, parseSelection, selectionQuery, serializeSelection } from "@/lib/pair-trading/selection";

const q = (s: string) => new URLSearchParams(s);

describe("parseSelection / serializeSelection", () => {
  it("round-trips every parameter of REF section 7", () => {
    const qs = "long=SHIB&short=PEPE&narr=memecoins,unassigned&anchor=bars:30&tf=4h&mode=btc&wl=0.25&n=2500&chart=co-movement&cm=4h-90d";
    const s = parseSelection(q(qs));
    expect(s).toEqual({ long: "SHIB", short: "PEPE", narr: ["memecoins", "unassigned"], anchor: "bars:30", tf: "4h",
                        mode: "btc", wl: 0.25, n: 2500, chart: "co-movement", cm: "4h-90d", notes: [] });
    expect(serializeSelection(s)).toBe(qs);
    expect(parseSelection(q(serializeSelection(s)))).toEqual(s);
  });

  it("omits defaults and parses an empty query to the defaults", () => {
    expect(parseSelection(q(""))).toEqual(DEFAULT_SELECTION);
    expect(serializeSelection(DEFAULT_SELECTION)).toBe("");
    expect(serializeSelection({ ...DEFAULT_SELECTION, long: "SHIB" })).toBe("long=SHIB");
  });

  it.each(["day", "week", "month", "bars:1", "2026-11-17T06:00:00Z", "2026-11-17T06:00Z"])("accepts anchor %s",
    (anchor) => {
      expect(parseSelection(q(`anchor=${anchor}`)).anchor).toBe(anchor);
    });

  it.each([
    ["mode=eur", "mode", "usd"],
    ["tf=2h", "tf", null],
    ["anchor=bars:0", "anchor", null],
    ["anchor=2026-13-45T00:00:00Z", "anchor", null],
    ["anchor=yesterday", "anchor", null],
    ["wl=1", "wl", 0.5],
    ["wl=0", "wl", 0.5],
    ["wl=abc", "wl", 0.5],
    ["n=-5", "n", 1000],
    ["n=0", "n", 1000],
    ["long=shib", "long", null],
    ["long=..%2FX", "long", null],
  ] as const)("rejects %s with a note", (qs, key, expected) => {
    const s = parseSelection(q(qs));
    expect(s[key]).toBe(expected);
    expect(s.notes).toHaveLength(1);
  });

  it("drops a leg not in the list with a visible note, keeps it while the list is unknown", () => {
    const universe = new Set(["SHIB", "PEPE"]);
    const s = parseSelection(q("long=SHIB&short=DOGE"), universe);
    expect([s.long, s.short]).toEqual(["SHIB", null]);
    expect(s.notes).toEqual(["Short leg DOGE is not in the list and was dropped."]);
    expect(parseSelection(q("long=SHIB&short=DOGE")).short).toBe("DOGE");
  });

  it("requires the legs to differ", () => {
    const s = parseSelection(q("long=SHIB&short=SHIB"));
    expect([s.long, s.short]).toEqual(["SHIB", null]);
    expect(s.notes[0]).toMatch(/must differ/);
  });

  it("dedupes narratives and drops malformed ids", () => {
    const s = parseSelection(q("narr=layer-2,layer-2,Bad_Id"));
    expect(s.narr).toEqual(["layer-2"]);
    expect(s.notes).toHaveLength(1);
  });
});

describe("chart and cm (Phase 03, CR-CM-1)", () => {
  it("defaults stay out of the URL; set values round-trip", () => {
    const d = parseSelection(q(""));
    expect([d.chart, d.cm]).toEqual(["returns", "1h-30d"]);
    expect(serializeSelection(d)).toBe("");
    const s = parseSelection(q("chart=co-movement&cm=4h-90d"));
    expect([s.chart, s.cm, s.notes]).toEqual(["co-movement", "4h-90d", []]);
    expect(serializeSelection(s)).toBe("chart=co-movement&cm=4h-90d");
  });

  it("refuses 1d-7d with a visible note and drops unknown values with a note", () => {
    const s = parseSelection(q("cm=1d-7d"));
    expect(s.cm).toBe("1h-30d");
    expect(s.notes).toEqual(["Co-movement 1d-7d is not shown: daily returns over 7 days."]);
    const u = parseSelection(q("cm=1m-30d&chart=scatter"));
    expect([u.cm, u.chart]).toEqual(["1h-30d", "returns"]);
    expect(u.notes).toHaveLength(2);
  });
});

describe("selectionQuery (PT-UI-1 review, D-10)", () => {
  it("rewrites the selection keys and keeps every other key in order", () => {
    const current = q("long=ARB&tl_from=2026-11-01&tf=1h&tl_asof=2026-12-11T16:00:00Z&pt_tab=pairs");
    const next = { ...parseSelection(current), long: null, short: "ARB", tf: null };
    expect(selectionQuery(current, next)).toBe("short=ARB&tl_from=2026-11-01&tl_asof=2026-12-11T16:00:00Z&pt_tab=pairs");
  });

  it("an empty selection with no other keys gives an empty query", () => {
    expect(selectionQuery(q("long=ARB"), { ...DEFAULT_SELECTION })).toBe("");
  });
});
