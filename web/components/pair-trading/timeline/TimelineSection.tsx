"use client";

// Timeline view on the Timetable v2 read model (Slices 1b and 2): one stubs request per range, legs, narrative
// filter, "as known on" time or data version (never on a pan, zoom, hover, tier change or layer toggle); the L1
// context layer and the L1b co-movement strip from `/timeline/context` calendar tiles at the tier the window width
// picks (D2-3, D2-13; they replace the Phase 07 conditions lane, D2-10); the ledger from `/timeline/ledger` pages
// (D1b-2); event detail from `/timeline/events`, prefetched per tile and fetched on demand into an LRU cache (10.3).
// This view's URL keys: `tl_from`, `tl_to`, `tl_lanes` (written at most once per 250 ms), `tl_scope`, `tl_ctx`,
// `tl_anchor`, `tl_l1b`, `tl_z_l`, `tl_c_l`, `tl_hedge`, `tl_z_fit`; defaults are left out, and any non-default
// filter shows the "filters on · reset" marker (TT-39). `tl_asof` is the shell's (PT-UI-2a D-P2-4): read from the URL
// on every render through `view-params.ts`, never written here, and its banner is the shell's, which this view tells
// when the share is shown. One polite status region names window, layer, scope, anchor and mode changes (frozen 9.3).
// The web computes no figure.
import { memo, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { useAsofShareShown } from "@/components/pair-trading/shared/AsofControl";
import { useKeyBinding } from "@/components/pair-trading/shared/SectionKeys";
import { useLiveData } from "@/components/screener/LiveProvider";
import { TimelineBrushMinimap } from "@/components/pair-trading/timeline/TimelineBrushMinimap";
import { CONTEXT_NAME, TimelineContextControls, type ContextSettings } from "@/components/pair-trading/timeline/TimelineContextControls";
import { TimelineContextTable } from "@/components/pair-trading/timeline/TimelineContextTable";
import { TimelineEventLedger, type DetailedEvent } from "@/components/pair-trading/timeline/TimelineEventLedger";
import { TimelineInspectorDrawer } from "@/components/pair-trading/timeline/TimelineInspectorDrawer";
import { RETENTION_PHRASE, Timetable, type OpenTarget, type TimetableContext } from "@/components/pair-trading/timeline/Timetable";
import { contextTiles, mergeTiles } from "@/components/pair-trading/timeline/context-tiles";
import { DetailCache } from "@/components/pair-trading/timeline/detail-cache";
import {
  PRESETS, centerOn, isoDate, panWindow, presetWindow, toMs, wideRange, zoomWindow, type Preset, type Win,
} from "@/components/pair-trading/timeline/layout";
import { assembleLanes, buildEvents, decodeStubs } from "@/components/pair-trading/timeline/stubs";
import { tierFor } from "@/lib/pair-trading/timeline-tiers";
import { LANE_LABEL } from "@/components/pair-trading/timeline/types";
import { createUrlWriter, type UrlWriter } from "@/components/pair-trading/timeline/useGesturePipeline";
import { useTileLoader, type Tile } from "@/components/pair-trading/timeline/useTileLoader";
import { JournalTray, studyAllowed, useJournal } from "@/components/pair-trading/shared/JournalTray";
import { permalink, withRange } from "@/lib/pair-trading/permalink";
import { TimelineExportMenu } from "@/components/pair-trading/timeline/TimelineExportMenu";
import { TimelineStudyView } from "@/components/pair-trading/timeline/TimelineStudyView";
import {
  LEDGER_DEFAULT, MAX_EVENT_IDS, STUDY_DEFAULT, getTimeline, getTimelineContext, getTimelineEvents, getTimelineLedger,
  getTimelineStudy, type LedgerOptions, type StudyOptions,
} from "@/lib/api/pair-trading/timeline";
import { usePairSelection } from "@/lib/pair-trading/selection";
import { SOURCE_STATE_PHRASE, formatWhen } from "@/lib/pair-trading/format-value-state";
import { readAsof } from "@/lib/pair-trading/view-params";
import {
  LANE_KINDS, type AlignBy, type EventKind, type EventStudyResponse, type LaneId, type LedgerPage, type LedgerSort,
  type NewsScope, type Orient, type StudyPreset, type StudySubject, type TimelineEventV2, type TimelineEventsResponse,
  type TimelineQuery, type TimelineResponseV2, type TimelineScope, type TimelineTier,
} from "@/lib/types/pair-trading/timeline";
import {
  L1B_KEYS, L1_KEYS, LEG_KEYS, type ContextKey, type ContextQuery, type ContextSeriesResponse, type Hedge, type ZFit,
  type CWindow,
  type ZWindow,
} from "@/lib/types/pair-trading/timeline-context";
import type { ChartHealth } from "@/lib/types/screener";
import { copyText } from "@/lib/pair-trading/clipboard";

const DEFAULT_PRESET: Preset = "90D";
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const FALLBACK_W = 960;
export const CONTEXT_RETRY_MS = 5_000;   // one retry per failed context tile (a cold API can miss the 10 s timeout)
export const STATUS_MS = 500;            // the status region's debounce (frozen 9.3)
const SCOPES: readonly TimelineScope[] = ["all", "legs", "long", "short"];
const SCOPE_LABEL: Readonly<Record<TimelineScope, string>> = { all: "All", legs: "Legs", long: "Long", short: "Short" };
const LanesView = memo(Timetable);

/** The timetable's key map (frozen 9.2) in the section's key list. `t` is a section key; the others act on a focused
 *  mark (the Timetable takes them), so their list entries pass the key through. */
const MARK_KEYS: readonly [string, string][] = [
  ["← →", "Timeline marks: previous or next mark in the sub-row"],
  ["↑ ↓", "Timeline marks: nearest mark in the sub-row above or below, across layers"],
  ["PageUp PageDown", "Timeline marks: first mark of the previous or next layer"],
  ["Home End", "Timeline marks: first or last in the sub-row; with Ctrl, in the timetable"],
  ["[ ]", "Timeline marks: previous or next event in time across rows"],
  ["Enter", "Timeline marks: open the inspector"],
  ["+ − 0", "Timeline marks: zoom in or out at the focused mark; reset"],
  ["Shift+← Shift+→", "Timeline marks: pan a quarter window"],
  ["Shift+A", "Timeline marks: anchor L1 at the focused mark"],
  ["Escape", "Timeline marks: close the inspector, then leave to the control deck"],
];

function TimetableKeys({ onToday, onStudy }: { onToday: () => void; onStudy: () => void }) {
  useKeyBinding({ keys: "t", label: "Timeline: centre on today", run: onToday });
  useKeyBinding({ keys: "s", label: "Timeline: event-aligned view on or off", run: onStudy });
  return <>{MARK_KEYS.map(([keys, label]) => <MarkKey key={keys} keys={keys} label={label} />)}</>;
}

function MarkKey({ keys, label }: { keys: string; label: string }) {
  useKeyBinding({ keys, label, run: () => false });
  return null;
}

/** The view's layers: L1 and L1b (Slice 2) and the three event lanes; every one is on by default. */
export type LayerId = "l1" | "l1b" | Exclude<LaneId, "conditions">;
export const LAYERS: readonly LayerId[] = ["l1", "l1b", "headlines", "governance", "supply"];
const EVENT_LANES: readonly LaneId[] = ["headlines", "governance", "supply"];
const LAYER_LABEL: Readonly<Record<LayerId, string>> = {
  l1: "L1 context", l1b: "L1b co-movement", headlines: LANE_LABEL.headlines, governance: LANE_LABEL.governance,
  supply: LANE_LABEL.supply,
};
const DEFAULT_L1B: ContextKey[] = ["corr"];

export interface TimelineFetchers {
  fetchStudy?: (q: TimelineQuery, opts: StudyOptions, signal?: AbortSignal) => Promise<EventStudyResponse>;
  fetchTimeline?: (q: TimelineQuery, signal?: AbortSignal) => Promise<TimelineResponseV2>;
  fetchEvents?: (ids: readonly string[], signal?: AbortSignal, asof?: string | null) => Promise<TimelineEventsResponse>;
  fetchLedger?: (q: TimelineQuery, page: number, signal?: AbortSignal, opts?: LedgerOptions) => Promise<LedgerPage>;
  fetchContext?: (q: ContextQuery, tile: string, signal?: AbortSignal) => Promise<ContextSeriesResponse>;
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

/** `tl_lanes`: a comma list of layers; an unknown value is dropped, the Phase 07 `conditions` reads as L1. */
export function readLayers(raw: string | null): LayerId[] {
  if (!raw) return [...LAYERS];
  const picked = raw.split(",").map((l) => (l === "conditions" ? "l1" : l)).filter((l): l is LayerId => (LAYERS as readonly string[]).includes(l));
  return picked.length ? LAYERS.filter((l) => picked.includes(l)) : [...LAYERS];
}

function pick<T extends string | number>(raw: string | null, allowed: readonly T[], fallback: T): T {
  const hit = allowed.find((a) => String(a) === raw);
  return hit ?? fallback;
}

/** The view's URL settings: the context keys (D2-11) and the scope; a value outside its closed list is dropped.
 *  `tl_ctx` absent: null (the default follows the legs, Q2). `tl_asof` through `view-params.ts` only. */
export type UrlSettings = {
  ctx: ContextKey | null; scope: TimelineScope; news: NewsScope;
  /** Slice 6: `tl_mode` (lanes or the event-aligned view), `tl_align`, `tl_orient`, `tl_study_h`, `tl_subject`,
   *  `tl_span_h` (6 to 168 hours, default 48). */
  mode: "lanes" | "study"; align: AlignBy; orient: Orient; studyH: StudyPreset; subject: StudySubject; spanH: number;
} & Omit<ContextSettings, "ctx">;
const SPAN_H_DEFAULT = 48;

export function readSettings(p: { get(k: string): string | null }): UrlSettings {
  const ctx = p.get("tl_ctx");
  const strip = (p.get("tl_l1b") ?? "").split(",").filter((k): k is ContextKey => L1B_KEYS.includes(k as ContextKey)).slice(0, 3);
  const anchor = p.get("tl_anchor");
  const spanH = Number(p.get("tl_span_h"));
  return {
    ctx: L1_KEYS.includes(ctx as ContextKey) ? ctx as ContextKey : null,
    scope: pick<TimelineScope>(p.get("tl_scope"), SCOPES, "all"),
    mode: pick<"lanes" | "study">(p.get("tl_mode"), ["lanes", "study"], "lanes"),
    align: pick<AlignBy>(p.get("tl_align"), ["effective_at", "known_at", "announced_at"], "effective_at"),
    orient: pick<Orient>(p.get("tl_orient"), ["long_minus_short", "event_leg_minus_other"], "long_minus_short"),
    studyH: pick<StudyPreset>(p.get("tl_study_h"), ["24h_72h", "7d_14d", "14d_30d"], "7d_14d"),
    subject: pick<StudySubject>(p.get("tl_subject"), ["pair", "coin"], "pair"),
    spanH: Number.isInteger(spanH) && spanH >= 6 && spanH <= 168 ? spanH : SPAN_H_DEFAULT,
    news: pick<NewsScope>(p.get("tl_news"), ["legs", "all"], "legs"),
    l1b: strip.length ? L1B_KEYS.filter((k) => strip.includes(k)) : DEFAULT_L1B,
    anchor: anchor && anchor.length <= 40 ? anchor : null,
    zL: pick<ZWindow>(p.get("tl_z_l"), [20, 60, 90], 60),
    cL: pick<CWindow>(p.get("tl_c_l"), [20, 60], 20),
    hedge: pick<Hedge>(p.get("tl_hedge"), ["unit", "ols"], "unit"),
    zFit: pick<ZFit>(p.get("tl_z_fit"), ["same", "prior"], "same"),
  };
}

/** Every filter key with its URL value; null is the default (left out of the URL, and not a filter that is on). */
export function filterParams(layers: readonly LayerId[], s: UrlSettings): [string, string | null][] {
  return [
    ["tl_lanes", layers.length === LAYERS.length ? null : layers.join(",")],
    ["tl_scope", s.scope === "all" ? null : s.scope],
    ["tl_news", s.news === "legs" ? null : s.news],
    ["tl_ctx", s.ctx],
    ["tl_anchor", s.anchor],
    ["tl_l1b", s.l1b.join(",") === DEFAULT_L1B.join(",") ? null : s.l1b.join(",")],
    ["tl_z_l", s.zL === 60 ? null : String(s.zL)],
    ["tl_c_l", s.cL === 20 ? null : String(s.cL)],
    ["tl_hedge", s.hedge === "unit" ? null : s.hedge],
    ["tl_z_fit", s.zFit === "same" ? null : s.zFit],
    ["tl_mode", s.mode === "lanes" ? null : s.mode],
    ["tl_align", s.align === "effective_at" ? null : s.align],
    ["tl_orient", s.orient === "long_minus_short" ? null : s.orient],
    ["tl_study_h", s.studyH === "7d_14d" ? null : s.studyH],
    ["tl_subject", s.subject === "pair" ? null : s.subject],
    ["tl_span_h", s.spanH === SPAN_H_DEFAULT ? null : String(s.spanH)],
  ];
}

interface UrlState {
  win: Win;
  layers: LayerId[];
  s: UrlSettings;
}

function writeUrl({ win, layers, s }: UrlState) {
  const u = new URL(window.location.href);
  const q = u.searchParams;
  q.set("tl_from", isoDate(win.from));
  q.set("tl_to", isoDate(win.to));
  for (const [k, v] of filterParams(layers, s)) {
    if (v === null) q.delete(k);
    else q.set(k, v);
  }
  // `tl_asof` stays as the shell wrote it: the writer starts from the current URL and leaves the key alone.
  window.history.replaceState(window.history.state, "", `${u.pathname}?${q.toString()}`);
}

/** The window-linked ledger waits this long after the window's days change before it asks (a pan crosses many days). */
const LEDGER_PAUSE_MS = 250;
const utcDay = (ms: number) => new Date(ms).toISOString().slice(0, 10);
const isAbort = (err: unknown) => err instanceof Error && err.name === "AbortError";
const message = (err: unknown) => (err instanceof Error ? err.message : String(err));

/** Wait `ms`, or reject at once when `signal` aborts. (Executor form: `Promise.withResolvers` is newer than the
 *  browsers this page supports.) */
function pause(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    const t = setTimeout(resolve, ms);
    signal.addEventListener("abort", () => {
      clearTimeout(t);
      reject(new DOMException("aborted", "AbortError"));
    }, { once: true });
  });
}

