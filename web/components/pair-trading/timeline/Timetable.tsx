"use client";

// The Timetable lanes (Timetable v2 Slice 1b): conditions context, headlines, governance and supply on one axis, one
// sub-row per coin. The SVG draws the ground, axis, bands, gaps and leader ticks; every target is an HTML <button>
// placed by its committed `--x` (frozen 10.5), so a gesture preview moves it with `--k`/`--tx` and no render.
// Placement (PAVA, frozen 9.4) runs over the query range at each zoom and on new data, never on a pan; culling picks
// the mounted slice at each commit (10.4). One neutral ink: kind by shape, date basis by outline. No verdict.
import {
  useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties, type KeyboardEvent, type MouseEvent,
} from "react";
import { ReadoutStrip, useReadout } from "@/components/pair-trading/shared/ReadoutStrip";
import { nearest, useCrosshair } from "@/components/pair-trading/shared/useCrosshair";
import { MARK_BUDGET, chooseOverscan, mountPlan, rowsInView, sliceIn, type RowExtent } from "@/components/pair-trading/timeline/culling";
import {
  centerOn, coverageLabel, gapSegments, isoDate, makeScale, mergeGapSegments, placeGapLabel, placeMarkLabels, textWidth,
  type Box, type GapSegment, type LabelSide, type Win,
} from "@/components/pair-trading/timeline/layout";
import { layoutRow, packIntervals } from "@/components/pair-trading/timeline/placement";
import {
  KIND_PHRASE, LANE_LABEL, basisStyle, dateText, isSpan, markLabel, shortName, type TimetableEvent, type TimetableLane,
  type TimetableRow,
} from "@/components/pair-trading/timeline/types";
import { useGesturePipeline } from "@/components/pair-trading/timeline/useGesturePipeline";
import type { ConditionsResponse } from "@/lib/types/pair-trading/conditions";
import type { CoverageNote, LaneHealth, TimelineTier } from "@/lib/types/pair-trading/timeline";

const AXIS_H = 28;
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
const SHAPE = { unlock: "diamond", listing: "circle", delisting: "square", "market-wide": "tick", "governance-vote": "bar" } as const;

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
  conditions?: ConditionsResponse | null;
  conditionsNote?: string | null;   // the conditions lane's phrase while it has no figures and no lane state
  compact?: boolean;
  labelWidth?: number;
  interactive?: boolean;      // gestures, crosshair and readout strip
  reduced?: boolean;
  tier?: TimelineTier;
  /** A gesture or keyboard move commits a window. */
  onWindow?: (w: Win) => void;
}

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

interface OrderEntry {
  key: string;
  row: number;
  x: number;
}

function layoutLanes(lanes: readonly TimetableLane[], pxPerMs: number, origin: number, compact: boolean) {
  timetableProbe.layouts++;
  const lx = (ms: number) => (ms - origin) * pxPerMs;
  let y = AXIS_H;
  const out: LaneGeom[] = [];
  const rows: RowGeom[] = [];
  const order: OrderEntry[] = [];
  const byId = new Map<string, TimetableEvent>();
  for (const lane of lanes) {
    const top = y;
    y += HEAD_H;
    const mine: RowGeom[] = [];
    if (lane.id === "conditions") {
      y += compact ? ROW_MIN_COMPACT : ROW_MIN;
    } else {
      for (const row of lane.rows) {
        const points = row.events.filter((e) => !isSpan(e));
        const spanEvents = row.events.filter(isSpan);
        const xs = Float64Array.from(points, (e) => lx(e.startMs)).sort();
        const sorted = [...points].sort((a, b) => a.startMs - b.startMs || (a.id < b.id ? -1 : 1));
        const placed = layoutRow(xs);
        const targets = placed.targets.map((t) => {
          const evs = sorted.slice(t.first, t.last + 1);
          return { key: evs.length > 1 ? `cluster:${evs[0].id}` : evs[0].id, ids: evs.map((e) => e.id), events: evs, x: t.x, y: t.y,
                   displaced: t.displaced };
        });
        const spansRaw = spanEvents.map((e) => ({ id: e.id, ev: e, x0: lx(e.startMs), x1: Math.max(lx(e.endMs!), lx(e.startMs) + TARGET) }));
        const { track, tracks } = packIntervals(spansRaw.map((s) => ({ id: s.id, x0: s.x0, x1: s.x1 })));
        const pointTracks = points.length ? 1 : 0;
        const height = Math.max(compact ? ROW_MIN_COMPACT : ROW_MIN, PAD * 2 + (pointTracks + tracks) * TRACK_H);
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
        for (const e of row.events) byId.set(e.id, e);
        rows.push(g);
        mine.push(g);
        y += height;
      }
    }
    out.push({ lane, top, height: y - top, rows: mine });
  }
  const tops = new Float64Array(rows.length + 1);
  rows.forEach((r, i) => { tops[i] = r.top; });
  tops[rows.length] = y;
  return { lanes: out, rows, order, byId, tops, height: y + FOOT_H };
}

