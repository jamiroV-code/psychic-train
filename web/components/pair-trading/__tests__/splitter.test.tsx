// Splitter and canvas width (UI spec 6.13, 7.7; UI-50, UI-31): a WAI-ARIA separator; a drag writes the CSS variable in
// rAF with no React render and commits once on release; keys step 1 % and 10 %, Home/End go to 40/80, Enter toggles
// the full canvas; the presets step by click and by `[` / `]`.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useRef } from "react";
import { CanvasWidthPresets, stepPreset, storedShare } from "@/components/pair-trading/pair/CanvasWidth";
import { Splitter, splitterProbe } from "@/components/pair-trading/shared/Splitter";
import type { Split } from "@/lib/pair-trading/view-params";
import { TestPointerEvent } from "@/components/pair-trading/timeline/__tests__/pointer-events";

let frames: FrameRequestCallback[] = [];
const flush = () => { const run = frames; frames = []; run.forEach((f) => f(0)); };

function Harness({ value, onCommit }: { value: Split; onCommit: (v: Split) => void }) {
  const box = useRef<HTMLDivElement>(null);
  return (
    <div ref={box} data-testid="box">
      <div id="pt-canvas" />
      <Splitter value={value} container={box} controls="pt-canvas" onCommit={onCommit} />
    </div>
  );
}

function mount(value: Split = 68) {
  const onCommit = vi.fn();
  render(<Harness value={value} onCommit={onCommit} />);
  const box = screen.getByTestId("box");
  box.getBoundingClientRect = () => ({ left: 100, width: 1000, top: 0, height: 10, right: 1100, bottom: 10, x: 100, y: 0,
                                       toJSON: () => ({}) });
  return { onCommit, sep: screen.getByRole("separator"), box };
}

beforeEach(() => {
  frames = [];
  vi.stubGlobal("requestAnimationFrame", (f: FrameRequestCallback) => frames.push(f));
  vi.stubGlobal("cancelAnimationFrame", () => undefined);
  vi.stubGlobal("PointerEvent", TestPointerEvent);
});
afterEach(() => vi.unstubAllGlobals());

describe("Splitter (UI-50)", () => {
  it("is a vertical separator with its value range, its controls and a text value", () => {
    const { sep, box } = mount(68);
    expect(sep).toHaveAttribute("aria-orientation", "vertical");
    expect(sep).toHaveAttribute("aria-valuemin", "40");
    expect(sep).toHaveAttribute("aria-valuemax", "80");
    expect(sep).toHaveAttribute("aria-valuenow", "68");
    expect(sep).toHaveAttribute("aria-controls", "pt-canvas");
    expect(sep).toHaveAttribute("tabindex", "0");
    expect(box.style.getPropertyValue("--pt-canvas")).toBe("68%");
  });

  it("a drag writes --pt-canvas in rAF with no React render, clamps to 40..80 and commits once on release", () => {
    const { sep, box, onCommit } = mount(68);
    fireEvent.pointerDown(sep, { clientX: 780, pointerId: 1 });
    const before = splitterProbe.renders;
    for (const x of [790, 800, 805, 812.4]) fireEvent.pointerMove(sep, { clientX: x, pointerId: 1 });
    expect(frames.length).toBe(1);                                   // one frame for four moves
    flush();
    expect(parseFloat(box.style.getPropertyValue("--pt-canvas"))).toBeCloseTo(71.24, 6);
    fireEvent.pointerMove(sep, { clientX: 1080, pointerId: 1 });     // 98 % asked: clamped
    flush();
    expect(box.style.getPropertyValue("--pt-canvas")).toBe("80%");
    expect(splitterProbe.renders).toBe(before);                     // no render while dragging
    expect(onCommit).not.toHaveBeenCalled();
    fireEvent.pointerUp(sep, { clientX: 1080, pointerId: 1 });
    expect(onCommit).toHaveBeenCalledTimes(1);
    expect(onCommit).toHaveBeenCalledWith(80);
  });

  it.each([
    [{ key: "ArrowRight" }, 69], [{ key: "ArrowLeft" }, 67], [{ key: "ArrowRight", shiftKey: true }, 78],
    [{ key: "ArrowLeft", shiftKey: true }, 58], [{ key: "Home" }, 40], [{ key: "End" }, 80], [{ key: "Enter" }, "full"],
  ] as const)("key %o commits %s", (key, want) => {
    const { sep, onCommit } = mount(68);
    fireEvent.keyDown(sep, key);
    expect(onCommit).toHaveBeenCalledWith(want);
  });

  it("Shift+arrow stops at the limits; Enter on the full canvas brings the last share back", () => {
    const a = mount(76);
    fireEvent.keyDown(a.sep, { key: "ArrowRight", shiftKey: true });
    expect(a.onCommit).toHaveBeenCalledWith(80);
    cleanup();
    const b = mount("full");
    expect(b.sep).toHaveAttribute("aria-valuetext", "full canvas");
    expect(b.box.style.getPropertyValue("--pt-canvas")).toBe("100%");
    fireEvent.keyDown(b.sep, { key: "Enter" });
    expect(b.onCommit).toHaveBeenCalledWith(68);
  });
});

describe("canvas width presets (UI-31)", () => {
  it("click picks a preset; the pressed one is the current share", () => {
    const onPick = vi.fn();
    render(<CanvasWidthPresets value={50} onPick={onPick} />);
    expect(screen.getByTestId("pt-canvas-width-50")).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(screen.getByTestId("pt-canvas-width-full"));
    expect(onPick).toHaveBeenCalledWith("full");
    fireEvent.click(screen.getByTestId("pt-canvas-width-67"));
    expect(onPick).toHaveBeenCalledWith(67);
  });

  it("] and [ step through ⅔, ½ and full canvas, from a share between presets to the nearest", () => {
    expect([stepPreset(67, 1), stepPreset(50, 1), stepPreset("full", 1)]).toEqual([50, "full", 67]);
    expect([stepPreset(67, -1), stepPreset(50, -1), stepPreset("full", -1)]).toEqual(["full", 67, 50]);
    expect([stepPreset(68, 1), stepPreset(68, -1), stepPreset(45, -1)]).toEqual(["full", 67, "full"]);
  });

  it("the device default must be a share in range or full", () => {
    expect([storedShare("72"), storedShare("full"), storedShare("39"), storedShare("81"), storedShare(null),
            storedShare("7x")]).toEqual([72, "full", null, null, null, null]);
  });
});
