"use client";

// Brush minimap (Phase 07, CR-P07-6): the whole requested range with a tick per event and the current window.
// A click moves the window there; the window can be dragged, or moved with the arrow keys when focused. The
// preset, pan and zoom buttons are the single-click alternative to dragging (WCAG 2.5.7).
import { useRef, type KeyboardEvent, type PointerEvent } from "react";
import { centerOn, isoDate, makeScale, panWindow, toMs, type Win } from "@/components/pair-trading/timeline/layout";
import type { TimelineEvent } from "@/lib/types/pair-trading/timeline";

const H = 34;

export interface TimelineBrushMinimapProps {
  span: Win;
  window: Win;
  events: TimelineEvent[];
  width: number;
  onMove: (w: Win) => void;
}

export function TimelineBrushMinimap({ span, window: win, events, width, onMove }: TimelineBrushMinimapProps) {
  const scale = makeScale(span, width);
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
        {events.map((e) => {
          const x0 = scale(new Date(toMs(e.record.start)));
          const x1 = e.record.end ? scale(new Date(toMs(e.record.end, true))) : x0;
          return x1 - x0 > 2
            ? <rect key={e.record.id} className="pt-tl-minimap__span" x={x0} y={H / 2 - 2} width={x1 - x0} height={4} />
            : <line key={e.record.id} className="pt-tl-minimap__tick" x1={x0} x2={x0} y1={8} y2={H - 8} />;
        })}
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
