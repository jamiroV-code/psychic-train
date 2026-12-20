"use client";

// The Screen scatter (UI spec 7.1, 11; PT-UI-2b2 D-P2b2-6; UI-16). Plain SVG in React over the table's own rows: X and
// Y are two served numeric columns of groups 1 to 3; a coin with either value missing is not drawn and is counted.
// Brushing (a pointer drag, a click on a point, or the keyboard: arrows move a focus point, Space adds it) picks coins
// and the table then shows only those rows; hovering or focusing a row outlines its point. The readout strip shows
// the coin and both values. No fitted line, no regression, no quadrant label; positions only (D-2).
import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { useScreenTableLink, type Column } from "@/components/pair-trading/screen/ScreenColumns";
import { legStroke } from "@/components/pair-trading/shared/LegEdge";
import { ReadoutStrip, useReadout } from "@/components/pair-trading/shared/ReadoutStrip";
import { PT_INK } from "@/lib/pair-trading/chart-ink";
import { extent } from "@/lib/pair-trading/screen-columns";
import { scaleLinear } from "d3-scale";

/** Drawn at the host's own width (19-12-26: a fixed 640-wide drawing stretched to fit made ovals of the dots and
 *  stretched the axis numbers); 640 until the host is measured. */
const W0 = 640;
const H = 220;
const PAD = { l: 64, r: 16, t: 12, b: 28 };
const SLOTS = [{ key: "coin", label: null }, { key: "x", label: "X" }, { key: "y", label: "Y" }] as const;

interface Point { symbol: string; x: number; y: number; px: number; py: number }

/** Columns the scatter may place: served numbers of groups 1 to 3 with a format. */
export function scatterColumns(columns: readonly Column[]): Column[] {
  return columns.filter((c) => c.value && c.format && c.group !== "4" && !c.key.startsWith("pending"));
}

function scale([lo, hi]: [number, number], a: number, b: number) {
  return (v: number) => (hi === lo ? (a + b) / 2 : a + ((v - lo) / (hi - lo)) * (b - a));
}

/** Round axis values inside the domain, about one per `px` pixels (at least the two ends' neighbours). */
export function axisTicks([lo, hi]: [number, number], px: number, every: number): number[] {
  if (hi === lo) return [lo];
  return scaleLinear().domain([lo, hi]).ticks(Math.max(2, Math.floor(px / every))).filter((t) => t >= lo && t <= hi);
}

