"use client";

// L1 context layer (frozen 3.3, 4.1, 8; PLAN step 8): one anchor-pinned series at a time, drawn as a neutral ink line
// at its bar closes (leg-changes: long solid, short 6-3 dash), broken at every null, with hatched gap bands that carry
// their closed-code phrase, a reference line, a left y axis with the unit and nothing after the newest closed bar
// ("after <bar close>: scheduled events only"). No fill, no band, no colour by value. The paths sit in the timetable's
// SVG world group, so a gesture preview moves them with no render. The geometry below is display geometry only.
import { useEffect, useRef } from "react";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { hatchFill } from "@/components/pair-trading/shared/HatchDefs";
import { fmtValue, type MergedChannel, type MergedLine } from "@/components/pair-trading/timeline/context-tiles";
import type { Win } from "@/components/pair-trading/timeline/layout";
import type { ChartHealth } from "@/lib/types/screener";

export const L1_HEIGHT = 140;
const PAD_Y = 10;
/** The plot keeps clear of the head row (status chip and legend, about 16 px) and of the bottom row (gap phrases and the
 *  footer), so no tick label, legend or line is drawn over another. */
export const L1_PLOT_TOP = 26;
export const L1_PLOT_BOTTOM = 22;
/** Gap phrases start right of the axis labels (at most "100.00 %"), so the two never meet. */
const TICK_COL_W = 56;

export interface ContextGeom {
  paths: { key: string; d: string; dashed: boolean }[];
  gaps: { a: number; b: number; phrase: string; code: string }[];
  ref: number | null;              // y of the reference line
  ticks: { y: number; label: string }[];
  y: (v: number) => number;
  /** The space kept above and below the plot. */
  pad: { top: number; bottom: number };
}

/** Display geometry of one channel on a band of `height` px at the window's x scale: a y scale fitted to the values
 *  inside the window (log for ratio channels), the line paths broken at nulls and the gap bands. */
export function contextGeometry(ch: MergedChannel, win: Win, width: number, height: number,
                                pad: { top: number; bottom: number } = { top: PAD_Y, bottom: PAD_Y }): ContextGeom {
  const pxPerMs = width / (win.to - win.from);
  const sx = (t: number) => (t - win.from) * pxPerMs;
  const log = ch.scale === "log";
  const tf = (v: number) => (log ? Math.log10(v) : v);
  let lo = Infinity;
  let hi = -Infinity;
  for (const l of ch.lines) {
    for (let i = 0; i < l.t.length; i++) {
      const v = l.v[i];
      if (v === null || l.t[i] < win.from || l.t[i] > win.to || (log && v <= 0)) continue;
      lo = Math.min(lo, tf(v));
      hi = Math.max(hi, tf(v));
    }
  }
  if (ch.reference !== null && (!log || ch.reference > 0)) {
    lo = Math.min(lo, tf(ch.reference));
    hi = Math.max(hi, tf(ch.reference));
  }
  if (!Number.isFinite(lo)) [lo, hi] = [0, 1];
  if (hi - lo < 1e-12) [lo, hi] = [lo - 0.5, hi + 0.5];
  const span = hi - lo;
  const y = (v: number) => pad.top + (1 - (tf(v) - lo) / span) * (height - pad.top - pad.bottom);
  const paths = ch.lines.map((l, k) => ({ key: l.key, d: linePath(l, sx, y, log), dashed: ch.key === "leg-changes" && k === 1 }));
  const gaps = ch.lines[0]?.gaps.flatMap((g) => {
    const a = Math.max(0, sx(g.from));
    const b = Math.min(width, sx(g.to));
    return b > a ? [{ a, b, phrase: g.phrase, code: g.code }] : [];
  }) ?? [];
  const ticks = [lo, (lo + hi) / 2, hi].map((t) => {
    const v = log ? 10 ** t : t;
    return { y: y(v), label: fmtValue(v, ch.unit) };
  });
  return { paths, gaps, ref: ch.reference !== null && (!log || ch.reference > 0) ? y(ch.reference) : null, ticks, y, pad };
}

function linePath(l: MergedLine, sx: (t: number) => number, y: (v: number) => number, log: boolean): string {
  let d = "";
  let pen = false;
  for (let i = 0; i < l.t.length; i++) {
    const v = l.v[i];
    if (v === null || (log && v <= 0)) {
      pen = false;
      continue;
    }
    const x = sx(l.t[i]).toFixed(1);
    const yy = y(v).toFixed(1);
    const isolated = !pen && (i + 1 >= l.t.length || l.v[i + 1] === null);
    d += isolated ? `M${x} ${yy}h0.01` : `${pen ? "L" : "M"}${x} ${yy}`;
    pen = true;
  }
  return d;
}

/** The paths, gap bands and reference of one band, for the timetable's SVG world group. */
export function ContextPaths({ geom, top, height, width, testId }: {
  geom: ContextGeom; top: number; height: number; width: number; testId: string;
}) {
  return (
    <g className="pt-tl-ctx" transform={`translate(0 ${top})`} data-testid={testId}>
      {geom.gaps.map((g) => (
        <rect key={`${g.a}-${g.code}`} className="pt-tl-ctx-gap" x={g.a} y={2} width={g.b - g.a} height={height - 4}
              fill={hatchFill("missing")} data-code={g.code}>
          <title>{g.phrase}</title>
        </rect>
      ))}
      {geom.ref !== null && <line className="pt-tl-ctx-ref" x1={-width} x2={2 * width} y1={geom.ref} y2={geom.ref} />}
      {geom.paths.map((p) => (
        <path key={p.key} className={`pt-tl-ctx-line${p.dashed ? " pt-tl-ctx-line--short" : ""}`} d={p.d}
              data-line={p.key} />
      ))}
    </g>
  );
}

