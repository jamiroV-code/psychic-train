import { describe, expect, it } from "vitest";
import {
  CLUSTER_PX, DAY_MS, PRESETS, centerOn, clampWindow, clusterPoints, coverageLabel, gapSegments, makeScale,
  mergeGapSegments, packIntervals, panWindow, placeGapLabel, placeMarkLabels, presetWindow, textWidth, toMs, zoomWindow,
  type Box,
} from "@/components/pair-trading/timeline/layout";
import type { KindCoverage } from "@/lib/types/pair-trading/timeline";

const SPAN = { from: toMs("2026-09-01"), to: toMs("2027-03-01") };
const TODAY = toMs("2026-12-09");

function cov(over: Partial<KindCoverage> = {}): KindCoverage {
  return { kind: "unlock", state: "ok", note: "events-in-range", reason: null, covered_from: null, covered_to: null,
           unavailable_since: null, gaps: [], ...over };
}

describe("dates", () => {
  it("reads a date as UTC midnight and a date end as the end of that day", () => {
    expect(toMs("2026-12-09")).toBe(Date.UTC(2026, 11, 9));
    expect(toMs("2026-12-09", true)).toBe(Date.UTC(2026, 11, 10) - 1000);
    expect(toMs("2026-12-09T10:30:00Z")).toBe(Date.UTC(2026, 11, 9, 10, 30));
  });
});

describe("anchor-bounded clustering", () => {
  it("does not chain: marks 20 px apart split at the 26 px anchor bound", () => {
    const pts = [0, 20, 40, 60, 80].map((x, i) => ({ id: `e${i}`, x }));
    expect(clusterPoints(pts).map((c) => c.ids)).toEqual([["e0", "e1"], ["e2", "e3"], ["e4"]]);
  });

  it("keeps every member within 26 px of its cluster's anchor and sorts input first", () => {
    const pts = [{ id: "c", x: 105 }, { id: "a", x: 100 }, { id: "b", x: 126 }, { id: "d", x: 127 }];
    const out = clusterPoints(pts);
    expect(out.map((c) => c.ids)).toEqual([["a", "c", "b"], ["d"]]);
    for (const c of out) expect(Math.max(...c.xs) - c.anchor).toBeLessThanOrEqual(CLUSTER_PX);
    expect(out[0].x).toBeCloseTo((100 + 105 + 126) / 3);
  });

  it("a single mark is its own cluster", () => {
    expect(clusterPoints([{ id: "x", x: 5 }])).toEqual([{ ids: ["x"], xs: [5], anchor: 5, x: 5 }]);
  });
});

describe("sweep-line interval packing", () => {
  it("assigns tracks with zero overlaps on a dense set", () => {
    const items = Array.from({ length: 40 }, (_, i) => ({ id: `v${i}`, x0: (i * 37) % 300, x1: ((i * 37) % 300) + 20 + (i % 7) * 15 }));
    const { track, tracks } = packIntervals(items);
    for (const a of items) {
      for (const b of items) {
        if (a.id >= b.id || track[a.id] !== track[b.id]) continue;
        expect(a.x1 + 2 <= b.x0 || b.x1 + 2 <= a.x0).toBe(true);
      }
    }
    expect(tracks).toBe(Math.max(...Object.values(track)) + 1);
  });

  it("reuses the first free track", () => {
    const { track, tracks } = packIntervals([{ id: "a", x0: 0, x1: 10 }, { id: "b", x0: 5, x1: 15 },
                                             { id: "c", x0: 20, x1: 30 }]);
    expect(track).toEqual({ a: 0, b: 1, c: 0 });
    expect(tracks).toBe(2);
  });
});

