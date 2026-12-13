"use client";

// Timeline view (Phase 07, CR-P07-6): four swim lanes on one axis with a shared crosshair, a brush minimap,
// window presets with pan, zoom and Reset buttons, the inspector drawer and the linked event ledger. Legs and the
// narrative filter come from the shared selection (read only); the window and the lane filter are this view's own
// URL params `tl_from`, `tl_to`, `tl_lanes`, kept with history.replaceState. The web computes no figure.
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { useLiveData } from "@/components/screener/LiveProvider";
import { TimelineBrushMinimap } from "@/components/pair-trading/timeline/TimelineBrushMinimap";
import { TimelineEventLedger } from "@/components/pair-trading/timeline/TimelineEventLedger";
import { TimelineInspectorDrawer } from "@/components/pair-trading/timeline/TimelineInspectorDrawer";
import { TimelineSwimlanesSvg, type OpenTarget } from "@/components/pair-trading/timeline/TimelineSwimlanesSvg";
import {
  PRESETS, centerOn, isoDate, panWindow, presetWindow, toMs, zoomWindow, type Preset, type Win,
} from "@/components/pair-trading/timeline/layout";
import { LANE_LABEL, buildLanes } from "@/components/pair-trading/timeline/types";
import { getTimelineV1 } from "@/lib/api/pair-trading/timeline";
import { usePairSelection } from "@/lib/pair-trading/selection";
import { SOURCE_STATE_PHRASE, formatWhen } from "@/lib/pair-trading/format-value-state";
import {
  EVENT_KINDS, LANES, LANE_KINDS, type EventKind, type LaneId, type TimelineEvent, type TimelineQuery, type TimelineResponse,
} from "@/lib/types/pair-trading/timeline";

const DEFAULT_PRESET: Preset = "90D";
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const FALLBACK_W = 960;

export interface TimelineSectionProps {
  fetchTimeline?: (q: TimelineQuery & { kinds?: EventKind[] }) => Promise<TimelineResponse>;
}

