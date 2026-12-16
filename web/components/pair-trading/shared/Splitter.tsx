"use client";

// Window splitter (UI spec 6.13; UI-50): dependency-free, WAI-ARIA `separator` between the canvas and the evidence
// column. While dragging, the canvas share is written in one rAF per frame as the CSS variable `--pt-canvas` on the
// container: no React state changes, so nothing renders until the drag ends. `pointerup` commits the rounded share.
// Keys: Left/Right 1 %, Shift 10 %, Home 40, End 80, Enter toggles the full canvas. The committed value goes to the
// caller (`pt_split` and the device default).
import { useEffect, useRef, type KeyboardEvent, type PointerEvent, type RefObject } from "react";
import { SPLIT_MAX, SPLIT_MIN, type Split } from "@/lib/pair-trading/view-params";

/** Test-only render counter (UI-50: no render while dragging). */
export const splitterProbe = { renders: 0 };

const clamp = (v: number) => Math.min(SPLIT_MAX, Math.max(SPLIT_MIN, v));

/** The share as the container's CSS variable: a number in percent, or the whole width. */
export function writeShare(el: HTMLElement | null, v: Split): void {
  el?.style.setProperty("--pt-canvas", v === "full" ? "100%" : `${v}%`);
}

export function Splitter({ value, container, controls, onCommit }: {
  /** The committed share. */
  value: Split;
  /** The element that carries `--pt-canvas` (the workbench grid). */
  container: RefObject<HTMLElement | null>;
  /** The canvas column's id (`aria-controls`). */
  controls: string;
  onCommit: (v: Split) => void;
}) {
  splitterProbe.renders++;
  const drag = useRef<{ pct: number; frame: number | null } | null>(null);
  const lastNumber = useRef(value === "full" ? 68 : value);
  if (value !== "full") lastNumber.current = value;

  useEffect(() => writeShare(container.current, value), [container, value]);

  const at = (clientX: number) => {
    const r = container.current?.getBoundingClientRect();
    return r && r.width > 0 ? clamp(((clientX - r.left) / r.width) * 100) : lastNumber.current;
  };
  const onPointerDown = (e: PointerEvent<HTMLDivElement>) => {
    e.currentTarget.setPointerCapture?.(e.pointerId);
    drag.current = { pct: at(e.clientX), frame: null };
  };
  const onPointerMove = (e: PointerEvent<HTMLDivElement>) => {
    const d = drag.current;
    if (!d) return;
    d.pct = at(e.clientX);
    if (d.frame === null) {
      d.frame = requestAnimationFrame(() => {
        d.frame = null;
        writeShare(container.current, d.pct);
      });
    }
  };
  const onPointerUp = (e: PointerEvent<HTMLDivElement>) => {
    const d = drag.current;
    if (!d) return;
    if (d.frame !== null) cancelAnimationFrame(d.frame);
    drag.current = null;
    e.currentTarget.releasePointerCapture?.(e.pointerId);
    onCommit(Math.round(d.pct));
  };
  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    const step = e.shiftKey ? 10 : 1;
    const cur = value === "full" ? lastNumber.current : value;
    const next: Split | null = e.key === "ArrowLeft" ? clamp(cur - step) : e.key === "ArrowRight" ? clamp(cur + step)
      : e.key === "Home" ? SPLIT_MIN : e.key === "End" ? SPLIT_MAX
        : e.key === "Enter" ? (value === "full" ? lastNumber.current : "full") : null;
    if (next === null) return;
    e.preventDefault();
    onCommit(next);
  };
  const now = value === "full" ? SPLIT_MAX : value;
  return (
    <div role="separator" tabIndex={0} aria-orientation="vertical" aria-label="Canvas width" aria-controls={controls}
         aria-valuemin={SPLIT_MIN} aria-valuemax={SPLIT_MAX} aria-valuenow={now}
         aria-valuetext={value === "full" ? "full canvas" : `canvas ${value} %`}
         className="pt-splitter" data-testid="pt-splitter"
         onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={onPointerUp}
         onPointerCancel={onPointerUp} onKeyDown={onKeyDown}>
      <span className="pt-splitter__rule" aria-hidden="true" />
    </div>
  );
}
