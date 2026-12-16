// Timetable v2 Slice 4 marks (frozen 3.5, 3.7, 8.1; TT-40, TT-44): every kind draws its own shape from one <symbol>
// per shape, official items in the market-wide band, incidents as periods with an open-end arrow, a one-off unlock
// as a diamond on its cliff stem, and every mark names its kind. Colour stays the leg's (TT-31).
import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { MarkDefs } from "@/components/pair-trading/timeline/MarkDefs";
import { Timetable } from "@/components/pair-trading/timeline/Timetable";
import { assembleLanes, buildEvents, decodeStubs } from "@/components/pair-trading/timeline/stubs";
import { DAY_MS, toMs } from "@/components/pair-trading/timeline/layout";
import { EVENT_KINDS, LANES, STUB_FLAG, type EventKind, type TimelineResponseV2 } from "@/lib/types/pair-trading/timeline";
import { bigTimeline } from "./fixtures-v2";

const T0 = toMs("2026-12-01");
const OPEN = STUB_FLAG.open_end;
const MARKET = STUB_FLAG.market_row;
// id, kind, row (index into rows or market_wide_rows), day offset, end day offset (null: point), flags
const EVENTS: [string, EventKind, number, number, number | null, number][] = [
  ["u-one", "unlock", 0, 1, null, STUB_FLAG.one_off],
  ["u-step", "unlock", 0, 4, null, STUB_FLAG.step_change],
  ["u-plain", "unlock", 0, 7, null, 0],
  ["lst", "listing", 0, 10, null, 0],
  ["dls", "delisting", 0, 13, null, 0],
  ["news", "news", 0, 16, null, 0],
  ["rel", "protocol-release", 0, 19, null, 0],
  ["adv", "security-advisory", 1, 22, null, STUB_FLAG.both_legs],
  ["wide", "market-wide", 0, 2, null, MARKET],
  ["off", "official-notice", 0, 8, null, MARKET],
  ["inc-done", "service-incident", 1, 3, 5, MARKET],
  ["inc-open", "service-incident", 1, 12, null, MARKET | OPEN],
];

function response(): TimelineResponseV2 {
  const base = bigTimeline(0, 2);
  const ev = [...EVENTS].sort((a, b) => a[3] - b[3]);
  return {
    ...base,
    range: { start: "2026-11-25", end: "2027-01-05", default: false, max_days: 731 },
    rows: base.rows.map((r, k) => ({ ...r, coverage: [], symbol: k ? "SHIB" : "PEPE" })),
    market_wide_rows: [
      { row_id: "market-wide:sec-press", coin_id: null, symbol: null, source_id: "sec-press", pinned: null, coverage: [] },
      { row_id: "market-wide:status-kraken", coin_id: null, symbol: null, source_id: "status-kraken", pinned: null, coverage: [] },
    ],
    stubs: {
      id: ev.map((e) => e[0]), kind: ev.map((e) => EVENT_KINDS.indexOf(e[1])), row: ev.map((e) => e[2]),
      start_ms: ev.map((e) => T0 + e[3] * DAY_MS), end_ms: ev.map((e) => (e[4] === null ? null : T0 + e[4] * DAY_MS)),
      known_ms: ev.map((e) => T0 + e[3] * DAY_MS), prec: ev.map(() => 0), basis: ev.map(() => 2),
      scale: ev.map((e) => (e[1] === "unlock" ? 0.5 : null)), size_pct: ev.map((e) => (e[1] === "unlock" ? 1.2 : null)),
      flags: ev.map((e) => e[5]),
    },
  };
}

function mount() {
  const r = response();
  const label = (id: string) => id;
  const lanes = assembleLanes(r, buildEvents(r, decodeStubs(r), label), LANES, label);
  const win = { from: toMs(r.range.start), to: toMs(r.range.end, true) };
  render(<><MarkDefs /><Timetable lanes={lanes} window={win} range={win} width={1400} today={T0} selectedId={null}
                                  onOpen={() => undefined} /></>);
}

