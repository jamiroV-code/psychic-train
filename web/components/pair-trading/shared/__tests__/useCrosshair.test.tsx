// Shared crosshair (frozen 10.5, CR-UI-1; TT-12): one rAF per frame, no render per pointer move, binary search.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, render, screen } from "@testing-library/react";
import { useRef } from "react";
import { nearest, useCrosshair } from "@/components/pair-trading/shared/useCrosshair";
import { TestPointerEvent } from "@/components/pair-trading/timeline/__tests__/pointer-events";
import { rng } from "@/components/pair-trading/timeline/__tests__/prng";

let frames: FrameRequestCallback[] = [];
const flush = () => act(() => {
  const run = frames;
  frames = [];
  run.forEach((f) => f(0));
});
const seen: (number | null)[] = [];
let renders = 0;

function Harness() {
  renders++;
  const plot = useRef<HTMLDivElement>(null);
  const line = useRef<HTMLDivElement>(null);
  useCrosshair({ plot, line, width: 500, enabled: true, onFrame: (x) => seen.push(x) });
  return <div ref={plot} data-testid="plot"><div ref={line} data-testid="line" /></div>;
}

beforeEach(() => {
  frames = [];
  seen.length = 0;
  vi.stubGlobal("requestAnimationFrame", (f: FrameRequestCallback) => frames.push(f));
  vi.stubGlobal("cancelAnimationFrame", () => undefined);
});
afterEach(() => vi.unstubAllGlobals());

describe("nearest", () => {
  it("finds the nearest entry with at most ⌈log₂ n⌉ + 1 comparisons", () => {
    const r = rng(9);
    for (let k = 0; k < 1_000; k++) {
      const xs = Float64Array.from({ length: r.int(1, 2_000) }, () => r.uniform(-1_000, 3_000)).sort();
      const x = r.uniform(-1_200, 3_200);
      const probe = { n: 0 };
      const i = nearest(xs, x, probe);
      const best = Math.min(...Array.from(xs, (v) => Math.abs(v - x)));
      expect(Math.abs(xs[i] - x)).toBe(best);
      expect(probe.n).toBeLessThanOrEqual(Math.ceil(Math.log2(xs.length)) + 1);
    }
    expect(nearest([], 3)).toBe(-1);
  });
});

describe("useCrosshair", () => {
  it("coalesces pointer moves into one frame, moves the line by transform and never renders", () => {
    render(<Harness />);
    const plot = screen.getByTestId("plot");
    plot.getBoundingClientRect = () => ({ left: 100, top: 0, width: 500, height: 50, right: 600, bottom: 50, x: 100, y: 0, toJSON: () => ({}) });
    const before = renders;
    for (const x of [150, 160, 170]) plot.dispatchEvent(new TestPointerEvent("pointermove", { clientX: x }));
    expect(frames).toHaveLength(1);
    flush();
    expect(seen).toEqual([70]);
    expect(screen.getByTestId("line").style.transform).toBe("translate3d(70px, 0, 0)");
    plot.dispatchEvent(new TestPointerEvent("pointerleave", {}));
    flush();
    expect(seen.at(-1)).toBeNull();
    expect(screen.getByTestId("line").style.display).toBe("none");
    expect(renders).toBe(before);
  });
});
