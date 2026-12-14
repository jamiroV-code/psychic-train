"use client";

// Multitrack swim lanes on one time axis (Phase 07, CR-P07-6): conditions context, headlines, governance and
// supply, one sub-row per coin (legs pinned first). The SVG draws the ground, axis, lane bands, gap bands and the
// shared crosshair; every event is an HTML <button> laid over it (accessible name, 24 px target, roving tabindex).
// One neutral ink: kind is told by shape, date basis by outline. Colour carries no verdict.
import { useMemo, useRef, useState, type KeyboardEvent, type MouseEvent } from "react";
import {
  CLUSTER_PX, clusterPoints, coverageLabel, gapSegments, isoDate, makeScale, textWidth, mergeGapSegments, packIntervals,
  placeGapLabel, placeMarkLabels, toMs, type Box, type GapSegment, type LabelSide, type Win,
} from "@/components/pair-trading/timeline/layout";
import {
  KIND_PHRASE, LANE_LABEL, basisStyle, dateText, isSpan, markName, sizeText, type LaneModel, type SubRow,
} from "@/components/pair-trading/timeline/types";
import type { ConditionsResponse } from "@/lib/types/pair-trading/conditions";
import type { CoverageNote, LaneHealth, TimelineEvent } from "@/lib/types/pair-trading/timeline";

const AXIS_H = 28;
const HEAD_H = 26;
const TRACK_H = 30;
const PAD = 6;
const TARGET = 28;
const FOOT_H = 18;            // room under the last row for the "today" label, so it never sits on a row
const ROW_MIN = 42;
const ROW_MIN_COMPACT = 34;
const GAP_LABEL_H = 16;
const NOTE_ONLY: readonly CoverageNote[] = ["no-event-in-range", "schedule-has-no-events"];
const SHAPE = { unlock: "diamond", listing: "circle", delisting: "square", "market-wide": "tick", "governance-vote": "bar" } as const;

export interface OpenTarget {
  ids: string[];
  focusId: string;
}

export interface TimelineSwimlanesSvgProps {
  lanes: LaneModel[];
  window: Win;
  range: Win;
  width: number;
  today: number;
  selectedId: string | null;
  onOpen: (target: OpenTarget, trigger: HTMLElement) => void;
  conditions?: ConditionsResponse | null;
  compact?: boolean;
  labelWidth?: number;
}

interface PlacedMark {
  key: string;
  ids: string[];
  events: TimelineEvent[];
  left: number;
  top: number;
  width: number;
  span: boolean;
  track: number;
  label: string;
  side: LabelSide;            // where the label sits; hidden: shown on hover/focus on `hoverSide`
  hoverSide: "right" | "left";
}

interface PlacedGap extends GapSegment {
  a: number;
  b: number;
  labelLeft: number | null;   // null: the phrase is kept for assistive tech and the band's tooltip, not drawn
}

interface PlacedRow {
  row: SubRow;
  top: number;
  height: number;
  marks: PlacedMark[];
  gaps: PlacedGap[];
  note: string | null;
}

interface PlacedLane {
  lane: LaneModel;
  top: number;
  height: number;
  rows: PlacedRow[];
}

/** The conditions numbers on one line, positioned in the lane (top relative to the lane). Its rule marks their time:
 *  on the left edge when the line runs right of it, on the right edge when it runs left (`end`). */
interface Readout {
  left: number;
  top: number;
  width: number;
  text: string;
  anchor: "start" | "end";
}

function markLabel(ev: TimelineEvent): string {
  const r = ev.record;
  return [r.date_precision === "month" || r.date_precision === "quarter" ? `date: ${r.date_precision}` : null,
          sizeText(ev), r.revision ? `revised: ${r.revision}` : null].filter(Boolean).join(" · ");
}

/** Each phrase is drawn once per row, in the first free stretch of its segment wide enough for it; a segment whose
 *  phrase is already drawn, or that has no free stretch, keeps it for assistive tech and the band's tooltip. */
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