// --- conditions readout (Phase 08 numbers at their own time) ------------------------------------------------------

function pct(v: number | null | undefined, digits = 2): string | null {
  return typeof v === "number" ? `${v >= 0 ? "+" : ""}${v.toFixed(digits)}%` : null;
}

function conditionsReadout(c: ConditionsResponse): { at: number; lines: string[] } {
  const btc = c.btc_vs_average?.find((b) => b.interval === "1d") ?? c.btc_vs_average?.[0];
  const lines: string[] = [];
  if (btc) {
    const d = pct(btc.distance_pct.value);
    lines.push(`BTC vs ${btc.length}-bar average (${btc.interval}): ${d ?? btc.distance_pct.state.replace(/-/g, " ")}`);
  }
  const share = c.share_above_average?.share;
  if (share) lines.push(`share above own average: ${share.value !== null ? `${share.value.toFixed(1)}%` : share.state.replace(/-/g, " ")}`);
  const at = Date.parse(btc?.bar_time ?? btc?.window.end ?? c.generated_at);
  return { at, lines };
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
  side: LabelSide;
  hoverSide: "right" | "left";
}

function Glyph({ ev }: { ev: TimetableEvent }) {
  if (ev.kind === "unlock") {
    const s = 8 + (ev.scale ?? 0) * 12;
    return (
      <svg className="pt-tl-glyph" width={s + 4} height={s + 4} viewBox={`0 0 ${s + 4} ${s + 4}`} aria-hidden="true">
        <path d={`M${(s + 4) / 2} 2 L${s + 2} ${(s + 4) / 2} L${(s + 4) / 2} ${s + 2} L2 ${(s + 4) / 2} Z`} />
      </svg>
    );
  }
  if (ev.kind === "listing") {
    return <svg className="pt-tl-glyph" width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><circle cx="7" cy="7" r="5.5" /></svg>;
  }
  if (ev.kind === "delisting") {
    return <svg className="pt-tl-glyph" width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><rect x="2" y="2" width="10" height="10" /></svg>;
  }
  return (
    <svg className="pt-tl-glyph" width="12" height="24" viewBox="0 0 12 24" aria-hidden="true">
      <path d="M6 1 V23" className="pt-tl-glyph__stem" />
      <path d="M1 1 H11 L6 7 Z" />
    </svg>
  );
}