export function ScreenScatter() {
  const link = useScreenTableLink();
  const options = useMemo(() => scatterColumns(link?.columns ?? []), [link?.columns]);
  const [xKey, setXKey] = useState("corr");
  const [yKey, setYKey] = useState("since");
  const readout = useReadout();
  const svg = useRef<SVGSVGElement>(null);
  const host = useRef<HTMLDivElement>(null);
  const [W, setW] = useState(W0);
  useEffect(() => {
    const el = host.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => { const w = Math.round(el.clientWidth); if (w > 0) setW(w); });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const [drag, setDrag] = useState<{ x0: number; y0: number; x1: number; y1: number } | null>(null);
  const [focus, setFocus] = useState(0);
  const xCol = options.find((c) => c.key === xKey) ?? options[0];
  const yCol = options.find((c) => c.key === yKey) ?? options.find((c) => c !== xCol) ?? options[0];

  const { points, notDrawn, xDom, yDom } = useMemo(() => {
    const rows = link?.rows ?? [];
    if (!xCol || !yCol) return { points: [] as Point[], notDrawn: rows.length, xDom: null, yDom: null };
    const vals = rows.map((c) => ({ symbol: c.symbol, x: xCol.value!(c), y: yCol.value!(c) }));
    const drawn = vals.filter((v): v is { symbol: string; x: number; y: number } =>
      typeof v.x === "number" && typeof v.y === "number");
    // A margin of 4 % on each side keeps the outermost dots off the axes.
    const pad = (d: [number, number] | null): [number, number] | null =>
      d && d[1] > d[0] ? [d[0] - (d[1] - d[0]) * 0.04, d[1] + (d[1] - d[0]) * 0.04] : d;
    const xd = pad(extent(drawn.map((v) => v.x)));
    const yd = pad(extent(drawn.map((v) => v.y)));
    const sx = xd ? scale(xd, PAD.l, W - PAD.r) : () => 0;
    const sy = yd ? scale(yd, H - PAD.b, PAD.t) : () => 0;
    const pts = drawn.map((v) => ({ ...v, px: sx(v.x), py: sy(v.y) }))
      .sort((a, b) => a.px - b.px || a.py - b.py);
    return { points: pts, notDrawn: rows.length - drawn.length, xDom: xd, yDom: yd };
  }, [link?.rows, xCol, yCol, W]);

  // The readout follows the hovered row or point (written by textContent, never a React render per move).
  const hover = link?.hover ?? null;
  useEffect(() => {
    const p = points.find((q) => q.symbol === hover);
    readout.write(p && xCol && yCol
      ? { coin: p.symbol, x: `${xCol.label} ${xCol.format!(p.x)}`, y: `${yCol.label} ${yCol.format!(p.y)}` }
      : { coin: hover ? `${hover}: not drawn (a value is missing)` : "no coin under the pointer", x: "", y: "" }, !!hover);
  }, [hover, points, xCol, yCol, readout]);

  if (!link || !xCol || !yCol) return null;
  const legOf = (s: string) => (s === link.legs.long ? "long" : s === link.legs.short ? "short" : null);

  const toPlot = (e: PointerEvent<SVGSVGElement>) => {
    const r = svg.current!.getBoundingClientRect();
    return { x: ((e.clientX - r.left) / (r.width || W)) * W, y: ((e.clientY - r.top) / (r.height || H)) * H };
  };
  const pickIn = (b: { x0: number; y0: number; x1: number; y1: number }) => {
    const [xl, xh] = [Math.min(b.x0, b.x1), Math.max(b.x0, b.x1)];
    const [yl, yh] = [Math.min(b.y0, b.y1), Math.max(b.y0, b.y1)];
    const inside = points.filter((p) => p.px >= xl && p.px <= xh && p.py >= yl && p.py <= yh).map((p) => p.symbol);
    link.setPicked(inside.length ? new Set(inside) : null);
  };
  const toggle = (symbol: string) => {
    const next = new Set(link.picked ?? []);
    if (next.has(symbol)) next.delete(symbol);
    else next.add(symbol);
    link.setPicked(next.size ? next : null);
  };
  const onKey = (e: KeyboardEvent<SVGSVGElement>) => {
    if (!points.length) return;
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (step) {
      e.preventDefault();
      const i = (focus + step + points.length) % points.length;
      setFocus(i);
      link.setHover(points[i].symbol);
    } else if (e.key === " " || e.key === "Enter") {
      e.preventDefault();
      toggle(points[Math.min(focus, points.length - 1)].symbol);
    } else if (e.key === "Escape") {
      link.setPicked(null);
    }
  };
  const fmtAxis = (c: Column, d: [number, number] | null) => (d ? `${c.format!(d[0])} to ${c.format!(d[1])}` : "no value");

  return (
    <section aria-label="Scatter of two columns" data-testid="pt-scatter" className="pt-scatter">
      <div className="pt-scatter__head">
        <label>X <select data-testid="pt-scatter-x" value={xCol.key} onChange={(e) => setXKey(e.target.value)}>
          {options.map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}
        </select></label>
        <label>Y <select data-testid="pt-scatter-y" value={yCol.key} onChange={(e) => setYKey(e.target.value)}>
          {options.map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}
        </select></label>
        <span className="pt-meta" data-testid="pt-scatter-counts">
          {points.length} drawn · <span data-testid="pt-scatter-not-drawn">{notDrawn} not drawn</span> (a value missing)
        </span>
      </div>
      <div ref={host} data-testid="pt-scatter-host" className="pt-plot-stage pt-scatter__stage" data-board-surface="comparison">
        <svg ref={svg} viewBox={`0 0 ${W} ${H}`} width={W} height={H} tabIndex={0}
             role="group" data-testid="pt-scatter-plot" className="pt-scatter__plot"
             aria-label={`${yCol.label} against ${xCol.label}: ${points.length} coins drawn, ${notDrawn} not drawn. `
               + `X ${fmtAxis(xCol, xDom)}; Y ${fmtAxis(yCol, yDom)}. Arrow keys move between coins, Space adds one `
               + "to the selection, Escape clears it; the coin table lists the values."}
             onKeyDown={onKey}
             onFocus={() => points[focus] && link.setHover(points[focus].symbol)}
             onBlur={() => link.setHover(null)}
             onPointerDown={(e) => {
               if ((e.target as Element).closest("[data-symbol]")) return;
               const p = toPlot(e);
               svg.current?.setPointerCapture?.(e.pointerId);
               setDrag({ x0: p.x, y0: p.y, x1: p.x, y1: p.y });
             }}
             onPointerMove={(e) => { if (drag) { const p = toPlot(e); setDrag({ ...drag, x1: p.x, y1: p.y }); } }}
             onPointerUp={() => {
               if (drag && (Math.abs(drag.x1 - drag.x0) > 3 || Math.abs(drag.y1 - drag.y0) > 3)) pickIn(drag);
               setDrag(null);
             }}>
          <line x1={PAD.l} x2={W - PAD.r} y1={H - PAD.b} y2={H - PAD.b} className="pt-scatter__axis" />
          <line x1={PAD.l} x2={PAD.l} y1={PAD.t} y2={H - PAD.b} className="pt-scatter__axis" />
          {xDom && axisTicks(xDom, W - PAD.l - PAD.r, 110).map((t) => {
            const x = scale(xDom, PAD.l, W - PAD.r)(t);
            return (
              <g key={`x${t}`}>
                <line x1={x} x2={x} y1={PAD.t} y2={H - PAD.b} className="pt-scatter__grid" />
                <text x={x} y={H - 8} textAnchor="middle" className="pt-scatter__tick">{xCol.format!(t)}</text>
              </g>
            );
          })}
          {yDom && axisTicks(yDom, H - PAD.t - PAD.b, 40).map((t) => {
            const y = scale(yDom, H - PAD.b, PAD.t)(t);
            return (
              <g key={`y${t}`}>
                <line x1={PAD.l} x2={W - PAD.r} y1={y} y2={y} className="pt-scatter__grid" />
                <text x={PAD.l - 6} y={y + 4} textAnchor="end" className="pt-scatter__tick">{yCol.format!(t)}</text>
              </g>
            );
          })}
          {points.map((p, i) => {
            const leg = legOf(p.symbol);
            const picked = link.picked?.has(p.symbol) ?? false;
            return (
              <circle key={p.symbol} cx={p.px} cy={p.py} r={leg ? 5 : 3.5} data-symbol={p.symbol}
                      data-testid={`pt-scatter-point-${p.symbol}`} data-leg={leg ?? undefined}
                      data-picked={picked ? "true" : undefined}
                      data-hover={link.hover === p.symbol ? "true" : undefined}
                      data-focus={i === focus ? "true" : undefined}
                      className="pt-scatter__point"
                      style={leg ? { fill: PT_INK[leg], ...legStroke(leg) } : undefined}
                      onPointerEnter={() => link.setHover(p.symbol)} onPointerLeave={() => link.setHover(null)}
                      onClick={() => toggle(p.symbol)} />
            );
          })}
          {drag && (
            <rect x={Math.min(drag.x0, drag.x1)} y={Math.min(drag.y0, drag.y1)} width={Math.abs(drag.x1 - drag.x0)}
                  height={Math.abs(drag.y1 - drag.y0)} className="pt-scatter__brush" data-testid="pt-scatter-brush" />
          )}
        </svg>
      </div>
      <ReadoutStrip readout={readout} slots={SLOTS} testId="pt-scatter-readout" />
    </section>
  );
}