function placeRow(row: SubRow, top: number, scale: (d: Date) => number, width: number, range: Win, compact: boolean): PlacedRow {
  const inView = (x0: number, x1: number) => x1 >= -TARGET && x0 <= width + TARGET;
  const spans = row.events.filter(isSpan).map((e) => ({
    id: e.record.id, ev: e,
    x0: scale(new Date(toMs(e.record.start))), x1: scale(new Date(toMs(e.record.end ?? e.record.start, true))),
  })).filter((s) => inView(s.x0, s.x1));
  const points = row.events.filter((e) => !isSpan(e))
    .map((e) => ({ id: e.record.id, ev: e, x: scale(new Date(toMs(e.record.start))) }))
    .filter((p) => inView(p.x, p.x));
  const pointTracks = points.length ? 1 : 0;
  const clipped = spans.map((s) => ({ ...s, x0: Math.max(s.x0, 0), x1: Math.min(Math.max(s.x1, s.x0 + TARGET), width) }));
  const { track, tracks } = packIntervals(clipped.map((s) => ({ id: s.id, x0: s.x0, x1: s.x1 })));
  const height = Math.max(compact ? ROW_MIN_COMPACT : ROW_MIN, PAD * 2 + (pointTracks + tracks) * TRACK_H);
  const byId = new Map(points.map((p) => [p.id, p.ev]));
  const marks: PlacedMark[] = [];
  for (const c of clusterPoints(points.map((p) => ({ id: p.id, x: p.x })), CLUSTER_PX)) {
    const events = c.ids.map((id) => byId.get(id)!);
    marks.push({ key: c.ids.length > 1 ? `cluster:${c.ids[0]}` : c.ids[0], ids: c.ids, events,
                 left: c.x - TARGET / 2, top: top + PAD, width: TARGET, span: false, track: 0,
                 label: c.ids.length > 1 ? "" : markLabel(events[0]), side: "hidden", hoverSide: "right" });
  }
  for (const s of clipped) {
    const t = track[s.id] + pointTracks;
    marks.push({ key: s.id, ids: [s.id], events: [s.ev], left: s.x0, top: top + PAD + t * TRACK_H, width: Math.max(TARGET - 4, s.x1 - s.x0),
                 span: true, track: track[s.id], label: markLabel(s.ev), side: "hidden", hoverSide: "right" });
  }
  const boxes = new Map(marks.map((m) => [m.key, { x0: m.left, x1: m.left + m.width, y0: m.top, y1: m.top + TARGET - 4 }]));
  const all = [...boxes.values()];
  const asks = marks.filter((m) => m.label).map((m) => ({ key: m.key, anchor: boxes.get(m.key)!, w: textWidth(m.label) }));
  const placed = placeMarkLabels(asks, all, width);
  for (const m of marks) {
    if (!m.label) continue;
    m.side = placed.side[m.key];
    m.hoverSide = m.left + m.width + 4 + textWidth(m.label) <= width ? "right" : "left";
  }
  const gaps = placeGaps(mergeGapSegments(row.coverage.flatMap((c) => gapSegments(c, range))),
                         (ms) => scale(new Date(ms)), width, top + height / 2, [...all, ...placed.boxes]);
  const multi = new Set(row.coverage.map((c) => c.kind)).size > 1;
  const notes = row.events.length ? [] : [...new Set(row.coverage.filter((c) => NOTE_ONLY.includes(c.note))
    .map((c) => (multi ? `${KIND_PHRASE[c.kind]}: ${coverageLabel(c)}` : coverageLabel(c))))];
  return { row, top, height, marks, gaps, note: notes.length ? notes.join("; ") : null };
}

function Glyph({ ev, scale }: { ev: TimelineEvent; scale?: number | null }) {
  const kind = ev.record.kind;
  if (kind === "unlock") {
    const s = 8 + (scale ?? 0) * 12;
    return (
      <svg className="pt-tl-glyph" width={s + 4} height={s + 4} viewBox={`0 0 ${s + 4} ${s + 4}`} aria-hidden="true">
        <path d={`M${(s + 4) / 2} 2 L${s + 2} ${(s + 4) / 2} L${(s + 4) / 2} ${s + 2} L2 ${(s + 4) / 2} Z`} />
      </svg>
    );
  }
  if (kind === "listing") {
    return <svg className="pt-tl-glyph" width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><circle cx="7" cy="7" r="5.5" /></svg>;
  }
  if (kind === "delisting") {
    return <svg className="pt-tl-glyph" width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><rect x="2" y="2" width="10" height="10" /></svg>;
  }
  return (
    <svg className="pt-tl-glyph" width="12" height="24" viewBox="0 0 12 24" aria-hidden="true">
      <path d="M6 1 V23" className="pt-tl-glyph__stem" />
      <path d="M1 1 H11 L6 7 Z" />
    </svg>
  );
}

