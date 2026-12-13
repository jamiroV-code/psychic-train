"use client";

// Shared crosshair (frozen 10.5, UI spec 6.1; CR-UI-1). A passive `pointermove` keeps the latest clientX in a ref;
// one rAF per frame reads it, moves the crosshair with `translate3d` and hands the plot x to `onFrame`, which writes
// the readout by `textContent`. No React render per pointer move (DF-2).
import { useEffect, useRef, type RefObject } from "react";

export interface CrosshairOptions {
  plot: RefObject<HTMLElement | null>;
  line: RefObject<HTMLElement | null>;
  width: number;
  enabled: boolean;
  /** Called once per frame with the plot x under the pointer, or null when it left the plot. */
  onFrame: (x: number | null) => void;
}

/** Index of the entry of `xs` (ascending) nearest to `x`, or -1 for an empty array: a binary search over the first
 *  n − 1 entries and one comparison with the left neighbour, so at most ⌈log₂ n⌉ + 1 comparisons, counted in `probe`
 *  when given (TT-12). */
export function nearest(xs: ArrayLike<number>, x: number, probe?: { n: number }): number {
  const n = xs.length;
  if (!n) return -1;
  let lo = 0;
  let hi = n - 1;
  while (lo < hi) {
    const mid = (lo + hi) >>> 1;
    if (probe) probe.n++;
    if (xs[mid] < x) lo = mid + 1;
    else hi = mid;
  }
  if (lo > 0) {
    if (probe) probe.n++;
    if (x - xs[lo - 1] <= xs[lo] - x) return lo - 1;
  }
  return lo;
}

export function useCrosshair(o: CrosshairOptions): void {
  const opts = useRef(o);
  opts.current = o;
  useEffect(() => {
    const plot = o.plot.current;
    if (!plot || !o.enabled) return;
    let clientX: number | null = null;
    let raf = 0;
    const frame = () => {
      raf = 0;
      const { line, width, onFrame } = opts.current;
      const x = clientX === null ? null : clientX - plot.getBoundingClientRect().left;
      const inside = x !== null && x >= 0 && x <= width;
      if (line.current) {
        line.current.style.display = inside ? "" : "none";
        if (inside) line.current.style.transform = `translate3d(${x}px, 0, 0)`;
      }
      onFrame(inside ? x : null);
    };
    const schedule = () => {
      if (!raf) raf = requestAnimationFrame(frame);
    };
    const onMove = (e: PointerEvent) => {
      clientX = e.clientX;
      schedule();
    };
    const onLeave = () => {
      clientX = null;
      schedule();
    };
    plot.addEventListener("pointermove", onMove, { passive: true });
    plot.addEventListener("pointerleave", onLeave, { passive: true });
    return () => {
      plot.removeEventListener("pointermove", onMove);
      plot.removeEventListener("pointerleave", onLeave);
      cancelAnimationFrame(raf);
    };
  }, [o.plot, o.enabled]);
}
