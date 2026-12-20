"use client";

// The Timetable lanes (Timetable v2 Slices 1b and 2): the L1 context layer and the L1b co-movement strip on top, then
// headlines, governance and supply on one axis, one sub-row per coin. The SVG draws the ground, axis, bands, gaps,
// the context lines and leader ticks; every target is an HTML <button> placed by its committed `--x` (frozen 10.5), so
// a gesture preview moves it with `--k`/`--tx` and no render. Placement (PAVA, frozen 9.4) runs over the query range
// at each zoom and on new data, never on a pan; culling picks the mounted slice at each commit (10.4). Colour is the
// leg only (frozen 8.1): kind by shape, date basis by outline, a both-legs item ringed on both leg rows. No verdict.
import {
  useCallback, useEffect, useId, useLayoutEffect, useMemo, useRef, useState, type CSSProperties, type KeyboardEvent, type MouseEvent,
} from "react";
import { ReadoutStrip, useReadout } from "@/components/pair-trading/shared/ReadoutStrip";
import { nearest, useCrosshair } from "@/components/pair-trading/shared/useCrosshair";
import { MARK_BUDGET, chooseOverscan, mountPlan, rowsInView, sliceIn, type RowExtent } from "@/components/pair-trading/timeline/culling";
import {
  centerOn, coverageLabel, gapSegments, isoDate, makeScale, mergeGapSegments, placeGapLabel, placeMarkLabels, textWidth, toMs, zoomWindow,
  type Box, type GapSegment, type LabelSide, type Win,
} from "@/components/pair-trading/timeline/layout";
import { layoutRow, packIntervals } from "@/components/pair-trading/timeline/placement";
import {
  KIND_PHRASE, LANE_LABEL, SCHEDULED_MAX, basisStyle, dateText, isOpenEnd, isSpan, markKey, markLabel, markShape,
  scheduledText, shortName, type TimetableEvent, type TimetableLane, type TimetableRow,
} from "@/components/pair-trading/timeline/types";
import { MARK_SYMBOLS, markSymbolId } from "@/components/pair-trading/timeline/MarkDefs";
import { ContextPaths, TimelineContextLayer, contextGeometry, l1Frame } from "@/components/pair-trading/timeline/TimelineContextLayer";
import { StripPaths, TimelineCoMovementStrip, stripGeometry, stripHeight } from "@/components/pair-trading/timeline/TimelineCoMovementStrip";
import { lastAt, valueAt, type MergedChannel } from "@/components/pair-trading/timeline/context-tiles";
import { BAR_MS } from "@/lib/pair-trading/timeline-tiers";
import { useGesturePipeline } from "@/components/pair-trading/timeline/useGesturePipeline";
import {
  STUB_FLAG, type CoverageNote, type EmissionSegment, type PlannedLine, type TimelineSpan, type TimelineTier,
} from "@/lib/types/pair-trading/timeline";
import type { ChartHealth } from "@/lib/types/screener";

const AXIS_H = 28;
const TICK_CHAR_W = 7;             // a date that would run past the right edge is left out; its grid line stays
const BRACKET_HEAD = 12;           // the line above a bracketed row that holds the bracket's words
const SPAN_WORDS_W = 112;          // "2 families within 48 h" at 10 px, with room for wider digits
const HEAD_H = 26;
const TRACK_H = 30;
const PAD = 6;
const TARGET = 28;
const FOOT_H = 18;
const ROW_MIN = 42;
const ROW_MIN_COMPACT = 34;
const GAP_LABEL_H = 16;
const NEAR_PX = 12;
const NOTE_ONLY: readonly CoverageNote[] = ["no-event-in-range", "schedule-has-no-events"];

/** Test-only counters: renders of the lanes (TT-10, TT-12), placement runs (TT-9), nearest-target comparisons. */
export const timetableProbe = { renders: 0, layouts: 0, cmp: { n: 0 } };

export interface OpenTarget {
  ids: string[];
  focusId: string;
}

export interface TimetableProps {
  lanes: TimetableLane[];
  window: Win;
  range: Win;                 // the query range: the layout domain
  width: number;
  today: number;
  selectedId: string | null;
  onOpen: (target: OpenTarget, trigger: HTMLElement) => void;
  /** The context layers (Slice 2): L1 and L1b drawn above the event lanes; absent on the Pair page's compact view. */
  context?: TimetableContext | null;
  compact?: boolean;
  labelWidth?: number;
  interactive?: boolean;      // gestures, crosshair and readout strip
  reduced?: boolean;
  tier?: TimelineTier;        // the context tier: crosshair time format and the `inside_<tier>` bit (D2-4)
  /** A gesture or keyboard move commits a window. */
  onWindow?: (w: Win) => void;
  /** Shift+A on a mark: anchor the comparison at the mark's time (ms). */
  onAnchor?: (ms: number) => void;
  /** 0 on a mark: back to the default window. */
  onReset?: () => void;
  /** Escape on a mark (the inspector closed): leave to the control deck. */
  onLeave?: () => void;
  /** The headline store's retention cutoff (ms, as served): headlines and governance draw the hatched
   *  `headlines_not_retained` band from the range start to it (TT-72). */
  retainedFrom?: number | null;
  /** `emission_segments` as served (TT-43): a band per stated rate on its coin's supply row. */
  emission?: readonly EmissionSegment[];
  /** `planned` as served (TT-45): at most 8 scheduled lines in view, then "+N scheduled". */
  planned?: readonly PlannedLine[];
  /** Slice 6 (frozen 5.5): multi-family spans, drawn as a neutral bracket on the coin's first row; `spanH` their H. */
  spans?: readonly TimelineSpan[];
  spanH?: number;
  /** A vote's published state word (`detail.source_state`) once its detail is loaded: shown in its label (frozen 3.6). */
  stateOf?: (id: string) => string | null;
}

export interface TimetableContext {
  l1: MergedChannel | null;
  l1b: MergedChannel[];
  showL1: boolean;
  showL1b: boolean;
  health: ChartHealth | null;
  stripHealth: ChartHealth | null;
  asOf: string | null;
  newestClose: string | null;
  title: string;              // the L1 legend while nothing is loaded
  /** Write the cursor's bar close (ms) for "Anchor L1 here" in the readout strip; null when the pointer leaves. */
  onCursor?: (barClose: number | null) => void;
  /** "Anchor L1 here (t0 = 100)" at the last bar close the cursor read (D2-11); shown with the readout strip. */
  onAnchorCursor?: () => void;
}

const INSIDE_PHRASE = "this bar's close includes prices after the event";
/** `headlines_not_retained` (frozen Q8): the lanes whose items come from the headline store. */
export const RETENTION_PHRASE = "headlines first seen more than 90 days ago are not kept";
const RETENTION_LANES: readonly string[] = ["headlines", "governance"];

// --- layout at a zoom (placement; independent of the pan) ----------------------------------------------------------

interface TargetGeom {
  key: string;
  ids: string[];
  events: TimetableEvent[];
  x: number;                  // layout px from the range start: true position (span midpoint)
  y: number;                  // placed position
  displaced: boolean;
}