/** The worst `chart_health` of the loaded tiles (a failed or stale tile marks only its layer, frozen 3.2 rule 5). */
function worstHealth(tiles: readonly ContextSeriesResponse[]): ChartHealth | null {
  const order = ["unavailable", "stale", "warning", "insufficient", "current"];
  let worst: ChartHealth | null = null;
  for (const t of tiles) {
    const h = t.chart_health;
    if (h && (!worst || order.indexOf(String(h.state)) < order.indexOf(String(worst.state)))) worst = h;
  }
  return worst;
}

export function TimelineSection({
  fetchTimeline = getTimeline, fetchEvents = getTimelineEvents, fetchLedger = getTimelineLedger,
  fetchContext = getTimelineContext, fetchStudy = getTimelineStudy,
}: TimelineSectionProps) {
  const { selection } = usePairSelection();
  const params = useSearchParams();
  const initial = useRef({ from: params.get("tl_from"), to: params.get("tl_to"), lanes: params.get("tl_lanes") });
  const { dataVersion } = useLiveData();
  const reduced = useReducedMotion();
  const [setPlot, measured] = useElementWidth(FALLBACK_W + 168);

  const [layers, setLayers] = useState<LayerId[]>(() => readLayers(initial.current.lanes));
  const [settingsUrl, setSettingsUrl] = useState(() => readSettings(params));
  const [data, setData] = useState<TimelineResponseV2 | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [win, setWin] = useState<Win | null>(null);
  const [preset, setPreset] = useState<Preset | null>(DEFAULT_PRESET);
  // The widest query range (TT-72): asked for once, when 1Y is chosen or the URL window starts before the default
  // range; a preset picked while it loads is applied when it arrives.
  const [wide, setWide] = useState<{ start: string; end: string } | null>(null);
  const pendingPreset = useRef<Preset | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [open, setOpen] = useState<OpenTarget | null>(null);
  const [ledger, setLedger] = useState<LedgerPage | null>(null);
  const [page, setPage] = useState(1);
  // Ledger (frozen 7.3, TT-47): the visible window by default, or the whole query range; sort and facets on the server.
  const [ledgerWhole, setLedgerWhole] = useState(false);
  const [ledgerOpts, setLedgerOpts] = useState<LedgerOptions>(LEDGER_DEFAULT);
  const [detailTick, setDetailTick] = useState(0);
  const [refetchGen, setRefetchGen] = useState(0);
  const [tileTick, setTileTick] = useState(0);
  const [contextError, setContextError] = useState<string | null>(null);
  const cache = useRef(new DetailCache<TimelineEventV2>());
  const tiles = useRef(new Map<string, ContextSeriesResponse>());
  const trigger = useRef<HTMLElement | null>(null);
  const dataRef = useRef<TimelineResponseV2 | null>(null);
  const cursorClose = useRef<number | null>(null);
  dataRef.current = data;

  const asof = readAsof(params).asof;
  const hasLegs = Boolean(selection.long && selection.short);
  // Q2: pair-ratio with both legs, else BTC against its average; a leg series without legs falls back to it.
  const ctx: ContextKey = settingsUrl.ctx && (hasLegs || !LEG_KEYS.includes(settingsUrl.ctx)) ? settingsUrl.ctx
    : hasLegs ? "pair-ratio" : "btc-vs-average";
  const settings: ContextSettings = { ...settingsUrl, ctx };

  const narrKey = selection.narr.join(",");
  // `tl_scope` needs both legs (the server answers 422 without them): without legs the view shows All.
  const scope: TimelineScope = hasLegs ? settingsUrl.scope : "all";
  const news = settingsUrl.news;
  const spanH = settingsUrl.spanH;
  const query = useMemo<TimelineQuery>(() => ({ long: selection.long, short: selection.short, narr: selection.narr, asof,
                                                scope, news, span_h: spanH, ...wide }),
  // eslint-disable-next-line react-hooks/exhaustive-deps -- the key string carries the narrative list
  [selection.long, selection.short, narrKey, asof, scope, news, spanH, wide]);

  // One stubs request per range, legs, narrative filter, "as known on" time or data version; a superseded one aborts.
  useEffect(() => {
    const ctl = new AbortController();
    fetchTimeline(query, ctl.signal)
      .then((d) => {
        if (ctl.signal.aborted) return;
        if (dataRef.current?.snapshot_gen !== d.snapshot_gen || dataRef.current?.asof !== d.asof) cache.current.clear();
        setData(d);
        setError(null);
      })
      .catch((err: unknown) => { if (!ctl.signal.aborted && !isAbort(err)) setError(message(err)); });
    return () => ctl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- fetchTimeline is a fixed dependency of the mount
  }, [query, dataVersion, refetchGen]);

  const sourceLabel = useCallback((id: string) => data?.sources.find((s) => s.source_id === id)?.label ?? id, [data]);
  const built = useMemo(() => (data ? buildEvents(data, decodeStubs(data), sourceLabel) : null), [data, sourceLabel]);
  const eventLanes = useMemo(() => EVENT_LANES.filter((l) => layers.includes(l as LayerId)), [layers]);
  const laneModels = useMemo(() => (data && built ? assembleLanes(data, built, eventLanes, sourceLabel) : []),
                              [data, built, eventLanes, sourceLabel]);
  const shownKinds = useMemo(() => new Set<EventKind>(eventLanes.flatMap((l) => LANE_KINDS[l])), [eventLanes]);
  const span = useMemo<Win | null>(() => (data ? { from: toMs(data.range.start), to: toMs(data.range.end, true) } : null),
                                     [data]);
  const today = data ? toMs(data.generated_at.slice(0, 10)) : 0;
  const retainedFrom = data ? toMs(data.headlines_retained_from) : null;

  useEffect(() => {
    if (!span || !data) return;
    const wideLoaded = wide !== null && data.range.start === wide.start;
    if (pendingPreset.current && wideLoaded) {
      const p = pendingPreset.current;
      pendingPreset.current = null;
      setWin(presetWindow(p, today, span));
      setPreset(p);
      return;
    }
    if (win) return;
    const { from, to } = initial.current;
    if (from && DATE_RE.test(from) && toMs(from) < span.from && data.range.default && !wide) {
      setWide(wideRange(today, data.range.max_days));          // the URL window starts before the default range
      return;
    }
    if (wide && !wideLoaded) return;                           // the wide range is on its way
    // A URL window is clamped to the data span; one that does not overlap it (or is not a date pair) is ignored.
    const asked = from && to && DATE_RE.test(from) && DATE_RE.test(to)
      ? { from: Math.max(span.from, toMs(from)), to: Math.min(span.to, toMs(to, true)) } : null;
    if (asked && asked.from < asked.to) {
      setWin(asked);
      setPreset(null);
    } else {
      setWin(presetWindow(DEFAULT_PRESET, today, span));
    }
  }, [span, data, win, today, wide]);
  const pickPreset = (p: Preset) => {
    if (!span || !data) return;
    if (p === "1Y" && data.range.default && !wide) {
      pendingPreset.current = p;
      setWide(wideRange(today, data.range.max_days));
      return;
    }
    move(presetWindow(p, today, span), p);
  };

  // The context tier follows the committed window with hysteresis (D2-13); the stubs carry every tier's bit (D2-4).
  const tierRef = useRef<TimelineTier | null>(null);
  const tier: TimelineTier = win ? tierFor(win.to - win.from, tierRef.current) : "1d";
  tierRef.current = win ? tier : tierRef.current;

  const url = useRef<UrlWriter<UrlState> | null>(null);
  useEffect(() => {
    url.current = createUrlWriter(writeUrl);
    return () => url.current?.cancel();
  }, []);
  useEffect(() => {
    if (win) url.current?.push({ win, layers, s: settingsUrl });
  }, [win, layers, settingsUrl]);
  const change = useCallback((next: Partial<UrlSettings>) => {
    setSettingsUrl((cur) => ({ ...cur, ...next }));
  }, []);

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
      fetchEvents(unknown.slice(i, i + MAX_EVENT_IDS), undefined, asof).then(apply, () => undefined);
    }
  }, [fetchEvents, apply, asof]);

  // Ledger: one server page (100 ids) over the visible window's UTC days (or the whole range), in the server's order;
  // its details fetched for the page. A window move re-asks only when its days change, after a short pause.
  // A window that covers the whole query range asks as the stubs do, so the two id sets cannot differ.
  const covers = Boolean(win && span && win.from <= span.from && win.to >= span.to);
  const winDays = win && !ledgerWhole && !covers ? `${utcDay(win.from)}|${utcDay(win.to - 1)}` : null;
  const ledgerShown = useRef(false);                                   // the first page is asked at once
  ledgerShown.current = ledger !== null;
  const ledgerQuery = useMemo<TimelineQuery>(() => {
    if (!winDays) return query;
    const [start, end] = winDays.split("|");
    return { ...query, start, end };
  }, [query, winDays]);
  // Slice 6: the footprint columns sort with the view's alignment and orientation (TT-48).
  const ledgerAsked = useMemo<LedgerOptions>(() => ({ ...ledgerOpts, align_by: settingsUrl.align,
                                                      orient: settingsUrl.orient }),
                                             [ledgerOpts, settingsUrl.align, settingsUrl.orient]);
  useEffect(() => setPage(1), [data, ledgerQuery, ledgerAsked]);
  useEffect(() => {
    if (!data) return;
    const ctl = new AbortController();
    const t = setTimeout(() => {
      fetchLedger(ledgerQuery, page, ctl.signal, ledgerAsked)
        .then((p) => {
          if (ctl.signal.aborted) return;
          setLedger(p);
          fetchDetails(p.ids);
        })
        .catch(() => undefined);
    }, winDays && ledgerShown.current ? LEDGER_PAUSE_MS : 0);
    return () => { clearTimeout(t); ctl.abort(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- fetchLedger is a fixed dependency of the mount
  }, [data, page, ledgerQuery, ledgerAsked]);
  // The event-aligned view's cohort is the ledger's selection (frozen 5.4): same range, filters and facets.
  const [studyFlags, setStudyFlags] = useState({ include_day: false, known_after: false });
  const studyOptions = useMemo<StudyOptions>(() => ({
    ...STUDY_DEFAULT, subject: settingsUrl.subject, preset: settingsUrl.studyH, align_by: settingsUrl.align,
    orient: settingsUrl.orient, facets: ledgerOpts.facets, ...studyFlags,
  }), [settingsUrl.subject, settingsUrl.studyH, settingsUrl.align, settingsUrl.orient, ledgerOpts.facets, studyFlags]);
  const onStudyOptions = useCallback((next: Partial<StudyOptions>) => {
    const { subject, preset: studyH, align_by: align, orient, include_day, known_after } = next;
    if (include_day !== undefined || known_after !== undefined) {
      setStudyFlags((f) => ({ include_day: include_day ?? f.include_day, known_after: known_after ?? f.known_after }));
    }
    setSettingsUrl((cur) => ({ ...cur, ...(subject ? { subject } : {}), ...(studyH ? { studyH } : {}),
                                ...(align ? { align } : {}), ...(orient ? { orient } : {}) }));
  }, []);
  // Research journal (UI 8.4): pre-registration gate and look counting for the event-aligned view.
  const journal = useJournal();
  const [copied, setCopied] = useState<{ link: string; ok: boolean } | null>(null);
  const [skippedPrereg, setSkippedPrereg] = useState(false);
  const studyShown = settingsUrl.mode === "study" && studyAllowed(journal, skippedPrereg);
  const lookKey = JSON.stringify({ q: ledgerQuery, o: studyOptions });
  const journalOpenId = journal.open?.id ?? null;
  const hasQuestion = Boolean(journal.open?.question.trim());
  useEffect(() => {
    if (studyShown && journalOpenId) void journal.logLook(JSON.parse(lookKey), "timeline-study", hasQuestion && !skippedPrereg);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- one look per distinct definition while an entry is open
  }, [studyShown, journalOpenId, lookKey]);
  const onLedgerSort = useCallback((sort: LedgerSort) => setLedgerOpts((o) => (
    { ...o, sort, dir: o.sort === sort && o.dir === "asc" ? "desc" : "asc" })), []);
  const onLedgerFacet = useCallback((f: string) => setLedgerOpts((o) => (
    { ...o, facets: o.facets.includes(f) ? o.facets.filter((x) => x !== f) : [...o.facets, f] })), []);

  // Event-detail tiles (D1b-6): each tile's first 200 ids in stub order are prefetched; the rest load on demand.
  const tileNote = useTileLoader<TimelineEventsResponse | null>({
    window: win ?? { from: 0, to: 1 }, range: span ?? { from: 0, to: 1 }, dataKey: data ? `${data.snapshot_gen}:${data.asof}` : "",
    enabled: Boolean(data && win && span && built),
    load: (tile: Tile, signal) => {
      const ids = built!.order.filter((e) => e.startMs >= tile.from && e.startMs < tile.to).slice(0, MAX_EVENT_IDS).map((e) => e.id);
      const unknown = cache.current.unknown(ids);
      return unknown.length ? fetchEvents(unknown, signal, asof) : Promise.resolve(null);
    },
    onLoad: (_tile, r) => { if (r) apply(r); },
  });

  // Context tiles (D2-3, D2-15): calendar tiles at the current tier, keyed by tier, tile, channels, anchor, legs, z_l,
  // c_l, hedge, z_fit and asof. Every tile carries the L1 series and the L1b channels even while a layer is hidden, so a
  // layer toggle never requests. A failed tile is retried once after 5 s; loaded tiles stay with a dated note.
  const channels = useMemo(() => [ctx, ...settings.l1b.filter((k) => k !== ctx)], [ctx, settings.l1b]);
  const ctxQuery = useMemo<ContextQuery>(() => ({
    channels, tf: tier, anchor: settings.anchor, long: selection.long, short: selection.short, z_l: settings.zL,
    c_l: settings.cL, hedge: settings.hedge, z_fit: settings.zFit, asof,
  }), [channels, tier, settings.anchor, selection.long, selection.short, settings.zL, settings.cL, settings.hedge, settings.zFit, asof]);
  const ctxKey = `${JSON.stringify(ctxQuery)}:${dataVersion}`;
  useEffect(() => {
    tiles.current = new Map();
    setContextError(null);
    setTileTick((t) => t + 1);
  }, [ctxKey]);
  const ctxNote = useTileLoader<ContextSeriesResponse>({
    window: win ?? { from: 0, to: 1 }, range: span ?? { from: 0, to: 1 }, dataKey: ctxKey,
    enabled: Boolean(win && span),
    tilesFor: (from, to, range) => contextTiles(from, to, range, ctxQuery.tf),
    load: (tile: Tile, signal) => fetchContext(ctxQuery, tile.id!, signal).catch((err: unknown) => {
      if (signal.aborted || isAbort(err)) throw err;
      return pause(CONTEXT_RETRY_MS, signal).then(() => fetchContext(ctxQuery, tile.id!, signal));
    }),
    onLoad: (tile, r) => {
      tiles.current.set(tile.id!, r);
      setTileTick((t) => t + 1);
    },
  });
  useEffect(() => { if (ctxNote) setContextError(ctxNote.message); }, [ctxNote]);
  const loaded = useMemo(() => [...tiles.current.values()],
  // eslint-disable-next-line react-hooks/exhaustive-deps -- the tick marks a new tile
  [tileTick]);
  const merged = useMemo(() => mergeTiles(loaded), [loaded]);
  const l1 = merged.get(ctx) ?? null;
  const strip = useMemo(() => settings.l1b.flatMap((k) => merged.get(k) ?? []), [merged, settings.l1b]);
  const anchorShown = loaded[0]?.anchor_resolved.instant ?? null;
  const newestClose = loaded.reduce<string | null>((m, t) => (t.newest_close && (!m || t.newest_close > m) ? t.newest_close : m), null);
  const onCursor = useCallback((t: number | null) => { if (t !== null) cursorClose.current = t; }, []);
  const anchorAtCursor = useCallback(() => {
    if (cursorClose.current !== null) change({ anchor: `${new Date(cursorClose.current).toISOString().slice(0, 16)}Z` });
  }, [change]);
  const context = useMemo<TimetableContext>(() => ({
    l1, l1b: strip, showL1: layers.includes("l1"), showL1b: layers.includes("l1b"),
    health: worstHealth(loaded), stripHealth: worstHealth(loaded), asOf: loaded.at(-1)?.generated_at ?? null,
    newestClose, title: `${CONTEXT_NAME[ctx]} (loading)`, onCursor, onAnchorCursor: anchorAtCursor,
  }), [l1, strip, layers, loaded, newestClose, ctx, onCursor, anchorAtCursor]);

  // A vote's published state word for its label (frozen 3.6), from the detail cache; it changes when details load.
  const stateOf = useCallback((id: string) => cache.current.get(id)?.detail?.source_state ?? null,
  // eslint-disable-next-line react-hooks/exhaustive-deps -- detailTick marks a cache change
  [detailTick]);
  const detailed = useCallback((id: string): DetailedEvent | null => {
    const ev = built?.byId.get(id);
    return ev ? { ev, detail: cache.current.get(id) ?? null, missing: cache.current.isMissing(id) } : null;
  }, [built]);

  const move = useCallback((w: Win, p: Preset | null = null) => {
    setWin(w);
    setPreset(p);
  }, []);
  const onWindow = useCallback((w: Win) => move(w), [move]);
  // The key map's actions on a focused mark (frozen 9.6, TT-35): Shift+A anchors at the mark, 0 resets, Escape leaves
  // to the control deck (its pressed preset, else its first button).
  const toolbar = useRef<HTMLDivElement | null>(null);
  const onKeyAnchor = useCallback((ms: number) => change({ anchor: `${new Date(ms).toISOString().slice(0, 16)}Z` }), [change]);
  const onKeyReset = useCallback(() => {
    if (span) move(presetWindow(DEFAULT_PRESET, today, span), DEFAULT_PRESET);
  }, [move, span, today]);
  const onLeave = useCallback(() => {
    const deck = toolbar.current;
    (deck?.querySelector<HTMLElement>("button[aria-pressed='true']") ?? deck?.querySelector<HTMLElement>("button"))?.focus();
  }, []);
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
  // The polite status region (frozen 9.3, TT-36): what changed since the last announcement, latest per topic, said
  // once the changes settle for STATUS_MS.
  const [status, setStatus] = useState("");
  const said = useRef<Record<string, string | null> | null>(null);
  const pendingSay = useRef(new Map<string, string>());
  const sayTimer = useRef<number | undefined>(undefined);
  const say = useCallback((topic: string, text: string) => {
    pendingSay.current.set(topic, text);
    window.clearTimeout(sayTimer.current);
    sayTimer.current = window.setTimeout(() => {
      setStatus([...pendingSay.current.values()].join(". "));
      pendingSay.current.clear();
    }, STATUS_MS);
  }, []);
  useEffect(() => () => window.clearTimeout(sayTimer.current), []);
  const windowText = win ? `${isoDate(win.from)} to ${isoDate(win.to)}` : null;
  // The window on screen, pinned into permalinks and journal entries when the URL leaves it to the default (UI-39).
  const shownRange = win ? { from: isoDate(win.from), to: isoDate(win.to) } : null;
  const layerText = layers.map((l) => LAYER_LABEL[l]).join(", ");
  useEffect(() => {
    if (!windowText) return;
    const now = { window: windowText, layers: layerText, scope, anchor: settingsUrl.anchor, mode: CONTEXT_NAME[ctx] };
    const prev = said.current;
    said.current = now;
    if (!prev) return;
    if (prev.window !== now.window) say("window", `Window ${now.window}`);
    if (prev.layers !== now.layers) say("layers", `Layers: ${now.layers}`);
    if (prev.scope !== now.scope) say("scope", `Scope: ${SCOPE_LABEL[scope]}`);
    if (prev.anchor !== now.anchor) say("anchor", now.anchor ? `Anchor ${now.anchor}` : "Anchor cleared");
    if (prev.mode !== now.mode) say("mode", `L1 shows ${now.mode}`);
  }, [windowText, layerText, scope, settingsUrl.anchor, ctx, say]);
  const close = () => {
    setOpen(null);
    say("inspector", "Inspector closed");
    // The mark that opened it, or the same mark drawn again: a row that left the drawn rows while the inspector was
    // open mounts a new button on its return (19-12-26), and focus on the old one would fall to the page.
    const el = trigger.current;
    const id = el?.dataset.testid;
    (el?.isConnected ? el : id ? document.querySelector<HTMLElement>(`[data-testid="${CSS.escape(id)}"]`) : null)?.focus();
  };
  const toggleLayer = (l: LayerId) => {
    setLayers((cur) => {
      const next = cur.includes(l) ? cur.filter((x) => x !== l) : LAYERS.filter((x) => x === l || cur.includes(x));
      return next.length ? next : cur;
    });
  };
  const filtersOn = filterParams(layers, settingsUrl).some(([, v]) => v !== null);
  const resetFilters = () => {
    setLayers([...LAYERS]);
    setSettingsUrl(readSettings(new URLSearchParams()));
  };
  const shareShown = (layers.includes("l1") && ctx === "share-above-average")
    || (layers.includes("l1b") && settings.l1b.includes("share-above-average"));
  useAsofShareShown(shareShown);

  if (error && !data) {
    return (
      <section className="pt-timeline" data-testid="pt-timeline">
        <p className="pt-tl-error" data-testid="pt-tl-error">Timeline unavailable: {error}</p>
      </section>
    );
  }
  // Under 640 px the label column narrows so labels and plot both fit the stage (no lane name cut at 375 px).
  const narrow = measured < 640;
  const labelWidth = narrow ? 112 : 168;
  const plotWidth = Math.max(narrow ? 200 : 320, measured - labelWidth);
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
      {contextError && (
        <p className="pt-meta" data-testid="pt-tl-ctx-note">
          Some context tiles could not load{ctxNote ? ` at ${formatWhen(new Date(ctxNote.at).toISOString())}` : ""}: {contextError}
        </p>
      )}
      {!data || !win || !span || !built ? <p className="pt-meta">Loading the timeline…</p> : (
        <>
          {c && (
            <p className="pt-meta" data-testid="pt-tl-counts">
              <strong>{c.coins_shown}</strong> coins shown, {c.coins_with_schedule_nothing_in_range} with a schedule but nothing in
              range, {c.coins_without_schedule_source} with no schedule source
              {c.coins_schedule_source_unavailable ? `, ${c.coins_schedule_source_unavailable} with the schedule source unavailable` : ""}
              {c.hidden_by_filter ? `, ${c.hidden_by_filter} hidden by the narrative filter` : ""}, of {c.total}.
              {" "}<span data-testid="pt-tl-retention-note">Headlines and governance: {RETENTION_PHRASE} (kept from {formatWhen(data.headlines_retained_from)}).</span>
            </p>
          )}
          {data.families.some((f) => f.family === "news" && f.drawn === "none") && (
            <p className="pt-meta" data-testid="pt-tl-news-note">
              News is drawn for the chosen legs only: choose both legs, or turn on news for all coins.
            </p>
          )}
          {coinList && coinList.state !== "ok" && coinList.state !== "stale" && (
            <p className="pt-meta" data-testid="pt-tl-coin-list">
              Coin list {SOURCE_STATE_PHRASE[coinList.state]}
              {coinList.unavailable_since ? ` since ${formatWhen(coinList.unavailable_since)}` : ""}: no coin rows.
            </p>
          )}
          <TimetableKeys onToday={() => move(centerOn(win, today, span))}
                         onStudy={() => change({ mode: settingsUrl.mode === "study" ? "lanes" : "study" })} />
          <div className="pt-tl-toolbar" role="toolbar" aria-label="Timeline window" ref={toolbar}>
            <div role="group" aria-label="Scope" className="pt-tl-seg" data-testid="pt-tl-scope">
              {SCOPES.map((s) => (
                <button key={s} type="button" aria-pressed={scope === s} data-testid={`pt-tl-scope-${s}`} aria-label={`Scope: ${SCOPE_LABEL[s]}`}
                        disabled={s !== "all" && !hasLegs} aria-describedby={s !== "all" && !hasLegs ? "pt-tl-scope-why" : undefined}
                        onClick={() => change({ scope: s })}>
                  {SCOPE_LABEL[s]}
                </button>
              ))}
            </div>
            {!hasLegs && <span className="pt-meta" id="pt-tl-scope-why" data-testid="pt-tl-scope-why">Legs, Long and Short: choose both legs</span>}
            <button type="button" className="pt-tl-chip" data-testid="pt-tl-news-all" aria-pressed={news === "all"}
                    onClick={() => change({ news: news === "all" ? "legs" : "all" })}>
              News for all coins
            </button>
            <div role="group" aria-label="Window presets" className="pt-tl-seg">
              {PRESETS.map((p) => (
                <button key={p} type="button" aria-pressed={preset === p} onClick={() => pickPreset(p)}>{p}</button>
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
            <span className="pt-meta" data-testid="pt-tl-tier">context at {tier} bars</span>
            <div role="group" aria-label="Layers" className="pt-tl-lanes-filter">
              {LAYERS.map((l) => (
                <button key={l} type="button" className="pt-tl-chip" data-testid={`pt-tl-layer-${l}`} aria-pressed={layers.includes(l)}
                        onClick={() => toggleLayer(l)}>
                  {LAYER_LABEL[l]}
                </button>
              ))}
            </div>
            <button type="button" className="pt-tl-chip" data-testid="pt-tl-mode-study" aria-pressed={settingsUrl.mode === "study"}
                    aria-keyshortcuts="s" onClick={() => change({ mode: settingsUrl.mode === "study" ? "lanes" : "study" })}>
              Event-aligned view
            </button>
            <label className="pt-tl-chip">
              Spans within{" "}
              <select data-testid="pt-tl-span-h" value={spanH} onChange={(e) => change({ spanH: Number(e.target.value) })}>
                {[6, 12, 24, 48, 72, 168].map((h) => <option key={h} value={h}>±{h} h</option>)}
              </select>
            </label>
            {filtersOn && (
              <button type="button" className="pt-tl-filters" data-testid="pt-tl-filters-reset" onClick={resetFilters}>
                filters on · reset
              </button>
            )}
          </div>
          <TimelineExportMenu query={query} tf={tier} alignBy={settingsUrl.align} orient={settingsUrl.orient}
                              hedge={settings.hedge} zFit={settings.zFit} anchor={settings.anchor} preset={settingsUrl.studyH} />
          <TimelineContextControls settings={settings} hasLegs={hasLegs} anchorShown={anchorShown} onChange={change} />
          <ul className="pt-tl-legend" aria-label="How to read the marks">
            <li><span className="pt-tl-key pt-tl-key--diamond" aria-hidden="true" />unlock (size on a fixed scale, {data.draw_scale_limits.lower_pct}% to {data.draw_scale_limits.upper_pct}% of circulating supply)</li>
            <li><span className="pt-tl-key pt-tl-key--circle" aria-hidden="true" />listing</li>
            <li><span className="pt-tl-key pt-tl-key--square" aria-hidden="true" />delisting</li>
            <li><span className="pt-tl-key pt-tl-key--bar" aria-hidden="true" />governance vote period</li>
            <li><span className="pt-tl-key pt-tl-key--tick" aria-hidden="true" />market-wide notice</li>
            <li><span className="pt-tl-key pt-tl-key--tick-round" aria-hidden="true" />official notice</li>
            <li><span className="pt-tl-key pt-tl-key--dot" aria-hidden="true" />news</li>
            <li><span className="pt-tl-key pt-tl-key--hexagon" aria-hidden="true" />protocol release</li>
            <li><span className="pt-tl-key pt-tl-key--ring" aria-hidden="true" />security advisory</li>
            <li><span className="pt-tl-key pt-tl-key--bar" aria-hidden="true" />service incident period (an arrow: no end stated yet)</li>
            <li><span className="pt-tl-key pt-tl-key--diamond-stem" aria-hidden="true" />one-off unlock on its cliff stem; a band: a stated emission rate</li>
            <li><span className="pt-tl-key pt-tl-key--bracket" aria-hidden="true" />month or quarter date</li>
            <li><span className="pt-tl-key pt-tl-key--filled" aria-hidden="true" />observed · <span className="pt-tl-key pt-tl-key--solid" aria-hidden="true" />scheduled · <span className="pt-tl-key pt-tl-key--dashed" aria-hidden="true" />announced</li>
            <li><span className="pt-tl-key pt-tl-key--gap" aria-hidden="true" />not covered (named, never 0)</li>
            <li>each L1 and L1b point is the close of its bar</li>
          </ul>
          {settingsUrl.mode === "study" && !studyShown && (
            <div className="pt-meta" data-testid="pt-tl-study-prereg">
              Pre-registration is on: write the open entry's question first (Research journal, below the ledger).{" "}
              <button type="button" data-testid="pt-tl-study-skip" onClick={() => setSkippedPrereg(true)}>
                View without pre-registering
              </button>
            </div>
          )}
          {studyShown && (
            <TimelineStudyView query={ledgerQuery} hasLegs={hasLegs} options={studyOptions} onOptions={onStudyOptions}
                               fetchStudy={fetchStudy} />
          )}
          <div className="pt-tl-stage" data-board-surface="comparison" ref={setPlot} hidden={settingsUrl.mode === "study"}>
            <LanesView lanes={laneModels} window={win} range={span} width={plotWidth} labelWidth={labelWidth} today={today}
                       selectedId={selectedId}
                       context={context} onOpen={onOpen} interactive reduced={reduced} tier={tier} onWindow={onWindow}
                       onAnchor={onKeyAnchor} onReset={onKeyReset} onLeave={onLeave} retainedFrom={retainedFrom}
                       emission={data.emission_segments} planned={data.planned} stateOf={stateOf}
                       spans={data.spans} spanH={data.span_h ?? spanH} />
            <div className="pt-tl-minimap-row" style={{ gridTemplateColumns: `${labelWidth}px auto` }}>
              <span className="pt-tl-minimap-label">Overview</span>
              <TimelineBrushMinimap span={span} window={win} events={built.order} width={plotWidth} onMove={(w) => move(w)}
                                    context={l1} />
            </div>
            {open && openItems.length > 0 && (
              <TimelineInspectorDrawer items={openItems} focusId={open.focusId} onClose={close}
                                       onPick={(id) => { setSelectedId(id); setOpen({ ids: [id], focusId: id }); fetchDetails([id]); }}
                                       onAnchor={(instant) => change({ anchor: instant })} />
            )}
          </div>
          {layers.includes("l1") && (
            <TimelineContextTable l1={l1} l1b={layers.includes("l1b") ? strip : []} window={win}
                                  anchorMs={anchorShown && (ctx === "pair-ratio" || ctx === "leg-changes") ? Date.parse(anchorShown) : null} />
          )}
          <TimelineEventLedger rows={ledgerRows} selectedId={selectedId} onSelect={select}
                               loading={ledger === null || ledger.ids.some((id) => !detailed(id))}
                               pager={ledger ? { page: ledger.page, pages: ledger.pages, onPage: setPage } : undefined}
                               controls={ledger ? {
                                 whole: ledgerWhole, onWhole: setLedgerWhole, shown: ledger.total, ofTotal: built.order.length,
                                 sort: ledgerOpts.sort, dir: ledgerOpts.dir, onSort: onLedgerSort,
                                 facetCounts: ledger.facet_counts, facets: ledgerOpts.facets, onFacet: onLedgerFacet,
                                 footprint: {
                                   hasLegs, alignBy: settingsUrl.align, orient: settingsUrl.orient,
                                   onAlign: (a) => change({ align: a }), onOrient: (o) => change({ orient: o }),
                                   values: ledger.sort_values ?? null,
                                 },
                               } : undefined} />
          {/* Below the ledger: the plot keeps its place at the top of the page (the lanes mount rows by viewport). */}
          <p className="pt-meta" data-testid="pt-tl-permalink">
            <button type="button" data-testid="pt-tl-permalink-copy" onClick={() => {
              const link = permalink(window.location.href, new Date(), shownRange);
              void copyText(link).then((ok) => setCopied({ link, ok }));
            }}>Copy permalink</button>
            {copied && <> {copied.ok ? "Copied:" : "Copy this link:"} <span data-testid="pt-tl-permalink-link">{copied.link}</span></>}
            {" "}· index as of {data.index_as_of}. Events and unlock revisions replay exactly as known; a bar corrected
            later shows its current value. For a bit-for-bit record, export the view and keep its hash.
          </p>
          <JournalTray journal={journal} viewUrl={typeof window !== "undefined" ? withRange(window.location.href, shownRange) : ""}
                       asof={asof}
                       indexAsOf={data.index_as_of} />
        </>
      )}
      <p role="status" aria-live="polite" className="visually-hidden" data-testid="pt-tl-status">{status}</p>
    </section>
  );
}
