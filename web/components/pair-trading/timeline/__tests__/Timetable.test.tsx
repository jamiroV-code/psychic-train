// The Timetable lanes (Slice 1b; TT-8, TT-9, TT-10 for the mounted component, TT-12, TT-13, DF-1).
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { Timetable, timetableProbe } from "@/components/pair-trading/timeline/Timetable";
import { assembleLanes, buildEvents, decodeStubs } from "@/components/pair-trading/timeline/stubs";
import { DAY_MS, toMs, type Win } from "@/components/pair-trading/timeline/layout";
import { SETTLE_MS } from "@/components/pair-trading/timeline/useGesturePipeline";
import { LANES, type TimelineResponseV2 } from "@/lib/types/pair-trading/timeline";
import { bigTimeline, timelineV2 } from "./fixtures-v2";
import { TestPointerEvent } from "./pointer-events";

const W = 960;
let frames: FrameRequestCallback[] = [];
const flushFrames = () => act(() => {
  const run = frames;
  frames = [];
  run.forEach((f) => f(0));
});

function lanesOf(r: TimelineResponseV2) {
  const label = (id: string) => r.sources.find((s) => s.source_id === id)?.label ?? id;
  return assembleLanes(r, buildEvents(r, decodeStubs(r), label), LANES, label);
}

const span = (r: TimelineResponseV2): Win => ({ from: toMs(r.range.start), to: toMs(r.range.end, true) });

function Harness({ data, start, onOpen = vi.fn() }: { data: TimelineResponseV2; start: Win; onOpen?: () => void }) {
  const [win, setWin] = useState(start);
  const [lanes] = useState(() => lanesOf(data));
  return (
    <div>
      <span data-testid="win">{win.from}-{win.to}</span>
      <Timetable lanes={lanes} window={win} range={span(data)} width={W} today={start.from} selectedId={null} onOpen={onOpen}
                 interactive onWindow={setWin} />
      <button type="button" data-testid="pan" onClick={() => setWin((w) => ({ from: w.from + DAY_MS, to: w.to + DAY_MS }))}>pan</button>
      <button type="button" data-testid="zoom" onClick={() => setWin((w) => ({ from: w.from, to: w.to - (w.to - w.from) / 2 }))}>zoom</button>
    </div>
  );
}

function mount(data: TimelineResponseV2, start: Win) {
  const r = render(<Harness data={data} start={start} />);
  const plot = screen.getByTestId("pt-tl-plot");
  plot.getBoundingClientRect = () => ({ left: 0, top: 0, width: W, height: 500, right: W, bottom: 500, x: 0, y: 0, toJSON: () => ({}) });
  return { ...r, plot };
}

const markCount = () => document.querySelectorAll("[data-mark]").length;
const xOf = (el: Element) => parseFloat((el as HTMLElement).style.getPropertyValue("--x"));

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

describe("placement on the page (DF-1, TT-8)", () => {
  it("no two targets of a row closer than 30 px, and a leader tick exactly for each displaced target", () => {
    const data = bigTimeline(3_000, 20, 4);
    const from = toMs("2026-03-01");
    mount(data, { from, to: from + 120 * DAY_MS });
    const rows = new Map<string, number[]>();
    for (const el of document.querySelectorAll<HTMLElement>(".pt-tl-marks [data-mark]")) {
      if (el.classList.contains("pt-tl-mark--span")) continue;
      const k = el.style.top;
      rows.set(k, [...(rows.get(k) ?? []), xOf(el)]);
    }
    for (const xs of rows.values()) {
      xs.sort((a, b) => a - b);
      for (let i = 1; i < xs.length; i++) expect(xs[i] - xs[i - 1]).toBeGreaterThanOrEqual(30 - 1e-6);
    }
    const leaders = [...document.querySelectorAll<SVGLineElement>(".pt-tl-leader")];
    expect(leaders.length).toBeGreaterThan(0);
    for (const l of leaders) {
      expect(Math.abs(Number(l.getAttribute("x1")) - Number(l.getAttribute("x2")))).toBeGreaterThan(1);
    }
    const displaced = [...document.querySelectorAll<HTMLElement>(".pt-tl-marks [data-displaced='true']")];
    expect(leaders.map((l) => l.dataset.leaderFor).sort())
      .toEqual(displaced.map((el) => (el.dataset.count ? `cluster:${el.dataset.ids!.split(" ")[0]}` : el.dataset.id!)).sort());
  });
});

describe("pan and zoom (TT-9)", () => {
  it("a pan runs no placement and moves every target by the same amount; a zoom runs it once", () => {
    const data = bigTimeline(2_000, 10, 6);
    const from = toMs("2026-06-01");
    mount(data, { from, to: from + 30 * DAY_MS });
    const before = new Map([...document.querySelectorAll<HTMLElement>("[data-mark]")].map((e) => [e.dataset.testid!, xOf(e)]));
    const layouts = timetableProbe.layouts;
    fireEvent.click(screen.getByTestId("pan"));
    expect(timetableProbe.layouts).toBe(layouts);
    const step = W / 30;
    let shared = 0;
    for (const e of document.querySelectorAll<HTMLElement>("[data-mark]:not(.pt-tl-mark--span)")) {
      const was = before.get(e.dataset.testid!);
      if (was === undefined) continue;
      shared++;
      expect(xOf(e)).toBeCloseTo(was - step, 6);
    }
    expect(shared).toBeGreaterThan(10);
    fireEvent.click(screen.getByTestId("zoom"));
    expect(timetableProbe.layouts).toBe(layouts + 1);
  });
});