interface SpanGeom {
  key: string;
  ev: TimetableEvent;
  x0: number;
  x1: number;
  track: number;
}

interface RowGeom {
  row: TimetableRow;
  index: number;
  top: number;
  height: number;
  pointTracks: number;
  ys: Float64Array;
  targets: TargetGeom[];
  spans: SpanGeom[];
  note: string | null;
}

interface LaneGeom {
  lane: TimetableLane;
  top: number;
  height: number;
  rows: RowGeom[];
}

export interface OrderEntry {
  key: string;
  row: number;
  x: number;
}

/** The navigation keys of the frozen 9.6 key map, as a pure step over the layout order (grouped by row, then x):
 *  ←/→ within the sub-row; ↑/↓ the nearest x in the row above or below, across lanes; PageUp/PageDown the first mark
 *  of the previous or next lane; Home/End the sub-row's ends, with Ctrl (or Cmd) the whole timetable's; [ and ] the
 *  previous or next mark in time across rows. Returns the target's index, or null when the key is not a move. */
export function keyTarget(order: readonly OrderEntry[], laneOf: (row: number) => number, i: number,
                          e: { key: string; ctrlKey?: boolean; metaKey?: boolean }): number | null {
  if (!order.length) return null;
  const at = order[i];
  const inRow = (row: number) => {
    const a = order.findIndex((o) => o.row === row);
    if (a < 0) return null;
    let b = a;
    while (b + 1 < order.length && order[b + 1].row === row) b++;
    return [a, b] as const;
  };
  const [a, b] = inRow(at.row)!;
  const nearestIn = (lo: number, hi: number) => {
    let best = lo;
    for (let k = lo; k <= hi; k++) if (Math.abs(order[k].x - at.x) < Math.abs(order[best].x - at.x)) best = k;
    return best;
  };
  const byTime = () => order.map((_, k) => k).sort((p, q) => order[p].x - order[q].x || p - q);
  switch (e.key) {
    case "ArrowRight": return Math.min(b, i + 1);
    case "ArrowLeft": return Math.max(a, i - 1);
    case "ArrowDown": return b + 1 < order.length ? nearestIn(...inRow(order[b + 1].row)!) : i;
    case "ArrowUp": return a > 0 ? nearestIn(...inRow(order[a - 1].row)!) : i;
    case "Home": return e.ctrlKey || e.metaKey ? 0 : a;
    case "End": return e.ctrlKey || e.metaKey ? order.length - 1 : b;
    case "PageDown": {
      const k = order.findIndex((o) => laneOf(o.row) > laneOf(at.row));
      return k < 0 ? i : k;
    }
    case "PageUp": {
      const lane = laneOf(at.row);
      const prev = order.findIndex((o) => laneOf(o.row) < lane && laneOf(o.row) === Math.max(
        ...order.filter((p) => laneOf(p.row) < lane).map((p) => laneOf(p.row))));
      return prev < 0 ? i : prev;
    }
    case "]": case "[": {
      const t = byTime();
      const pos = t.indexOf(i);
      return t[Math.max(0, Math.min(t.length - 1, pos + (e.key === "]" ? 1 : -1)))];
    }
    default: return null;
  }
}

function layoutLanes(lanes: readonly TimetableLane[], pxPerMs: number, origin: number, rangeTo: number, compact: boolean,
                     ctxHeight: number, nameH: Readonly<Record<string, number>> = {},
                     bracketed: ReadonlySet<string> = new Set()) {
  timetableProbe.layouts++;
  const lx = (ms: number) => (ms - origin) * pxPerMs;
  let y = AXIS_H + ctxHeight;
  const out: LaneGeom[] = [];
  const rows: RowGeom[] = [];
  const order: OrderEntry[] = [];
  const byId = new Map<string, TimetableEvent>();
  const headed = new Set<string>();
  for (const lane of lanes) {
    const top = y;
    y += HEAD_H;
    const mine: RowGeom[] = [];
    for (const row of lane.rows) {
      // The first row of a coin with a multi-family bracket gets a line above it for the bracket's words, so they
      // never touch the row above (20-12-26: "3 families within 48 h" on the circles above).
      const rowId = row.key.slice(row.key.indexOf(":") + 1);
      const bid = rowId.startsWith("market-wide:") ? "market-wide" : rowId;
      if (bracketed.has(bid) && !headed.has(bid)) {
        headed.add(bid);
        y += BRACKET_HEAD;
      }
      const points = row.events.filter((e) => !isSpan(e));
      const spanEvents = row.events.filter(isSpan);
      const xs = Float64Array.from(points, (e) => lx(e.startMs)).sort();
      const sorted = [...points].sort((a, b) => a.startMs - b.startMs || (a.id < b.id ? -1 : 1));
      const placed = layoutRow(xs);
      const targets = placed.targets.map((t) => {
        const evs = sorted.slice(t.first, t.last + 1);
        return { key: evs.length > 1 ? `cluster:${markKey(evs[0])}` : markKey(evs[0]), ids: evs.map((e) => e.id), events: evs, x: t.x, y: t.y,
                 displaced: t.displaced };
      });
      // An open end (a running incident) runs to the range end, where its arrow says the end is not known yet.
      const spansRaw = spanEvents.map((e) => ({ id: markKey(e), ev: e, x0: lx(e.startMs),
                                                x1: Math.max(lx(e.endMs ?? rangeTo), lx(e.startMs) + TARGET) }));
      const { track, tracks } = packIntervals(spansRaw.map((s) => ({ id: s.id, x0: s.x0, x1: s.x1 })));
      const pointTracks = points.length ? 1 : 0;
      // A row is at least as tall as its wrapped name (a long market-wide name on a phone), so no name runs into the next.
      const height = Math.max(compact ? ROW_MIN_COMPACT : ROW_MIN, PAD * 2 + (pointTracks + tracks) * TRACK_H,
                              nameH[row.key] ?? 0);
      const multi = new Set(row.coverage.map((c) => c.kind)).size > 1;
      const notes = row.events.length ? [] : [...new Set(row.coverage.filter((c) => NOTE_ONLY.includes(c.note))
        .map((c) => (multi ? `${KIND_PHRASE[c.kind]}: ${coverageLabel(c)}` : coverageLabel(c))))];
      const g: RowGeom = {
        row, index: rows.length, top: y, height, pointTracks, ys: Float64Array.from(targets, (t) => t.y), targets,
        spans: spansRaw.map((s) => ({ key: s.id, ev: s.ev, x0: s.x0, x1: s.x1, track: track[s.id] })),
        note: notes.length ? notes.join("; ") : null,
      };
      const items = [...targets.map((t) => ({ key: t.key, x: t.y })), ...g.spans.map((s) => ({ key: s.key, x: s.x0 }))]
        .sort((a, b) => a.x - b.x);
      for (const it of items) order.push({ key: it.key, row: g.index, x: it.x });
      for (const e of row.events) if (!e.mirror) byId.set(e.id, e);
      rows.push(g);
      mine.push(g);
      y += height;
    }
    out.push({ lane, top, height: y - top, rows: mine });
  }
  const tops = new Float64Array(rows.length + 1);
  rows.forEach((r, i) => { tops[i] = r.top; });
  tops[rows.length] = y;
  return { lanes: out, rows, order, byId, tops, height: y + FOOT_H };
}

