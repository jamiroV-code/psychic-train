"use client";

// Timeline view on the Timetable v2 read model (Slice 1b): one stubs request per range, legs, narrative filter or data
// version (never on a pan, zoom, hover or lane toggle); the conditions lane from `/conditions` at the 1d interval
// (D1b-1); the ledger from `/timeline/ledger` pages (D1b-2); event detail from `/timeline/events`, prefetched per
// tile and fetched on demand into an LRU cache (10.3). The window and the lane filter are this view's own URL params
// `tl_from`, `tl_to`, `tl_lanes`, written at most once per 250 ms. The web computes no figure.
import { memo, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { useLiveData } from "@/components/screener/LiveProvider";
import { TimelineBrushMinimap } from "@/components/pair-trading/timeline/TimelineBrushMinimap";
import { TimelineEventLedger, type DetailedEvent } from "@/components/pair-trading/timeline/TimelineEventLedger";
import { TimelineInspectorDrawer } from "@/components/pair-trading/timeline/TimelineInspectorDrawer";
import { Timetable, type OpenTarget } from "@/components/pair-trading/timeline/Timetable";
import { DetailCache } from "@/components/pair-trading/timeline/detail-cache";
import {
  PRESETS, centerOn, isoDate, panWindow, presetWindow, toMs, zoomWindow, type Preset, type Win,
} from "@/components/pair-trading/timeline/layout";
import { assembleLanes, buildEvents, decodeStubs } from "@/components/pair-trading/timeline/stubs";
import { LANE_LABEL } from "@/components/pair-trading/timeline/types";
import { createUrlWriter, type UrlWriter } from "@/components/pair-trading/timeline/useGesturePipeline";
import { useTileLoader, type Tile } from "@/components/pair-trading/timeline/useTileLoader";
import { fetchConditions as getConditions } from "@/lib/api/pair-trading/conditions";
import { MAX_EVENT_IDS, getTimeline, getTimelineEvents, getTimelineLedger } from "@/lib/api/pair-trading/timeline";
import { usePairSelection } from "@/lib/pair-trading/selection";
import { SOURCE_STATE_PHRASE, formatWhen } from "@/lib/pair-trading/format-value-state";
import type { ConditionsResponse } from "@/lib/types/pair-trading/conditions";
import {
  LANES, LANE_KINDS, type EventKind, type LaneId, type LedgerPage, type TimelineEventV2, type TimelineEventsResponse,
  type TimelineQuery, type TimelineResponseV2,
} from "@/lib/types/pair-trading/timeline";

const DEFAULT_PRESET: Preset = "90D";
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const FALLBACK_W = 960;
const CONDITIONS_TF = "1d";        // the interval the Phase 07 lane embedded (owner decision B-2)
const CONDITIONS_RETRY_MS = 5_000; // one retry after a failed conditions request (a cold API can miss the 10 s timeout)
export const CONDITIONS_LOADING = "loading the figures";
export const CONDITIONS_FAILED = "not loaded: the request failed";
const LanesView = memo(Timetable);

export interface TimelineFetchers {
  fetchTimeline?: (q: TimelineQuery, signal?: AbortSignal) => Promise<TimelineResponseV2>;
  fetchEvents?: (ids: readonly string[], signal?: AbortSignal) => Promise<TimelineEventsResponse>;
  fetchLedger?: (q: TimelineQuery, page: number, signal?: AbortSignal) => Promise<LedgerPage>;
  fetchConditions?: (tf: string | null) => Promise<ConditionsResponse>;
}

export type TimelineSectionProps = TimelineFetchers;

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

function writeUrl({ win, lanes }: { win: Win; lanes: LaneId[] }) {
  const u = new URL(window.location.href);
  u.searchParams.set("tl_from", isoDate(win.from));
  u.searchParams.set("tl_to", isoDate(win.to));
  if (lanes.length === LANES.length) u.searchParams.delete("tl_lanes");
  else u.searchParams.set("tl_lanes", lanes.join(","));
  window.history.replaceState(window.history.state, "", `${u.pathname}?${u.searchParams.toString()}`);
}

const isAbort = (err: unknown) => err instanceof Error && err.name === "AbortError";
const message = (err: unknown) => (err instanceof Error ? err.message : String(err));

export function TimelineSection({
  fetchTimeline = getTimeline, fetchEvents = getTimelineEvents, fetchLedger = getTimelineLedger,
  fetchConditions = getConditions,
}: TimelineSectionProps) {
  const { selection } = usePairSelection();
  const params = useSearchParams();
  const initial = useRef({ from: params.get("tl_from"), to: params.get("tl_to"), lanes: params.get("tl_lanes") });
  const { dataVersion } = useLiveData();
  const reduced = useReducedMotion();
  const [setPlot, measured] = useElementWidth(FALLBACK_W + 168);

  const [lanes, setLanes] = useState<LaneId[]>(() => readLanes(initial.current.lanes));
  const [data, setData] = useState<TimelineResponseV2 | null>(null);
  const [conditions, setConditions] = useState<ConditionsResponse | null>(null);
  const [conditionsNote, setConditionsNote] = useState<string>(CONDITIONS_LOADING);
  const [error, setError] = useState<string | null>(null);
  const [win, setWin] = useState<Win | null>(null);
  const [preset, setPreset] = useState<Preset | null>(DEFAULT_PRESET);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [open, setOpen] = useState<OpenTarget | null>(null);
  const [ledger, setLedger] = useState<LedgerPage | null>(null);
  const [page, setPage] = useState(1);
  const [, setDetailTick] = useState(0);
  const [refetchGen, setRefetchGen] = useState(0);
  const cache = useRef(new DetailCache<TimelineEventV2>());
  const trigger = useRef<HTMLElement | null>(null);
  const dataRef = useRef<TimelineResponseV2 | null>(null);
  dataRef.current = data;

  const narrKey = selection.narr.join(",");
  const query = useMemo<TimelineQuery>(() => ({ long: selection.long, short: selection.short, narr: selection.narr }),
  // eslint-disable-next-line react-hooks/exhaustive-deps -- the key string carries the narrative list
  [selection.long, selection.short, narrKey]);

  // One stubs request per range, legs, narrative filter or data version; a superseded one is aborted.
  useEffect(() => {
    const ctl = new AbortController();
    fetchTimeline(query, ctl.signal)
      .then((d) => {
        if (ctl.signal.aborted) return;
        if (dataRef.current?.snapshot_gen !== d.snapshot_gen) cache.current.clear();
        setData(d);
        setError(null);
      })
      .catch((err: unknown) => { if (!ctl.signal.aborted && !isAbort(err)) setError(message(err)); });
    return () => ctl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- fetchTimeline is a fixed dependency of the mount
  }, [query, dataVersion, refetchGen]);

  // The conditions lane: once per mount and per data version (D1b-1). A failed request is retried once after
  // CONDITIONS_RETRY_MS; figures already shown stay until new ones arrive; with none, the lane names the failure
  // (a request that failed is not a source that is unavailable).
  useEffect(() => {
    let live = true;
    let retry: ReturnType<typeof setTimeout> | undefined;
    const attempt = (retriesLeft: number) => {
      fetchConditions(CONDITIONS_TF)
        .then((c) => { if (live) setConditions(c); })
        .catch(() => {
          if (!live) return;
          if (retriesLeft > 0) retry = setTimeout(() => attempt(retriesLeft - 1), CONDITIONS_RETRY_MS);
          else setConditionsNote(CONDITIONS_FAILED);
        });
    };
    attempt(1);
    return () => {
      live = false;
      if (retry !== undefined) clearTimeout(retry);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- fetchConditions is a fixed dependency of the mount
  }, [dataVersion]);

  const sourceLabel = useCallback((id: string) => data?.sources.find((s) => s.source_id === id)?.label ?? id, [data]);
  const built = useMemo(() => (data ? buildEvents(data, decodeStubs(data), sourceLabel) : null), [data, sourceLabel]);
  const laneModels = useMemo(() => (data && built ? assembleLanes(data, built, lanes, sourceLabel) : []),
                              [data, built, lanes, sourceLabel]);
  const shownKinds = useMemo(() => new Set<EventKind>(lanes.flatMap((l) => LANE_KINDS[l])), [lanes]);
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

  const url = useRef<UrlWriter<{ win: Win; lanes: LaneId[] }> | null>(null);
  useEffect(() => {
    url.current = createUrlWriter(writeUrl);
    return () => url.current?.cancel();
  }, []);
  useEffect(() => {
    if (win) url.current?.push({ win, lanes });
  }, [win, lanes]);

  // Event detail: cached by id; an answer from a newer snapshot asks for the stubs again, once per generation.
  const apply = useCallback((r: TimelineEventsResponse) => {
    for (const item of r.items) cache.current.set(item.record.id, item);
    cache.current.markMissing(r.missing_ids);
    const gen = dataRef.current?.snapshot_gen ?? r.snapshot_gen;
    if (r.snapshot_gen > gen) setRefetchGen((g) => Math.max(g, r.snapshot_gen));
    setDetailTick((t) => t + 1);
  }, []);
  const fetchDetails = useCallback((ids: readonly string[]) => {
    const unknown = cache.current.unknown(ids);
    for (let i = 0; i < unknown.length; i += MAX_EVENT_IDS) {
      fetchEvents(unknown.slice(i, i + MAX_EVENT_IDS)).then(apply, () => undefined);
    }
  }, [fetchEvents, apply]);

  // Ledger: one server page (100 ids, date order) over the query range; its details fetched for the page.
  useEffect(() => setPage(1), [data]);
  useEffect(() => {
    if (!data) return;
    const ctl = new AbortController();
    fetchLedger(query, page, ctl.signal)
      .then((p) => {
        if (ctl.signal.aborted) return;
        setLedger(p);
        fetchDetails(p.ids);
      })
      .catch(() => undefined);
    return () => ctl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- fetchLedger is a fixed dependency of the mount
  }, [data, page]);

  // Tiles (D1b-6): each tile's first 200 ids in stub order are prefetched; the rest load on demand.
  const tileNote = useTileLoader<TimelineEventsResponse | null>({
    window: win ?? { from: 0, to: 1 }, range: span ?? { from: 0, to: 1 }, dataKey: data ? `${data.snapshot_gen}` : "",
    enabled: Boolean(data && win && span && built),
    load: (tile: Tile, signal) => {
      const ids = built!.order.filter((e) => e.startMs >= tile.from && e.startMs < tile.to).slice(0, MAX_EVENT_IDS).map((e) => e.id);
      const unknown = cache.current.unknown(ids);
      return unknown.length ? fetchEvents(unknown, signal) : Promise.resolve(null);
    },
    onLoad: (_tile, r) => { if (r) apply(r); },
  });

  const detailed = useCallback((id: string): DetailedEvent | null => {
    const ev = built?.byId.get(id);
    return ev ? { ev, detail: cache.current.get(id) ?? null, missing: cache.current.isMissing(id) } : null;
  }, [built]);

  const move = useCallback((w: Win, p: Preset | null = null) => {
    setWin(w);
    setPreset(p);
  }, []);
  const onWindow = useCallback((w: Win) => move(w), [move]);
  const onOpen = useCallback((t: OpenTarget, el: HTMLElement) => {
    trigger.current = el;
    setSelectedId(t.focusId);
    setOpen(t);
    fetchDetails(t.ids);
  }, [fetchDetails]);
  const select = (id: string) => {
    setSelectedId(id);
    const ev = built?.byId.get(id);
    if (ev && win && span) {
      const end = ev.endMs ?? ev.startMs;
      if (end < win.from || ev.startMs > win.to) move(centerOn(win, ev.startMs, span));
    }
  };
  const close = () => {
    setOpen(null);
    trigger.current?.focus();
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
  const coinList = data?.sources.find((s) => s.source_id === "attention-universe");
  const ledgerRows = (ledger?.ids ?? []).flatMap((id) => {
    const d = detailed(id);
    return d && shownKinds.has(d.ev.kind) ? [d] : [];
  });
  const openItems = open ? open.ids.flatMap((id) => { const d = detailed(id); return d ? [d] : []; }) : [];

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
      {tileNote && (
        <p className="pt-meta" data-testid="pt-tl-tile-note">
          Some event details could not load at {formatWhen(new Date(tileNote.at).toISOString())}; they load when opened.
        </p>
      )}
      {!data || !win || !span || !built ? <p className="pt-meta">Loading the timeline…</p> : (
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
            <LanesView lanes={laneModels} window={win} range={span} width={plotWidth} today={today} selectedId={selectedId}
                       conditions={conditions} conditionsNote={conditionsNote} onOpen={onOpen} interactive reduced={reduced} tier={data.tf} onWindow={onWindow} />
            <div className="pt-tl-minimap-row">
              <span className="pt-tl-minimap-label">Overview</span>
              <TimelineBrushMinimap span={span} window={win} events={built.order} width={plotWidth} onMove={(w) => move(w)} />
            </div>
            {open && openItems.length > 0 && (
              <TimelineInspectorDrawer items={openItems} focusId={open.focusId} onClose={close}
                                       onPick={(id) => { setSelectedId(id); setOpen({ ids: [id], focusId: id }); fetchDetails([id]); }} />
            )}
          </div>
          <TimelineEventLedger rows={ledgerRows} selectedId={selectedId} onSelect={select}
                               pager={ledger ? { page: ledger.page, pages: ledger.pages, onPage: setPage } : undefined} />
        </>
      )}
    </section>
  );
}