describe("gestures on the page (TT-10)", () => {
  it("a wheel zoom renders the lanes zero times, mounts nothing new, then commits once", () => {
    vi.useFakeTimers();
    const data = bigTimeline(2_000, 10, 6);
    const from = toMs("2026-06-01");
    const { plot } = mount(data, { from, to: from + 60 * DAY_MS });
    const renders = timetableProbe.renders;
    const nodes = markCount();
    for (let i = 0; i < 10; i++) {
      plot.dispatchEvent(new WheelEvent("wheel", { ctrlKey: true, deltaY: -20, clientX: 480, bubbles: true, cancelable: true }));
      flushFrames();
    }
    expect(timetableProbe.renders).toBe(renders);
    expect(markCount()).toBe(nodes);
    expect(screen.getByTestId("pt-tl-lanes").classList.contains("is-preview")).toBe(true);
    act(() => { vi.advanceTimersByTime(SETTLE_MS); });
    expect(timetableProbe.renders).toBe(renders + 1);
    expect(screen.getByTestId("pt-tl-lanes").classList.contains("is-preview")).toBe(false);
  });
});

describe("crosshair and readout (TT-12)", () => {
  it("pointer moves render nothing; the readout names the nearest target per lane by binary search", () => {
    const data = bigTimeline(4_000, 12, 9);
    const from = toMs("2026-06-01");
    const { plot } = mount(data, { from, to: from + 60 * DAY_MS });
    flushFrames();
    const renders = timetableProbe.renders;
    const rows = document.querySelectorAll("[data-testid^='pt-tl-row-']:not([data-testid='pt-tl-row-conditions:context'])").length;
    const n = markCount();                      // no row holds more targets than all mounted marks
    for (let x = 10; x < W; x += 37) {
      timetableProbe.cmp.n = 0;
      plot.dispatchEvent(new TestPointerEvent("pointermove", { clientX: x, bubbles: true }));
      flushFrames();
      expect(timetableProbe.cmp.n).toBeLessThanOrEqual(rows * Math.ceil(Math.log2(Math.max(2, n))) + rows);
    }
    expect(timetableProbe.renders).toBe(renders);
    expect(screen.getByTestId("pt-tl-readout-strip-summary").textContent).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    expect(screen.getByTestId("pt-tl-crosshair-label").textContent).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    for (const lane of ["headlines", "governance", "supply"]) {
      expect(screen.getByTestId(`pt-tl-readout-strip-${lane}`).textContent).not.toBe("");
    }
    expect(screen.getByTestId("pt-tl-crosshair").style.transform).toMatch(/^translate3d\(/);
    plot.dispatchEvent(new TestPointerEvent("pointerleave", { bubbles: true }));
    flushFrames();
    expect(screen.getByTestId("pt-tl-crosshair").style.display).toBe("none");
    expect(screen.getByTestId("pt-tl-readout-strip-summary").textContent).toMatch(/ to /);
    expect(timetableProbe.renders).toBe(renders);
  });
});

describe("DOM budget (TT-13)", () => {
  it.each([["1 day", 1], ["7 days", 7], ["30 days", 30], ["180 days", 180], ["731 days", 731]])(
    "a 20,000-event fixture mounts at most 2,000 marks at %s", (_, days) => {
      const data = bigTimeline(20_000, 300);
      const from = toMs("2026-01-01");
      mount(data, { from, to: Math.min(from + days * DAY_MS, span(data).to) });
      expect(markCount()).toBeLessThanOrEqual(2_000);
      expect(markCount()).toBeGreaterThan(0);
    });

  it("rows outside the viewport ± one viewport are not mounted; each run is one spacer", () => {
    const data = bigTimeline(20_000, 300);
    const from = toMs("2026-01-01");
    mount(data, { from, to: from + 30 * DAY_MS });
    const mounted = document.querySelectorAll("[data-testid^='pt-tl-row-']").length;
    expect(mounted).toBeLessThan(300);
    expect(document.querySelectorAll(".pt-tl-spacer").length).toBeGreaterThan(0);
  });

  it("moving focus to a target in an unmounted row mounts it and focuses it", () => {
    const data = bigTimeline(20_000, 300);
    const from = toMs("2026-01-01");
    mount(data, { from, to: from + 30 * DAY_MS });
    const first = document.querySelector<HTMLButtonElement>(".pt-tl-marks [tabindex='0']")!;
    first.focus();
    act(() => { fireEvent.keyDown(first, { key: "End" }); });
    const focused = document.activeElement as HTMLElement;
    expect(focused).not.toBe(first);
    expect(focused.dataset.mark).toBe("");
    expect(markCount()).toBeLessThanOrEqual(2_000);
  });
});

describe("the Phase 07 fixture on the new lanes", () => {
  it("draws every event once as a mark or inside a cluster", () => {
    const data = timelineV2();
    mount(data, span(data));
    const ids = [...document.querySelectorAll<HTMLElement>("[data-mark]")]
      .flatMap((b) => (b.dataset.ids ?? b.dataset.id ?? "").split(" "));
    expect(ids.sort()).toEqual([...data.stubs.id].sort());
  });
});