interface PlacedGap extends GapSegment {
  a: number;
  b: number;
  labelLeft: number | null;
}

function placeGaps(gaps: readonly GapSegment[], x: (ms: number) => number, width: number, centre: number,
                   taken: readonly Box[]): PlacedGap[] {
  const shown = new Set<string>();
  const out: PlacedGap[] = [];
  for (const g of gaps) {
    const a = Math.max(0, Math.min(width, x(g.from)));
    const b = Math.max(0, Math.min(width, x(g.to)));
    if (b - a <= 0) continue;
    const left = shown.has(g.label) ? null
      : placeGapLabel({ x0: a, x1: b }, textWidth(g.label), centre - GAP_LABEL_H / 2, centre + GAP_LABEL_H / 2, taken);
    if (left !== null) shown.add(g.label);
    out.push({ ...g, a, b, labelLeft: left });
  }
  return out;
}

// --- one mounted target --------------------------------------------------------------------------------------------

interface MountedMark {
  key: string;
  ids: string[];
  events: TimetableEvent[];
  x: number;                  // committed screen px: centre of a point target, left edge of a span
  trueX: number;              // a point target's true position (a leader tick joins it when displaced)
  displaced: boolean;
  top: number;
  width: number;
  span: boolean;
  track: number;
  label: string;
  /** A vote's published state word, source text (frozen 3.6). */
  state: string | null;
  side: LabelSide;
  hoverSide: "right" | "left";
  /** The leg the mark's row is (frozen 8.1): its ink; `both` draws the double ring on both leg rows (TT-33). */
  leg: "long" | "short" | "both" | null;
}

/** A point mark's glyph: its shape's <symbol> (MarkDefs). An unlock's diamond grows with its draw scale (12 px wide
 *  at the low limit, 24 px at the high one); a one-off's cliff stem keeps the symbol's proportion. */
function Glyph({ ev }: { ev: TimetableEvent }) {
  const shape = markShape(ev);
  if (shape === "bar" || shape === "bracket") return null;
  const box = MARK_SYMBOLS[shape];
  const k = ev.kind === "unlock" ? (12 + (ev.scale ?? 0) * 12) / box.w : 1;
  return (
    <svg className="pt-tl-glyph" width={box.w * k} height={box.h * k} viewBox={`0 0 ${box.w} ${box.h}`} aria-hidden="true"
         data-symbol={shape}>
      <use href={`#${markSymbolId(shape)}`} />
    </svg>
  );
}

function Mark({ m, selectedId, active, onOpen, onKey, register, onInside }: {
  m: MountedMark; selectedId: string | null; active: boolean; onOpen: TimetableProps["onOpen"];
  onKey: (e: KeyboardEvent<HTMLButtonElement>, key: string) => void; register: (key: string, el: HTMLButtonElement | null) => void;
  onInside?: (ev: TimetableEvent | null) => void;
}) {
  const pressed = selectedId !== null && m.ids.includes(selectedId);
  const one = m.ids.length === 1 ? m.events[0] : null;
  const common = {
    ref: (el: HTMLButtonElement | null) => register(m.key, el),
    tabIndex: active ? 0 : -1,
    "aria-pressed": pressed,
    "data-mark": "",
    "data-displaced": m.span ? undefined : m.displaced,
    onKeyDown: (e: KeyboardEvent<HTMLButtonElement>) => onKey(e, m.key),
    onClick: (e: MouseEvent<HTMLButtonElement>) => onOpen({ ids: m.ids, focusId: m.ids[0] }, e.currentTarget),
    // Hover and focus outline the event's containing bar on L1 by DOM writes, never a render (TT-25, TT-12).
    onPointerEnter: onInside && one ? () => onInside(one) : undefined,
    onPointerLeave: onInside && one ? () => onInside(null) : undefined,
    onFocus: onInside && one ? () => onInside(one) : undefined,
    onBlur: onInside && one ? () => onInside(null) : undefined,
  };
  if (m.ids.length > 1) {
    const first = m.events[0];
    return (
      <button type="button" {...common} className="pt-tl-cluster" data-testid={`pt-tl-cluster-${m.ids[0]}${first.mirror ? "-both" : ""}`}
              data-leg={m.leg ?? undefined}
              data-ids={m.ids.join(" ")} data-count={m.ids.length}
              aria-label={`${m.ids.length} events from ${dateText(first)}, ${first.who}: open the list`}
              style={{ "--x": `${m.x}px`, top: m.top, width: TARGET, height: TARGET } as CSSProperties}>
        <span aria-hidden="true">{m.ids.length}</span>
      </button>
    );
  }
  const ev = m.events[0];
  const basis = basisStyle(ev);
  const shape = markShape(ev);
  const open = m.span && isOpenEnd(ev);
  return (
    <button type="button" {...common} className={`pt-tl-mark pt-tl-mark--${shape}${m.span ? " pt-tl-mark--span" : ""}`}
            data-testid={`pt-tl-mark-${ev.id}${ev.mirror ? "-both" : ""}`} data-id={ev.id} data-kind={ev.kind} data-shape={shape} data-basis={basis}
            data-leg={m.leg ?? undefined}
            data-precision={ev.prec} data-track={m.span ? m.track : undefined} data-label={m.side === "right" ? undefined : m.side}
            data-open-end={open || undefined}
            data-hover-side={m.side === "hidden" ? m.hoverSide : undefined} aria-label={ev.name}
            style={{ "--x": `${m.x}px`, top: m.top, width: m.span ? m.width : TARGET, height: TARGET - 4 } as CSSProperties}>
      {m.span ? (
        <span className="pt-tl-span-scale" aria-hidden="true">
          {shape === "bracket" ? <span className="pt-tl-bracket" /> : <span className="pt-tl-bar" />}
          {open && <span className="pt-tl-open-end" data-testid={`pt-tl-open-end-${ev.id}`} />}
        </span>
      ) : <Glyph ev={ev} />}
      {(m.label || m.state) && (
        <span className="pt-tl-mark__label">
          {m.state && <span data-source-text="" data-testid={`pt-tl-state-${ev.id}`}>{m.state}</span>}
          {m.state && m.label ? " · " : ""}{m.label}
        </span>
      )}
    </button>
  );
}

// --- the component -------------------------------------------------------------------------------------------------