function Mark({ m, selectedId, active, onOpen, onKey, register }: {
  m: MountedMark; selectedId: string | null; active: boolean; onOpen: TimetableProps["onOpen"];
  onKey: (e: KeyboardEvent<HTMLButtonElement>, key: string) => void; register: (key: string, el: HTMLButtonElement | null) => void;
}) {
  const pressed = selectedId !== null && m.ids.includes(selectedId);
  const common = {
    ref: (el: HTMLButtonElement | null) => register(m.key, el),
    tabIndex: active ? 0 : -1,
    "aria-pressed": pressed,
    "data-mark": "",
    "data-displaced": m.span ? undefined : m.displaced,
    onKeyDown: (e: KeyboardEvent<HTMLButtonElement>) => onKey(e, m.key),
    onClick: (e: MouseEvent<HTMLButtonElement>) => onOpen({ ids: m.ids, focusId: m.ids[0] }, e.currentTarget),
  };
  if (m.ids.length > 1) {
    const first = m.events[0];
    return (
      <button type="button" {...common} className="pt-tl-cluster" data-testid={`pt-tl-cluster-${m.ids[0]}`}
              data-ids={m.ids.join(" ")} data-count={m.ids.length}
              aria-label={`${m.ids.length} events from ${dateText(first)}, ${first.who}: open the list`}
              style={{ "--x": `${m.x}px`, top: m.top, width: TARGET, height: TARGET } as CSSProperties}>
        <span aria-hidden="true">{m.ids.length}</span>
      </button>
    );
  }
  const ev = m.events[0];
  const basis = basisStyle(ev);
  const shape = ev.prec === "month" || ev.prec === "quarter" ? "bracket" : SHAPE[ev.kind];
  return (
    <button type="button" {...common} className={`pt-tl-mark pt-tl-mark--${shape}${m.span ? " pt-tl-mark--span" : ""}`}
            data-testid={`pt-tl-mark-${ev.id}`} data-id={ev.id} data-kind={ev.kind} data-shape={shape} data-basis={basis}
            data-precision={ev.prec} data-track={m.span ? m.track : undefined} data-label={m.side === "right" ? undefined : m.side}
            data-hover-side={m.side === "hidden" ? m.hoverSide : undefined} aria-label={ev.name}
            style={{ "--x": `${m.x}px`, top: m.top, width: m.span ? m.width : TARGET, height: TARGET - 4 } as CSSProperties}>
      {m.span ? (
        <span className="pt-tl-span-scale" aria-hidden="true">
          {shape === "bracket" ? <span className="pt-tl-bracket" /> : <span className="pt-tl-bar" />}
        </span>
      ) : <Glyph ev={ev} />}
      {m.label && <span className="pt-tl-mark__label">{m.label}</span>}
    </button>
  );
}

// --- the component -------------------------------------------------------------------------------------------------

