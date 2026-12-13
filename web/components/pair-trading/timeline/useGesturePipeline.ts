"use client";

// Two-phase gesture pipeline (frozen 9.1, 10.5). Phase A, preview: input handlers only accumulate the zoom k (about a
// pivot) and the pan tx in a ref, and one rAF per frame writes `matrix(k 0 0 1 tx 0)` on the SVG world group, `--k`
// and `--tx` on the marks container and the preview class on the root: zero React renders, no layout. Phase B,
// commit (150 ms with no wheel input, pointer up, touch end; a double-click at once): the window the preview shows
// goes to `onCommit` once; the Timetable then lays out again and `reset` clears the preview in the same paint.
// Vertical wheel scrolls the page. No inertia; reduced motion commits every input at once with no preview.
import { useEffect, useLayoutEffect, useRef, type RefObject } from "react";
import { clampWindow, type Win } from "@/components/pair-trading/timeline/layout";

export const SETTLE_MS = 150;
export const HOUR_MS = 3_600_000;
export const ZOOM_PER_PX = 0.002;
const LINE_PX = 16;
const DRAG_MIN_PX = 3;

export interface GestureView {
  window: Win;      // committed
  range: Win;       // the query range: the preview never leaves it
  width: number;    // plot px
}

export interface GestureOptions extends GestureView {
  plot: RefObject<HTMLElement | null>;
  world: RefObject<SVGGElement | null>;
  marks: RefObject<HTMLElement | null>;
  root: RefObject<HTMLElement | null>;
  onCommit: (w: Win) => void;
  reduced: boolean;
  enabled: boolean;
}

interface State {
  k: number;
  tx: number;
  raf: number;
  settle: ReturnType<typeof setTimeout> | null;
  pointers: Map<number, number>;          // pointer id -> clientX
  drag: { x: number; k: number; tx: number } | null;
  pinch: { d: number; c: number; k: number; tx: number } | null;
  moved: boolean;
}

/** The window a preview (k, tx) shows, in the committed view's terms: screen x' = x k + tx. */
export function previewWindow(v: GestureView, k: number, tx: number): Win {
  const msPerPx = (v.window.to - v.window.from) / v.width;
  return { from: v.window.from + (-tx / k) * msPerPx, to: v.window.from + ((v.width - tx) / k) * msPerPx };
}

/** k clamped so the shown width stays in [1 hour, range], then tx so the shown window stays inside the range. */
export function clampPreview(v: GestureView, k: number, tx: number): { k: number; tx: number } {
  const shown = v.window.to - v.window.from;
  const kMin = shown / (v.range.to - v.range.from);
  const kMax = shown / HOUR_MS;
  const kk = Math.min(Math.max(k, Math.min(kMin, 1)), Math.max(kMax, 1));
  const w = previewWindow(v, kk, tx);
  const pxPerMs = (v.width / shown) * kk;
  let t = tx;
  if (w.from < v.range.from) t -= (v.range.from - w.from) * pxPerMs;
  else if (w.to > v.range.to) t += (w.to - v.range.to) * pxPerMs;
  return { k: kk, tx: t };
}

/** A trailing throttle for the URL (TT-11): `write` runs at most once per `interval` ms, always with the latest value,
 *  and the last value is never dropped. */
export interface UrlWriter<T> {
  push: (v: T) => void;
  cancel: () => void;
}

export function createUrlWriter<T>(write: (v: T) => void, interval = 250): UrlWriter<T> {
  let last = -Infinity;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let pending: { v: T } | null = null;
  const flush = () => {
    timer = undefined;
    if (!pending) return;
    last = Date.now();
    const { v } = pending;
    pending = null;
    write(v);
  };
  return {
    push: (v) => {
      pending = { v };
      if (timer !== undefined) return;
      const wait = last + interval - Date.now();
      if (wait <= 0) flush();
      else timer = setTimeout(flush, wait);
    },
    cancel: () => {
      clearTimeout(timer);
      timer = undefined;
      pending = null;
    },
  };
}