export function Timetable({
  lanes, window: win, range, width, today, selectedId, onOpen, context = null, compact = false,
  labelWidth = compact ? 112 : 168, interactive = false, reduced = false, tier = "1d", onWindow, onAnchor, onReset, onLeave,
  retainedFrom = null, emission = [], planned = [], stateOf, spans = [], spanH = 48,
}: TimetableProps) {
  timetableProbe.renders++;
  const pxPerMs = width / (win.to - win.from);
  const [l1Text, setL1Text] = useState({ head: 0, foot: 0, width: 0 });
  // A text height only shrinks when the band's width changed too: a taller band can add the page scroll bar, and a
  // band that then shrank back would take it away again, over and over.
  const onL1Text = useCallback((t: { head: number; foot: number; width: number }) =>
    setL1Text((p) => {
      const keep = p.width === t.width;
      const head = keep ? Math.max(p.head, t.head) : t.head;
      const foot = keep ? Math.max(p.foot, t.foot) : t.foot;
      return head === p.head && foot === p.foot && t.width === p.width ? p : { head, foot, width: t.width };
    }), []);
  const l1 = l1Frame(l1Text);
  const ctxL1 = context?.showL1 ? l1.height : 0;
  // L1b labels: as for L1, a height only shrinks with a width change, so the band cannot oscillate with the scroll bar.
  const [l1bText, setL1bText] = useState<{ heights: number[]; width: number }>({ heights: [], width: 0 });
  const onL1bLabels = useCallback((t: { heights: number[]; width: number }) =>
    setL1bText((p) => {
      const heights = p.width === t.width && p.heights.length === t.heights.length
        ? t.heights.map((h, i) => Math.max(h, p.heights[i])) : t.heights;
      return p.width === t.width && heights.every((h, i) => h === p.heights[i]) && heights.length === p.heights.length
        ? p : { heights, width: t.width };
    }), []);
  const l1bH = stripHeight(l1bText.heights, context?.l1b.length ?? 0);
  const ctxHeight = context ? ctxL1 + (context.showL1b ? l1bH : 0) : 0;
  // Each drawn row name's own height, measured after it wraps in the label column; kept per label width (a height only
  // grows at one width, so the rows cannot oscillate).
  const [nameH, setNameH] = useState<{ width: number; h: Record<string, number> }>({ width: labelWidth, h: {} });
  const names = nameH.width === labelWidth ? nameH.h : {};
  const bracketKey = spans.map((s) => s.row_id).join("|");      // a default `[]` is a new array on every render
  const bracketed = useMemo(() => new Set(bracketKey ? bracketKey.split("|") : []), [bracketKey]);
  const geo = useMemo(() => layoutLanes(lanes, pxPerMs, range.from, range.to, compact, ctxHeight, names, bracketed),
                      [lanes, pxPerMs, range.from, range.to, compact, ctxHeight, names, bracketed]);
  const offset = (win.from - range.from) * pxPerMs;
  const scale = useMemo(() => makeScale(win, width), [win, width]);
  const sx = (ms: number) => (ms - win.from) * pxPerMs;
  // Scheduled lines (frozen 3.9, TT-45, D-C-4): the server's `planned` in date order; the first 8 inside the window are
  // drawn, the rest in view counted. The cap is a view rule only.
  const scheduled = useMemo(() => {
    const inView = planned.map((p) => ({ ...p, ms: Date.parse(p.at) })).filter((p) => p.ms >= win.from && p.ms <= win.to);
    return { shown: inView.slice(0, SCHEDULED_MAX), more: Math.max(0, inView.length - SCHEDULED_MAX) };
  }, [planned, win.from, win.to]);
  // Multi-family spans (frozen 5.5): one bracket per span on the first visible row of its coin (or of the market band);
  // the family count is the only number, no colour by value.
  const brackets = useMemo(() => {
    const firstTop = new Map<string, number>();
    for (const lg of geo.lanes) {
      for (const r of lg.rows) {
        const rowId = r.row.key.slice(r.row.key.indexOf(":") + 1);
        const id = rowId.startsWith("market-wide:") ? "market-wide" : rowId;
        if (!firstTop.has(id)) firstTop.set(id, r.top);
      }
    }
    return spans.flatMap((s) => {
      const top = firstTop.get(s.row_id);
      const a = Date.parse(s.start);
      const b = Date.parse(s.end);
      return top === undefined || b < win.from || a > win.to ? [] : [{ s, top, a, b }];
    });
  }, [spans, geo, win.from, win.to]);
  /** Where each bracket prints its words: beside an earlier bracket's words on the same row there is no room, and the
   *  bracket then keeps them as its title only; near the right edge they end at the bracket instead of starting there. */
  const bracketWords = useMemo(() => {
    const used = new Map<number, number>();
    const out = new Map<string, { x: number; end: boolean } | null>();
    const px = width / (win.to - win.from);
    for (const { s, top, a, b } of [...brackets].sort((p, q) => p.top - q.top || p.a - q.a)) {
      const x1 = Math.max(0, (a - win.from) * px - 4);
      const x2 = Math.max((b - win.from) * px + 4, x1 + 8);
      const end = x1 + SPAN_WORDS_W > width;
      const left = end ? x2 - SPAN_WORDS_W : x1;
      const fits = left >= (used.get(top) ?? -Infinity) && (!end || left >= 0);
      if (fits) used.set(top, left + SPAN_WORDS_W + 4);
      out.set(`${s.row_id}-${s.start}`, fits ? { x: end ? x2 : x1, end } : null);
    }
    return out;
  }, [brackets, width, win.from, win.to]);
  const hatchId = `pt-tl-hatch-${useId().replace(/:/g, "")}`;
  const retained = retainedFrom !== null && retainedFrom > range.from ? Math.min(retainedFrom, range.to) : null;

  const root = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const el = root.current;
    if (!el) return;
    const seen: Record<string, number> = {};
    for (const n of el.querySelectorAll<HTMLElement>("[data-row-name]")) seen[n.dataset.rowName!] = Math.ceil(n.scrollHeight) + 8;
    setNameH((p) => {
      const base = p.width === labelWidth ? p.h : {};
      const grown = Object.entries(seen).filter(([k, h]) => h > (base[k] ?? 0));
      return grown.length || p.width !== labelWidth ? { width: labelWidth, h: { ...base, ...Object.fromEntries(grown) } } : p;
    });
  }, [geo, labelWidth]);
  const plot = useRef<HTMLDivElement>(null);
  const world = useRef<SVGGElement>(null);
  const marks = useRef<HTMLDivElement>(null);
  const line = useRef<HTMLDivElement>(null);
  const label = useRef<HTMLSpanElement>(null);
  const els = useRef(new Map<string, HTMLButtonElement>());
  const pendingFocus = useRef<string | null>(null);
  const [activeKey, setActiveKey] = useState<string | null>(null);
  const [forced, setForced] = useState<ReadonlySet<number>>(new Set());
  // The page band to mount rows in, in plot px (frozen 10.4: the viewport ± one viewport); before the first
  // measurement the plot is taken to start at the top of the viewport.
  const [band, setBand] = useState<[number, number]>(() => {
    const vh = typeof window === "undefined" ? 800 : window.innerHeight || 800;
    return [-vh, 2 * vh];
  });
  const bandRef = useRef(band);
  bandRef.current = band;

  // Vertical virtualisation: rows within the page viewport ± one viewport (a scroll listener, one rAF).
  useLayoutEffect(() => {
    let raf = 0;
    const measure = () => {
      raf = 0;
      const el = plot.current;
      if (!el || typeof window === "undefined") return;
      const top = el.getBoundingClientRect().top;
      const vh = window.innerHeight || 800;
      const [a, b] = rowsInView(geo.tops, -top - vh, -top + 2 * vh);
      const [c, d] = rowsInView(geo.tops, bandRef.current[0], bandRef.current[1]);
      if (a !== c || b !== d) setBand([-top - vh, -top + 2 * vh]);     // a render only when the mounted rows change
    };
    measure();
    const on = () => { if (!raf) raf = requestAnimationFrame(measure); };
    window.addEventListener("scroll", on);         // scroll and resize events cannot be cancelled
    window.addEventListener("resize", on);
    // A layout shift above the plot (a block that loads or opens) moves the rows without a scroll or resize event:
    // the page's height changes, so a ResizeObserver on the body re-measures the band too.
    const ro = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(on);
    ro?.observe(document.body);
    return () => {
      window.removeEventListener("scroll", on);
      window.removeEventListener("resize", on);
      ro?.disconnect();
      cancelAnimationFrame(raf);
    };
  }, [geo]);

  // Context layers: display geometry at the committed window (a gesture preview moves the world group instead).
  const l1Geom = useMemo(() => (context?.showL1 && context.l1
    ? contextGeometry(context.l1, win, width, l1.height, { top: l1.top, bottom: l1.bottom }) : null),
                         [context, win, width, l1.height, l1.top, l1.bottom]);
  const strip = useMemo(() => (context?.showL1b ? stripGeometry(context.l1b, win, width, l1bText.heights) : null),
                        [context, win, width, l1bText.heights]);
  const l1bTop = AXIS_H + ctxL1;
  const outline = useRef<SVGRectElement>(null);
  const insideNote = useRef<HTMLSpanElement>(null);
  const bar = BAR_MS[tier];
  const insideBit = STUB_FLAG[`inside_${tier}`];
  const insideBox = (ev: TimetableEvent | null | undefined) => {
    if (!ev || !(ev.flags & insideBit)) return null;
    const open = Math.floor(ev.startMs / bar) * bar;
    return { a: (open - win.from) * pxPerMs, w: bar * pxPerMs };
  };
  const selectedBox = context?.showL1 ? insideBox(selectedId ? geo.byId.get(selectedId) : null) : null;
  const insideRef = useRef(insideBox);
  insideRef.current = insideBox;
  const selectedRef = useRef(selectedBox);
  selectedRef.current = selectedBox;
  const onInside = context?.showL1 ? (ev: TimetableEvent | null) => {
    const r = outline.current;
    const n = insideNote.current;
    if (!r || !n) return;
    const box = (ev ? insideRef.current(ev) : null) ?? selectedRef.current;
    r.style.display = box ? "" : "none";
    n.hidden = !box;
    if (!box) return;
    r.setAttribute("x", String(box.a));
    r.setAttribute("width", String(Math.max(2, box.w)));
    n.style.left = `${Math.max(0, box.a)}px`;
  } : undefined;

  // The committed view: mounted rows and marks, labels, gaps (every commit; placement is not re-run here).
  const vview = useMemo(() => rowsInView(geo.tops, band[0], band[1]), [geo, band]);
  const view = useMemo(() => {
    const plan = mountPlan(geo.rows.length, vview, forced);
    const mountedRows = plan.mounted.map((i) => geo.rows[i]);
    const m = chooseOverscan(mountedRows.map((r): RowExtent => ({ xs: r.ys, spans: r.spans, shift: offset })), width);
    const lo = offset - m;
    const hi = offset + width + m;
    const rows = new Map<number, { marks: MountedMark[]; gaps: PlacedGap[]; inView: TargetGeom[] }>();
    for (const r of mountedRows) {
      const legOf = (ev: TimetableEvent) => (ev.flags & STUB_FLAG.both_legs && r.row.pinned ? "both" : r.row.pinned);
      const [i0, i1] = sliceIn(r.ys, lo, hi);
      const out: MountedMark[] = [];
      for (let i = i0; i < i1; i++) {
        const t = r.targets[i];
        out.push({ key: t.key, ids: t.ids, events: t.events, x: t.y - offset, trueX: t.x - offset, displaced: t.displaced,
                   top: r.top + PAD, width: TARGET, span: false, track: 0,
                   label: t.ids.length > 1 ? "" : markLabel(t.events[0]), state: null, side: "hidden", hoverSide: "right",
                   leg: legOf(t.events[0]) });
      }
      for (const s of r.spans) {
        if (s.x1 < lo || s.x0 > hi) continue;
        const a = Math.max(s.x0, lo) - offset;
        const b = Math.min(s.x1, hi) - offset;
        out.push({ key: s.key, ids: [s.ev.id], events: [s.ev], x: a, trueX: a, displaced: false,
                   top: r.top + PAD + (s.track + r.pointTracks) * TRACK_H,
                   width: Math.max(TARGET - 4, b - a), span: true, track: s.track, label: markLabel(s.ev),
                   state: s.ev.kind === "governance-vote" ? stateOf?.(s.ev.id) ?? null : null, side: "hidden",
                   hoverSide: "right", leg: legOf(s.ev) });
      }
      const boxes = new Map(out.map((k) => [k.key, k.span
        ? { x0: k.x, x1: k.x + k.width, y0: k.top, y1: k.top + TARGET - 4 }
        : { x0: k.x - TARGET / 2, x1: k.x + TARGET / 2, y0: k.top, y1: k.top + TARGET - 4 }]));
      const all = [...boxes.values()];
      const asks = out.filter((k) => k.label).map((k) => ({ key: k.key, anchor: boxes.get(k.key)!, w: textWidth(k.label) }));
      const placed = placeMarkLabels(asks, all, width);
      for (const k of out) {
        if (!k.label) continue;
        k.side = placed.side[k.key];
        k.hoverSide = boxes.get(k.key)!.x1 + 4 + textWidth(k.label) <= width ? "right" : "left";
      }
      const gaps = placeGaps(mergeGapSegments(r.row.coverage.flatMap((c) => gapSegments(c, range))), sx, width,
                             r.top + r.height / 2, [...all, ...placed.boxes]);
      rows.set(r.index, { marks: out, gaps, inView: r.targets.slice(i0, i1) });
    }
    return { plan, rows, m };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- sx follows win and pxPerMs
  }, [geo, vview, forced, offset, width, range, win.from, pxPerMs, stateOf]);

  const order = useMemo(() => (onWindow ? geo.order : geo.order.filter((o) => {
    const x = o.x - offset;
    return x >= -TARGET && x <= width + TARGET;
  })), [geo, onWindow, offset, width]);
  const orderIndex = useMemo(() => new Map(order.map((o, i) => [o.key, i])), [order]);
  const laneIndex = useMemo(() => new Map(lanes.map((l, k) => [l.id, k])), [lanes]);
  const mountedKeys = new Set<string>();
  for (const r of view.rows.values()) for (const k of r.marks) mountedKeys.add(k.key);
  const current = activeKey && orderIndex.has(activeKey) && mountedKeys.has(activeKey)
    ? activeKey : order.find((o) => mountedKeys.has(o.key))?.key ?? null;

  const register = (key: string, el: HTMLButtonElement | null) => {
    if (el) els.current.set(key, el);
    else els.current.delete(key);
  };
  const onKey = (e: KeyboardEvent<HTMLButtonElement>, key: string) => {
    const i = orderIndex.get(key) ?? 0;
    const at = range.from + (order[i]?.x ?? 0) / pxPerMs;     // the focused mark's time
    const act = (f: () => void) => {
      e.preventDefault();
      f();
    };
    const k = e.key;
    if (k === "Escape" && onLeave) return act(onLeave);
    if (onWindow && e.shiftKey && (k === "ArrowLeft" || k === "ArrowRight")) {
      const q = (win.to - win.from) / 4 * (k === "ArrowLeft" ? -1 : 1);
      return act(() => onWindow(centerOn(win, (win.from + win.to) / 2 + q, range)));
    }
    if (e.shiftKey && (k === "A" || k === "a")) return onAnchor ? act(() => onAnchor(at)) : undefined;
    if (onWindow && !e.ctrlKey && !e.metaKey && !e.altKey) {
      if (k === "+" || k === "=") return act(() => onWindow(centerOn(zoomWindow(win, "in", range), at, range)));
      if (k === "-") return act(() => onWindow(centerOn(zoomWindow(win, "out", range), at, range)));
      if (k === "0" && onReset) return act(onReset);
      if (k === "t") return act(() => onWindow(centerOn(win, today, range)));
    }
    const next = keyTarget(order, (row) => laneIndex.get(geo.rows[row]?.row.lane ?? "") ?? 0, i, e);
    if (next === null) return;
    e.preventDefault();
    const target = order[next];
    setActiveKey(target.key);
    const el = els.current.get(target.key);
    if (el) {
      el.focus();
      return;
    }
    pendingFocus.current = target.key;
    if (!view.plan.mounted.includes(target.row)) setForced(new Set([target.row]));
    const x = target.x - offset;
    if ((x < 0 || x > width) && onWindow) onWindow(centerOn(win, range.from + target.x / pxPerMs, range));
  };
  useLayoutEffect(() => {
    const key = pendingFocus.current;
    const el = key ? els.current.get(key) : undefined;
    if (!el) return;
    pendingFocus.current = null;
    el.focus();
    el.scrollIntoView?.({ block: "nearest", inline: "nearest" });
  });

  // DOM budget (frozen 10.4): a development build throws when a commit mounts more than 2,000 marks.
  useEffect(() => {
    if (process.env.NODE_ENV === "production") return;
    const n = marks.current?.querySelectorAll("[data-mark]").length ?? 0;
    if (n > MARK_BUDGET) throw new Error(`${n} mark nodes mounted; the budget is ${MARK_BUDGET}`);
  });

  useGesturePipeline({ plot, world, marks, root, window: win, range, width, reduced, enabled: interactive && Boolean(onWindow),
                       onCommit: (w) => onWindow?.(w) });

  // Crosshair and readout strip: written in the crosshair's rAF, never through React (TT-12).
  const readout = useReadout();
  const eventLanes = geo.lanes;
  const ctxSlots = context ? [...(context.showL1 ? [{ key: "l1", label: "L1" }] : []),
    ...(context.showL1b ? [{ key: "l1b", label: "L1b" }] : [])] : [];
  const slots = useMemo(() => [{ key: "summary", label: null }, ...ctxSlots,
    ...eventLanes.map((l) => ({ key: l.lane.id, label: LANE_LABEL[l.lane.id] }))],
  // eslint-disable-next-line react-hooks/exhaustive-deps -- the lane ids and layer keys carry the slots
  [eventLanes.map((l) => l.lane.id).join(","), ctxSlots.map((s) => s.key).join(",")]);
  const fmtTime = (t: number) => (tier === "1d" ? isoDate(t) : `${new Date(t).toISOString().slice(0, 13).replace("T", " ")}:00 UTC`);
  const idle = () => {
    const ev = selectedId ? geo.byId.get(selectedId) : undefined;
    return { summary: ev ? ev.name : `${isoDate(win.from)} to ${isoDate(win.to)}`,
             ...Object.fromEntries([...ctxSlots.map((s) => [s.key, ""]), ...eventLanes.map((l) => [l.lane.id, ""])]) };
  };
  const frameState = useRef({ view, geo, offset, idle, pxPerMs, winFrom: win.from, eventLanes, pointer: false, context, strip });
  frameState.current = { view, geo, offset, idle, pxPerMs, winFrom: win.from, eventLanes, pointer: frameState.current.pointer,
                         context, strip };
  useCrosshair({
    plot, line, width, enabled: interactive,
    onFrame: (x) => {
      const f = frameState.current;
      if (x === null) {
        f.pointer = false;
        if (label.current) label.current.textContent = "";
        f.context?.onCursor?.(null);
        readout.write(f.idle(), false);
        return;
      }
      f.pointer = true;
      const at = f.winFrom + x / f.pxPerMs;
      const time = fmtTime(at);
      if (label.current) label.current.textContent = time;
      const values: Record<string, string> = { summary: time };
      // L1 and L1b: the last bar closed at or before the cursor (frozen 4.1), its value or its gap phrase.
      const c = f.context;
      if (c?.showL1) {
        values.l1 = c.l1 ? channelText(c.l1, at, fmtTime) : "nothing loaded here";
        const k = c.l1?.lines[0] ? lastAt(c.l1.lines[0].t, at) : -1;
        c.onCursor?.(k >= 0 ? c.l1!.lines[0].t[k] : null);
      }
      if (c?.showL1b) values.l1b = f.strip?.rows.map((r) => channelText(r.channel, at, fmtTime)).join(" · ") || "nothing loaded here";
      const lx = x + f.offset;
      for (const l of f.eventLanes) {
        let best: { d: number; text: string } | null = null;
        for (const r of l.rows) {
          if (!f.view.rows.has(r.index)) continue;
          const i = nearest(r.ys, lx, timetableProbe.cmp);
          if (i >= 0) {
            const t = r.targets[i];
            const d = Math.abs(t.y - lx);
            if (!best || d < best.d) {
              best = { d, text: t.events.length > 1
                ? `${t.events.length} events from ${dateText(t.events[0])}, ${t.events[0].who}` : shortName(t.events[0]) };
            }
          }
          for (const s of r.spans) {
            const d = lx < s.x0 ? s.x0 - lx : lx > s.x1 ? lx - s.x1 : 0;
            if (!best || d < best.d) best = { d, text: shortName(s.ev) };
          }
        }
        values[l.lane.id] = best && best.d <= NEAR_PX ? best.text : `no event within ${NEAR_PX} px`;
      }
      readout.write(values, true);
    },
  });
  useLayoutEffect(() => {
    if (interactive && !frameState.current.pointer) readout.write(frameState.current.idle(), false);
  });

  const ticks = scale.ticks(Math.max(2, Math.floor(width / 120)));
  const fmt = scale.tickFormat(Math.max(2, Math.floor(width / 120)));
  const totalRows = geo.rows.length;

  return (
    <>
      <div ref={root} className={`pt-tl-lanes${compact ? " pt-tl-lanes--compact" : ""}${labelWidth < (compact ? 112 : 168) ? " pt-tl-lanes--narrow" : ""}`} data-testid="pt-tl-lanes"
           style={{ gridTemplateColumns: `${labelWidth}px ${width}px` }}>
        <div className="pt-tl-labels" style={{ height: geo.height }}>
          {context?.showL1 && <div className="pt-tl-lane-head pt-tl-ctx-head-label" style={{ top: AXIS_H, height: l1.height }}>L1 context</div>}
          {context?.showL1b && <div className="pt-tl-lane-head pt-tl-ctx-head-label" style={{ top: l1bTop, height: l1bH }}>L1b co-movement</div>}
          {geo.lanes.map((lg) => (
            <div key={lg.lane.id}>
              <div className="pt-tl-lane-head" style={{ top: lg.top, height: HEAD_H }}>{LANE_LABEL[lg.lane.id]}</div>
              {lg.rows.filter((r) => view.rows.has(r.index)).map((r) => (
                <div key={r.row.key} className="pt-tl-row-label" style={{ top: r.top, height: r.height }}>
                  {r.row.pinned && <span className={`pt-leg__swatch pt-leg__swatch--${r.row.pinned}`} aria-hidden="true" />}
                  <span className="pt-tl-row-label__name" title={r.row.label} data-row-name={r.row.key}>{r.row.label}</span>
                  {r.row.pinned && <span className="pt-tl-row-label__leg">{r.row.pinned}</span>}
                  <span className="visually-hidden">, row {r.index + 1} of {totalRows}</span>
                </div>
              ))}
            </div>
          ))}
          {view.plan.spacers.map((s) => (
            <div key={`spacer-${s.from}`} className="pt-tl-spacer" data-rows={s.to - s.from} aria-hidden="true"
                 style={{ top: geo.tops[s.from], height: geo.tops[s.to] - geo.tops[s.from] }} />
          ))}
        </div>
        <div ref={plot} className="pt-tl-plot" data-testid="pt-tl-plot" style={{ height: geo.height, width }}>
          <svg className="pt-tl-svg" width={width} height={geo.height} aria-hidden="true">
            <defs>
              <pattern id={hatchId} patternUnits="userSpaceOnUse" width={6} height={6} patternTransform="rotate(45)">
                <line className="pt-tl-hatch" x1={0} y1={0} x2={0} y2={6} />
              </pattern>
            </defs>
            {geo.lanes.map((lg, i) => (
              <g key={lg.lane.id}>
                <rect className={`pt-tl-band pt-tl-band--${i % 2 ? "odd" : "even"}`} x={0} y={lg.top} width={width} height={lg.height} />
                <line className="pt-tl-lane-rule" x1={0} x2={width} y1={lg.top} y2={lg.top} />
                {lg.rows.filter((r) => view.rows.has(r.index)).map((r) => (
                  <line key={r.row.key} className="pt-tl-row-rule" x1={0} x2={width} y1={r.top} y2={r.top} />
                ))}
              </g>
            ))}
            <g ref={world} className="pt-tl-world">
              {ticks.map((t) => (
                <g key={t.getTime()}>
                  <line className="pt-tl-grid" x1={sx(t.getTime())} x2={sx(t.getTime())} y1={AXIS_H - 4} y2={geo.height} />
                  {sx(t.getTime()) + 3 + fmt(t).length * TICK_CHAR_W <= width && (
                    <text className="pt-tl-tick" x={sx(t.getTime()) + 3} y={AXIS_H - 10}>{fmt(t)}</text>
                  )}
                </g>
              ))}
              {l1Geom && <ContextPaths geom={l1Geom} top={AXIS_H} height={l1.height} width={width} testId="pt-tl-l1-paths" />}
              {strip && <StripPaths strip={strip} top={l1bTop} width={width} />}
              {context?.showL1 && (
                <rect ref={outline} className="pt-tl-inside" data-testid="pt-tl-inside" x={selectedBox?.a ?? 0} y={AXIS_H + 1}
                      width={Math.max(2, selectedBox?.w ?? 0)} height={l1.height - 2} style={{ display: selectedBox ? undefined : "none" }} />
              )}
              {retained && geo.lanes.filter((lg) => RETENTION_LANES.includes(lg.lane.id)).map((lg) => (
                <rect key={`retention-${lg.lane.id}`} className="pt-tl-retention" data-testid={`pt-tl-retention-${lg.lane.id}`}
                      x={sx(range.from)} y={lg.top + HEAD_H} width={sx(retained) - sx(range.from)} height={lg.height - HEAD_H}
                      fill={`url(#${hatchId})`} />
              ))}
              {geo.lanes.map((lg) => (
                <g key={lg.lane.id}>
                  {lg.rows.filter((r) => view.rows.has(r.index)).map((r) => (
                    <g key={r.row.key}>
                      {view.rows.get(r.index)!.gaps.map((g) => <GapBand key={`${g.from}-${g.label}`} g={g} top={r.top} height={r.height} />)}
                      {view.rows.get(r.index)!.marks.filter((k) => k.displaced).map((k) => (
                        <line key={k.key} className="pt-tl-leader" data-leader-for={k.key} x1={k.x} x2={k.trueX}
                              y1={r.top + PAD + TARGET - 4} y2={r.top + PAD + TARGET} />
                      ))}
                    </g>
                  ))}
                </g>
              ))}
              {today >= win.from && today <= win.to && (
                <line className="pt-tl-today" x1={sx(today)} x2={sx(today)} y1={AXIS_H - 6} y2={geo.height} />
              )}
              {scheduled.shown.map((p) => (
                <line key={p.id} className={`pt-tl-scheduled pt-tl-scheduled--${p.side}`} data-testid={`pt-tl-scheduled-${p.id}`}
                      x1={sx(p.ms)} x2={sx(p.ms)} y1={AXIS_H} y2={geo.height} />
              ))}
              {brackets.map(({ s, top, a, b }) => {
                const x1 = sx(a) - 4;
                const x2 = Math.max(sx(b) + 4, x1 + 8);
                const words = `${s.families.length} families within ${spanH} h`;
                const at = bracketWords.get(`${s.row_id}-${s.start}`);
                return (
                  <g key={`${s.row_id}-${s.start}`} className="pt-tl-span" data-testid={`pt-tl-span-${s.row_id}`}>
                    <path d={`M${x1},${top + 8}V${top + 3}H${x2}V${top + 8}`} />
                    <title>{words}</title>
                    {at && <text x={at.x} y={top - 1} textAnchor={at.end ? "end" : "start"} className="pt-tl-span__label">{words}</text>}
                  </g>
                );
              })}
            </g>
          </svg>
          {today >= win.from && today <= win.to && <span className="pt-tl-today-label" style={{ left: sx(today) + 4 }}>today</span>}
          {scheduled.shown.map((p, i) => (
            <span key={p.id} className="pt-tl-scheduled-label" data-testid={`pt-tl-scheduled-label-${p.id}`}
                  style={{ left: sx(p.ms) + 4, top: geo.height - FOOT_H - (i + 1) * 14,
                           // Kept inside the plot: a label that would pass the right edge shifts left by the overflow
                           // (its own width is the 100 %), never past the left edge.
                           transform: `translateX(max(${-(sx(p.ms) + 4)}px, min(0px, calc(${width - sx(p.ms) - 4}px - 100%))))` }}>
              {scheduledText(p)}
            </span>
          ))}
          {scheduled.more > 0 && (
            <span className="pt-tl-scheduled-more" data-testid="pt-tl-scheduled-more">+{scheduled.more} scheduled</span>
          )}
          {interactive && (
            <div ref={line} className="pt-tl-crosshair" data-testid="pt-tl-crosshair" style={{ display: "none", height: geo.height }}>
              <span ref={label} className="pt-tl-crosshair-label" data-testid="pt-tl-crosshair-label" />
            </div>
          )}
          {context?.showL1 && (
            <>
              <TimelineContextLayer channel={context.l1} geom={l1Geom} health={context.health} asOf={context.asOf} top={AXIS_H}
                                    newestClose={context.newestClose} title={context.title} height={l1.height}
                                    onText={onL1Text} />
              <span ref={insideNote} className="pt-tl-inside-note" data-testid="pt-tl-inside-note" hidden={!selectedBox}
                    style={{ top: AXIS_H + l1.height - 18, left: Math.max(0, selectedBox?.a ?? 0) }}>{INSIDE_PHRASE}</span>
            </>
          )}
          {context?.showL1b && strip && (
            <TimelineCoMovementStrip strip={strip} health={context.stripHealth} asOf={context.asOf} top={l1bTop}
                                     onLabels={onL1bLabels} />
          )}
          {geo.lanes.map((lg) => (
            <div key={lg.lane.id} className="pt-tl-lane" data-testid={`pt-tl-lane-${lg.lane.id}`} data-lane={lg.lane.id}
                 style={{ top: lg.top, height: lg.height }}>
              {retained && RETENTION_LANES.includes(lg.lane.id) && sx(retained) > 0 && sx(range.from) < width && (
                <span className="pt-tl-retention-label" data-testid={`pt-tl-retention-label-${lg.lane.id}`}
                      style={{ left: Math.max(0, sx(range.from)) + 4 }}>
                  {RETENTION_PHRASE} (before {isoDate(retained)})
                </span>
              )}
              {lg.rows.filter((r) => view.rows.has(r.index)).map((r) => (
                <div key={r.row.key} className="pt-tl-row" data-testid={`pt-tl-row-${r.row.key}`} data-label={r.row.label}
                     data-pinned={r.row.pinned ?? undefined} style={{ top: r.top - lg.top, height: r.height }}>
                  {lg.lane.id === "supply" && emission.filter((s) => r.row.key === `supply:${s.coin_id}`).map((s) => {
                    const a = Math.max(0, sx(toMs(s.start)));
                    const b = Math.min(width, sx(s.end ? toMs(s.end) : range.to));
                    return b > a && (
                      <div key={s.event_id} className="pt-tl-emission" data-testid={`pt-tl-emission-${s.event_id}`}
                           data-open-end={s.open_end || undefined} style={{ left: a, width: b - a }}>
                        <span className="pt-tl-emission__label">{s.tokens_per_year} tokens a year (stated)</span>
                        {s.open_end && <span className="pt-tl-open-end" data-testid={`pt-tl-emission-open-${s.event_id}`} />}
                      </div>
                    );
                  })}
                  {view.rows.get(r.index)!.gaps.map((g) => <GapLabel key={`${g.from}-${g.label}`} g={g} />)}
                  {r.note && <span className="pt-tl-row-note" data-testid="pt-tl-row-note">{r.note}</span>}
                </div>
              ))}
            </div>
          ))}
          <div ref={marks} className="pt-tl-marks" style={{ "--k": 1, "--tx": "0px" } as CSSProperties}>
            <span className="visually-hidden">Dated events: arrow keys move between them, Enter opens the details.</span>
            {geo.rows.filter((r) => view.rows.has(r.index)).flatMap((r) => view.rows.get(r.index)!.marks.map((k) => (
              <Mark key={k.key} m={k} selectedId={selectedId} active={k.key === current} onOpen={onOpen} onKey={onKey}
                    register={register} onInside={onInside} />
            )))}
          </div>
        </div>
      </div>
      {interactive && <ReadoutStrip readout={readout} slots={slots} testId="pt-tl-readout-strip" />}
      {interactive && context?.showL1 && context.onAnchorCursor && (
        <button type="button" className="pt-tl-anchor-cursor" data-testid="pt-tl-anchor-cursor" onClick={context.onAnchorCursor}>
          Anchor L1 here (t0 = 100): the last bar close read under the pointer
        </button>
      )}
    </>
  );
}