/** A gap's words in short, for a run too narrow for its whole phrase (a phone). */
const GAP_SHORT: Readonly<Record<string, string>> = {
  context_short_history: "short history", context_leg_unpriced: "no US-dollar close",
  context_conversion_gap: "no conversion", context_not_collected: "not collected",
};
/** About the width of one character of the 11 px gap phrase, padding included per label as 10 px. */
const GAP_CHAR_W = 6;

export type GapLabel = { left: number; right: number; phrase: string; text: string; drawn: boolean };

/** Gap phrases, once per run of the same phrase, left to right, from `minLeft` (clear of the axis labels). A run too
 *  narrow for the whole phrase prints its short form and keeps the phrase for hover and assistive tech; a run too
 *  narrow for either prints nothing (`drawn` false), as the event lanes do. Never wrapped or cut. */
export function gapLabels(gaps: ContextGeom["gaps"], minLeft = 0): GapLabel[] {
  const out: GapLabel[] = [];
  let last = "";
  for (const g of gaps) {
    if (g.phrase === last) continue;
    last = g.phrase;
    const left = Math.max(g.a + 4, minLeft);
    const room = g.b - left - 4;
    const fits = (t: string) => t.length * GAP_CHAR_W + 10 <= room;
    const short = GAP_SHORT[g.code];
    const text = fits(g.phrase) ? g.phrase : short && fits(short) ? short : "";
    out.push({ left, right: g.b, phrase: g.phrase, text, drawn: text !== "" });
  }
  return out;
}

/** Where the plot starts and ends for a head row and a footer of the given heights: below the head and above the footer,
 *  never closer to the edges than `L1_PLOT_TOP` and `L1_PLOT_BOTTOM`. On a narrow screen the legend and the footer wrap
 *  and the band grows by what they take, so the plot keeps its height and nothing is drawn over a label. */
export function l1Frame(text: { head: number; foot: number }): { top: number; bottom: number; height: number } {
  const top = Math.max(L1_PLOT_TOP, Math.ceil(text.head) + 10);
  const bottom = Math.max(L1_PLOT_BOTTOM, Math.ceil(text.foot) + 10);
  return { top, bottom, height: L1_HEIGHT + (top - L1_PLOT_TOP) + (bottom - L1_PLOT_BOTTOM) };
}

/** The L1 band's HTML: status chip, legend with unit and window, axis labels, gap phrases and the footer. */
export function TimelineContextLayer({ channel, geom, health, asOf, top, newestClose, title, height = L1_HEIGHT, onText }: {
  channel: MergedChannel | null; geom: ContextGeom | null; health: ChartHealth | null; asOf: string | null; top: number;
  newestClose: string | null; title: string; height?: number;
  /** Reports the head row's and the footer's heights whenever they change, so the plot can keep clear of both. */
  onText?: (text: { head: number; foot: number; width: number }) => void;
}) {
  const note = channel?.lines.find((l) => l.note)?.note;
  const head = useRef<HTMLDivElement>(null);
  const foot = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    if (!onText || typeof ResizeObserver === "undefined") return;
    const report = () => onText({ head: head.current?.offsetHeight ?? 0, foot: foot.current?.offsetHeight ?? 0,
                                   width: head.current?.offsetWidth ?? 0 });
    const ro = new ResizeObserver(report);
    if (head.current) ro.observe(head.current);
    if (foot.current) ro.observe(foot.current);
    report();
    return () => ro.disconnect();
  }, [onText, newestClose]);
  return (
    <div className="pt-tl-ctx-band" data-testid="pt-tl-l1" style={{ top, height }}>
      <div className="pt-tl-ctx-head" ref={head}>
        <ChartStatus health={health} source="Pair Trading timeline context" asOf={asOf} testId="pt-tl-l1-status" />
        <span className="pt-tl-ctx-legend" data-testid="pt-tl-l1-legend"
              title={channel ? [...channel.lines.map((l) => l.label), channel.unit, channel.window, note].filter(Boolean).join(" · ") : title}>
          {channel ? channel.lines.map((l, i) => (
            <span key={l.key} className="pt-tl-ctx-legend__item">
              <span className={`pt-tl-ctx-swatch${channel.key === "leg-changes" && i === 1 ? " pt-tl-ctx-swatch--short" : ""}`}
                    aria-hidden="true" />
              {l.label}
            </span>
          )) : title}
          {channel && <span className="pt-muted"> · {channel.unit}{channel.window ? ` · ${channel.window}` : ""}</span>}
          {note && <span className="pt-muted" data-testid="pt-tl-l1-note"> · {note}</span>}
        </span>
      </div>
      {geom?.ticks.map((t) => (
        <span key={t.label} className="pt-tl-ctx-tick" style={{ top: t.y - 7 }}>{t.label}</span>
      ))}
      {geom && gapLabels(geom.gaps, TICK_COL_W).map((g) => (
        <span key={`${g.left}-${g.phrase}`} className={g.drawn ? "pt-tl-gap pt-tl-ctx-gap-label" : "visually-hidden"}
              data-testid="pt-tl-l1-gap" data-drawn={g.drawn} title={g.phrase}
              style={g.drawn ? { left: g.left, top: "auto", bottom: geom.pad.bottom + 2 } : undefined}>
          {g.drawn ? g.text : g.phrase}
          {g.drawn && g.text !== g.phrase && <span className="visually-hidden">: {g.phrase}</span>}
        </span>
      ))}
      {newestClose && (
        <span className="pt-tl-ctx-foot" data-testid="pt-tl-l1-foot" ref={foot}>
          after {newestClose.slice(0, 16).replace("T", " ")} UTC: scheduled events only
        </span>
      )}
    </div>
  );
}
