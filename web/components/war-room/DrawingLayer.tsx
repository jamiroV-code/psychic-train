"use client";

/**
 * Interactive drawing layer for SyncedStack paneSlots (Step F, F-3 PR 4, D8-D12, N4).
 * Single manager ISeriesPrimitive + single drag overlay <canvas> per pane (Spike S5).
 */

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { DrawingToolbar, type DrawingTool } from "@/components/war-room/DrawingToolbar";
import {
  createDrawing, deleteDrawing, getStudy, listStudies, ObservationsApiError, updateDrawing,
  type DrawingFields, type DrawingKind, type DrawingMutationResponse, type DrawingPoint,
  type DrawingRecord, type DrawingRole, type DrawingTarget, type StudySummary, type Timeframe,
} from "@/lib/api/observations";
import { resolveChartTheme, subscribeChartTheme, type ChartTheme } from "@/lib/chart-theme";
import {
  beginRetrySave, createDrawingEditorState, discardUnsaved, filterDrawingsForPane, formatPointTimeUtc,
  hitTestDrawings, hydrateStudy, markSaveFailed, markSaveSucceeded, parsePointTimeMs, projectDrawing,
  redoDrawingState, resolvePendingLocalDelete, snapToLine, snapToOhlc, stageCreate, stageDelete, stageUpdate,
  toDrawingPayload, undoDrawingState, type DrawingEditorState, type LineSnapPoint, type OhlcSnapBar,
  type PaneCoordMapper, type ProjectedDrawing, type ScreenPoint, type StagedChange,
} from "@/lib/quant/stack/drawings";
import type { DrawingLayerSlot, PaneSlotHandle } from "@/lib/quant/stack/types";
import "./war-room-drawings.css";

export const DRAWING_ROLES: readonly DrawingRole[] = ["base", "leg", "distribution", "support", "resistance", "break", "event", "other"];
export const RSI_GUIDE_LEVELS = [30, 50, 70] as const;
export const PHONE_MAX_WIDTH_PX = 640;

const DRAG_COMMIT_PX = 6;
const HANDLE_HALF_PX = 4;

export interface DrawingApiClient {
  listStudies: typeof listStudies;
  getStudy: typeof getStudy;
  createDrawing: typeof createDrawing;
  updateDrawing: typeof updateDrawing;
  deleteDrawing: typeof deleteDrawing;
}

const DEFAULT_API: DrawingApiClient = { listStudies, getStudy, createDrawing, updateDrawing, deleteDrawing };

export interface DrawingLayerProps {
  study?: string;
  onStudyChange?: (study: string) => void;
  instrument: string;
  sourceId: string;
  chartMaxDateSeen: string;
  timeframe: Timeframe;
  pricePaneId?: string;
  rsiPaneId?: string;
  priceSnapBars?: readonly OhlcSnapBar[];
  rsiSnapPoints?: readonly LineSnapPoint[];
  readOnly?: boolean;
  api?: Partial<DrawingApiClient>;
  children?: (ctx: { paneSlots: Readonly<Record<string, DrawingLayerSlot>>; study: string; hidden: boolean }) => React.ReactNode;
}

interface SeriesLike {
  attachPrimitive?: (primitive: unknown) => void;
  detachPrimitive?: (primitive: unknown) => void;
  priceToCoordinate?: (price: number) => number | null;
  coordinateToPrice?: (px: number) => number | null;
  data?: () => readonly Record<string, unknown>[];
}

interface ActiveDrag {
  readonly target: DrawingTarget;
  readonly localId: string;
  readonly handleIndex: number | null;
  readonly startPx: number;
  readonly startPy: number;
  readonly origPoints: readonly DrawingPoint[];
  draft: DrawingRecord;
  moved: boolean;
  snapPoint: ScreenPoint | null;
}

interface ActivePlacement {
  readonly target: DrawingTarget;
  readonly kind: Extract<DrawingKind, "line" | "ellipse" | "price_range">;
  readonly startPx: number;
  readonly startPy: number;
  readonly p0: DrawingPoint;
  p1: DrawingPoint;
  dragging: boolean;
  moved: boolean;
  snapPoint: ScreenPoint | null;
}

interface PendingTextPlacement {
  readonly target: DrawingTarget;
  readonly timeframe: Timeframe;
  readonly scale: "log" | "linear";
  readonly point: DrawingPoint;
}

interface PaneSlotRuntime {
  readonly target: DrawingTarget;
  readonly handle: PaneSlotHandle;
  readonly overlayCanvas: HTMLCanvasElement | null;
  interactiveLocked: boolean;
  lastWidth: number;
  lastHeight: number;
  requestUpdate: () => void;
  redrawOverlay: () => void;
}

const isAbortError = (err: unknown): boolean =>
  typeof err === "object" && err !== null && "name" in err && (err as { name?: unknown }).name === "AbortError";

function isTextInputFocused(target: EventTarget | null): boolean {
  const isField = (el: EventTarget | null) =>
    el instanceof HTMLElement && (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.tagName === "SELECT" || el.isContentEditable);
  return isField(target) || (typeof document !== "undefined" && isField(document.activeElement));
}

function resolvePlotHost(paneElement: HTMLElement | null): HTMLElement | null {
  if (!paneElement || paneElement.tagName !== "TR") return paneElement;
  const cells = paneElement.querySelectorAll(":scope > td");
  const paneCell = (cells[1] ?? cells[0]) as HTMLElement | undefined;
  return paneCell ? ((paneCell.querySelector(":scope > div") as HTMLElement | null) ?? paneCell) : paneElement;
}

function toMs(raw: unknown): number | null {
  if (typeof raw === "number" && Number.isFinite(raw)) return raw * 1000;
  if (typeof raw === "string") { const ms = Date.parse(raw); return Number.isFinite(ms) ? ms : null; }
  return null;
}

function extractOhlcBars(series: SeriesLike | null): OhlcSnapBar[] {
  const out: OhlcSnapBar[] = [];
  for (const r of series?.data?.() ?? []) {
    const timeMs = toMs(r.time);
    if (timeMs !== null && typeof r.open === "number" && typeof r.high === "number" && typeof r.low === "number" && typeof r.close === "number") {
      out.push({ timeMs, open: r.open, high: r.high, low: r.low, close: r.close });
    }
  }
  return out;
}