/** Width of an element, followed with ResizeObserver where the browser has it. */
export function useElementWidth(fallback: number): [(el: HTMLDivElement | null) => void, number] {
  const [width, setWidth] = useState(fallback);
  const [el, setEl] = useState<HTMLDivElement | null>(null);
  useLayoutEffect(() => {
    if (!el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(([entry]) => {
      const w = Math.floor(entry.contentRect.width);
      if (w > 0) setWidth(w);
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, [el]);
  return [setEl, width];
}

export function useReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") return;
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReduced(mq.matches);
    const on = (e: MediaQueryListEvent) => setReduced(e.matches);
    mq.addEventListener?.("change", on);
    return () => mq.removeEventListener?.("change", on);
  }, []);
  return reduced;
}

function readLanes(raw: string | null): LaneId[] {
  if (!raw) return [...LANES];
  const picked = raw.split(",").filter((l): l is LaneId => (LANES as readonly string[]).includes(l));
  return picked.length ? LANES.filter((l) => picked.includes(l)) : [...LANES];
}

function writeUrl(win: Win, lanes: LaneId[]) {
  const u = new URL(window.location.href);
  u.searchParams.set("tl_from", isoDate(win.from));
  u.searchParams.set("tl_to", isoDate(win.to));
  if (lanes.length === LANES.length) u.searchParams.delete("tl_lanes");
  else u.searchParams.set("tl_lanes", lanes.join(","));
  window.history.replaceState(window.history.state, "", `${u.pathname}?${u.searchParams.toString()}`);
}

export function TimelineSection({ fetchTimeline = getTimelineV1 }: TimelineSectionProps) {
  const { selection } = usePairSelection();
  const params = useSearchParams();
  const initial = useRef({ from: params.get("tl_from"), to: params.get("tl_to"), lanes: params.get("tl_lanes") });
  const { dataVersion } = useLiveData();
  const reduced = useReducedMotion();
  const [setPlot, measured] = useElementWidth(FALLBACK_W + 168);

  const [lanes, setLanes] = useState<LaneId[]>(() => readLanes(initial.current.lanes));
  const kinds = useMemo<EventKind[] | undefined>(() => {
    const k = EVENT_KINDS.filter((kind) => lanes.some((l) => LANE_KINDS[l].includes(kind)));
    return k.length === EVENT_KINDS.length ? undefined : k;
  }, [lanes]);
  const [data, setData] = useState<TimelineResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [win, setWin] = useState<Win | null>(null);
  const [preset, setPreset] = useState<Preset | null>(DEFAULT_PRESET);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [open, setOpen] = useState<OpenTarget | null>(null);
  const trigger = useRef<HTMLElement | null>(null);

  const kindsKey = kinds?.join(",") ?? "all";
  useEffect(() => {
    let live = true;
    fetchTimeline({ long: selection.long, short: selection.short, narr: selection.narr, kinds })
      .then((d) => { if (live) { setData(d); setError(null); } })
      .catch((err: unknown) => { if (live) setError(err instanceof Error ? err.message : String(err)); });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the key strings carry the request identity
  }, [selection.long, selection.short, selection.narr.join(","), kindsKey, dataVersion]);

  const span = useMemo<Win | null>(() => (data ? { from: toMs(data.range.start), to: toMs(data.range.end, true) } : null),
                                     [data]);
  const today = data ? toMs(data.generated_at.slice(0, 10)) : 0;

  useEffect(() => {
    if (!span || win) return;
    const { from, to } = initial.current;
    // A URL window is clamped to the data span; one that does not overlap it (or is not a date pair) is ignored.
    const asked = from && to && DATE_RE.test(from) && DATE_RE.test(to)
      ? { from: Math.max(span.from, toMs(from)), to: Math.min(span.to, toMs(to, true)) } : null;
    if (asked && asked.from < asked.to) {
      setWin(asked);
      setPreset(null);
    } else {
      setWin(presetWindow(DEFAULT_PRESET, today, span));
    }
  }, [span, win, today]);

  useEffect(() => {
    if (win) writeUrl(win, lanes);
  }, [win, lanes]);

  const sourceLabel = useCallback((id: string) => data?.sources.find((s) => s.source_id === id)?.label ?? id, [data]);
  const coinList = data?.sources.find((s) => s.source_id === "attention-universe");
  const laneModels = useMemo(() => (data
    ? buildLanes(data.rows, data.market_wide_rows, data.lanes, lanes, data.kinds, sourceLabel) : []),
  [data, lanes, sourceLabel]);
  const byId = useMemo(() => {
    const m = new Map<string, { ev: TimelineEvent; who: string }>();
    for (const l of laneModels) for (const r of l.rows) for (const e of r.events) m.set(e.record.id, { ev: e, who: r.label });
    return m;
  }, [laneModels]);
  const ledger = useMemo(() => (data ? data.agenda.flatMap((id) => (byId.has(id) ? [byId.get(id)!.ev] : [])) : []),
                         [data, byId]);
  const who = useCallback((ev: TimelineEvent) => byId.get(ev.record.id)?.who ?? ev.record.coin_id ?? "market-wide", [byId]);

  const move = (w: Win, p: Preset | null = null) => {
    setWin(w);
    setPreset(p);
  };
  const select = (id: string) => {
    setSelectedId(id);
    const hit = byId.get(id);
    if (hit && win && span) {
      const t = toMs(hit.ev.record.start);
      const end = hit.ev.record.end ? toMs(hit.ev.record.end, true) : t;
      if (end < win.from || t > win.to) move(centerOn(win, t, span));
    }
  };
  const close = () => {
    setOpen(null);
    const el = trigger.current;
    el?.focus();
  };
  const toggleLane = (l: LaneId) => {
    setLanes((cur) => {
      const next = cur.includes(l) ? cur.filter((x) => x !== l) : LANES.filter((x) => x === l || cur.includes(x));
      return next.length ? next : cur;
    });
  };

  if (error && !data) {
    return (
      <section className="pt-timeline" data-testid="pt-timeline">
        <p className="pt-tl-error" data-testid="pt-tl-error">Timeline unavailable: {error}</p>
      </section>
    );
  }
  const plotWidth = Math.max(320, measured - 168);
  const c = data?.counts;
  const openEvents = open ? open.ids.flatMap((id) => (byId.has(id) ? [byId.get(id)!.ev] : [])) : [];

  return (
    <section className="pt-timeline" data-testid="pt-timeline" data-motion={reduced ? "reduced" : "full"} aria-labelledby="pt-tl-title">
      <header className="pt-tl-head">
        <h2 id="pt-tl-title">Timeline</h2>
        {data && (
          <ChartStatus health={data.chart_health} source="Pair Trading timeline" asOf={data.generated_at}
                       testId="pt-timeline-status" />
        )}
        {data && (
          <p className="pt-meta" data-testid="pt-tl-range">
            Data from {data.range.start} to {data.range.end}
            {data.range.default ? " (default range)" : ""} · as of {data.generated_at.slice(0, 16).replace("T", " ")} UTC
          </p>
        )}
      </header>
      {error && <p className="pt-meta" data-testid="pt-tl-stale">Last update failed; showing the data from {data?.generated_at}.</p>}
      {!data || !win || !span ? <p className="pt-meta">Loading the timeline…</p> : (
        <>
          {c && (
            <p className="pt-meta" data-testid="pt-tl-counts">
              <strong>{c.coins_shown}</strong> coins shown, {c.coins_with_schedule_nothing_in_range} with a schedule but nothing in
              range, {c.coins_without_schedule_source} with no schedule source
              {c.coins_schedule_source_unavailable ? `, ${c.coins_schedule_source_unavailable} with the schedule source unavailable` : ""}
              {c.hidden_by_filter ? `, ${c.hidden_by_filter} hidden by the narrative filter` : ""}, of {c.total}
            </p>
          )}
          {coinList && coinList.state !== "ok" && coinList.state !== "stale" && (
            <p className="pt-meta" data-testid="pt-tl-coin-list">
              Coin list {SOURCE_STATE_PHRASE[coinList.state]}
              {coinList.unavailable_since ? ` since ${formatWhen(coinList.unavailable_since)}` : ""}: no coin rows.
            </p>
          )}
          <div className="pt-tl-toolbar" role="toolbar" aria-label="Timeline window">
            <div role="group" aria-label="Window presets" className="pt-tl-seg">
              {PRESETS.map((p) => (
                <button key={p} type="button" aria-pressed={preset === p} onClick={() => move(presetWindow(p, today, span), p)}>{p}</button>
              ))}
            </div>
            <div role="group" aria-label="Pan and zoom" className="pt-tl-seg">
              <button type="button" aria-label="Earlier" title="Earlier" onClick={() => move(panWindow(win, -1, span))}>‹</button>
              <button type="button" aria-label="Later" title="Later" onClick={() => move(panWindow(win, 1, span))}>›</button>
              <button type="button" aria-label="Zoom in" title="Zoom in" onClick={() => move(zoomWindow(win, "in", span))}>+</button>
              <button type="button" aria-label="Zoom out" title="Zoom out" onClick={() => move(zoomWindow(win, "out", span))}>−</button>
              <button type="button" onClick={() => move(presetWindow(DEFAULT_PRESET, today, span), DEFAULT_PRESET)}>Reset</button>
            </div>
            <span className="pt-tl-window" data-testid="pt-tl-window">{isoDate(win.from)} to {isoDate(win.to)}</span>
            <div role="group" aria-label="Lanes" className="pt-tl-lanes-filter">
              {LANES.map((l) => (
                <button key={l} type="button" className="pt-tl-chip" aria-pressed={lanes.includes(l)} onClick={() => toggleLane(l)}>
                  {LANE_LABEL[l]}
                </button>
              ))}
            </div>
          </div>
          <ul className="pt-tl-legend" aria-label="How to read the marks">
            <li><span className="pt-tl-key pt-tl-key--diamond" aria-hidden="true" />unlock (size on a fixed scale, {data.draw_scale_limits.lower_pct}% to {data.draw_scale_limits.upper_pct}% of circulating supply)</li>
            <li><span className="pt-tl-key pt-tl-key--circle" aria-hidden="true" />listing</li>
            <li><span className="pt-tl-key pt-tl-key--square" aria-hidden="true" />delisting</li>
            <li><span className="pt-tl-key pt-tl-key--bar" aria-hidden="true" />governance vote period</li>
            <li><span className="pt-tl-key pt-tl-key--tick" aria-hidden="true" />market-wide notice</li>
            <li><span className="pt-tl-key pt-tl-key--bracket" aria-hidden="true" />month or quarter date</li>
            <li><span className="pt-tl-key pt-tl-key--filled" aria-hidden="true" />observed · <span className="pt-tl-key pt-tl-key--solid" aria-hidden="true" />scheduled · <span className="pt-tl-key pt-tl-key--dashed" aria-hidden="true" />announced</li>
            <li><span className="pt-tl-key pt-tl-key--gap" aria-hidden="true" />not covered (named, never 0)</li>
          </ul>
          <div className="pt-tl-stage" data-board-surface="comparison" ref={setPlot}>
            <TimelineSwimlanesSvg lanes={laneModels} window={win} range={span} width={plotWidth} today={today}
                                  selectedId={selectedId} conditions={data.conditions_context}
                                  onOpen={(t, el) => { trigger.current = el; setSelectedId(t.focusId); setOpen(t); }} />
            <div className="pt-tl-minimap-row">
              <span className="pt-tl-minimap-label">Overview</span>
              <TimelineBrushMinimap span={span} window={win} events={ledger} width={plotWidth} onMove={(w) => move(w)} />
            </div>
            {open && openEvents.length > 0 && (
              <TimelineInspectorDrawer events={openEvents} focusId={open.focusId} who={who} onClose={close}
                                       onPick={(id) => { setSelectedId(id); setOpen({ ids: [id], focusId: id }); }} />
            )}
          </div>
          <TimelineEventLedger events={ledger} selectedId={selectedId} onSelect={select} who={who} />
        </>
      )}
    </section>
  );
}