export function Timetable({
  lanes, window: win, range, width, today, selectedId, onOpen, conditions = null, conditionsNote = null, compact = false,
  labelWidth = compact ? 112 : 168, interactive = false, reduced = false, tier = "1d", onWindow,
}: TimetableProps) {
  timetableProbe.renders++;
  const pxPerMs = width / (win.to - win.from);
  const geo = useMemo(() => layoutLanes(lanes, pxPerMs, range.from, compact), [lanes, pxPerMs, range.from, compact]);
  const offset = (win.from - range.from) * pxPerMs;
  const scale = useMemo(() => makeScale(win, width), [win, width]);
  const sx = (ms: number) => (ms - win.from) * pxPerMs;

  const root = useRef<HTMLDivElement>(null);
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
    return () => {
      window.removeEventListener("scroll", on);
      window.removeEventListener("resize", on);
      cancelAnimationFrame(raf);
    };
  }, [geo]);

  const ctx = useMemo(() => (conditions ? conditionsReadout(conditions) : null), [conditions]);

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
      const [i0, i1] = sliceIn(r.ys, lo, hi);
      const out: MountedMark[] = [];
      for (let i = i0; i < i1; i++) {
        const t = r.targets[i];
        out.push({ key: t.key, ids: t.ids, events: t.events, x: t.y - offset, trueX: t.x - offset, displaced: t.displaced,
                   top: r.top + PAD, width: TARGET, span: false, track: 0,
                   label: t.ids.length > 1 ? "" : markLabel(t.events[0]), side: "hidden", hoverSide: "right" });
      }
      for (const s of r.spans) {
        if (s.x1 < lo || s.x0 > hi) continue;
        const a = Math.max(s.x0, lo) - offset;
        const b = Math.min(s.x1, hi) - offset;
        out.push({ key: s.key, ids: [s.ev.id], events: [s.ev], x: a, trueX: a, displaced: false,
                   top: r.top + PAD + (s.track + r.pointTracks) * TRACK_H,
                   width: Math.max(TARGET - 4, b - a), span: true, track: s.track, label: markLabel(s.ev), side: "hidden",
                   hoverSide: "right" });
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
  }, [geo, vview, forced, offset, width, range, win.from, pxPerMs]);

  const order = useMemo(() => (onWindow ? geo.order : geo.order.filter((o) => {
    const x = o.x - offset;
    return x >= -TARGET && x <= width + TARGET;
  })), [geo, onWindow, offset, width]);
  const orderIndex = useMemo(() => new Map(order.map((o, i) => [o.key, i])), [order]);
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
    const next = { ArrowRight: i + 1, ArrowDown: i + 1, ArrowLeft: i - 1, ArrowUp: i - 1, Home: 0, End: order.length - 1 }[e.key];
    if (next === undefined) return;
    e.preventDefault();
    const target = order[Math.max(0, Math.min(order.length - 1, next))];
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
  const eventLanes = geo.lanes.filter((l) => l.lane.id !== "conditions");
  const slots = useMemo(() => [{ key: "summary", label: null },
    ...eventLanes.map((l) => ({ key: l.lane.id, label: LANE_LABEL[l.lane.id] }))],
  // eslint-disable-next-line react-hooks/exhaustive-deps -- the lane ids carry the slots
  [eventLanes.map((l) => l.lane.id).join(",")]);
  const fmtTime = (t: number) => (tier === "1d" ? isoDate(t) : `${new Date(t).toISOString().slice(0, 13).replace("T", " ")}:00 UTC`);
  const idle = () => {
    const ev = selectedId ? geo.byId.get(selectedId) : undefined;
    return { summary: ev ? ev.name : `${isoDate(win.from)} to ${isoDate(win.to)}`,
             ...Object.fromEntries(eventLanes.map((l) => [l.lane.id, ""])) };
  };
  const frameState = useRef({ view, geo, offset, idle, pxPerMs, winFrom: win.from, eventLanes, pointer: false });
  frameState.current = { view, geo, offset, idle, pxPerMs, winFrom: win.from, eventLanes, pointer: frameState.current.pointer };
  useCrosshair({
    plot, line, width, enabled: interactive,
    onFrame: (x) => {
      const f = frameState.current;
      if (x === null) {
        f.pointer = false;
        if (label.current) label.current.textContent = "";
        readout.write(f.idle(), false);
        return;
      }
      f.pointer = true;
      const time = fmtTime(f.winFrom + x / f.pxPerMs);
      if (label.current) label.current.textContent = time;
      const values: Record<string, string> = { summary: time };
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
  const healthGap = (h: LaneHealth | null) => (h && h.state !== "ok"
    ? `${h.state.replace(/-/g, " ")}${h.as_of ? ` since ${h.as_of.slice(0, 10)}` : ""}` : null);
  const totalRows = geo.rows.length;

  // Conditions lane: the Phase 08 numbers at their own time on one line; the rest of the row reads its state.
  const conditionsRow = (lg: LaneGeom) => {
    const y = lg.top + HEAD_H;
    const height = compact ? ROW_MIN_COMPACT : ROW_MIN;
    const health = healthGap(lg.lane.health);
    const taken: Box[] = [];
    let ro: { left: number; top: number; width: number; text: string; anchor: "start" | "end" } | null = null;
    if (ctx && ctx.at >= win.from && ctx.at <= win.to) {
      const text = [isoDate(ctx.at), ...ctx.lines].join(" · ");
      const at = sx(ctx.at);
      const end = width - at < textWidth(text) + 12 && at > width - at;
      const w = Math.min(end ? at : width - at, textWidth(text) + 12);
      const left = end ? at - w : at;
      ro = { left, top: y + (height - 20) / 2 - lg.top, width: w, text, anchor: end ? "end" : "start" };
      taken.push({ x0: left, x1: left + w, y0: y, y1: y + height });
    }
    const seg: GapSegment = ctx && !health
      ? { from: win.from, to: win.to, label: "not covered: no history carried", tone: "uncovered" }
      : { from: win.from, to: win.to, label: health ?? conditionsNote ?? "source unavailable", tone: "unavailable" };
    return { y, height, ro, gaps: placeGaps([seg], sx, width, y + height / 2, taken) };
  };

  return (
    <>
      <div ref={root} className={`pt-tl-lanes${compact ? " pt-tl-lanes--compact" : ""}`} data-testid="pt-tl-lanes"
           style={{ gridTemplateColumns: `${labelWidth}px ${width}px` }}>
        <div className="pt-tl-labels" style={{ height: geo.height }}>
          {geo.lanes.map((lg) => (
            <div key={lg.lane.id}>
              <div className="pt-tl-lane-head" style={{ top: lg.top, height: HEAD_H }}>{LANE_LABEL[lg.lane.id]}</div>
              {lg.rows.filter((r) => view.rows.has(r.index)).map((r) => (
                <div key={r.row.key} className="pt-tl-row-label" style={{ top: r.top, height: r.height }}>
                  {r.row.pinned && <span className={`pt-leg__swatch pt-leg__swatch--${r.row.pinned}`} aria-hidden="true" />}
                  <span className="pt-tl-row-label__name">{r.row.label}</span>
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
                  <text className="pt-tl-tick" x={sx(t.getTime()) + 3} y={AXIS_H - 10}>{fmt(t)}</text>
                </g>
              ))}
              {geo.lanes.map((lg) => lg.lane.id === "conditions" ? (
                <g key={lg.lane.id}>
                  {conditionsRow(lg).gaps.map((g) => <GapBand key={`${g.from}-${g.label}`} g={g} top={lg.top + HEAD_H} height={compact ? ROW_MIN_COMPACT : ROW_MIN} />)}
                </g>
              ) : (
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
            </g>
          </svg>
          {today >= win.from && today <= win.to && <span className="pt-tl-today-label" style={{ left: sx(today) + 4 }}>today</span>}
          {interactive && (
            <div ref={line} className="pt-tl-crosshair" data-testid="pt-tl-crosshair" style={{ display: "none", height: geo.height }}>
              <span ref={label} className="pt-tl-crosshair-label" data-testid="pt-tl-crosshair-label" />
            </div>
          )}
          {geo.lanes.map((lg) => {
            const c = lg.lane.id === "conditions" ? conditionsRow(lg) : null;
            return (
              <div key={lg.lane.id} className="pt-tl-lane" data-testid={`pt-tl-lane-${lg.lane.id}`} data-lane={lg.lane.id}
                   style={{ top: lg.top, height: lg.height }}>
                {c && (
                  <div className="pt-tl-row" data-testid="pt-tl-row-conditions:context" data-label="BTC and universe"
                       style={{ top: c.y - lg.top, height: c.height }}>
                    {c.gaps.map((g) => <GapLabel key={`${g.from}-${g.label}`} g={g} />)}
                  </div>
                )}
                {lg.rows.filter((r) => view.rows.has(r.index)).map((r) => (
                  <div key={r.row.key} className="pt-tl-row" data-testid={`pt-tl-row-${r.row.key}`} data-label={r.row.label}
                       data-pinned={r.row.pinned ?? undefined} style={{ top: r.top - lg.top, height: r.height }}>
                    {view.rows.get(r.index)!.gaps.map((g) => <GapLabel key={`${g.from}-${g.label}`} g={g} />)}
                    {r.note && <span className="pt-tl-row-note" data-testid="pt-tl-row-note">{r.note}</span>}
                  </div>
                ))}
                {c?.ro && ctx && (
                  <div className="pt-tl-readout" data-testid="pt-tl-conditions-readout" title={c.ro.text} data-anchor={c.ro.anchor}
                       style={{ left: c.ro.left, top: c.ro.top, width: c.ro.width }}>
                    <span className="pt-tl-readout__date">{isoDate(ctx.at)}</span>
                    {ctx.lines.map((l) => <span key={l} className="pt-tl-readout__line"> · {l}</span>)}
                  </div>
                )}
              </div>
            );
          })}
          <div ref={marks} className="pt-tl-marks" style={{ "--k": 1, "--tx": "0px" } as CSSProperties}>
            <span className="visually-hidden">Dated events: arrow keys move between them, Enter opens the details.</span>
            {geo.rows.filter((r) => view.rows.has(r.index)).flatMap((r) => view.rows.get(r.index)!.marks.map((k) => (
              <Mark key={k.key} m={k} selectedId={selectedId} active={k.key === current} onOpen={onOpen} onKey={onKey}
                    register={register} />
            )))}
          </div>
        </div>
      </div>
      {interactive && <ReadoutStrip readout={readout} slots={slots} testId="pt-tl-readout-strip" />}
    </>
  );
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
