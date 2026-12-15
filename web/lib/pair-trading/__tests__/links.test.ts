import { describe, expect, it } from "vitest";
import {
  EVIDENCE_HEADLINES_ID, evidenceHeadlinesHref, keepQueryHref, keepQueryTabHref, linkState, pairAtEventHref, readLinkState,
  rowHref, tabHref, timelineAtEventHref, viewHref,
} from "@/lib/pair-trading/links";
import { parseViewParams } from "@/lib/pair-trading/view-params";

const FROM = "long=ARB&short=OP&narr=layer-2&anchor=month&tf=4h&mode=btc&wl=0.25&n=2500&cm=4h-90d"
  + "&tl_from=2026-11-01&tl_to=2026-12-01&tl_asof=2026-12-11T16:00:00Z";
const state = linkState(new URLSearchParams(FROM));

describe("links.ts round trips (UI-5, UI spec 8.1)", () => {
  it("parses the whole state of a query", () => {
    expect(state.selection.long).toBe("ARB");
    expect(state.selection.cm).toBe("4h-90d");
    expect(state.asof).toBe("2026-12-11T16:00:00Z");
    expect(state.range).toEqual({ from: "2026-11-01", to: "2026-12-01" });
  });

  it("every view link reproduces the state; only the Timeline carries the range", () => {
    for (const view of ["screen", "pair", "timeline"] as const) {
      const { path, state: back } = readLinkState(viewHref(view, state));
      expect(path).toBe({ screen: "/pair-trading", pair: "/pair-trading/pair", timeline: "/pair-trading/timeline" }[view]);
      expect(back).toEqual({ ...state, range: view === "timeline" ? state.range : null });
    }
  });

  it("Screen row -> Pair and Timeline: the row's coin becomes the leg, everything else is kept", () => {
    const pair = readLinkState(rowHref("pair", state, "SHIB", "long"));
    expect(pair.path).toBe("/pair-trading/pair");
    expect(pair.state).toEqual({ ...state, range: null, selection: { ...state.selection, long: "SHIB" } });
    const tl = readLinkState(rowHref("timeline", state, "SHIB", "short"));
    expect(tl.state).toEqual({ ...state, selection: { ...state.selection, short: "SHIB" } });
  });

  it("a row coin that is already the other leg swaps out of it rather than doubling", () => {
    const { state: back } = readLinkState(rowHref("pair", state, "OP", "long"));
    expect(back.selection.long).toBe("OP");
    expect(back.selection.short).toBeNull();
    expect(back.selection.notes).toEqual([]);
  });

  it("Pair evidence -> Timeline at the event: the event's range, legs and tl_asof kept", () => {
    const range = { from: "2026-10-01", to: "2026-10-31" };
    const { path, state: back } = readLinkState(timelineAtEventHref(state, range));
    expect(path).toBe("/pair-trading/timeline");
    expect(back).toEqual({ ...state, range });
  });

  it("Timeline inspector -> Pair at the event's t0: the anchor is the event's UTC instant", () => {
    const t0 = Date.UTC(2026, 9, 14, 12, 0, 0);
    const { state: back } = readLinkState(pairAtEventHref(state, t0));
    expect(back.selection.anchor).toBe("2026-10-14T12:00:00Z");
    expect(back).toEqual({ ...state, range: null, selection: { ...state.selection, anchor: "2026-10-14T12:00:00Z" } });
  });

  it("no link carries a local time (UI-60)", () => {
    const hrefs = [viewHref("timeline", state), rowHref("pair", state, "SHIB", "long"), pairAtEventHref(state, 1.7e12)];
    for (const h of hrefs) {
      for (const [k, v] of new URLSearchParams(h.split("?")[1])) {
        if (/T\d{2}:\d{2}/.test(v)) expect(v, k).toMatch(/Z$/);
      }
    }
  });

  it("SectionNav keeps every key of the query, tl_asof included, and drops a malformed tl_asof", () => {
    expect(keepQueryHref("/pair-trading/pair", new URLSearchParams("long=ARB&narr=a,b&pt_tab=pairs&tl_asof=2026-12-11T16:00:00Z")))
      .toBe("/pair-trading/pair?long=ARB&narr=a,b&pt_tab=pairs&tl_asof=2026-12-11T16:00:00Z");
    expect(keepQueryHref("/pair-trading", new URLSearchParams("tl_asof=yesterday"))).toBe("/pair-trading");
    expect(keepQueryHref("/pair-trading", new URLSearchParams(""))).toBe("/pair-trading");
  });

  it("tabHref opens a /pair-trading tab with the selection and tl_asof kept; Screen writes no pt_tab (PT-UI-2a)", () => {
    for (const tab of ["screen", "conditions", "headlines"] as const) {
      const href = tabHref(tab, state);
      const { path, state: back } = readLinkState(href);
      expect(path).toBe("/pair-trading");
      expect(back).toEqual({ ...state, range: null });
      expect(parseViewParams(new URLSearchParams(href.split("?")[1])).tab).toBe(tab);
      expect(href.includes("pt_tab=")).toBe(tab !== "screen");
    }
    expect(tabHref("screen", linkState(new URLSearchParams("")))).toBe("/pair-trading");
    expect(tabHref("headlines", linkState(new URLSearchParams("")))).toBe("/pair-trading?pt_tab=headlines");
  });

  it("keepQueryTabHref keeps every key of the query and only changes pt_tab (the tab row, D-P2-3)", () => {
    const cur = new URLSearchParams("long=ARB&pt_cols=2&tl_from=2026-11-01&pt_tab=pairs&tl_asof=2026-12-11T16:00:00Z");
    expect(keepQueryTabHref("headlines", cur))
      .toBe("/pair-trading?long=ARB&pt_cols=2&tl_from=2026-11-01&pt_tab=headlines&tl_asof=2026-12-11T16:00:00Z");
    expect(keepQueryTabHref("screen", cur)).toBe("/pair-trading?long=ARB&pt_cols=2&tl_from=2026-11-01&tl_asof=2026-12-11T16:00:00Z");
    expect(keepQueryTabHref("conditions", new URLSearchParams(""))).toBe("/pair-trading?pt_tab=conditions");
  });

  it("evidenceHeadlinesHref opens the Pair page at the leg evidence's Tagged headlines (PT-UI-2a D-P2-8)", () => {
    const href = evidenceHeadlinesHref(state);
    const [base, hash] = href.split("#");
    expect(hash).toBe(EVIDENCE_HEADLINES_ID);
    const { path, state: back } = readLinkState(base);
    expect(path).toBe("/pair-trading/pair");
    expect(back).toEqual({ ...state, range: null });
  });
});
