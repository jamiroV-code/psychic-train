// L1 and L1b on the Timetable (Slice 2, PLAN steps 8 and 9): breaks at nulls, hatched gaps with their phrase, the
// reference line and no fill; the readout at the last bar closed at or before the cursor (TT-24); the inside-bar
// outline on selection and on hover with no render (TT-25); zero lane renders during a gesture or pointer move with
// both layers mounted (T2-11).
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { Timetable, timetableProbe, type TimetableContext } from "@/components/pair-trading/timeline/Timetable";
import { contextGeometry } from "@/components/pair-trading/timeline/TimelineContextLayer";
import { lastAt, mergeTiles } from "@/components/pair-trading/timeline/context-tiles";
import { assembleLanes, buildEvents, decodeStubs } from "@/components/pair-trading/timeline/stubs";
import { DAY_MS, toMs, type Win } from "@/components/pair-trading/timeline/layout";
import { SETTLE_MS } from "@/components/pair-trading/timeline/useGesturePipeline";
import { STUB_FLAG, type LaneId, type TimelineResponseV2 } from "@/lib/types/pair-trading/timeline";
import type { ContextQuery } from "@/lib/types/pair-trading/timeline-context";
import { bigTimeline } from "./fixtures-v2";
import { GAP_CLOSES, contextAnswer } from "./context-fixtures";
import { CONTEXT_NAME, TimelineContextControls } from "@/components/pair-trading/timeline/TimelineContextControls";
import { TimelineContextTable } from "@/components/pair-trading/timeline/TimelineContextTable";
import { TestPointerEvent } from "./pointer-events";

const W = 960;
const EVENT_LANES: LaneId[] = ["headlines", "governance", "supply"];
let frames: FrameRequestCallback[] = [];
const flushFrames = () => act(() => {
  const run = frames;
  frames = [];
  run.forEach((f) => f(0));
});

const Q: ContextQuery = { channels: ["pair-ratio", "corr", "hedge-ratio"], tf: "4h", anchor: null, long: "PEPE",
                          short: "SHIB", z_l: 60, c_l: 20, hedge: "unit", z_fit: "same", asof: null };

function context(merged = mergeTiles(["2026-11", "2026-12"].map((t) => contextAnswer(Q, t))),
                 onCursor?: (t: number | null) => void): TimetableContext {
  return { l1: merged.get("pair-ratio")!, l1b: [merged.get("corr")!, merged.get("hedge-ratio")!], showL1: true, showL1b: true,
           health: null, stripHealth: null, asOf: null, newestClose: "2026-12-09T12:00:00Z", title: "pair ratio", onCursor };
}

function Harness({ data, start, ctx, selectedId = null, flagFirst = false }: {
  data: TimelineResponseV2; start: Win; ctx: TimetableContext; selectedId?: string | null; flagFirst?: boolean;
}) {
  const [win, setWin] = useState(start);
  const [lanes] = useState(() => {
    const label = (id: string) => id;
    const built = buildEvents(data, decodeStubs(data), label);
    if (flagFirst) for (const e of built.order) e.flags |= STUB_FLAG.inside_4h;
    return assembleLanes(data, built, EVENT_LANES, label);
  });
  return <Timetable lanes={lanes} window={win} range={{ from: toMs(data.range.start), to: toMs(data.range.end, true) }}
                    width={W} today={start.from} selectedId={selectedId} onOpen={vi.fn()} interactive onWindow={setWin}
                    context={ctx} tier="4h" />;
}

function mount(props: Parameters<typeof Harness>[0]) {
  const r = render(<Harness {...props} />);
  const plot = screen.getByTestId("pt-tl-plot");
  plot.getBoundingClientRect = () => ({ left: 0, top: 0, width: W, height: 500, right: W, bottom: 500, x: 0, y: 0, toJSON: () => ({}) });
  return { ...r, plot };
}

