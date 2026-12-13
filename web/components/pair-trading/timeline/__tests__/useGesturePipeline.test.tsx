// Two-phase gesture pipeline (frozen 9.1, 10.5; TT-10, TT-11, T1b-12). A harness renders the four elements the
// pipeline writes to and counts its own renders; time and frames are driven by hand.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, render } from "@testing-library/react";
import { useRef, useState } from "react";
import {
  HOUR_MS, SETTLE_MS, clampPreview, createUrlWriter, previewWindow, useGesturePipeline,
} from "@/components/pair-trading/timeline/useGesturePipeline";
import type { Win } from "@/components/pair-trading/timeline/layout";
import { TestPointerEvent } from "./pointer-events";

const DAY = 86_400_000;
const RANGE: Win = { from: 0, to: 100 * DAY };
const START: Win = { from: 40 * DAY, to: 50 * DAY };
const W = 1000;

let frames: FrameRequestCallback[] = [];
const flushFrames = () => act(() => {
  const run = frames;
  frames = [];
  run.forEach((f) => f(0));
});

const probe = { renders: 0, commits: [] as Win[] };

function Harness({ reduced = false }: { reduced?: boolean }) {
  probe.renders++;
  const [win, setWin] = useState(START);
  const plot = useRef<HTMLDivElement>(null);
  const world = useRef<SVGGElement>(null);
  const marks = useRef<HTMLDivElement>(null);
  const root = useRef<HTMLDivElement>(null);
  useGesturePipeline({ plot, world, marks, root, window: win, range: RANGE, width: W, reduced, enabled: true,
                       onCommit: (w) => { probe.commits.push(w); setWin(w); } });
  return (
    <div ref={root} data-testid="root">
      <div ref={plot} data-testid="plot">
        <svg><g ref={world} data-testid="world" /></svg>
        <div ref={marks} data-testid="marks"><button type="button" data-mark="" data-testid="mark">m</button></div>
      </div>
    </div>
  );
}

function mount(reduced = false) {
  const r = render(<Harness reduced={reduced} />);
  const plot = r.getByTestId("plot");
  plot.getBoundingClientRect = () => ({ left: 0, top: 0, width: W, height: 200, right: W, bottom: 200, x: 0, y: 0, toJSON: () => ({}) });
  probe.renders = 0;
  probe.commits = [];
  return { ...r, plot };
}

const wheel = (el: Element, init: WheelEventInit) => {
  const e = new WheelEvent("wheel", { bubbles: true, cancelable: true, ...init });
  el.dispatchEvent(e);
  return e;
};