function extractLinePoints(series: SeriesLike | null): LineSnapPoint[] {
  const out: LineSnapPoint[] = [];
  for (const r of series?.data?.() ?? []) {
    const timeMs = toMs(r.time);
    if (timeMs !== null && typeof r.value === "number" && Number.isFinite(r.value)) out.push({ timeMs, value: r.value });
  }
  return out;
}

function buildMapper(handle: PaneSlotHandle, width: number, height: number): PaneCoordMapper {
  const s = handle.primarySeries as SeriesLike | null;
  return {
    scaleMode: handle.scaleMode, width, height, timeToX: handle.timeToX, xToTime: handle.xToTime,
    priceToY: (v) => s?.priceToCoordinate?.(v) ?? null,
    yToPrice: (px) => s?.coordinateToPrice?.(px) ?? null,
  };
}

function drawTextPill(ctx: CanvasRenderingContext2D, text: string, x: number, y: number, theme: ChartTheme, border: string): void {
  if (!text) return;
  ctx.font = "12px JustowlingSans, system-ui, sans-serif";
  const w = Math.max(24, ctx.measureText(text).width + 10);
  const top = Math.max(2, y - 18);
  ctx.fillStyle = theme.bg;
  ctx.fillRect(x, top, w, 18);
  ctx.strokeStyle = border;
  ctx.lineWidth = 1;
  ctx.strokeRect(x, top, w, 18);
  ctx.fillStyle = theme.ink1;
  ctx.fillText(text, x + 5, top + 13);
}

export function drawRsiGuides(ctx: CanvasRenderingContext2D, mapper: PaneCoordMapper, theme: ChartTheme): void {
  ctx.save();
  ctx.strokeStyle = theme.axis;
  ctx.fillStyle = theme.ink3;
  ctx.lineWidth = 1;
  ctx.setLineDash([4, 4]);
  ctx.font = "11px JustowlingSans, system-ui, sans-serif";
  for (const level of RSI_GUIDE_LEVELS) {
    const y = mapper.priceToY(level);
    if (y === null || !Number.isFinite(y) || y < 0 || y > mapper.height) continue;
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(mapper.width, y); ctx.stroke();
    ctx.fillText(String(level), Math.max(4, mapper.width - 24), Math.max(11, y - 3));
  }
  ctx.restore();
}

export function drawProjectedDrawing(
  ctx: CanvasRenderingContext2D,
  projected: ProjectedDrawing,
  opts: { theme: ChartTheme; selected: boolean; unsaved: boolean; ownerText: string; height: number },
): void {
  const { theme, selected, unsaved, ownerText, height } = opts;
  const stroke = unsaved ? theme.series[6] : selected ? theme.series[3] : theme.series[0];
  const fillTint = theme.palette === "dusk" ? "rgba(109, 179, 242, 0.12)" : "rgba(36, 99, 160, 0.10)";
  let handles: readonly ScreenPoint[] = [];
  let unsavedPos: ScreenPoint | null = null;

  ctx.save();
  ctx.strokeStyle = stroke;
  ctx.lineWidth = selected ? 2.25 : 1.5;
  if (unsaved) ctx.setLineDash([6, 4]);

  if (projected.kind === "line") {
    if (projected.polyline.length >= 2) {
      ctx.beginPath();
      ctx.moveTo(projected.polyline[0].x, projected.polyline[0].y);
      for (let i = 1; i < projected.polyline.length; i++) ctx.lineTo(projected.polyline[i].x, projected.polyline[i].y);
      ctx.stroke();
    }
    ctx.setLineDash([]);
    if (ownerText) drawTextPill(ctx, ownerText, projected.handles[1].x + 6, projected.handles[1].y, theme, stroke);
    handles = projected.handles;
    unsavedPos = { x: projected.handles[0].x + 6, y: projected.handles[0].y + 20 };
  } else if (projected.kind === "vline") {
    if (!unsaved && !selected) ctx.setLineDash([5, 3]);
    ctx.beginPath(); ctx.moveTo(projected.x, 0); ctx.lineTo(projected.x, height); ctx.stroke();
    ctx.setLineDash([]);
    if (ownerText) drawTextPill(ctx, ownerText, projected.x + 6, 22, theme, stroke);
    handles = [projected.handle];
    unsavedPos = { x: projected.x + 6, y: 44 };
  } else if (projected.kind === "text") {
    ctx.setLineDash([]);
    ctx.fillStyle = stroke;
    ctx.beginPath(); ctx.arc(projected.point.x, projected.point.y, 3, 0, Math.PI * 2); ctx.fill();
    drawTextPill(ctx, projected.text || "(note)", projected.point.x + 6, projected.point.y - 2, theme, stroke);
    handles = [projected.point];
    unsavedPos = { x: projected.point.x + 6, y: projected.point.y + 18 };
  } else if (projected.kind === "ellipse") {
    ctx.beginPath();
    ctx.ellipse(projected.cx, projected.cy, Math.max(1, projected.rx), Math.max(1, projected.ry), 0, 0, Math.PI * 2);
    ctx.fillStyle = fillTint; ctx.fill(); ctx.stroke();
    ctx.setLineDash([]);
    if (ownerText) drawTextPill(ctx, ownerText, projected.cx - 20, projected.cy - projected.ry - 4, theme, stroke);
    handles = projected.handles;
    unsavedPos = { x: projected.handles[0].x + 6, y: projected.handles[0].y + 20 };
  } else {
    ctx.fillStyle = fillTint;
    ctx.fillRect(projected.left, projected.top, projected.width, projected.height);
    ctx.strokeRect(projected.left, projected.top, projected.width, projected.height);
    ctx.setLineDash([]);
    const sign = projected.delta >= 0 ? "+" : "";
    const num = Math.abs(projected.delta) >= 100 ? projected.delta.toFixed(0) : projected.delta.toFixed(2);
    const pct = projected.pctChange !== null && Number.isFinite(projected.pctChange)
      ? ` (${projected.pctChange >= 0 ? "+" : ""}${projected.pctChange.toFixed(1)}%)` : "";
    const label = `${sign}${num}${pct}`;
    drawTextPill(ctx, ownerText ? `${label} · ${ownerText}` : label, projected.left + 4, Math.max(20, projected.top - 2), theme, stroke);
    handles = projected.handles;
    unsavedPos = { x: projected.left + 4, y: projected.top + projected.height + 20 };
  }

  if (unsaved && unsavedPos) drawTextPill(ctx, "not saved", unsavedPos.x, unsavedPos.y, theme, stroke);
  if (selected) {
    ctx.fillStyle = theme.bg; ctx.strokeStyle = stroke; ctx.lineWidth = 1.5;
    for (const pt of handles) {
      ctx.fillRect(pt.x - HANDLE_HALF_PX, pt.y - HANDLE_HALF_PX, HANDLE_HALF_PX * 2, HANDLE_HALF_PX * 2);
      ctx.strokeRect(pt.x - HANDLE_HALF_PX, pt.y - HANDLE_HALF_PX, HANDLE_HALF_PX * 2, HANDLE_HALF_PX * 2);
    }
  }
  ctx.restore();
}