/** A channel at the last bar closed at or before `t`: the bar close, each line's value or gap phrase, and for the
 *  spread its β and bar count (frozen 3.10, 5.1). */
function channelText(ch: MergedChannel, t: number, fmtTime: (t: number) => string): string {
  const first = ch.lines[0];
  const k = first ? lastAt(first.t, t) : -1;
  if (k < 0) return "nothing loaded here";
  const parts = ch.lines.map((l) => {
    const v = valueAt(l, t, ch.unit);
    return `${ch.lines.length > 1 ? `${l.label} ` : ""}${v ? v.text : "no value"}`;
  });
  const beta = ch.extra.beta?.[k];
  const used = ch.extra.bars_used?.[k];
  const expected = ch.scalars.bars_expected;
  const tail = [typeof beta === "number" ? `β ${beta.toFixed(3)}` : null,
    typeof used === "number" && typeof expected === "number" ? `${used}/${expected} bars` : null].filter(Boolean);
  const note = first.note ? ` (${first.note})` : "";
  return `close ${fmtTime(first.t[k])}: ${parts.join(", ")}${tail.length ? ` · ${tail.join(" · ")}` : ""}${note}`;
}

function GapBand({ g, top, height }: { g: PlacedGap; top: number; height: number }) {
  return (
    <g className={`pt-tl-gapband pt-tl-gapband--${g.tone}`}>
      <title>{g.label}</title>
      <rect x={g.a} y={top + 3} width={g.b - g.a} height={height - 6} />
      <line x1={g.a} x2={g.b} y1={top + height / 2} y2={top + height / 2} />
    </g>
  );
}

function GapLabel({ g }: { g: PlacedGap }) {
  // A phrase without a free stretch (or already drawn on this row) stays in the DOM for assistive tech.
  return (
    <span className={g.labelLeft === null ? "pt-tl-gap visually-hidden" : "pt-tl-gap"} data-testid="pt-tl-gap" data-tone={g.tone}
          data-drawn={g.labelLeft !== null} style={g.labelLeft === null ? undefined : { left: g.labelLeft }}>{g.label}</span>
  );
}