beforeEach(() => {
  frames = [];
  vi.stubGlobal("requestAnimationFrame", (f: FrameRequestCallback) => frames.push(f));
  vi.stubGlobal("cancelAnimationFrame", () => undefined);
  vi.stubGlobal("PointerEvent", TestPointerEvent);
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const START = toMs("2026-11-25");
const WIN: Win = { from: START, to: START + 10 * DAY_MS };

describe("L1 drawing (frozen 3.3, 8; TT-17 client)", () => {
  it("breaks the line at every null, hatches the gap with its phrase and draws the reference, no fill", () => {
    const ch = context().l1!;
    const g = contextGeometry(ch, WIN, W, 120);
    expect(g.paths).toHaveLength(1);
    expect((g.paths[0].d.match(/M/g) ?? []).length).toBe(2);           // one break at the two-bar gap
    expect(g.gaps).toHaveLength(1);
    expect(g.gaps[0].phrase).toContain("not collected");
    expect(g.ref).not.toBeNull();
    mount({ data: bigTimeline(200, 6, 3), start: WIN, ctx: context() });
    const band = screen.getByTestId("pt-tl-l1-paths");
    expect(band.querySelectorAll("path[data-line]")).toHaveLength(1);
    expect(band.querySelector(".pt-tl-ctx-gap")?.getAttribute("fill")).toBe("url(#pt-hatch-missing)");
    expect(band.querySelector("path")?.getAttribute("fill")).toBeNull();
    expect(screen.getByTestId("pt-tl-l1-gap")).toHaveTextContent("not collected");
    expect(screen.getByTestId("pt-tl-l1-foot")).toHaveTextContent("after 2026-12-09 12:00 UTC: scheduled events only");
    expect(screen.getByTestId("pt-tl-l1-status")).toBeInTheDocument();
    expect(screen.getByTestId("pt-tl-l1b-status")).toBeInTheDocument();
    expect(screen.getByTestId("pt-tl-l1b-row-corr")).toBeInTheDocument();
    expect(screen.getByTestId("pt-tl-l1b-row-hedge-ratio")).toBeInTheDocument();
  });
});

describe("readout and budgets with L1 and L1b mounted (TT-24, T2-11)", () => {
  it("pointer moves render nothing; the L1 slot reads the last bar closed at or before the cursor", () => {
    const seen: (number | null)[] = [];
    const ctx = context(undefined, (t) => seen.push(t));
    const { plot } = mount({ data: bigTimeline(2_000, 10, 6), start: WIN, ctx });
    flushFrames();
    const renders = timetableProbe.renders;
    const pxPerMs = W / (WIN.to - WIN.from);
    for (const x of [37, 211, 480, 700]) {
      plot.dispatchEvent(new TestPointerEvent("pointermove", { clientX: x, bubbles: true }));
      flushFrames();
      const at = WIN.from + x / pxPerMs;
      const k = lastAt(ctx.l1!.lines[0].t, at);
      const close = ctx.l1!.lines[0].t[k];
      expect(close).toBeLessThanOrEqual(at);
      const hour = new Date(close).toISOString().slice(0, 13).replace("T", " ");
      expect(screen.getByTestId("pt-tl-readout-strip-l1").textContent).toMatch(new RegExp(`^close ${hour}:00 UTC: `));
      expect(screen.getByTestId("pt-tl-readout-strip-l1b").textContent).toContain("close ");
      expect(seen.at(-1)).toBe(close);
    }
    expect(timetableProbe.renders).toBe(renders);
  });

  it("the readout at a gap bar prints the gap phrase, never 0", () => {
    const { plot } = mount({ data: bigTimeline(50, 4, 2), start: WIN, ctx: context() });
    const pxPerMs = W / (WIN.to - WIN.from);
    plot.dispatchEvent(new TestPointerEvent("pointermove", { clientX: (GAP_CLOSES[0] + 60_000 - WIN.from) * pxPerMs, bubbles: true }));
    flushFrames();
    expect(screen.getByTestId("pt-tl-readout-strip-l1").textContent).toContain("not collected");
  });

  it("a wheel zoom renders the lanes zero times with L1 and L1b mounted, then commits once", () => {
    vi.useFakeTimers();
    const { plot } = mount({ data: bigTimeline(2_000, 10, 6), start: WIN, ctx: context() });
    const renders = timetableProbe.renders;
    for (let i = 0; i < 10; i++) {
      plot.dispatchEvent(new WheelEvent("wheel", { ctrlKey: true, deltaY: -20, clientX: 480, bubbles: true, cancelable: true }));
      flushFrames();
    }
    expect(timetableProbe.renders).toBe(renders);
    act(() => { vi.advanceTimersByTime(SETTLE_MS); });
    expect(timetableProbe.renders).toBe(renders + 1);
  });
});

describe("inside-bar outline (frozen 4.2; TT-25)", () => {
  it("a selected event with the current tier's bit outlines its containing bar with the phrase", () => {
    const data = bigTimeline(60, 4, 2);
    const id = data.stubs.id.find((_, i) => data.stubs.start_ms[i] >= WIN.from && data.stubs.start_ms[i] <= WIN.to)!;
    mount({ data, start: WIN, ctx: context(), selectedId: id, flagFirst: true });
    const rect = screen.getByTestId("pt-tl-inside");
    expect(rect.style.display).not.toBe("none");
    const start = data.stubs.start_ms[data.stubs.id.indexOf(id)];
    const open = Math.floor(start / 14_400_000) * 14_400_000;
    expect(Number(rect.getAttribute("x"))).toBeCloseTo((open - WIN.from) * (W / (WIN.to - WIN.from)), 6);
    expect(Number(rect.getAttribute("width"))).toBeCloseTo(14_400_000 * (W / (WIN.to - WIN.from)), 6);
    expect(screen.getByTestId("pt-tl-inside-note")).toHaveTextContent("this bar's close includes prices after the event");
    expect(screen.getByTestId("pt-tl-inside-note").hidden).toBe(false);
  });

  it("hover outlines by DOM writes with no render; an event without the bit shows none", () => {
    const data = bigTimeline(60, 4, 2);
    mount({ data, start: WIN, ctx: context(), flagFirst: true });
    const rect = screen.getByTestId("pt-tl-inside");
    expect(rect.style.display).toBe("none");
    const mark = document.querySelector<HTMLElement>(".pt-tl-mark")!;
    const renders = timetableProbe.renders;
    fireEvent.pointerEnter(mark);
    expect(rect.style.display).toBe("");
    fireEvent.pointerLeave(mark);
    expect(rect.style.display).toBe("none");
    expect(timetableProbe.renders).toBe(renders);
  });
});

describe("no verdict words (T2-1)", () => {
  const VERDICT = /\b(score|signal|strong|weak|decoupl\w*|abnormal|edge|alpha|verdict|rating|bullish|bearish|recommend\w*|outperform\w*|cheap|expensive)\b/i;

  it("every channel name, control, layer, readout and table string is free of verdict words", () => {
    const keys = Object.keys(CONTEXT_NAME) as ContextQuery["channels"];
    const merged = mergeTiles(["2026-11", "2026-12"].map((t) => contextAnswer({ ...Q, channels: keys }, t)));
    const ctx: TimetableContext = { ...context(merged), l1b: ["corr", "vol-ratio", "share-above-average"].map((k) => merged.get(k as never)!) };
    const { plot } = mount({ data: bigTimeline(200, 6, 3), start: WIN, ctx });
    plot.dispatchEvent(new TestPointerEvent("pointermove", { clientX: 300, bubbles: true }));
    flushFrames();
    render(<TimelineContextControls settings={{ ctx: "pair-ratio", l1b: ["corr"], anchor: null, zL: 60, cL: 20, hedge: "unit", zFit: "same",
                                                asof: "2026-11-30T00:00:00Z" }} hasLegs anchorShown="2026-11-01T00:00:00Z"
                                    onChange={vi.fn()} />);
    render(<TimelineContextTable l1={merged.get("spread-standardized")!} l1b={ctx.l1b} window={WIN} anchorMs={null} />);
    const text = [document.body.textContent ?? "", ...Object.values(CONTEXT_NAME),
                  ...[...merged.values()].flatMap((c) => [c.unit, c.window ?? "", ...c.lines.flatMap((l) => [l.label, l.note ?? "", ...l.gaps.map((g) => g.phrase)])])]
      .join(" \n ");
    expect(merged.size).toBe(keys.length);
    expect(text).not.toMatch(VERDICT);
    expect(text.toLowerCase()).not.toContain("passiv" + "e");
  });
});