function useIsPhone(): boolean {
  const [isPhone, setIsPhone] = useState(() => (typeof window !== "undefined" ? window.innerWidth < PHONE_MAX_WIDTH_PX : false));
  useEffect(() => {
    if (typeof window === "undefined") return;
    const sync = () => setIsPhone(window.innerWidth < PHONE_MAX_WIDTH_PX);
    sync();
    window.addEventListener("resize", sync);
    const mq = typeof window.matchMedia === "function" ? window.matchMedia(`(max-width: ${PHONE_MAX_WIDTH_PX - 0.02}px)`) : null;
    mq?.addEventListener?.("change", sync);
    return () => { window.removeEventListener("resize", sync); mq?.removeEventListener?.("change", sync); };
  }, []);
  return isPhone;
}

function sanitizeNoteText(raw: string): string {
  let out = "";
  for (let i = 0; i < raw.length && out.length < 280; i++) {
    const code = raw.charCodeAt(i);
    if ((code >= 32 && code !== 127) || raw[i] === "\n") out += raw[i];
  }
  return out;
}

export function DrawingLayer({
  study: initialStudy = "default", onStudyChange, instrument, sourceId, chartMaxDateSeen, timeframe,
  pricePaneId = "price", rsiPaneId = "rsi14", priceSnapBars, rsiSnapPoints, readOnly = false,
  api: apiOverrides, children,
}: DrawingLayerProps) {
  const api = useMemo<DrawingApiClient>(() => ({ ...DEFAULT_API, ...apiOverrides }), [apiOverrides]);
  const isReadOnly = readOnly || useIsPhone();

  const [activeStudy, setActiveStudy] = useState(initialStudy);
  const [studies, setStudies] = useState<StudySummary[]>([]);
  const [editorState, setEditorState] = useState<DrawingEditorState>(() => createDrawingEditorState(initialStudy));
  const [activeTool, setActiveTool] = useState<DrawingTool>("select");
  const [selectedLocalId, setSelectedLocalId] = useState<string | null>(null);
  const [hidden, setHidden] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [pendingText, setPendingText] = useState<PendingTextPlacement | null>(null);
  const [pendingTextValue, setPendingTextValue] = useState("");
  const [inspectorText, setInspectorText] = useState("");
  const [inspectorLeg, setInspectorLeg] = useState("");

  const stateRef = useRef(editorState); stateRef.current = editorState;
  const toolRef = useRef(activeTool); toolRef.current = activeTool;
  const selectedRef = useRef(selectedLocalId); selectedRef.current = selectedLocalId;
  const hiddenRef = useRef(hidden); hiddenRef.current = hidden;
  const readOnlyRef = useRef(isReadOnly); readOnlyRef.current = isReadOnly;
  const themeRef = useRef<ChartTheme>(resolveChartTheme());
  const metaRef = useRef({ instrument, sourceId, chartMaxDateSeen, timeframe, priceSnapBars, rsiSnapPoints });
  metaRef.current = { instrument, sourceId, chartMaxDateSeen, timeframe, priceSnapBars, rsiSnapPoints };
  const pendingTextRef = useRef(pendingText); pendingTextRef.current = pendingText;

  const slotsRef = useRef<Map<DrawingTarget, PaneSlotRuntime>>(new Map());
  const dragRef = useRef<ActiveDrag | null>(null);
  const placeRef = useRef<ActivePlacement | null>(null);
  const queueRef = useRef<Promise<void>>(Promise.resolve());
  const studyEpochRef = useRef(0);

  const commitState = useCallback((updater: (prev: DrawingEditorState) => DrawingEditorState) => {
    const next = updater(stateRef.current);
    stateRef.current = next;
    setEditorState(next);
    return next;
  }, []);

  const repaintAll = useCallback(() => {
    for (const slot of slotsRef.current.values()) { slot.requestUpdate(); slot.redrawOverlay(); }
  }, []);

  useEffect(() => { repaintAll(); }, [editorState, selectedLocalId, hidden, pendingText, isReadOnly, activeTool, repaintAll]);
  useEffect(() => { if (initialStudy !== activeStudy) setActiveStudy(initialStudy); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [initialStudy]);

  const loadStudy = useCallback(async (slug: string, signal?: AbortSignal) => {
    const epoch = ++studyEpochRef.current;
    try {
      const [list, resp] = await Promise.all([
        api.listStudies({ signal }).catch((e) => { if (isAbortError(e)) throw e; return null; }),
        api.getStudy(slug, { signal }),
      ]);
      if (studyEpochRef.current !== epoch) return;
      if (list) setStudies(list);
      setLoadError(null);
      commitState((prev) => hydrateStudy(prev, resp, { preserveUnsaved: true, conflictDetected: false }));
    } catch (err) {
      if (isAbortError(err) || studyEpochRef.current !== epoch) return;
      setLoadError(err instanceof Error ? err.message : "Drawings could not be loaded.");
    }
  }, [api, commitState]);

  useEffect(() => {
    const ctrl = new AbortController();
    void loadStudy(activeStudy, ctrl.signal);
    return () => ctrl.abort();
  }, [activeStudy, loadStudy]);

  const enqueue = useCallback((task: () => Promise<void>) => { queueRef.current = queueRef.current.then(task, task); }, []);

  const dispatchStagedChanges = useCallback(
    (changes: readonly StagedChange[], targetStudy: string) => {
      for (const change of changes) {
        enqueue(async () => {
          if (stateRef.current.study !== targetStudy) return;
          const it = stateRef.current.items.find((x) => x.localId === change.localId);
          if (!it || it.changeSeq !== change.changeSeq) return;
          try {
            let res: DrawingMutationResponse | null = null;
            if (it.pendingOp === "delete") {
              if (!it.serverRecord) {
                commitState((prev) => resolvePendingLocalDelete(prev, change.localId, change.changeSeq));
                if (selectedRef.current === change.localId) setSelectedLocalId(null);
                return;
              }
              res = await api.deleteDrawing(targetStudy, it.serverRecord.drawing_id, stateRef.current.revision);
            } else if (it.serverRecord) {
              res = await api.updateDrawing(
                targetStudy,
                it.serverRecord.drawing_id,
                toDrawingPayload(it.draft, stateRef.current.revision),
              );
            } else {
              res = await api.createDrawing(
                targetStudy,
                toDrawingPayload(it.draft, stateRef.current.revision),
              );
            }
            if (!res || stateRef.current.study !== targetStudy) return;
            const updated = commitState((prev) => markSaveSucceeded(prev, change.localId, res, change.changeSeq));
            if (selectedRef.current === change.localId) {
              const kept = updated.items.find((x) => x.localId === res.drawing.drawing_id || x.localId === change.localId);
              setSelectedLocalId(kept && !(kept.syncStatus === "saving" && kept.pendingOp === "delete") ? kept.localId : null);
            }
          } catch (err) {
            if (isAbortError(err) || stateRef.current.study !== targetStudy) return;
            const isConflict = err instanceof ObservationsApiError && err.isConflict;
            commitState((prev) =>
              markSaveFailed(
                prev,
                change.localId,
                err instanceof Error ? err.message : "Drawing could not be saved.",
                { conflictDetected: isConflict, changeSeq: change.changeSeq },
              ),
            );
          }
        });
      }
    },
    [api, commitState, enqueue],
  );

  const commitCreate = useCallback((fields: DrawingFields) => {
    const staged = stageCreate(stateRef.current, fields);
    stateRef.current = staged.state;
    setEditorState(staged.state);
    setSelectedLocalId(staged.localId);
    dispatchStagedChanges(staged.state.lastStagedChanges, staged.state.study);
  }, [dispatchStagedChanges]);

  const commitUpdate = useCallback((localId: string, patch: Partial<DrawingFields>) => {
    const next = commitState((prev) => stageUpdate(prev, localId, patch));
    dispatchStagedChanges(next.lastStagedChanges, next.study);
  }, [commitState, dispatchStagedChanges]);

  const commitDelete = useCallback((localId: string) => {
    const next = commitState((prev) => stageDelete(prev, localId));
    if (selectedRef.current === localId) setSelectedLocalId(null);
    dispatchStagedChanges(next.lastStagedChanges, next.study);
  }, [commitState, dispatchStagedChanges]);

  const retrySave = useCallback((localId: string) => {
    const next = commitState((prev) => beginRetrySave(prev, localId));
    dispatchStagedChanges(next.lastStagedChanges, next.study);
  }, [commitState, dispatchStagedChanges]);

  const handleDiscardUnsaved = useCallback((localId: string) => {
    const prevItem = stateRef.current.items.find((it) => it.localId === localId);
    const next = commitState((prev) => discardUnsaved(prev, localId));
    if (selectedRef.current === localId) {
      const nextId = prevItem?.serverRecord?.drawing_id ?? null;
      setSelectedLocalId(nextId && next.items.some((it) => it.localId === nextId) ? nextId : null);
    }
  }, [commitState]);

  const handleUndo = useCallback(() => {
    if (stateRef.current.past.length === 0) return;
    const after = commitState((prev) => undoDrawingState(prev));
    if (
      selectedRef.current &&
      !after.items.some((i) => i.localId === selectedRef.current && !(i.syncStatus === "saving" && i.pendingOp === "delete"))
    ) {
      setSelectedLocalId(null);
    }
    dispatchStagedChanges(after.lastStagedChanges, after.study);
  }, [commitState, dispatchStagedChanges]);

  const handleRedo = useCallback(() => {
    if (stateRef.current.future.length === 0) return;
    const after = commitState((prev) => redoDrawingState(prev));
    if (
      selectedRef.current &&
      !after.items.some((i) => i.localId === selectedRef.current && !(i.syncStatus === "saving" && i.pendingOp === "delete"))
    ) {
      setSelectedLocalId(null);
    }
    dispatchStagedChanges(after.lastStagedChanges, after.study);
  }, [commitState, dispatchStagedChanges]);

  const unlockSlot = useCallback((slot: PaneSlotRuntime | undefined) => {
    if (!slot) return;
    slot.overlayCanvas?.classList.remove("wr-drawing-overlay--active");
    if (!slot.interactiveLocked) return;
    slot.interactiveLocked = false;
    slot.handle.setInteractive(true);
  }, []);

  const cancelInProgress = useCallback(() => {
    if (dragRef.current) { const s = slotsRef.current.get(dragRef.current.target); dragRef.current = null; unlockSlot(s); }
    if (placeRef.current) { const s = slotsRef.current.get(placeRef.current.target); placeRef.current = null; unlockSlot(s); }
    if (pendingTextRef.current) { setPendingText(null); setPendingTextValue(""); }
    repaintAll();
  }, [repaintAll, unlockSlot]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (readOnlyRef.current) return;
      if (e.key === "Escape") {
        if (dragRef.current || placeRef.current || pendingTextRef.current) { e.preventDefault(); cancelInProgress(); return; }
        if (toolRef.current !== "select") { e.preventDefault(); setActiveTool("select"); return; }
        if (selectedRef.current !== null) { e.preventDefault(); setSelectedLocalId(null); }
        return;
      }
      if (e.key === "Delete" && selectedRef.current !== null && !isTextInputFocused(e.target)) {
        e.preventDefault();
        commitDelete(selectedRef.current);
      }
    };
    const onBlur = () => {
      for (const slot of slotsRef.current.values()) unlockSlot(slot);
      if (dragRef.current || placeRef.current?.dragging) {
        dragRef.current = null;
        if (placeRef.current) placeRef.current.dragging = false;
        repaintAll();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("blur", onBlur);
    return () => { window.removeEventListener("keydown", onKeyDown); window.removeEventListener("blur", onBlur); };
  }, [cancelInProgress, commitDelete, repaintAll, unlockSlot]);

  const makeSlot = useCallback((target: DrawingTarget): DrawingLayerSlot => (handle: PaneSlotHandle) => {
    const series = handle.primarySeries as SeriesLike | null;
    const plotHost = resolvePlotHost(handle.paneElement);
    let overlayCanvas: HTMLCanvasElement | null = null;
    let restoredPosition = false;
    if (plotHost) {
      if (typeof window !== "undefined" && window.getComputedStyle?.(plotHost).position === "static") {
        plotHost.style.position = "relative";
        restoredPosition = true;
      }
      overlayCanvas = document.createElement("canvas");
      overlayCanvas.className = "wr-drawing-overlay";
      overlayCanvas.dataset.testid = `wr-drawing-overlay-${target}`;
      overlayCanvas.setAttribute("aria-hidden", "true");
      plotHost.appendChild(overlayCanvas);
    }

    let primRequestUpdate: (() => void) | null = null;
    const slotRuntime: PaneSlotRuntime = {
      target, handle, overlayCanvas, interactiveLocked: false,
      lastWidth: plotHost?.clientWidth || 800, lastHeight: plotHost?.clientHeight || 300,
      requestUpdate: () => primRequestUpdate?.(), redrawOverlay: () => undefined,
    };

    const resolvePaneTf = (): Timeframe => (handle.timeframe === "1w" ? "1w" : metaRef.current.timeframe);
    const getSize = () => {
      const r = plotHost?.getBoundingClientRect();
      return { width: Math.max(1, r && r.width > 0 ? r.width : slotRuntime.lastWidth), height: Math.max(1, r && r.height > 0 ? r.height : slotRuntime.lastHeight) };
    };
    const syncSize = () => {
      if (!overlayCanvas) return;
      const { width, height } = getSize();
      const dpr = typeof window !== "undefined" ? Math.max(1, window.devicePixelRatio || 1) : 1;
      const bw = Math.round(width * dpr), bh = Math.round(height * dpr);
      if (overlayCanvas.width !== bw) overlayCanvas.width = bw;
      if (overlayCanvas.height !== bh) overlayCanvas.height = bh;
    };

    const resolvePoint = (px: number, py: number, altKey: boolean, mapper: PaneCoordMapper) => {
      if (altKey) {
        const snap = target === "price"
          ? snapToOhlc(px, py, metaRef.current.priceSnapBars ?? extractOhlcBars(series), mapper)
          : snapToLine(px, py, metaRef.current.rsiSnapPoints ?? extractLinePoints(series), mapper);
        if (snap) {
          const sx = mapper.timeToX(snap.tMs), sy = mapper.priceToY(snap.v);
          return { point: { t_utc: formatPointTimeUtc(snap.tMs), v: snap.v }, snapScreen: sx !== null && sy !== null ? { x: sx, y: sy } : null };
        }
      }
      const tMs = mapper.xToTime(px), v = mapper.yToPrice(py);
      if (tMs === null || v === null || !Number.isFinite(tMs) || !Number.isFinite(v)) return null;
      if (handle.scaleMode === "log" && target === "price" && v <= 0) return null;
      return { point: { t_utc: formatPointTimeUtc(tMs), v }, snapScreen: null };
    };

    const redrawOverlay = () => {
      if (!overlayCanvas) return;
      syncSize();
      const ctx = overlayCanvas.getContext?.("2d");
      if (!ctx) return;
      const { width, height } = getSize();
      const dpr = typeof window !== "undefined" ? Math.max(1, window.devicePixelRatio || 1) : 1;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, width, height);

      const drag = dragRef.current, place = placeRef.current, pText = pendingTextRef.current;
      const hasWork = (drag && drag.target === target) || (place && place.target === target) || (pText && pText.target === target);
      if (!hasWork) return;

      const mapper = buildMapper(handle, width, height);
      const theme = themeRef.current;
      let snapScreen: ScreenPoint | null = null;
      const previewObj = drag?.target === target
        ? (snapScreen = drag.snapPoint, drag.draft)
        : place?.target === target
          ? (snapScreen = place.snapPoint, { kind: place.kind, scale: handle.scaleMode, points: [place.p0, place.p1], extend_right: false, text: "" })
          : pText?.target === target
            ? { kind: "text" as const, scale: pText.scale, points: [pText.point], extend_right: false, text: "New note..." }
            : null;
      if (previewObj) {
        const proj = projectDrawing(previewObj, mapper);
        if (proj) drawProjectedDrawing(ctx, proj, { theme, selected: true, unsaved: false, ownerText: previewObj.text, height });
      }
      if (snapScreen) {
        ctx.save(); ctx.strokeStyle = theme.ink1; ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.arc(snapScreen.x, snapScreen.y, 6, 0, Math.PI * 2); ctx.stroke(); ctx.restore();
      }
    };
    slotRuntime.redrawOverlay = redrawOverlay;

    const managerPrimitive = {
      attached(p: { requestUpdate?: () => void }) { primRequestUpdate = p?.requestUpdate ?? null; },
      detached() { primRequestUpdate = null; },
      updateAllViews() {},
      paneViews() {
        return [{
          renderer() {
            return {
              draw(surface: { useMediaCoordinateSpace: (fn: (a: { context: CanvasRenderingContext2D; mediaSize: { width: number; height: number } }) => void) => void }) {
                surface.useMediaCoordinateSpace(({ context: ctx, mediaSize }) => {
                  slotRuntime.lastWidth = mediaSize.width;
                  slotRuntime.lastHeight = mediaSize.height;
                  const mapper = buildMapper(handle, mediaSize.width, mediaSize.height);
                  const theme = themeRef.current;
                  if (target === "rsi14") drawRsiGuides(ctx, mapper, theme);
                  if (hiddenRef.current) return;
                  const draggingId = dragRef.current?.target === target ? dragRef.current.localId : null;
                  const itemById = new Map(stateRef.current.items.map((it) => [it.localId, it]));
                  for (const draft of filterDrawingsForPane(stateRef.current.items.map((it) => it.draft), target, resolvePaneTf())) {
                    if (draft.drawing_id === draggingId) continue;
                    const item = itemById.get(draft.drawing_id);
                    if (item?.syncStatus === "saving" && item.pendingOp === "delete") continue;
                    const proj = projectDrawing(draft, mapper);
                    if (proj) drawProjectedDrawing(ctx, proj, { theme, selected: draft.drawing_id === selectedRef.current, unsaved: item?.syncStatus === "unsaved", ownerText: draft.text, height: mediaSize.height });
                  }
                });
              },
            };
          },
        }];
      },
    };

    series?.attachPrimitive?.(managerPrimitive);
    slotsRef.current.set(target, slotRuntime);

    const localCoords = (e: PointerEvent) => {
      const r = plotHost?.getBoundingClientRect();
      return { px: r ? e.clientX - r.left : e.offsetX, py: r ? e.clientY - r.top : e.offsetY };
    };
    const buildFields = (kind: DrawingKind, points: DrawingPoint[], text = ""): DrawingFields => ({
      chart_max_date_seen: metaRef.current.chartMaxDateSeen || new Date().toISOString().slice(0, 10),
      instrument: metaRef.current.instrument, source_id: metaRef.current.sourceId, timeframe: resolvePaneTf(),
      target, scale: handle.scaleMode, kind, points, extend_right: false, role: "other", leg_number: null, text, retrospective_reference: false,
    });
    const lock = () => {
      slotRuntime.overlayCanvas?.classList.add("wr-drawing-overlay--active");
      if (!slotRuntime.interactiveLocked) { slotRuntime.interactiveLocked = true; handle.setInteractive(false); }
    };

    const onMove = (e: PointerEvent) => {
      const { px, py } = localCoords(e);
      const { width, height } = getSize();
      const mapper = buildMapper(handle, width, height);
      const drag = dragRef.current;
      if (drag && drag.target === target) {
        if (Math.hypot(px - drag.startPx, py - drag.startPy) >= 2) drag.moved = true;
        if (drag.handleIndex !== null) {
          const res = resolvePoint(px, py, e.altKey, mapper);
          if (!res) return;
          drag.draft = { ...drag.draft, points: drag.draft.points.map((pt, i) => (i === drag.handleIndex ? res.point : pt)) };
          drag.snapPoint = res.snapScreen;
        } else {
          const sMs = mapper.xToTime(drag.startPx), cMs = mapper.xToTime(px), sV = mapper.yToPrice(drag.startPy), cV = mapper.yToPrice(py);
          if (sMs === null || cMs === null || sV === null || cV === null) return;
          const isLog = handle.scaleMode === "log" && target === "price";
          if (isLog && (sV <= 0 || cV <= 0)) return;
          const ratio = isLog ? cV / sV : 1, dv = isLog ? 0 : cV - sV, dt = cMs - sMs;
          const nextPts: DrawingPoint[] = [];
          for (const orig of drag.origPoints) {
            const oMs = parsePointTimeMs(orig.t_utc);
            const nv = isLog ? orig.v * ratio : orig.v + dv;
            if (oMs === null || !Number.isFinite(nv) || (isLog && nv <= 0)) return;
            nextPts.push({ t_utc: formatPointTimeUtc(oMs + dt), v: nv });
          }
          drag.draft = { ...drag.draft, points: nextPts };
          drag.snapPoint = null;
        }
        redrawOverlay();
        return;
      }
      const place = placeRef.current;
      if (place && place.target === target) {
        const res = resolvePoint(px, py, e.altKey, mapper);
        if (!res) return;
        place.p1 = res.point;
        place.snapPoint = res.snapScreen;
        if (Math.hypot(px - place.startPx, py - place.startPy) >= DRAG_COMMIT_PX) place.moved = true;
        redrawOverlay();
      }
    };

    const finish = (cancelled: boolean) => {
      const drag = dragRef.current;
      if (drag && drag.target === target) {
        dragRef.current = null;
        unlockSlot(slotRuntime);
        if (!cancelled && drag.moved) commitUpdate(drag.localId, { points: drag.draft.points });
        slotRuntime.requestUpdate();
        redrawOverlay();
      }
      const place = placeRef.current;
      if (place && place.target === target && place.dragging) {
        place.dragging = false;
        unlockSlot(slotRuntime);
        if (cancelled) { placeRef.current = null; redrawOverlay(); }
        else if (place.moved) { const f = buildFields(place.kind, [place.p0, place.p1]); placeRef.current = null; redrawOverlay(); commitCreate(f); }
      } else if (slotRuntime.interactiveLocked) {
        unlockSlot(slotRuntime);
      }
    };
    const onUp = () => finish(false);
    const onCancel = () => finish(true);

    const onDown = (e: PointerEvent) => {
      if (readOnlyRef.current || hiddenRef.current || e.button !== 0 || e.shiftKey) return;
      const { px, py } = localCoords(e);
      const { width, height } = getSize();
      const mapper = buildMapper(handle, width, height);
      const activePlace = placeRef.current;
      if (activePlace && activePlace.target === target && !activePlace.dragging) {
        e.preventDefault(); e.stopPropagation();
        const res = resolvePoint(px, py, e.altKey, mapper);
        placeRef.current = null; redrawOverlay();
        if (res) commitCreate(buildFields(activePlace.kind, [activePlace.p0, res.point]));
        return;
      }
      const tool = toolRef.current;
      if (tool === "select") {
        const selectable = filterDrawingsForPane(
          stateRef.current.items.filter((it) => !(it.syncStatus === "saving" && it.pendingOp === "delete")).map((it) => it.draft),
          target, resolvePaneTf(),
        );
        const hit = hitTestDrawings(selectable, mapper, px, py);
        if (!hit) { if (selectedRef.current !== null) setSelectedLocalId(null); return; }
        const item = stateRef.current.items.find((it) => it.localId === hit.drawingId);
        if (!item) return;
        e.preventDefault(); e.stopPropagation();
        setSelectedLocalId(item.localId);
        lock();
        dragRef.current = {
          target, localId: item.localId, handleIndex: hit.handleIndex, startPx: px, startPy: py,
          origPoints: item.draft.points.map((p) => ({ ...p })),
          draft: { ...item.draft, points: item.draft.points.map((p) => ({ ...p })) },
          moved: false, snapPoint: null,
        };
        slotRuntime.requestUpdate(); redrawOverlay();
        return;
      }
      const res = resolvePoint(px, py, e.altKey, mapper);
      if (!res) return;
      e.preventDefault(); e.stopPropagation();
      if (tool === "vline") { lock(); commitCreate(buildFields("vline", [res.point])); return; }
      if (tool === "text") { setPendingText({ target, timeframe: resolvePaneTf(), scale: handle.scaleMode, point: res.point }); setPendingTextValue(""); redrawOverlay(); return; }
      lock();
      placeRef.current = { target, kind: tool, startPx: px, startPy: py, p0: res.point, p1: res.point, dragging: true, moved: false, snapPoint: res.snapScreen };
      redrawOverlay();
    };
    const onMouseDown = (e: MouseEvent) => { if (slotRuntime.interactiveLocked) { e.preventDefault(); e.stopPropagation(); } };

    plotHost?.addEventListener("pointerdown", onDown, true);
    plotHost?.addEventListener("mousedown", onMouseDown, true);
    if (typeof window !== "undefined") {
      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onUp);
      window.addEventListener("pointercancel", onCancel);
    }
    const unsubView = handle.onViewChange(() => { syncSize(); redrawOverlay(); slotRuntime.requestUpdate(); });
    const unsubTheme = subscribeChartTheme((t) => { themeRef.current = t; redrawOverlay(); slotRuntime.requestUpdate(); });
    const ro = plotHost && typeof ResizeObserver !== "undefined" ? new ResizeObserver(() => { syncSize(); redrawOverlay(); }) : null;
    if (ro && plotHost) ro.observe(plotHost);
    syncSize();

    return () => {
      if (dragRef.current?.target === target) dragRef.current = null;
      if (placeRef.current?.target === target) placeRef.current = null;
      unlockSlot(slotRuntime);
      ro?.disconnect(); unsubView(); unsubTheme();
      plotHost?.removeEventListener("pointerdown", onDown, true);
      plotHost?.removeEventListener("mousedown", onMouseDown, true);
      if (typeof window !== "undefined") {
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onUp);
        window.removeEventListener("pointercancel", onCancel);
      }
      overlayCanvas?.parentNode?.removeChild(overlayCanvas);
      if (restoredPosition && plotHost) plotHost.style.position = "";
      series?.detachPrimitive?.(managerPrimitive);
      slotsRef.current.delete(target);
    };
  }, [commitCreate, commitUpdate, unlockSlot]);

  const paneSlots = useMemo<Readonly<Record<string, DrawingLayerSlot>>>(
    () => ({ [pricePaneId]: makeSlot("price"), [rsiPaneId]: makeSlot("rsi14") }),
    [makeSlot, pricePaneId, rsiPaneId],
  );

  const handleSwitchStudy = useCallback((nextStudy: string) => {
    cancelInProgress(); setSelectedLocalId(null); setActiveStudy(nextStudy); onStudyChange?.(nextStudy);
  }, [cancelInProgress, onStudyChange]);

  const handleConfirmPendingText = (e: React.FormEvent) => {
    e.preventDefault();
    if (!pendingText) return;
    const placed = pendingText;
    const text = sanitizeNoteText(pendingTextValue.trim());
    setPendingText(null); setPendingTextValue("");
    commitCreate({
      chart_max_date_seen: chartMaxDateSeen || new Date().toISOString().slice(0, 10),
      instrument, source_id: sourceId, timeframe: placed.timeframe, target: placed.target, scale: placed.scale,
      kind: "text", points: [placed.point], extend_right: false, role: "other", leg_number: null, text, retrospective_reference: false,
    });
  };

  const unsavedItems = useMemo(() => editorState.items.filter((it) => it.syncStatus === "unsaved"), [editorState.items]);
  const selectedItem = useMemo(() => (selectedLocalId ? editorState.items.find((it) => it.localId === selectedLocalId) ?? null : null), [editorState.items, selectedLocalId]);

  useEffect(() => {
    setInspectorText(selectedItem?.draft.text ?? "");
    setInspectorLeg(selectedItem?.draft.leg_number != null ? String(selectedItem.draft.leg_number) : "");
  }, [selectedItem?.localId, selectedItem?.draft.text, selectedItem?.draft.leg_number]);

  const flushInspectorText = useCallback(() => {
    if (!selectedItem) return;
    const cleaned = sanitizeNoteText(inspectorText);
    if (cleaned !== selectedItem.draft.text) commitUpdate(selectedItem.localId, { text: cleaned });
  }, [commitUpdate, inspectorText, selectedItem]);

  const flushInspectorLeg = useCallback(() => {
    if (!selectedItem || selectedItem.draft.role !== "leg") return;
    const trimmed = inspectorLeg.trim();
    const n = trimmed === "" ? null : Number.parseInt(trimmed, 10);
    const nextLeg = n !== null && Number.isInteger(n) && n >= 1 && n <= 20 ? n : null;
    if (nextLeg !== selectedItem.draft.leg_number) commitUpdate(selectedItem.localId, { leg_number: nextLeg });
  }, [commitUpdate, inspectorLeg, selectedItem]);

  return (
    <div className="wr-drawing-layer" data-testid="wr-drawing-layer" data-readonly={isReadOnly ? "true" : "false"}>
      {!isReadOnly && (
        <DrawingToolbar
          activeTool={activeTool}
          onSelectTool={(t) => { if (t !== activeTool) cancelInProgress(); setActiveTool(t); }}
          study={activeStudy} studies={studies} onSwitchStudy={handleSwitchStudy}
          canUndo={editorState.past.length > 0} canRedo={editorState.future.length > 0}
          hasSelection={selectedItem !== null} hidden={hidden} unsavedCount={unsavedItems.length}
          onUndo={handleUndo} onRedo={handleRedo}
          onDeleteSelected={() => { if (selectedLocalId) commitDelete(selectedLocalId); }}
          onToggleHidden={() => setHidden((h) => !h)}
        />
      )}

      {children?.({ paneSlots, study: activeStudy, hidden })}

      {!isReadOnly && pendingText && (
        <form className="wr-drawing-text-prompt" onSubmit={handleConfirmPendingText} data-testid="wr-text-prompt">
          <label className="wr-drawing-field" style={{ flex: "1 1 220px" }}>
            <span>Your note</span>
            <input type="text" className="wr-drawing-input wr-drawing-input--note" aria-label="New text note" data-owner-note="true" data-testid="wr-text-prompt-input" maxLength={280} placeholder="Write your note (up to 280 characters)" value={pendingTextValue} onChange={(e) => setPendingTextValue(e.target.value)} autoFocus />
          </label>
          <button type="submit" className="wr-drawing-btn" aria-label="Save text note" data-testid="wr-text-prompt-save">Save note</button>
          <button type="button" className="wr-drawing-btn" aria-label="Cancel text note" data-testid="wr-text-prompt-cancel" onClick={() => { setPendingText(null); setPendingTextValue(""); }}>Cancel</button>
        </form>
      )}

      {!isReadOnly && selectedItem && (
        <div className="wr-drawing-inspector" role="region" aria-label="Selected drawing details" data-testid="wr-drawing-inspector">
          <label className="wr-drawing-field">
            <span>Tag</span>
            <select className="wr-drawing-select" aria-label="Owner tag" data-owner-note="true" data-testid="wr-inspector-role" value={selectedItem.draft.role} onChange={(e) => { const role = e.target.value as DrawingRole; commitUpdate(selectedItem.localId, { role, leg_number: role === "leg" ? (selectedItem.draft.leg_number ?? 1) : null }); }}>
              {DRAWING_ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
            </select>
          </label>
          {selectedItem.draft.role === "leg" && (
            <label className="wr-drawing-field">
              <span>Number</span>
              <input type="number" min={1} max={20} className="wr-drawing-input wr-drawing-input--num" aria-label="Leg number" data-owner-note="true" data-testid="wr-inspector-leg-number" value={inspectorLeg} onChange={(e) => setInspectorLeg(e.target.value)} onBlur={flushInspectorLeg} onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); flushInspectorLeg(); } }} />
            </label>
          )}
          {selectedItem.draft.kind === "line" && (
            <label className="wr-drawing-check">
              <input type="checkbox" aria-label="Extend line to the right" data-testid="wr-inspector-extend-right" checked={selectedItem.draft.extend_right} onChange={(e) => commitUpdate(selectedItem.localId, { extend_right: e.target.checked })} />
              <span>Extend right</span>
            </label>
          )}
          <label className="wr-drawing-check">
            <input type="checkbox" aria-label="Mark as historical reference" data-testid="wr-inspector-retrospective" checked={selectedItem.draft.retrospective_reference} onChange={(e) => commitUpdate(selectedItem.localId, { retrospective_reference: e.target.checked })} />
            <span>Historical reference</span>
          </label>
          <label className="wr-drawing-field" style={{ flex: "1 1 200px" }}>
            <span>Your note</span>
            <input type="text" className="wr-drawing-input wr-drawing-input--note" aria-label="Your note text" data-owner-note="true" data-testid="wr-inspector-text" maxLength={280} value={inspectorText} onChange={(e) => setInspectorText(sanitizeNoteText(e.target.value))} onBlur={flushInspectorText} onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); flushInspectorText(); } else if (e.key === "Escape") { e.stopPropagation(); setInspectorText(selectedItem.draft.text); e.currentTarget.blur(); } }} />
          </label>
          {selectedItem.syncStatus === "unsaved" && (
            <span className="wr-drawing-banner__actions" data-testid="wr-inspector-unsaved">
              <span className="wr-drawing-unsaved-tag">Not saved</span>
              <button type="button" className="wr-drawing-btn" aria-label="Save selected drawing again" data-testid="wr-inspector-retry" onClick={() => retrySave(selectedItem.localId)}>Save again</button>
              <button type="button" className="wr-drawing-btn" aria-label="Discard unsaved changes" data-testid="wr-inspector-discard" onClick={() => handleDiscardUnsaved(selectedItem.localId)}>Discard</button>
            </span>
          )}
          <button type="button" className="wr-drawing-btn" aria-label="Delete selected drawing" data-testid="wr-inspector-delete" onClick={() => commitDelete(selectedItem.localId)}>Delete</button>
        </div>
      )}

      {(loadError || editorState.nearLimit || editorState.conflictDetected || unsavedItems.length > 0) && (
        <div className="wr-drawing-banners" data-testid="wr-drawing-banners">
          {loadError && (
            <div className="wr-drawing-banner wr-drawing-banner--warn" role="alert" data-testid="wr-load-error">
              <span>{loadError}</span>
              <button type="button" className="wr-drawing-btn" aria-label="Reload study" onClick={() => void loadStudy(activeStudy)}>Reload</button>
            </div>
          )}
          {editorState.nearLimit && (
            <div className="wr-drawing-banner wr-drawing-banner--warn" role="status" data-testid="wr-near-limit-banner">
              <span>This study has reached 80% of its storage cap (500 drawings or 2 MB). Nothing is removed automatically.</span>
            </div>
          )}
          {editorState.conflictDetected && (
            <div className="wr-drawing-banner wr-drawing-banner--warn" role="alert" data-testid="wr-conflict-banner">
              <span>This study changed in another tab. Reload the latest revision before saving again.</span>
              <button type="button" className="wr-drawing-btn" aria-label="Reload study from server" data-testid="wr-conflict-reload" onClick={() => void loadStudy(activeStudy)}>Reload study</button>
            </div>
          )}
          {!isReadOnly && unsavedItems.map((item) => (
            <div key={item.localId} className="wr-drawing-banner wr-drawing-banner--unsaved" role="status" data-testid={`wr-unsaved-banner-${item.localId}`}>
              <span>
                <span className="wr-drawing-unsaved-tag">Not saved</span>{" "}
                <span>{item.pendingOp === "delete" ? "Delete failed" : "Save failed"}</span>
                {item.draft.text && <>{" · "}<span data-owner-note="true">{item.draft.text}</span></>}
                {item.saveError ? ` (${item.saveError})` : ""}
              </span>
              <span className="wr-drawing-banner__actions">
                <button type="button" className="wr-drawing-btn" aria-label="Save unsaved drawing again" data-testid={`wr-unsaved-retry-${item.localId}`} onClick={() => retrySave(item.localId)}>Save again</button>
                <button type="button" className="wr-drawing-btn" aria-label="Discard unsaved drawing" data-testid={`wr-unsaved-discard-${item.localId}`} onClick={() => handleDiscardUnsaved(item.localId)}>Discard</button>
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