describe("window presets, pan, zoom and clamping", () => {
  it("presets are 7D, 30D, 90D, 180D and All", () => {
    expect(PRESETS).toEqual(["7D", "30D", "90D", "180D", "All"]);
  });

  it("a day preset centres on today; All is the data span", () => {
    expect(presetWindow("30D", TODAY, SPAN)).toEqual({ from: TODAY - 15 * DAY_MS, to: TODAY + 15 * DAY_MS });
    expect(presetWindow("All", TODAY, SPAN)).toEqual(SPAN);
  });

  it("a preset near the span edge is shifted inside it, never cut", () => {
    const w = presetWindow("90D", toMs("2027-02-25"), SPAN);
    expect(w).toEqual({ from: SPAN.to - 90 * DAY_MS, to: SPAN.to });
  });

  it("a window wider than the span becomes the span", () => {
    expect(clampWindow({ from: SPAN.from - DAY_MS, to: SPAN.to + DAY_MS }, SPAN)).toEqual(SPAN);
  });

  it("pan moves by a quarter of the width and stops at the edge", () => {
    const w = presetWindow("30D", TODAY, SPAN);
    expect(panWindow(w, 1, SPAN)).toEqual({ from: w.from + 7.5 * DAY_MS, to: w.to + 7.5 * DAY_MS });
    const edge = { from: SPAN.from, to: SPAN.from + 30 * DAY_MS };
    expect(panWindow(edge, -1, SPAN)).toEqual(edge);
  });

  it("zoom in halves, zoom out doubles around the centre; limits one day and the span", () => {
    const w = presetWindow("30D", TODAY, SPAN);
    expect(zoomWindow(w, "in", SPAN)).toEqual({ from: TODAY - 7.5 * DAY_MS, to: TODAY + 7.5 * DAY_MS });
    expect(zoomWindow(w, "out", SPAN)).toEqual({ from: TODAY - 30 * DAY_MS, to: TODAY + 30 * DAY_MS });
    const day = { from: TODAY, to: TODAY + DAY_MS };
    expect(zoomWindow(day, "in", SPAN)).toEqual(day);
    expect(zoomWindow(SPAN, "out", SPAN)).toEqual(SPAN);
  });

  it("click-to-move centres the window on the clicked time, clamped", () => {
    const w = presetWindow("30D", TODAY, SPAN);
    expect(centerOn(w, toMs("2026-11-01"), SPAN)).toEqual({ from: toMs("2026-10-17"), to: toMs("2026-11-16") });
    expect(centerOn(w, SPAN.to, SPAN)).toEqual({ from: SPAN.to - 30 * DAY_MS, to: SPAN.to });
  });

  it("the scale maps the window onto the pixel width", () => {
    const s = makeScale({ from: 0, to: 1000 }, 500);
    expect(s(new Date(500))).toBe(250);
  });
});

describe("gap segments from KindCoverage (never 0)", () => {
  const range = { from: toMs("2026-12-01"), to: toMs("2026-12-31", true) };

  it("partly covered: the parts outside the covered span read not covered", () => {
    const segs = gapSegments(cov({ note: "partly-covered", covered_from: "2026-12-05T00:00:00Z",
                                   covered_to: "2026-12-20T00:00:00Z" }), range);
    expect(segs.map((s) => [s.from, s.to, s.label])).toEqual([
      [range.from, toMs("2026-12-05T00:00:00Z"), "not covered"],
      [toMs("2026-12-20T00:00:00Z"), range.to, "not covered"],
    ]);
  });

  it("a covered span wholly outside the range leaves the whole range not covered", () => {
    for (const [from, to] of [["2027-02-01", "2027-03-01"], ["2026-10-01", "2026-11-01"]]) {
      expect(gapSegments(cov({ note: "partly-covered", covered_from: from, covered_to: to }), range))
        .toEqual([{ from: range.from, to: range.to, label: "not covered", tone: "uncovered" }]);
    }
  });

  it("collection gaps are named with their dates", () => {
    const segs = gapSegments(cov({ note: "collection-gap", covered_from: "2026-11-01", covered_to: "2027-01-31",
                                   gaps: [{ start: "2026-12-02T00:00:00Z", end: "2026-12-03T12:00:00Z" }] }), range);
    expect(segs).toEqual([{ from: toMs("2026-12-02T00:00:00Z"), to: toMs("2026-12-03T12:00:00Z"),
                            label: "collection gap 2026-12-02 to 2026-12-03", tone: "gap" }]);
  });

  it.each([
    ["no-unlock-schedule-in-source", "not-covered", "no unlock schedule in the source"],
    ["no-governance-source", "not-covered", "no governance source for this coin"],
    ["governance-space-unverified", "identity-unverified", "governance space unverified"],
    ["not-collected-yet", "not-collected-yet", "not collected yet"],
    ["not-covered", "not-covered", "not covered"],
    ["source-unavailable", "source-unavailable", "source unavailable"],
  ] as const)("%s covers the whole range with its phrase", (note, state, label) => {
    const segs = gapSegments(cov({ note, state }), range);
    expect(segs).toEqual([{ from: range.from, to: range.to, label, tone: note === "source-unavailable" ? "unavailable" : "uncovered" }]);
    expect(label).not.toMatch(/^0$|\b0\b/);
  });

  it("a failing source after a covered span is dated", () => {
    const segs = gapSegments(cov({ note: "partly-covered", state: "source-unavailable", covered_from: "2026-11-01",
                                   covered_to: "2026-12-08T00:00:00Z", unavailable_since: "2026-12-09T00:00:00Z" }), range);
    expect(segs.at(-1)).toEqual({ from: toMs("2026-12-08T00:00:00Z"), to: range.to,
                                  label: "source unavailable since 2026-12-09", tone: "unavailable" });
  });

  it("a covered range has no segment and its label states the note", () => {
    expect(gapSegments(cov({ covered_from: "2026-01-01", covered_to: "2027-12-31" }), range)).toEqual([]);
    expect(coverageLabel(cov({ note: "no-event-in-range" }))).toBe("no event in range");
    expect(coverageLabel(cov({ note: "schedule-has-no-events" }))).toBe("schedule has no events");
  });
});