function Mark({ m, selectedId, active, who, onOpen, onKey, register }: {
  m: PlacedMark; selectedId: string | null; active: boolean; who: (ev: TimelineEvent) => string;
  onOpen: TimelineSwimlanesSvgProps["onOpen"]; onKey: (e: KeyboardEvent<HTMLButtonElement>, key: string) => void;
  register: (key: string, el: HTMLButtonElement | null) => void;
}) {
  const pressed = selectedId !== null && m.ids.includes(selectedId);
  const common = {
    ref: (el: HTMLButtonElement | null) => register(m.key, el),
    tabIndex: active ? 0 : -1,
    "aria-pressed": pressed,
    onKeyDown: (e: KeyboardEvent<HTMLButtonElement>) => onKey(e, m.key),
    onClick: (e: MouseEvent<HTMLButtonElement>) => onOpen({ ids: m.ids, focusId: m.ids[0] }, e.currentTarget),
  };
  if (m.ids.length > 1) {
    const first = m.events[0];
    return (
      <button type="button" {...common} className="pt-tl-cluster" data-testid={`pt-tl-cluster-${m.ids[0]}`}
              data-ids={m.ids.join(" ")} data-count={m.ids.length}
              aria-label={`${m.ids.length} events from ${dateText(first)}, ${who(first)}: open the list`}
              style={{ left: m.left, top: m.top, width: TARGET, height: TARGET }}>
        <span aria-hidden="true">{m.ids.length}</span>
      </button>
    );
  }
  const ev = m.events[0];
  const r = ev.record;
  const basis = basisStyle(ev);
  const shape = r.date_precision === "month" || r.date_precision === "quarter" ? "bracket" : SHAPE[r.kind];
  const extra = m.label;
  return (
    <button type="button" {...common} className={`pt-tl-mark pt-tl-mark--${shape}`} data-testid={`pt-tl-mark-${r.id}`}
            data-id={r.id} data-kind={r.kind} data-shape={shape} data-basis={basis} data-precision={r.date_precision}
            data-track={m.span ? m.track : undefined} data-label={m.side === "right" ? undefined : m.side}
            data-hover-side={m.side === "hidden" ? m.hoverSide : undefined} aria-label={markName(ev, who(ev))}
            style={{ left: m.left, top: m.top, width: m.span ? m.width : TARGET, height: TARGET - 4 }}>
      {m.span ? (
        shape === "bracket"
          ? <span className="pt-tl-bracket" aria-hidden="true" />
          : <span className="pt-tl-bar" aria-hidden="true" />
      ) : <Glyph ev={ev} scale={ev.draw_scale} />}
      {extra && <span className="pt-tl-mark__label">{extra}</span>}
    </button>
  );
}

function pct(v: number | null | undefined, digits = 2): string | null {
  return typeof v === "number" ? `${v >= 0 ? "+" : ""}${v.toFixed(digits)}%` : null;
}

/** Phase 08 numbers at their own time (no history is carried: the rest of the lane reads not covered). */
function conditionsReadout(c: ConditionsResponse): { at: number; lines: string[] } {
  const btc = c.btc_vs_average?.find((b) => b.interval === "1d") ?? c.btc_vs_average?.[0];
  const lines: string[] = [];
  if (btc) {
    const d = pct(btc.distance_pct.value);
    lines.push(`BTC vs ${btc.length}-bar average (${btc.interval}): ${d ?? btc.distance_pct.state.replace(/-/g, " ")}`);
  }
  const share = c.share_above_average?.share;
  if (share) lines.push(`share above own average: ${share.value !== null ? `${share.value.toFixed(1)}%` : share.state.replace(/-/g, " ")}`);
  const at = toMs(btc?.bar_time ?? btc?.window.end ?? c.generated_at);
  return { at, lines };
}