export function useGesturePipeline(o: GestureOptions): void {
  const opts = useRef(o);
  opts.current = o;
  const st = useRef<State>({ k: 1, tx: 0, raf: 0, settle: null, pointers: new Map(), drag: null, pinch: null, moved: false });

  useEffect(() => {
    const plot = o.plot.current;
    if (!plot || !o.enabled) return;
    const s = st.current;

    const paint = () => {
      s.raf = 0;
      const { world, marks, root } = opts.current;
      world.current?.setAttribute("transform", `matrix(${s.k} 0 0 1 ${s.tx} 0)`);
      marks.current?.style.setProperty("--k", String(s.k));
      marks.current?.style.setProperty("--tx", `${s.tx}px`);
      root.current?.classList.add("is-preview");
    };
    const commit = () => {
      clearTimeout(s.settle ?? undefined);
      s.settle = null;
      const v = opts.current;
      if (s.k === 1 && s.tx === 0) return;
      const shown = previewWindow(v, s.k, s.tx);
      const next = clampWindow(shown, v.range);
      if (next.from === v.window.from && next.to === v.window.to) {
        resetVisual(opts.current, s);
        return;
      }
      v.onCommit(next);
    };
    const update = (k: number, tx: number, settle: boolean) => {
      const c = clampPreview(opts.current, k, tx);
      s.k = c.k;
      s.tx = c.tx;
      if (opts.current.reduced) {
        commit();
        return;
      }
      if (!s.raf) s.raf = requestAnimationFrame(paint);
      if (settle) {
        clearTimeout(s.settle ?? undefined);
        s.settle = setTimeout(commit, SETTLE_MS);
      }
    };
    const localX = (clientX: number) => clientX - plot.getBoundingClientRect().left;
    const zoomAt = (p: number, f: number) => [s.k * f, s.tx * f + p * (1 - f)] as const;

    const onWheel = (e: WheelEvent) => {
      const unit = e.deltaMode === 1 ? LINE_PX : 1;
      const dx = e.deltaX * unit;
      const dy = e.deltaY * unit;
      if (e.ctrlKey || e.metaKey) {
        e.preventDefault();
        const [k, tx] = zoomAt(localX(e.clientX), Math.exp(-dy * ZOOM_PER_PX));
        update(k, tx, true);
      } else if (e.shiftKey || Math.abs(dx) > Math.abs(dy)) {
        e.preventDefault();
        update(s.k, s.tx - (e.shiftKey ? dy || dx : dx), true);
      }
    };
    const onDown = (e: PointerEvent) => {
      if (e.button !== 0 || (e.target as Element | null)?.closest?.("button, a, [data-mark]")) return;
      s.pointers.set(e.pointerId, e.clientX);
      plot.setPointerCapture?.(e.pointerId);
      if (s.pointers.size === 1) {
        s.drag = { x: e.clientX, k: s.k, tx: s.tx };
        s.moved = false;
      } else if (s.pointers.size === 2) {
        const [a, b] = [...s.pointers.values()];
        s.drag = null;
        s.pinch = { d: Math.max(1, Math.abs(a - b)), c: localX((a + b) / 2), k: s.k, tx: s.tx };
      }
    };
    const onMove = (e: PointerEvent) => {
      if (!s.pointers.has(e.pointerId)) return;
      s.pointers.set(e.pointerId, e.clientX);
      if (s.pinch && s.pointers.size >= 2) {
        e.preventDefault();
        const [a, b] = [...s.pointers.values()];
        const f = Math.max(1, Math.abs(a - b)) / s.pinch.d;
        const c = localX((a + b) / 2);
        update(s.pinch.k * f, s.pinch.tx * f + s.pinch.c * (1 - f) + (c - s.pinch.c), false);
      } else if (s.drag) {
        const dx = e.clientX - s.drag.x;
        if (!s.moved && Math.abs(dx) < DRAG_MIN_PX) return;
        s.moved = true;
        e.preventDefault();
        update(s.drag.k, s.drag.tx + dx, false);
      }
    };
    const onUp = (e: PointerEvent) => {
      if (!s.pointers.delete(e.pointerId)) return;
      if (s.pointers.size === 0) {
        s.drag = null;
        s.pinch = null;
        commit();
      } else if (s.pinch && s.pointers.size === 1) {
        s.pinch = null;
        s.drag = { x: [...s.pointers.values()][0], k: s.k, tx: s.tx };
      }
    };
    const onDouble = (e: MouseEvent) => {
      if ((e.target as Element | null)?.closest?.("button, a, [data-mark]")) return;
      e.preventDefault();
      const [k, tx] = zoomAt(localX(e.clientX), e.shiftKey ? 0.5 : 2);
      const c = clampPreview(opts.current, k, tx);
      s.k = c.k;
      s.tx = c.tx;
      commit();
    };

    plot.addEventListener("wheel", onWheel);       // an element target: wheel listeners there may cancel by default
    plot.addEventListener("pointerdown", onDown);
    plot.addEventListener("pointermove", onMove);
    plot.addEventListener("pointerup", onUp);
    plot.addEventListener("pointercancel", onUp);
    plot.addEventListener("dblclick", onDouble);
    return () => {
      plot.removeEventListener("wheel", onWheel);
      plot.removeEventListener("pointerdown", onDown);
      plot.removeEventListener("pointermove", onMove);
      plot.removeEventListener("pointerup", onUp);
      plot.removeEventListener("pointercancel", onUp);
      plot.removeEventListener("dblclick", onDouble);
      clearTimeout(s.settle ?? undefined);
      cancelAnimationFrame(s.raf);
      s.settle = null;
      s.raf = 0;
    };
  }, [o.plot, o.enabled]);

  // A committed view (from this pipeline or anywhere else) clears the preview before the browser paints it.
  useLayoutEffect(() => {
    resetVisual(opts.current, st.current);
  }, [o.window.from, o.window.to, o.width]);
}

function resetVisual(o: GestureOptions, s: State): void {
  cancelAnimationFrame(s.raf);
  s.raf = 0;
  s.k = 1;
  s.tx = 0;
  if (s.drag) s.drag = { x: s.drag.x, k: 1, tx: 0 };
  o.world.current?.removeAttribute("transform");
  o.marks.current?.style.setProperty("--k", "1");
  o.marks.current?.style.setProperty("--tx", "0px");
  o.root.current?.classList.remove("is-preview");
}