beforeEach(() => {
  vi.useFakeTimers();
  frames = [];
  vi.stubGlobal("requestAnimationFrame", (f: FrameRequestCallback) => frames.push(f));
  vi.stubGlobal("cancelAnimationFrame", () => undefined);
  vi.stubGlobal("PointerEvent", TestPointerEvent);
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("preview math", () => {
  const v = { window: START, range: RANGE, width: W };
  it("a pan of +100 px shows the window one tenth earlier; a zoom of 2 at the centre halves it", () => {
    expect(previewWindow(v, 1, 100)).toEqual({ from: 39 * DAY, to: 49 * DAY });
    const z = previewWindow(v, 2, 500 * (1 - 2));
    expect(z.from).toBeCloseTo(42.5 * DAY);
    expect(z.to).toBeCloseTo(47.5 * DAY);
  });
  it("zoom stops at one hour and at the whole range; pan stops at the range's edges", () => {
    const tight = clampPreview(v, 1e9, 0);
    const shown = previewWindow(v, tight.k, tight.tx);
    expect(shown.to - shown.from).toBeCloseTo(HOUR_MS);
    const wide = clampPreview(v, 1e-9, 0);
    const all = previewWindow(v, wide.k, wide.tx);
    expect(all.from).toBeCloseTo(RANGE.from);
    expect(all.to).toBeCloseTo(RANGE.to);
    expect(previewWindow(v, 1, clampPreview(v, 1, 1e7).tx).from).toBeCloseTo(RANGE.from);
  });
});

describe("Phase A and Phase B (TT-10)", () => {
  it("a Ctrl+wheel sequence renders nothing and commits once on settle", async () => {
    const { plot, getByTestId } = mount();
    for (let i = 0; i < 20; i++) {
      const e = wheel(plot, { ctrlKey: true, deltaY: -10, clientX: 500 });
      expect(e.defaultPrevented).toBe(true);
      vi.advanceTimersByTime(16);
      flushFrames();
    }
    expect(probe.renders).toBe(0);
    expect(getByTestId("world").getAttribute("transform")).toMatch(/^matrix\(\S+ 0 0 1 \S+ 0\)$/);
    expect(getByTestId("marks").style.getPropertyValue("--tx")).toMatch(/px$/);
    expect(getByTestId("root").classList.contains("is-preview")).toBe(true);
    act(() => { vi.advanceTimersByTime(SETTLE_MS); });
    expect(probe.commits).toHaveLength(1);
    expect(probe.renders).toBe(1);
    const w = probe.commits[0];
    expect(w.to - w.from).toBeLessThan(START.to - START.from);
    expect((w.from + w.to) / 2).toBeCloseTo((START.from + START.to) / 2, -3);
    expect(getByTestId("world").hasAttribute("transform")).toBe(false);
    expect(getByTestId("marks").style.getPropertyValue("--k")).toBe("1");
    expect(getByTestId("root").classList.contains("is-preview")).toBe(false);
  });

  it("a drag on the empty plot renders nothing and commits once on pointer up", () => {
    const { plot } = mount();
    fireEvent.pointerDown(plot, { pointerId: 1, button: 0, clientX: 300 });
    for (let x = 310; x <= 500; x += 10) {
      fireEvent.pointerMove(plot, { pointerId: 1, clientX: x });
      flushFrames();
    }
    expect(probe.renders).toBe(0);
    act(() => { fireEvent.pointerUp(plot, { pointerId: 1, clientX: 500 }); });
    expect(probe.commits).toHaveLength(1);
    expect(probe.commits[0].from).toBeCloseTo(START.from - 2 * DAY);
    expect(probe.renders).toBe(1);
  });

  it("a pinch zooms at its centre without a render and commits when the last finger lifts", () => {
    const { plot } = mount();
    fireEvent.pointerDown(plot, { pointerId: 1, button: 0, clientX: 400 });
    fireEvent.pointerDown(plot, { pointerId: 2, button: 0, clientX: 600 });
    for (let d = 110; d <= 200; d += 10) {
      fireEvent.pointerMove(plot, { pointerId: 2, clientX: 500 + d });
      fireEvent.pointerMove(plot, { pointerId: 1, clientX: 500 - d });
      flushFrames();
    }
    expect(probe.renders).toBe(0);
    fireEvent.pointerUp(plot, { pointerId: 2 });
    expect(probe.commits).toHaveLength(0);
    act(() => { fireEvent.pointerUp(plot, { pointerId: 1 }); });
    expect(probe.commits).toHaveLength(1);
    const w = probe.commits[0];
    expect(w.to - w.from).toBeCloseTo((START.to - START.from) / 2, -3);
    expect((w.from + w.to) / 2).toBeCloseTo((START.from + START.to) / 2, -3);
  });

  it("a press on a mark is not a drag", () => {
    const { plot, getByTestId } = mount();
    fireEvent.pointerDown(getByTestId("mark"), { pointerId: 1, button: 0, clientX: 300 });
    fireEvent.pointerMove(plot, { pointerId: 1, clientX: 600 });
    fireEvent.pointerUp(plot, { pointerId: 1 });
    expect(probe.commits).toHaveLength(0);
  });

  it("a vertical wheel scrolls the page: nothing prevented, nothing previewed", () => {
    const { plot } = mount();
    expect(wheel(plot, { deltaY: 120 }).defaultPrevented).toBe(false);
    expect(frames).toHaveLength(0);
    vi.advanceTimersByTime(SETTLE_MS * 2);
    expect(probe.commits).toHaveLength(0);
  });

  it("Shift+wheel and a horizontal swipe pan", () => {
    const { plot } = mount();
    expect(wheel(plot, { shiftKey: true, deltaY: 100 }).defaultPrevented).toBe(true);
    expect(wheel(plot, { deltaX: 100, deltaY: 5 }).defaultPrevented).toBe(true);
    act(() => { vi.advanceTimersByTime(SETTLE_MS); });
    expect(probe.commits[0].from).toBeCloseTo(START.from + 2 * DAY);
  });

  it("a double-click zooms in ×2 at the cursor at once; Shift+double-click zooms out", () => {
    const { plot } = mount();
    act(() => { fireEvent.dblClick(plot, { clientX: 500 }); });
    expect(probe.commits[0].to - probe.commits[0].from).toBeCloseTo(5 * DAY, -3);
    act(() => { fireEvent.dblClick(plot, { clientX: 500, shiftKey: true }); });
    expect(probe.commits[1].to - probe.commits[1].from).toBeCloseTo(10 * DAY, -3);
  });
});

describe("reduced motion (T1b-12)", () => {
  it("every input commits at once and no preview transform is written", () => {
    const { plot, getByTestId } = mount(true);
    act(() => { wheel(plot, { ctrlKey: true, deltaY: -50, clientX: 500 }); });
    expect(probe.commits).toHaveLength(1);
    expect(frames).toHaveLength(0);
    expect(getByTestId("world").hasAttribute("transform")).toBe(false);
    expect(getByTestId("root").classList.contains("is-preview")).toBe(false);
  });
});

describe("URL writes (TT-11)", () => {
  it("at most one write per 250 ms during a continuous gesture, and the last value always lands", () => {
    vi.setSystemTime(0);
    const writes: [number, number][] = [];
    const url = createUrlWriter<number>((v) => writes.push([Date.now(), v]));
    for (let t = 0; t <= 1_000; t += 16) {
      url.push(Date.now());
      vi.advanceTimersByTime(16);
    }
    vi.advanceTimersByTime(250);
    for (let i = 1; i < writes.length; i++) expect(writes[i][0] - writes[i - 1][0]).toBeGreaterThanOrEqual(250);
    expect(writes.at(-1)![1]).toBe(992);
    expect(writes.length).toBeLessThanOrEqual(6);
  });
});