export function TimelineSwimlanesSvg({
  lanes, window: win, range, width, today, selectedId, onOpen, conditions = null, compact = false, labelWidth = compact ? 112 : 168,
}: TimelineSwimlanesSvgProps) {
  const scale = useMemo(() => makeScale(win, width), [win, width]);
  const [cross, setCross] = useState<number | null>(null);
  const [activeKey, setActiveKey] = useState<string | null>(null);
  const els = useRef(new Map<string, HTMLButtonElement>());

  const ctx = useMemo(() => (conditions ? conditionsReadout(conditions) : null), [conditions]);
  const placed = useMemo(() => {
    const healthGap = (h: LaneHealth | null) => (h && h.state !== "ok"
      ? `${h.state.replace(/-/g, " ")}${h.as_of ? ` since ${h.as_of.slice(0, 10)}` : ""}` : null);
    let y = AXIS_H;
    const out: PlacedLane[] = [];
    let readout: Readout | null = null;
    for (const lane of lanes) {
      const top = y;
      y += HEAD_H;
      const rows: PlacedRow[] = [];
      if (lane.id === "conditions") {
        // One lane row like the others: the Phase 08 numbers sit at their own time on one line, the rest of the row
        // reads its named state (no history carried, or the source state), never a blank or 0.
        const height = compact ? ROW_MIN_COMPACT : ROW_MIN;
        const health = healthGap(lane.health);
        const taken: Box[] = [];
        if (ctx && ctx.at >= win.from && ctx.at <= win.to) {
          const text = [isoDate(ctx.at), ...ctx.lines].join(" · ");
          const at = scale(new Date(ctx.at));
          const end = width - at < textWidth(text) + 12 && at > width - at;
          const w = Math.min(end ? at : width - at, textWidth(text) + 12);
          const left = end ? at - w : at;
          readout = { left, top: y + (height - 20) / 2 - top, width: w, text, anchor: end ? "end" : "start" };
          taken.push({ x0: left, x1: left + w, y0: y, y1: y + height });
        }
        const seg: GapSegment = ctx && !health
          ? { from: win.from, to: win.to, label: "not covered: no history carried", tone: "uncovered" }
          : { from: win.from, to: win.to, label: health ?? "source unavailable", tone: "unavailable" };
        rows.push({ row: { key: "conditions:context", lane: "conditions", label: "BTC and universe", pinned: null, events: [], coverage: [] },
                    top: y, height, marks: [], note: null,
                    gaps: placeGaps([seg], (ms) => scale(new Date(ms)), width, y + height / 2, taken) });
        y += height;
      } else {
        for (const r of lane.rows) {
          const p = placeRow(r, y, (d) => scale(d), width, range, compact);
          rows.push(p);
          y += p.height;
        }
      }
      out.push({ lane, top, height: y - top, rows });
    }
    return { lanes: out, height: y + FOOT_H, readout };
  }, [lanes, scale, width, range, compact, ctx, win]);

  const order = placed.lanes.flatMap((l) => l.rows.flatMap((r) => [...r.marks].sort((a, b) => a.left - b.left).map((m) => m.key)));
  const current = activeKey && order.includes(activeKey) ? activeKey : order[0] ?? null;
  const register = (key: string, el: HTMLButtonElement | null) => {
    if (el) els.current.set(key, el);
    else els.current.delete(key);
  };
  const onKey = (e: KeyboardEvent<HTMLButtonElement>, key: string) => {
    const i = order.indexOf(key);
    const next = { ArrowRight: i + 1, ArrowDown: i + 1, ArrowLeft: i - 1, ArrowUp: i - 1, Home: 0, End: order.length - 1 }[e.key];
    if (next === undefined) return;
    e.preventDefault();
    const k = order[Math.max(0, Math.min(order.length - 1, next))];
    setActiveKey(k);
    els.current.get(k)?.focus();
  };

  const who = (ev: TimelineEvent) => {
    for (const l of lanes) for (const r of l.rows) if (r.events.includes(ev)) return r.label;
    return ev.record.coin_id ?? "market-wide";
  };

  const ticks = scale.ticks(Math.max(2, Math.floor(width / 120)));
  const fmt = scale.tickFormat(Math.max(2, Math.floor(width / 120)));
  const x = (ms: number) => scale(new Date(ms));
  const onMove = (e: MouseEvent<HTMLDivElement>) => {
    const left = e.currentTarget.getBoundingClientRect().left;
    const px = e.clientX - left;
    setCross(px >= 0 && px <= width ? px : null);
  };

  return (
    <div className={`pt-tl-lanes${compact ? " pt-tl-lanes--compact" : ""}`} data-testid="pt-tl-lanes"
         style={{ gridTemplateColumns: `${labelWidth}px ${width}px` }}>
      <div className="pt-tl-labels" style={{ height: placed.height }}>
        {placed.lanes.map((pl) => (
          <div key={pl.lane.id}>
            <div className="pt-tl-lane-head" style={{ top: pl.top, height: HEAD_H }}>{LANE_LABEL[pl.lane.id]}</div>
            {pl.rows.map((r) => (
              <div key={r.row.key} className="pt-tl-row-label" style={{ top: r.top, height: r.height }}>
                {r.row.pinned && <span className={`pt-leg__swatch pt-leg__swatch--${r.row.pinned}`} aria-hidden="true" />}
                <span className="pt-tl-row-label__name">{r.row.label}</span>
                {r.row.pinned && <span className="pt-tl-row-label__leg">{r.row.pinned}</span>}
              </div>
            ))}
          </div>
        ))}
      </div>
      <div className="pt-tl-plot" data-testid="pt-tl-plot" style={{ height: placed.height, width }}
           onMouseMove={onMove} onMouseLeave={() => setCross(null)}>
        <svg className="pt-tl-svg" width={width} height={placed.height} aria-hidden="true">
          {ticks.map((t) => (
            <g key={t.getTime()}>
              <line className="pt-tl-grid" x1={x(t.getTime())} x2={x(t.getTime())} y1={AXIS_H - 4} y2={placed.height} />
              <text className="pt-tl-tick" x={x(t.getTime()) + 3} y={AXIS_H - 10}>{fmt(t)}</text>
            </g>
          ))}
          {placed.lanes.map((pl, i) => (
            <g key={pl.lane.id}>
              <rect className={`pt-tl-band pt-tl-band--${i % 2 ? "odd" : "even"}`} x={0} y={pl.top} width={width} height={pl.height} />
              <line className="pt-tl-lane-rule" x1={0} x2={width} y1={pl.top} y2={pl.top} />
              {pl.rows.map((r) => (
                <g key={r.row.key}>
                  <line className="pt-tl-row-rule" x1={0} x2={width} y1={r.top} y2={r.top} />
                  {r.gaps.map((g) => (
                    <g key={`${g.from}-${g.label}`} className={`pt-tl-gapband pt-tl-gapband--${g.tone}`}>
                      <title>{g.label}</title>
                      <rect x={g.a} y={r.top + 3} width={g.b - g.a} height={r.height - 6} />
                      <line x1={g.a} x2={g.b} y1={r.top + r.height / 2} y2={r.top + r.height / 2} />
                    </g>
                  ))}
                </g>
              ))}
            </g>
          ))}
          {today >= win.from && today <= win.to && (
            <line className="pt-tl-today" x1={x(today)} x2={x(today)} y1={AXIS_H - 6} y2={placed.height} />
          )}
          {cross !== null && <line className="pt-tl-crosshair" data-testid="pt-tl-crosshair" x1={cross} x2={cross} y1={0} y2={placed.height} />}
        </svg>
        {today >= win.from && today <= win.to && <span className="pt-tl-today-label" style={{ left: x(today) + 4 }}>today</span>}
        {cross !== null && (
          <span className="pt-tl-crosshair-label" data-testid="pt-tl-crosshair-label" style={{ left: Math.min(cross + 4, width - 84) }}>
            {isoDate(scale.invert(cross).getTime())}
          </span>
        )}
        {placed.lanes.map((pl) => (
          <div key={pl.lane.id} className="pt-tl-lane" data-testid={`pt-tl-lane-${pl.lane.id}`} data-lane={pl.lane.id}
               style={{ top: pl.top, height: pl.height }}>
            {pl.rows.map((r) => (
              <div key={r.row.key} className="pt-tl-row" data-testid={`pt-tl-row-${r.row.key}`} data-label={r.row.label}
                   data-pinned={r.row.pinned ?? undefined} style={{ top: r.top - pl.top, height: r.height }}>
                {r.gaps.map((g) => (
                  // A phrase without a free stretch (or already drawn on this row) stays in the DOM for assistive tech.
                  <span key={`${g.from}-${g.label}`} className={g.labelLeft === null ? "pt-tl-gap visually-hidden" : "pt-tl-gap"}
                        data-testid="pt-tl-gap" data-tone={g.tone} data-drawn={g.labelLeft !== null}
                        style={g.labelLeft === null ? undefined : { left: g.labelLeft }}>{g.label}</span>
                ))}
                {r.note && <span className="pt-tl-row-note" data-testid="pt-tl-row-note">{r.note}</span>}
              </div>
            ))}
            {pl.lane.id === "conditions" && ctx && placed.readout && (
              <div className="pt-tl-readout" data-testid="pt-tl-conditions-readout" title={placed.readout.text}
                   data-anchor={placed.readout.anchor}
                   style={{ left: placed.readout.left, top: placed.readout.top, width: placed.readout.width }}>
                <span className="pt-tl-readout__date">{isoDate(ctx.at)}</span>
                {ctx.lines.map((l) => <span key={l} className="pt-tl-readout__line"> · {l}</span>)}
              </div>
            )}
          </div>
        ))}
        <div className="pt-tl-marks">
          <span className="visually-hidden">Dated events: arrow keys move between them, Enter opens the details.</span>
          {placed.lanes.flatMap((pl) => pl.rows.flatMap((r) => r.marks.map((m) => (
            <Mark key={m.key} m={m} selectedId={selectedId} active={m.key === current} who={who} onOpen={onOpen}
                  onKey={onKey} register={register} />
          ))))}
        </div>
      </div>
    </div>
  );
}