describe("label placement (no overlap, no clipping)", () => {
  const box = (x0: number, x1: number, y0 = 0, y1 = 20) => ({ x0, x1, y0, y1 });
  const overlaps = (a: Box, b: Box) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;

  it("puts a label right of its mark when free, left when the right edge would clip it, else hides it", () => {
    const marks = [box(10, 34), box(470, 494), box(200, 224), box(240, 264), box(150, 174)];
    const asks = [
      { key: "a", anchor: marks[0], w: 60 },
      { key: "edge", anchor: marks[1], w: 60 },
      { key: "boxed", anchor: marks[2], w: 60 },
    ];
    const { side, boxes } = placeMarkLabels(asks, marks, 500);
    expect(side).toEqual({ a: "right", edge: "left", boxed: "hidden" });
    for (const b of boxes) {
      expect(b.x0).toBeGreaterThanOrEqual(0);
      expect(b.x1).toBeLessThanOrEqual(500);
      expect(marks.filter((m) => overlaps(m, b))).toEqual([]);
    }
  });

  it("two labels never overlap each other", () => {
    const marks = [box(0, 24), box(30, 54, 30, 50)];
    const { side, boxes } = placeMarkLabels([{ key: "a", anchor: marks[0], w: 100 }, { key: "b", anchor: marks[1], w: 100 }],
                                            marks, 400);
    expect(side).toEqual({ a: "right", b: "right" });
    expect(overlaps(boxes[0], boxes[1])).toBe(false);
  });

  it("a label is not placed over another placed label", () => {
    const marks = [box(0, 24, 0, 20), box(200, 224, 15, 35)];
    const { side } = placeMarkLabels([{ key: "a", anchor: marks[0], w: 100 }, { key: "b", anchor: marks[1], w: 100 }],
                                     marks, 300);
    expect(side).toEqual({ a: "right", b: "hidden" });
  });

  it("a gap label takes the first free stretch of its segment, or none", () => {
    const taken = [box(40, 64, 0, 20)];
    expect(placeGapLabel({ x0: 0, x1: 300 }, 50, 0, 20, taken)).toBe(68);
    expect(placeGapLabel({ x0: 0, x1: 300 }, 30, 0, 20, taken)).toBe(4);
    expect(placeGapLabel({ x0: 0, x1: 300 }, 50, 30, 50, taken)).toBe(4);
    expect(placeGapLabel({ x0: 0, x1: 100 }, 50, 0, 20, taken)).toBeNull();
  });

  it("estimates a label's width from its text", () => {
    expect(textWidth("not covered")).toBeGreaterThan(textWidth("gap"));
  });
});

describe("gap segments merge per contiguous stretch", () => {
  it("merges overlapping or touching segments with the same phrase, keeps others apart", () => {
    const s = (from: number, to: number, label = "not covered", tone: "uncovered" | "gap" = "uncovered") => ({ from, to, label, tone });
    expect(mergeGapSegments([s(50, 90), s(0, 40), s(10, 50), s(100, 120), s(30, 60, "collection gap", "gap")])).toEqual([
      s(0, 90), s(30, 60, "collection gap", "gap"), s(100, 120),
    ]);
    expect(mergeGapSegments([s(0, 100), s(20, 40)])).toEqual([s(0, 100)]);
  });
});
