import { describe, expect, it } from "vitest";
import {
  DEFAULT_VIEW, MAX_SET, parseViewParams, readAsof, writeAsof, writeViewParams,
} from "@/lib/pair-trading/view-params";

const q = (s: string) => new URLSearchParams(s);

describe("parseViewParams (UI-4)", () => {
  it("round-trips every key of UI spec 4.2 and tl_asof", () => {
    const qs = "pt_tab=co-movement&pt_cols=3&pt_set=ARB,OP&pt_cmo=cluster&pt_cmd=1&pt_coin=SHIB&pt_canvas=spread-z"
      + "&pt_split=72&pt_ev=supply&tl_asof=2026-12-11T16:00:00Z";
    const v = parseViewParams(q(qs));
    expect(v).toEqual({ tab: "co-movement", cols: "3", set: ["ARB", "OP"], cmo: "cluster", cmd: true, coin: "SHIB",
                        canvas: "spread-z", split: 72, ev: "supply", asof: "2026-12-11T16:00:00Z", notes: [] });
    expect(parseViewParams(writeViewParams(new URLSearchParams(), v))).toEqual(v);
  });

  it("an empty query is the defaults, and the defaults write nothing", () => {
    expect(parseViewParams(q(""))).toEqual(DEFAULT_VIEW);
    expect(writeViewParams(new URLSearchParams(), DEFAULT_VIEW).toString()).toBe("");
  });

  it("drops every bad value with a note and keeps the rest", () => {
    const v = parseViewParams(q("pt_tab=verdicts&pt_cols=5&pt_cmo=alpha&pt_cmd=yes&pt_coin=shib!&pt_canvas=x"
      + "&pt_split=39&pt_ev=news&pt_set=ARB,bad coin,ARB"));
    expect(v).toEqual({ ...DEFAULT_VIEW, set: ["ARB"], notes: v.notes });
    expect(v.notes).toHaveLength(9);
    expect(v.notes.join(" ")).toContain('"verdicts"');
    expect(v.notes.join(" ")).toContain('"39"');
  });

  it("pt_split takes 40 to 80 or full; one-digit and three-digit values are dropped", () => {
    expect(parseViewParams(q("pt_split=40")).split).toBe(40);
    expect(parseViewParams(q("pt_split=80")).split).toBe(80);
    expect(parseViewParams(q("pt_split=full")).split).toBe("full");
    for (const bad of ["81", "100", "7", "60.5", "-50"]) {
      const v = parseViewParams(q(`pt_split=${bad}`));
      expect(v.split, bad).toBeNull();
      expect(v.notes, bad).toHaveLength(1);
    }
  });

  it("the set keeps at most 30 coins and names each one it drops", () => {
    const coins = Array.from({ length: MAX_SET + 2 }, (_, i) => `C${i}`);
    const v = parseViewParams(q(`pt_set=${coins.join(",")}`));
    expect(v.set).toEqual(coins.slice(0, MAX_SET));
    expect(v.notes).toEqual([`Set coin C30 was dropped: the set holds at most 30 coins.`,
                             `Set coin C31 was dropped: the set holds at most 30 coins.`]);
  });

  it("other keys of the query are kept when the view keys are written", () => {
    const out = writeViewParams(q("long=SHIB&pt_tab=pairs&tl_from=2026-11-01"), { ...DEFAULT_VIEW, cmd: true });
    expect(out.toString()).toBe("long=SHIB&tl_from=2026-11-01&pt_cmd=1");
  });
});

describe("readAsof / writeAsof (D-P1-3, UI-60)", () => {
  it("keeps a UTC instant", () => {
    expect(readAsof(q("tl_asof=2026-12-11T16:00Z"))).toEqual({ asof: "2026-12-11T16:00Z", note: null });
    expect(readAsof(q("tl_asof=2026-12-11T16:00:05.250Z")).asof).toBe("2026-12-11T16:00:05.250Z");
    expect(readAsof(q(""))).toEqual({ asof: null, note: null });
  });

  it("drops a local time, an offset, a bare date and an impossible date, with a note", () => {
    for (const bad of ["2026-12-11T17:00", "2026-12-11T17:00+01:00", "2026-12-11", "2026-13-40T00:00Z", "live"]) {
      const r = readAsof(q(`tl_asof=${encodeURIComponent(bad)}`));
      expect(r.asof, bad).toBeNull();
      expect(r.note, bad).toContain("not a UTC instant");
    }
  });

  it("writes only a valid UTC instant and clears the key otherwise", () => {
    expect(writeAsof(q("long=A"), "2026-12-11T16:00:00Z").get("tl_asof")).toBe("2026-12-11T16:00:00Z");
    expect(writeAsof(q("tl_asof=2026-12-11T16:00:00Z"), null).has("tl_asof")).toBe(false);
    expect(writeAsof(q(""), "2026-12-11T17:00").has("tl_asof")).toBe(false);
  });
});
