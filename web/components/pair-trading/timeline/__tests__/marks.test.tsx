// Timetable v2 Slice 4 marks (frozen 3.5, 3.7, 8.1; TT-40, TT-44): every kind draws its own shape from one <symbol>
// per shape, official items in the market-wide band, incidents as periods with an open-end arrow, a one-off unlock
// as a diamond on its cliff stem, and every mark names its kind. Colour stays the leg's (TT-31).
import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { MarkDefs } from "@/components/pair-trading/timeline/MarkDefs";
import { Timetable } from "@/components/pair-trading/timeline/Timetable";
import { assembleLanes, buildEvents, decodeStubs } from "@/components/pair-trading/timeline/stubs";
import { DAY_MS, toMs } from "@/components/pair-trading/timeline/layout";
import {
  EVENT_KINDS, LANES, STUB_FLAG, type EmissionSegment, type EventKind, type PlannedLine, type TimelineResponseV2,
} from "@/lib/types/pair-trading/timeline";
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

function mount(extra: { emission?: EmissionSegment[]; planned?: PlannedLine[]; stateOf?: (id: string) => string | null } = {},
               r = response()) {
  const label = (id: string) => id;
  const lanes = assembleLanes(r, buildEvents(r, decodeStubs(r), label), LANES, label);
  const win = { from: toMs(r.range.start), to: toMs(r.range.end, true) };
  render(<><MarkDefs /><Timetable lanes={lanes} window={win} range={win} width={1400} today={T0} selectedId={null}
                                  onOpen={() => undefined} {...extra} /></>);
}

const PROV = { source_id: "curated-unlock-schedules", source_label: "Curated", venue: null, observed_at: "2026-11-30T00:00:00Z",
               fetched_at: null, unit: null, quote: null, fx_source_id: null, fx_observed_at: null };
const seg = (id: string, start: string, end: string | null, rate: string): EmissionSegment => ({
  coin_id: "coin-0", event_id: id, start, end, open_end: end === null, tokens_per_year: rate, rate_basis: "as-stated",
  source_id: PROV.source_id, prov: PROV,
});
const plan = (k: number, side: "long" | "short" = "long"): PlannedLine => ({
  id: `p${k}`, kind: k % 3 ? "unlock" : "governance-vote", coin_id: "coin-0", symbol: side === "long" ? "PEPE" : "SHIB", side,
  at: new Date(T0 + (2 + k * 3) * DAY_MS).toISOString().replace(".000Z", "Z"), prec: "day", source_id: "curated-unlock-schedules",
});
const COUNTDOWN = /days? (until|left)|countdown|t-minus|in \d+ days?/i;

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

describe("Slice 4 bands, scheduled lines and vote states (TT-43, TT-45, TT-46)", () => {
  it("a stated rate is a band on its coin's supply row from its step to the next, labelled as stated; an open end has an arrow", () => {
    mount({ emission: [seg("coin-0:a", "2026-11-28", "2026-12-10", "1200000"), seg("coin-0:b", "2026-12-10", null, "600000.25")] });
    const row = screen.getByTestId("pt-tl-row-supply:coin-0");
    const a = screen.getByTestId("pt-tl-emission-coin-0:a");
    const b = screen.getByTestId("pt-tl-emission-coin-0:b");
    expect(row.contains(a) && row.contains(b)).toBe(true);
    expect(a).toHaveTextContent("1200000 tokens a year (stated)");
    expect(b).toHaveTextContent("600000.25 tokens a year (stated)");
    expect(parseFloat(a.style.left) + parseFloat(a.style.width)).toBeCloseTo(parseFloat(b.style.left), 3);   // next step
    expect(screen.queryByTestId("pt-tl-emission-open-coin-0:a")).toBeNull();
    expect(screen.getByTestId("pt-tl-emission-open-coin-0:b")).toBeTruthy();
    expect(parseFloat(b.style.left) + parseFloat(b.style.width)).toBeCloseTo(1400, 0);                         // range end
  });

  it("at most 8 scheduled lines in view, labelled with kind, coin and date, then '+N scheduled'; never a countdown", () => {
    mount({ planned: Array.from({ length: 12 }, (_, k) => plan(k, k % 2 ? "short" : "long")) });
    const lines = document.querySelectorAll(".pt-tl-scheduled");
    expect(lines.length).toBe(8);
    expect(screen.getByTestId("pt-tl-scheduled-more")).toHaveTextContent("+4 scheduled");
    expect(screen.getByTestId("pt-tl-scheduled-label-p1")).toHaveTextContent("scheduled · unlock · SHIB · 2026-12-06");
    expect(screen.getByTestId("pt-tl-scheduled-label-p0")).toHaveTextContent("scheduled · vote ends · PEPE · 2026-12-03");
    expect(screen.getByTestId("pt-tl-scheduled-p1").getAttribute("class")).toContain("pt-tl-scheduled--short");
    expect(document.body.textContent).not.toMatch(COUNTDOWN);
  });

  it("no '+N' while everything fits", () => {
    mount({ planned: [plan(1), plan(2)] });
    expect(document.querySelectorAll(".pt-tl-scheduled").length).toBe(2);
    expect(screen.queryByTestId("pt-tl-scheduled-more")).toBeNull();
  });

  it("a vote's label carries its published state word as source text once its detail is known", () => {
    const r = response();
    const k = r.stubs.id.length;
    const vote: TimelineResponseV2 = { ...r, stubs: {
      id: [...r.stubs.id, "vote"], kind: [...r.stubs.kind, EVENT_KINDS.indexOf("governance-vote")], row: [...r.stubs.row, 0],
      start_ms: [...r.stubs.start_ms, T0 + 25 * DAY_MS], end_ms: [...r.stubs.end_ms, T0 + 30 * DAY_MS],
      known_ms: [...r.stubs.known_ms, T0], prec: [...r.stubs.prec, 0], basis: [...r.stubs.basis, 2],
      scale: [...r.stubs.scale, null], size_pct: [...r.stubs.size_pct, null], flags: [...r.stubs.flags, 0] } };
    expect(vote.stubs.id.length).toBe(k + 1);
    mount({ stateOf: (id) => (id === "vote" ? "active" : null) }, vote);
    const state = screen.getByTestId("pt-tl-state-vote");
    expect(state).toHaveTextContent("active");
    expect(state).toHaveAttribute("data-source-text");
  });
});