const mark = (id: string) => screen.getByTestId(`pt-tl-mark-${id}`);

describe("Slice 4 marks (TT-40, TT-44)", () => {
  it.each([
    ["u-one", "diamond-stem", "one-off unlock"], ["u-step", "diamond", "step-change unlock"], ["u-plain", "diamond", "unlock"],
    ["lst", "circle", "listing"], ["dls", "square", "delisting"], ["wide", "tick", "market-wide notice"],
    ["off", "tick-round", "official notice"], ["news", "dot", "news"], ["rel", "hexagon", "protocol release"],
    ["adv", "ring", "security advisory"],
  ])("%s draws the %s symbol and names its kind", (id, shape, phrase) => {
    mount();
    const el = mark(id);
    expect(el.dataset.shape).toBe(shape);
    expect(el.querySelector("use")?.getAttribute("href")).toBe(`#pt-tl-sym-${shape}`);
    expect(document.getElementById(`pt-tl-sym-${shape}`)?.tagName.toLowerCase()).toBe("symbol");
    expect(el.getAttribute("aria-label")!.startsWith(`${phrase}, `)).toBe(true);
  });

  it("a one-off unlock's symbol carries its cliff stem; other diamonds have none", () => {
    mount();
    expect(document.querySelector("#pt-tl-sym-diamond-stem .pt-tl-glyph__stem")).not.toBeNull();
    expect(document.querySelector("#pt-tl-sym-diamond .pt-tl-glyph__stem")).toBeNull();
  });

  it("official notices and incidents sit in the market-wide band of the headlines lane", () => {
    mount();
    const lane = screen.getByTestId("pt-tl-lane-headlines");
    const band = (source: string) => {
      const row = screen.getByTestId(`pt-tl-row-headlines:market-wide:${source}`);
      expect(lane.contains(row)).toBe(true);
      const top = parseFloat(lane.style.top) + parseFloat(row.style.top);
      return [top, top + parseFloat(row.style.height)] as const;
    };
    const inside = (id: string, [a, b]: readonly [number, number]) => {
      const y = parseFloat(mark(id).style.top);
      expect(y >= a && y < b).toBe(true);
    };
    for (const id of ["off", "wide"]) inside(id, band("sec-press"));
    for (const id of ["inc-done", "inc-open"]) inside(id, band("status-kraken"));
    expect(mark("off").getAttribute("aria-label")).toContain("market-wide · sec-press");
    expect(mark("inc-open").getAttribute("aria-label")).toContain("market-wide · status-kraken");
  });

  it("incidents are periods; a running one runs to the range end with an open-end arrow", () => {
    mount();
    const done = mark("inc-done");
    const open = mark("inc-open");
    expect(done.dataset.shape).toBe("bar");
    expect(done.classList.contains("pt-tl-mark--span")).toBe(true);
    expect(done.dataset.openEnd).toBeUndefined();
    expect(screen.queryByTestId("pt-tl-open-end-inc-done")).toBeNull();
    expect(open.classList.contains("pt-tl-mark--span")).toBe(true);
    expect(open.dataset.openEnd).toBe("true");
    expect(screen.getByTestId("pt-tl-open-end-inc-open")).toBeTruthy();
    expect(open.getAttribute("aria-label")).toContain("no end stated yet");
    expect(parseFloat(open.style.width)).toBeGreaterThan(parseFloat(done.style.width));
  });

  it("a both-legs item rings on both leg rows and says so; colour is the leg's", () => {
    mount();
    expect(mark("adv").dataset.leg).toBe("both");
    expect(mark("adv-both").dataset.leg).toBe("both");
    expect(mark("adv").getAttribute("aria-label")).toContain("concerns both legs");
    expect(mark("news").dataset.leg).toBe("long");
  });
});
