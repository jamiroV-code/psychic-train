"use client";

// Brush minimap (Phase 07, CR-P07-6; Timetable v2 Slice 2, frozen 3.8, TT-30): the whole requested range with the L1
// series of the loaded tiles (gaps hatched), a tick per event (from the stubs, one SVG path for all of them) and the
// current window. A click moves the window there; the window can be dragged, or moved with the arrow keys when
// focused. The preset, pan and zoom buttons are the single-click alternative to dragging (WCAG 2.5.7).
import { useMemo, useRef, type KeyboardEvent, type PointerEvent } from "react";
import { hatchFill } from "@/components/pair-trading/shared/HatchDefs";
import type { MergedChannel } from "@/components/pair-trading/timeline/context-tiles";
import { centerOn, isoDate, makeScale, panWindow, type Win } from "@/components/pair-trading/timeline/layout";
import type { TimetableEvent } from "@/components/pair-trading/timeline/types";

const H = 34;

export interface TimelineBrushMinimapProps {
  span: Win;
  window: Win;
  events: readonly TimetableEvent[];
  width: number;
  onMove: (w: Win) => void;
  /** The L1 series over the loaded tiles (Slice 2); its first line is drawn. */
  context?: MergedChannel | null;
}

/** The sparkline of one line over the span: a path broken at nulls and the gap runs, display geometry only. */
export function sparkline(ch: MergedChannel, span: Win, width: number): { d: string; gaps: { a: number; b: number; phrase: string }[] } {
  const l = ch.lines[0];
  if (!l) return { d: "", gaps: [] };
  const log = ch.scale === "log";
  const tf = (v: number) => (log ? Math.log10(v) : v);
  let lo = Infinity;
  let hi = -Infinity;
  for (const v of l.v) {
    if (v === null || (log && v <= 0)) continue;
    lo = Math.min(lo, tf(v));
    hi = Math.max(hi, tf(v));
  }
  if (!Number.isFinite(lo)) return { d: "", gaps: [] };
  if (hi - lo < 1e-12) [lo, hi] = [lo - 0.5, hi + 0.5];
  const k = width / (span.to - span.from);
  const y = (v: number) => 4 + (1 - (tf(v) - lo) / (hi - lo)) * (H - 8);
  let d = "";
  let pen = false;
  for (let i = 0; i < l.t.length; i++) {
    const v = l.v[i];
    if (v === null || (log && v <= 0) || l.t[i] < span.from || l.t[i] > span.to) {
      pen = false;
      continue;
    }
    d += `${pen ? "L" : "M"}${((l.t[i] - span.from) * k).toFixed(1)} ${y(v).toFixed(1)}`;
    pen = true;
  }
  const gaps = l.gaps.flatMap((g) => {
    const a = Math.max(0, (g.from - span.from) * k);
    const b = Math.min(width, (g.to - span.from) * k);
    return b > a ? [{ a, b, phrase: g.phrase }] : [];
  });
  return { d, gaps };
}

export function TimelineBrushMinimap({ span, window: win, events, width, onMove, context = null }: TimelineBrushMinimapProps) {
  const scale = makeScale(span, width);
  const paths = useMemo(() => {
    const k = width / (span.to - span.from);
    let ticks = "";
    let spans = "";
    for (const e of events) {
      const x0 = (e.startMs - span.from) * k;
      const x1 = e.endMs === null ? x0 : (e.endMs - span.from) * k;
      if (x1 - x0 > 2) spans += `M${x0.toFixed(1)} ${H / 2}H${x1.toFixed(1)}`;
      else ticks += `M${x0.toFixed(1)} 8V${H - 8}`;
    }
    return { ticks, spans };
  }, [events, span.from, span.to, width]);
  const spark = useMemo(() => (context ? sparkline(context, span, width) : null), [context, span, width]);
  const drag = useRef<{ x: number; win: Win } | null>(null);
  const at = (clientX: number, el: Element) => scale.invert(clientX - el.getBoundingClientRect().left).getTime();
  const a = scale(new Date(win.from));
  const b = scale(new Date(win.to));

  const onKey = (e: KeyboardEvent<HTMLDivElement>) => {
    const dir = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!dir) return;
    e.preventDefault();
    onMove(panWindow(win, dir, span));
  };
  const onDown = (e: PointerEvent<HTMLDivElement>) => {
    e.stopPropagation();
    drag.current = { x: e.clientX, win };
    e.currentTarget.setPointerCapture?.(e.pointerId);
  };
  const onDrag = (e: PointerEvent<HTMLDivElement>) => {
    if (!drag.current) return;
    const ms = (e.clientX - drag.current.x) * ((span.to - span.from) / width);
    const w = drag.current.win;
    onMove(centerOn(w, (w.from + w.to) / 2 + ms, span));
  };

  return (
    <div className="pt-tl-minimap" data-testid="pt-tl-minimap" style={{ width, height: H }}
         onClick={(e) => { if (!drag.current) onMove(centerOn(win, at(e.clientX, e.currentTarget), span)); }}>
      <svg width={width} height={H} aria-hidden="true">
        <rect className="pt-tl-minimap__ground" x={0} y={0} width={width} height={H} />
        {spark?.gaps.map((g) => (
          <rect key={`${g.a}-${g.phrase}`} className="pt-tl-minimap__gap" data-testid="pt-tl-minimap-gap" x={g.a} y={0}
                width={g.b - g.a} height={H} fill={hatchFill("missing")}><title>{g.phrase}</title></rect>
        ))}
        {spark?.d && <path className="pt-tl-minimap__spark" data-testid="pt-tl-minimap-spark" d={spark.d} />}
        <path className="pt-tl-minimap__ticks" d={paths.ticks} />
        <path className="pt-tl-minimap__spans" d={paths.spans} />
      </svg>
      <div className="pt-tl-minimap__window" data-testid="pt-tl-minimap-window" role="slider" tabIndex={0}
           aria-label="Visible window" aria-valuemin={span.from} aria-valuemax={span.to} aria-valuenow={(win.from + win.to) / 2}
           aria-valuetext={`${isoDate(win.from)} to ${isoDate(win.to)}`}
           style={{ left: a, width: Math.max(6, b - a) }}
           onKeyDown={onKey} onPointerDown={onDown} onPointerMove={onDrag}
           onPointerUp={(e) => { e.stopPropagation(); setTimeout(() => { drag.current = null; }, 0); }}
           onClick={(e) => e.stopPropagation()} />
    </div>
  );
}
