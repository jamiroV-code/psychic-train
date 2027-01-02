import fs from "node:fs";
import path from "node:path";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { DrawingLayer, type DrawingApiClient } from "@/components/war-room/DrawingLayer";
import { EpochSyncProvider } from "@/components/quant/EpochSyncProvider";
import { SyncedStack } from "@/components/quant/SyncedStack";
import {
  ObservationsApiError,
  type DrawingMutationResponse,
  type DrawingRecord,
  type StudyResponse,
  type StudySummary,
} from "@/lib/api/observations";
import type { CatalogQuery, CatalogQueryResponse } from "@/lib/quant/catalog-client";
import type { DrawingLayerSlot, PaneDef, PaneSlotHandle } from "@/lib/quant/stack/types";

interface CanvasCall {
  op: string;
  args: unknown[];
  strokeStyle?: string;
  dash?: number[];
}

function makeFakeContext(log: CanvasCall[]): CanvasRenderingContext2D {
  let strokeStyle = "#000";
  let fillStyle = "#000";
  let lineWidth = 1;
  let font = "";
  let dash: number[] = [];

  const ctx = {
    get strokeStyle() {
      return strokeStyle;
    },
    set strokeStyle(v: string) {
      strokeStyle = v;
    },
    get fillStyle() {
      return fillStyle;
    },
    set fillStyle(v: string) {
      fillStyle = v;
    },
    get lineWidth() {
      return lineWidth;
    },
    set lineWidth(v: number) {
      lineWidth = v;
    },
    get font() {
      return font;
    },
    set font(v: string) {
      font = v;
    },
    save: () => undefined,
    restore: () => undefined,
    setTransform: () => undefined,
    clearRect: (...args: unknown[]) => log.push({ op: "clearRect", args }),
    setLineDash: (d: number[]) => {
      dash = [...d];
    },
    beginPath: () => log.push({ op: "beginPath", args: [] }),
    moveTo: (x: number, y: number) => log.push({ op: "moveTo", args: [x, y] }),
    lineTo: (x: number, y: number) => log.push({ op: "lineTo", args: [x, y] }),
    stroke: () => log.push({ op: "stroke", args: [], strokeStyle, dash: [...dash] }),
    fill: () => log.push({ op: "fill", args: [] }),
    arc: (...args: unknown[]) => log.push({ op: "arc", args }),
    ellipse: (...args: unknown[]) => log.push({ op: "ellipse", args }),
    fillRect: (...args: unknown[]) => log.push({ op: "fillRect", args }),
    strokeRect: (...args: unknown[]) => log.push({ op: "strokeRect", args, strokeStyle, dash: [...dash] }),
    fillText: (...args: unknown[]) => log.push({ op: "fillText", args }),
    measureText: (txt: string) => ({ width: txt.length * 7 }),
  };
  return ctx as unknown as CanvasRenderingContext2D;
}

const BASE_MS = Date.UTC(2024, 0, 1);
const DAY_MS = 86_400_000;

function makeLwcRowElement(width = 800, height = 300): { tr: HTMLTableRowElement; plotDiv: HTMLDivElement } {
  const tr = document.createElement("tr");
  const leftTd = document.createElement("td");
  const midTd = document.createElement("td");
  const rightTd = document.createElement("td");
  const plotDiv = document.createElement("div");
  plotDiv.style.position = "relative";
  plotDiv.getBoundingClientRect = () =>
    ({ left: 0, top: 0, right: width, bottom: height, width, height, x: 0, y: 0, toJSON: () => ({}) }) as DOMRect;
  Object.defineProperty(plotDiv, "clientWidth", { value: width, configurable: true });
  Object.defineProperty(plotDiv, "clientHeight", { value: height, configurable: true });
  midTd.appendChild(plotDiv);
  tr.append(leftTd, midTd, rightTd);
  document.body.appendChild(tr);
  return { tr, plotDiv };
}

function makeFakeSlotHandle(opts: {
  paneId: string;
  paneIndex: number;
  scaleMode: "log" | "linear";
  timeframe: "1d" | "1w";
  pMin: number;
  pMax: number;
  width?: number;
  height?: number;
  seriesData?: readonly Record<string, unknown>[];
}) {
  const width = opts.width ?? 800;
  const height = opts.height ?? 300;
  const { tr, plotDiv } = makeLwcRowElement(width, height);
  const viewListeners = new Set<() => void>();
  const interactiveHistory: boolean[] = [];
  const attachedPrimitives: any[] = [];
  const detachedPrimitives: any[] = [];
  const requestUpdateSpy = vi.fn();

  const lnMin = Math.log(Math.max(1e-6, opts.pMin));
  const lnSpan = Math.log(Math.max(opts.pMax, opts.pMin + 1)) - lnMin;
  const linSpan = opts.pMax - opts.pMin;

  const primarySeries = {
    attachPrimitive: vi.fn((prim: any) => {
      attachedPrimitives.push(prim);
      prim.attached?.({ requestUpdate: requestUpdateSpy });
    }),
    detachPrimitive: vi.fn((prim: any) => {
      detachedPrimitives.push(prim);
      prim.detached?.();
    }),
    priceToCoordinate: vi.fn((v: number) => {
      if (!Number.isFinite(v)) return null;
      if (opts.scaleMode === "log") {
        if (v <= 0) return null;
        return height * (1 - (Math.log(v) - lnMin) / lnSpan);
      }
      return height * (1 - (v - opts.pMin) / linSpan);
    }),
    coordinateToPrice: vi.fn((py: number) => {
      if (!Number.isFinite(py)) return null;
      const frac = 1 - py / height;
      return opts.scaleMode === "log" ? Math.exp(lnMin + frac * lnSpan) : opts.pMin + frac * linSpan;
    }),
    data: vi.fn(() => opts.seriesData ?? []),
  };

  const handle: PaneSlotHandle = {
    paneId: opts.paneId,
    paneIndex: opts.paneIndex,
    paneElement: tr,
    chart: {},
    primarySeries,
    scaleMode: opts.scaleMode,
    timeframe: opts.timeframe,
    setInteractive: vi.fn((v: boolean) => {
      interactiveHistory.push(v);
    }),
    timeToX: (ms: number) => ((ms - BASE_MS) / DAY_MS) * 10,
    xToTime: (px: number) => BASE_MS + (px / 10) * DAY_MS,
    onViewChange: (cb: () => void) => {
      viewListeners.add(cb);
      return () => viewListeners.delete(cb);
    },
  };

  const drawPrimitive = (): CanvasCall[] => {
    const log: CanvasCall[] = [];
    const ctx = makeFakeContext(log);
    for (const prim of attachedPrimitives) {
      for (const view of prim.paneViews?.() ?? []) {
        view.renderer().draw({
          useMediaCoordinateSpace: (fn: (arg: { context: CanvasRenderingContext2D; mediaSize: { width: number; height: number } }) => void) =>
            fn({ context: ctx, mediaSize: { width, height } }),
        });
      }
    }
    return log;
  };

  const cleanupDom = () => {
    tr.remove();
  };

  return {
    handle,
    tr,
    plotDiv,
    primarySeries,
    interactiveHistory,
    attachedPrimitives,
    detachedPrimitives,
    requestUpdateSpy,
    drawPrimitive,
    cleanupDom,
  };
}

function makeRecord(overrides: Partial<DrawingRecord> = {}): DrawingRecord {
  return {
    drawing_id: "d-1",
    rev: 1,
    prev_sha256: null,
    sha256: "hash1",
    deleted: false,
    created_utc: "2027-01-01T00:00:00.000Z",
    running_bar_at_save: null,
    study: "bullrun-2022-2025",
    chart_max_date_seen: "2027-01-01",
    instrument: "BTC",
    source_id: "kraken-spot-history",
    timeframe: "1d",
    target: "price",
    scale: "log",
    kind: "line",
    points: [
      { t_utc: new Date(BASE_MS + 10 * DAY_MS).toISOString(), v: 20_000 },
      { t_utc: new Date(BASE_MS + 30 * DAY_MS).toISOString(), v: 60_000 },
    ],
    extend_right: false,
    role: "other",
    leg_number: null,
    text: "",
    retrospective_reference: false,
    ...overrides,
  };
}

function makeStudy(drawings: DrawingRecord[], overrides: Partial<StudyResponse> = {}): StudyResponse {
  return {
    study: "bullrun-2022-2025",
    revision: 1,
    drawings,
    active_count: drawings.length,
    max_active: 500,
    study_bytes: 1024,
    max_bytes: 2_097_152,
    near_limit: false,
    integrity_ok: true,
    integrity_errors: [],
    ...overrides,
  };
}

function makeMockApi(initialStudy: StudyResponse, summaries?: StudySummary[]): {
  api: DrawingApiClient;
  calls: { create: any[]; update: any[]; del: any[]; getStudy: string[] };
} {
  let current = initialStudy;
  let seq = 0;
  const calls = { create: [] as any[], update: [] as any[], del: [] as any[], getStudy: [] as string[] };
  const api: DrawingApiClient = {
    listStudies: vi.fn(async () =>
      summaries ?? [
        {
          study: current.study,
          revision: current.revision,
          active_count: current.active_count,
          study_bytes: current.study_bytes,
          max_bytes: current.max_bytes,
          max_active: current.max_active,
          near_limit: current.near_limit,
          retrospective_reference: false,
          integrity_ok: true,
        },
      ],
    ),
    getStudy: vi.fn(async (study) => {
      calls.getStudy.push(study);
      return current.study === study ? current : makeStudy([], { study, revision: 0 });
    }),
    createDrawing: vi.fn(async (study, body): Promise<DrawingMutationResponse> => {
      calls.create.push({ study, body });
      const rec = makeRecord({
        ...body,
        drawing_id: `srv-${++seq}`,
        study,
        rev: 1,
      });
      current = { ...current, study, revision: current.revision + 1, drawings: [...current.drawings, rec], active_count: current.drawings.length + 1 };
      return { drawing: rec, study: current };
    }),
    updateDrawing: vi.fn(async (study, drawingId, body): Promise<DrawingMutationResponse> => {
      calls.update.push({ study, drawingId, body });
      const rec = makeRecord({ ...body, drawing_id: drawingId, study, rev: 2 });
      current = {
        ...current,
        revision: current.revision + 1,
        drawings: current.drawings.map((d) => (d.drawing_id === drawingId ? rec : d)),
      };
      return { drawing: rec, study: current };
    }),
    deleteDrawing: vi.fn(async (study, drawingId, revision): Promise<DrawingMutationResponse> => {
      calls.del.push({ study, drawingId, revision });
      const target = current.drawings.find((d) => d.drawing_id === drawingId) ?? makeRecord({ drawing_id: drawingId });
      const rec = { ...target, deleted: true, rev: target.rev + 1 };
      const rest = current.drawings.filter((d) => d.drawing_id !== drawingId);
      current = { ...current, revision: current.revision + 1, drawings: rest, active_count: rest.length };
      return { drawing: rec, study: current };
    }),
  };
  return { api, calls };
}

function setViewportWidth(w: number): void {
  Object.defineProperty(window, "innerWidth", { writable: true, configurable: true, value: w });
  window.dispatchEvent(new Event("resize"));
}

function dispatchPointer(target: EventTarget, type: string, init: { clientX?: number; clientY?: number; button?: number; altKey?: boolean; shiftKey?: boolean } = {}): void {
  const ev = new MouseEvent(type, {
    bubbles: true,
    cancelable: true,
    clientX: init.clientX ?? 0,
    clientY: init.clientY ?? 0,
    button: init.button ?? 0,
    altKey: init.altKey ?? false,
    shiftKey: init.shiftKey ?? false,
  });
  act(() => {
    target.dispatchEvent(ev);
  });
}

const originalGetContext = HTMLCanvasElement.prototype.getContext;
let overlayLogs: CanvasCall[] = [];

beforeEach(() => {
  setViewportWidth(1280);
  overlayLogs = [];
  HTMLCanvasElement.prototype.getContext = vi.fn(() => makeFakeContext(overlayLogs)) as any;
});

afterEach(() => {
  cleanup();
  HTMLCanvasElement.prototype.getContext = originalGetContext;
  document.querySelectorAll("tr").forEach((el) => el.remove());
});

describe("DrawingLayer — single manager primitive, drag overlay, RSI guides & SyncedStack teardown", () => {
  it("attaches exactly 1 manager primitive & 1 overlay canvas per pane even with 200 drawings, draws RSI 30/50/70 guides, and survives slot teardown", async () => {
    const many = Array.from({ length: 200 }, (_, i) =>
      makeRecord({
        drawing_id: `d-${i}`,
        kind: "vline",
        points: [{ t_utc: new Date(BASE_MS + (i + 1) * DAY_MS).toISOString(), v: 30_000 }],
      }),
    );
    const { api } = makeMockApi(makeStudy(many));
    let slots: Readonly<Record<string, DrawingLayerSlot>> = {};

    render(
      <DrawingLayer
        study="bullrun-2022-2025"
        instrument="BTC"
        sourceId="kraken-spot-history"
        chartMaxDateSeen="2027-01-01"
        timeframe="1d"
        api={api}
      >
        {({ paneSlots }) => {
          slots = paneSlots;
          return <div data-testid="stack-placeholder" />;
        }}
      </DrawingLayer>,
    );

    await waitFor(() => expect(api.getStudy).toHaveBeenCalledTimes(1));

    const priceSlot = makeFakeSlotHandle({ paneId: "price", paneIndex: 0, scaleMode: "log", timeframe: "1d", pMin: 10_000, pMax: 100_000 });
    const rsiSlot = makeFakeSlotHandle({ paneId: "rsi14", paneIndex: 1, scaleMode: "linear", timeframe: "1d", pMin: 0, pMax: 100 });

    const disposePrice = slots.price(priceSlot.handle) as () => void;
    const disposeRsi = slots.rsi14(rsiSlot.handle) as () => void;

    // Exactly ONE manager primitive per pane + ONE overlay canvas inside LWC's middle <td><div>
    expect(priceSlot.attachedPrimitives).toHaveLength(1);
    expect(rsiSlot.attachedPrimitives).toHaveLength(1);
    expect(priceSlot.plotDiv.querySelectorAll("canvas.wr-drawing-overlay")).toHaveLength(1);
    expect(rsiSlot.plotDiv.querySelectorAll("canvas.wr-drawing-overlay")).toHaveLength(1);

    // RSI 30/50/70 neutral dashed guide lines render on Pane 2 even when drawings are hidden
    fireEvent.click(screen.getByTestId("wr-action-toggle-visibility"));
    const rsiCalls = rsiSlot.drawPrimitive();
    const guideTextCalls = rsiCalls.filter((c) => c.op === "fillText").map((c) => c.args[0]);
    expect(guideTextCalls).toEqual(["30", "50", "70"]);
    const guideStrokes = rsiCalls.filter((c) => c.op === "stroke");
    expect(guideStrokes).toHaveLength(3);
    expect(guideStrokes.every((s) => JSON.stringify(s.dash) === JSON.stringify([4, 4]))).toBe(true);

    // Price pane has 0 drawing strokes while hidden, 200 strokes once shown again
    expect(priceSlot.drawPrimitive().filter((c) => c.op === "stroke")).toHaveLength(0);
    fireEvent.click(screen.getByTestId("wr-action-toggle-visibility"));
    expect(priceSlot.drawPrimitive().filter((c) => c.op === "stroke")).toHaveLength(200);

    // SyncedStack teardown & re-attachment (zoom/pan refetch): cleans up old canvas/primitive, keeps all 200 drawings
    disposePrice();
    disposeRsi();
    expect(priceSlot.detachedPrimitives).toHaveLength(1);
    expect(rsiSlot.detachedPrimitives).toHaveLength(1);
    expect(priceSlot.plotDiv.querySelectorAll("canvas.wr-drawing-overlay")).toHaveLength(0);

    const priceSlot2 = makeFakeSlotHandle({ paneId: "price", paneIndex: 0, scaleMode: "linear", timeframe: "1w", pMin: 10_000, pMax: 100_000 });
    const disposePrice2 = slots.price(priceSlot2.handle) as () => void;
    expect(priceSlot2.drawPrimitive().filter((c) => c.op === "stroke")).toHaveLength(200);
    disposePrice2();

    priceSlot.cleanupDom();
    rsiSlot.cleanupDom();
    priceSlot2.cleanupDom();
  });

  it("applies §2.4 timeframe rule: price drawings cross 1d<->1w while rsi14 drawings stay on their own timeframe", async () => {
    const { api } = makeMockApi(
      makeStudy([
        makeRecord({ drawing_id: "p-1d", target: "price", timeframe: "1d", kind: "vline", points: [{ t_utc: new Date(BASE_MS + 5 * DAY_MS).toISOString(), v: 30_000 }] }),
        makeRecord({ drawing_id: "r-1d", target: "rsi14", timeframe: "1d", kind: "vline", points: [{ t_utc: new Date(BASE_MS + 5 * DAY_MS).toISOString(), v: 50 }] }),
      ]),
    );
    let slots: Readonly<Record<string, DrawingLayerSlot>> = {};

    render(
      <DrawingLayer
        study="bullrun-2022-2025"
        instrument="BTC"
        sourceId="kraken-spot-history"
        chartMaxDateSeen="2027-01-01"
        timeframe="1w"
        api={api}
      >
        {({ paneSlots }) => {
          slots = paneSlots;
          return null;
        }}
      </DrawingLayer>,
    );
    await waitFor(() => expect(api.getStudy).toHaveBeenCalled());

    const priceW = makeFakeSlotHandle({ paneId: "price", paneIndex: 0, scaleMode: "log", timeframe: "1w", pMin: 10_000, pMax: 100_000 });
    const rsiW = makeFakeSlotHandle({ paneId: "rsi14", paneIndex: 1, scaleMode: "linear", timeframe: "1w", pMin: 0, pMax: 100 });
    const d1 = slots.price(priceW.handle) as () => void;
    const d2 = slots.rsi14(rsiW.handle) as () => void;

    // 1d price vline still renders on 1w
    expect(priceW.drawPrimitive().filter((c) => c.op === "stroke")).toHaveLength(1);
    // 1d rsi14 vline does NOT render on 1w (only the 3 RSI 30/50/70 guide strokes appear)
    expect(rsiW.drawPrimitive().filter((c) => c.op === "stroke")).toHaveLength(3);

    d1();
    d2();
    priceW.cleanupDom();
    rsiW.cleanupDom();
  });
});

describe("DrawingLayer — 5 tools, Alt-snap, drag isolation, setInteractive restoration & keyboard rules", () => {
  it("creates drawings with Alt-snap, drags on overlay canvas without redrawing manager primitive, and restores setInteractive(true) on pointerup, pointercancel, blur, and teardown", async () => {
    const existing = makeRecord({
      drawing_id: "line-1",
      kind: "line",
      points: [
        { t_utc: new Date(BASE_MS + 10 * DAY_MS).toISOString(), v: 20_000 },
        { t_utc: new Date(BASE_MS + 30 * DAY_MS).toISOString(), v: 50_000 },
      ],
    });
    const { api, calls } = makeMockApi(makeStudy([existing]));
    let slots: Readonly<Record<string, DrawingLayerSlot>> = {};

    const bars = [
      { timeMs: BASE_MS + 15 * DAY_MS, open: 28_000, high: 33_000, low: 26_000, close: 31_000 },
      { timeMs: BASE_MS + 25 * DAY_MS, open: 31_000, high: 45_000, low: 30_000, close: 42_000 },
    ];

    render(
      <DrawingLayer
        study="bullrun-2022-2025"
        instrument="BTC"
        sourceId="kraken-spot-history"
        chartMaxDateSeen="2027-01-01"
        timeframe="1d"
        priceSnapBars={bars}
        api={api}
      >
        {({ paneSlots }) => {
          slots = paneSlots;
          return null;
        }}
      </DrawingLayer>,
    );
    await waitFor(() => expect(api.getStudy).toHaveBeenCalled());

    const priceSlot = makeFakeSlotHandle({ paneId: "price", paneIndex: 0, scaleMode: "log", timeframe: "1d", pMin: 10_000, pMax: 100_000 });
    let dispose = slots.price(priceSlot.handle) as () => void;

    // 1. Line tool with Alt-snap -> snaps both endpoints to exact OHLC highs
    fireEvent.click(screen.getByTestId("wr-tool-line"));
    const x1 = priceSlot.handle.timeToX(BASE_MS + 15 * DAY_MS)!;
    const y1 = priceSlot.primarySeries.priceToCoordinate(33_000)!;
    const x2 = priceSlot.handle.timeToX(BASE_MS + 25 * DAY_MS)!;
    const y2 = priceSlot.primarySeries.priceToCoordinate(45_000)!;

    dispatchPointer(priceSlot.plotDiv, "pointerdown", { clientX: x1 + 2, clientY: y1 + 1, altKey: true });
    expect(priceSlot.interactiveHistory[priceSlot.interactiveHistory.length - 1]).toBe(false);
    dispatchPointer(window, "pointermove", { clientX: x2 - 1, clientY: y2 + 1, altKey: true });
    dispatchPointer(window, "pointerup", { clientX: x2 - 1, clientY: y2 + 1, altKey: true });
    expect(priceSlot.interactiveHistory[priceSlot.interactiveHistory.length - 1]).toBe(true);

    await waitFor(() => expect(calls.create).toHaveLength(1));
    expect(calls.create[0].body.kind).toBe("line");
    expect(calls.create[0].body.points[0].v).toBe(33_000);
    expect(calls.create[0].body.points[1].v).toBe(45_000);

    // 2. Date line (vline) & Text note (HTML escaped, never executed)
    fireEvent.click(screen.getByTestId("wr-tool-vline"));
    dispatchPointer(priceSlot.plotDiv, "pointerdown", { clientX: 200, clientY: 120 });
    dispatchPointer(window, "pointerup", { clientX: 200, clientY: 120 });
    await waitFor(() => expect(calls.create).toHaveLength(2));
    expect(calls.create[1].body.kind).toBe("vline");

    fireEvent.click(screen.getByTestId("wr-tool-text"));
    dispatchPointer(priceSlot.plotDiv, "pointerdown", { clientX: 220, clientY: 100 });
    const promptInput = screen.getByTestId("wr-text-prompt-input") as HTMLInputElement;
    fireEvent.change(promptInput, { target: { value: "<script>alert(1)</script>" } });
    fireEvent.click(screen.getByTestId("wr-text-prompt-save"));
    await waitFor(() => expect(calls.create).toHaveLength(3));
    expect(calls.create[2].body.kind).toBe("text");
    expect(calls.create[2].body.text).toBe("<script>alert(1)</script>");
    expect(document.querySelector("script")).toBeNull();

    // 3. Select & drag handle of line-1 -> draws on overlay canvas without calling manager requestUpdate during pointermove
    fireEvent.click(screen.getByTestId("wr-tool-select"));
    const h0x = priceSlot.handle.timeToX(BASE_MS + 10 * DAY_MS)!;
    const h0y = priceSlot.primarySeries.priceToCoordinate(20_000)!;
    dispatchPointer(priceSlot.plotDiv, "pointerdown", { clientX: h0x, clientY: h0y });
    expect(priceSlot.interactiveHistory[priceSlot.interactiveHistory.length - 1]).toBe(false);

    const updatesBeforeMove = priceSlot.requestUpdateSpy.mock.calls.length;
    overlayLogs.length = 0;
    dispatchPointer(window, "pointermove", { clientX: h0x + 30, clientY: h0y - 20 });
    dispatchPointer(window, "pointermove", { clientX: h0x + 50, clientY: h0y - 30 });
    expect(priceSlot.requestUpdateSpy.mock.calls.length).toBe(updatesBeforeMove);
    expect(overlayLogs.some((c) => c.op === "stroke")).toBe(true);

    // 4. pointercancel restores setInteractive(true) without committing
    dispatchPointer(window, "pointercancel");
    expect(priceSlot.interactiveHistory[priceSlot.interactiveHistory.length - 1]).toBe(true);
    expect(calls.update).toHaveLength(0);

    // 5. window blur mid-drag restores setInteractive(true)
    dispatchPointer(priceSlot.plotDiv, "pointerdown", { clientX: h0x, clientY: h0y });
    expect(priceSlot.interactiveHistory[priceSlot.interactiveHistory.length - 1]).toBe(false);
    act(() => {
      window.dispatchEvent(new Event("blur"));
    });
    expect(priceSlot.interactiveHistory[priceSlot.interactiveHistory.length - 1]).toBe(true);

    // 6. slot teardown mid-drag restores setInteractive(true)
    dispatchPointer(priceSlot.plotDiv, "pointerdown", { clientX: h0x, clientY: h0y });
    expect(priceSlot.interactiveHistory[priceSlot.interactiveHistory.length - 1]).toBe(false);
    dispose();
    expect(priceSlot.interactiveHistory[priceSlot.interactiveHistory.length - 1]).toBe(true);

    priceSlot.cleanupDom();
  });

  it("honours Escape to stop and Delete only when a drawing is selected and no text field has focus", async () => {
    const existing = makeRecord({ drawing_id: "d-sel", text: "my note" });
    const { api, calls } = makeMockApi(makeStudy([existing]));
    let slots: Readonly<Record<string, DrawingLayerSlot>> = {};

    render(
      <DrawingLayer
        study="bullrun-2022-2025"
        instrument="BTC"
        sourceId="kraken-spot-history"
        chartMaxDateSeen="2027-01-01"
        timeframe="1d"
        api={api}
      >
        {({ paneSlots }) => {
          slots = paneSlots;
          return null;
        }}
      </DrawingLayer>,
    );
    await waitFor(() => expect(api.getStudy).toHaveBeenCalled());

    const priceSlot = makeFakeSlotHandle({ paneId: "price", paneIndex: 0, scaleMode: "log", timeframe: "1d", pMin: 10_000, pMax: 100_000 });
    const dispose = slots.price(priceSlot.handle) as () => void;

    // Escape switches an active drawing tool back to select
    fireEvent.click(screen.getByTestId("wr-tool-ellipse"));
    expect(screen.getByTestId("wr-tool-ellipse").getAttribute("aria-pressed")).toBe("true");
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.getByTestId("wr-tool-select").getAttribute("aria-pressed")).toBe("true");

    // Select d-sel by clicking handle 0
    const hx = priceSlot.handle.timeToX(BASE_MS + 10 * DAY_MS)!;
    const hy = priceSlot.primarySeries.priceToCoordinate(20_000)!;
    dispatchPointer(priceSlot.plotDiv, "pointerdown", { clientX: hx, clientY: hy });
    dispatchPointer(window, "pointerup");
    expect(screen.getByTestId("wr-drawing-inspector")).toBeTruthy();

    // Focus the note text field -> pressing Delete MUST NOT delete the drawing
    const noteInput = screen.getByTestId("wr-inspector-text") as HTMLInputElement;
    noteInput.focus();
    fireEvent.keyDown(noteInput, { key: "Delete" });
    expect(calls.del).toHaveLength(0);
    expect(screen.getByTestId("wr-drawing-inspector")).toBeTruthy();

    // Blur text field -> pressing Delete deletes the selected drawing
    noteInput.blur();
    fireEvent.keyDown(window, { key: "Delete" });
    await waitFor(() => expect(calls.del).toHaveLength(1));
    expect(calls.del[0].drawingId).toBe("d-sel");

    dispose();
    priceSlot.cleanupDom();
  });
});

describe("DrawingLayer — Note N4 unsaved edits, 409 conflict, 80% cap, phone read-only, a11y & F-G6", () => {
  it("N4: keeps failed save on screen marked Not saved across 409 reload until saved again or discarded, and shows 80% near_limit banner", async () => {
    const rec = makeRecord({ drawing_id: "d-1", text: "original" });
    const initial = makeStudy([rec], { near_limit: true, revision: 2 });
    const { api } = makeMockApi(initial);

    // First create fails with HTTP 409 revision-conflict; second succeeds; later update fails with 503
    const conflictErr = new ObservationsApiError("Revision conflict", 409, "revision-conflict");
    const realCreate = api.createDrawing;
    const realUpdate = api.updateDrawing;
    let attempt = 0;
    let failNextUpdate = false;
    api.createDrawing = vi.fn(async (study, body) => {
      attempt += 1;
      if (attempt === 1) throw conflictErr;
      return realCreate(study, body);
    });
    api.updateDrawing = vi.fn(async (study, drawingId, body) => {
      if (failNextUpdate) throw new ObservationsApiError("Service busy", 503, "busy");
      return realUpdate(study, drawingId, body);
    });

    let slots: Readonly<Record<string, DrawingLayerSlot>> = {};
    render(
      <DrawingLayer
        study="bullrun-2022-2025"
        instrument="BTC"
        sourceId="kraken-spot-history"
        chartMaxDateSeen="2027-01-01"
        timeframe="1d"
        api={api}
      >
        {({ paneSlots }) => {
          slots = paneSlots;
          return null;
        }}
      </DrawingLayer>,
    );

    await waitFor(() => expect(screen.getByTestId("wr-near-limit-banner")).toBeTruthy());

    const priceSlot = makeFakeSlotHandle({ paneId: "price", paneIndex: 0, scaleMode: "log", timeframe: "1d", pMin: 10_000, pMax: 100_000 });
    const dispose = slots.price(priceSlot.handle) as () => void;

    // Create a vline -> fails with 409 -> stays rendered (dashed + "not saved") + conflict & unsaved banners shown
    fireEvent.click(screen.getByTestId("wr-tool-vline"));
    dispatchPointer(priceSlot.plotDiv, "pointerdown", { clientX: 250, clientY: 100 });
    dispatchPointer(window, "pointerup");

    await waitFor(() => expect(screen.getByTestId("wr-conflict-banner")).toBeTruthy());
    expect(screen.getByTestId("wr-toolbar-unsaved-count").textContent).toContain("Not saved: 1");
    const drawCalls = priceSlot.drawPrimitive();
    expect(drawCalls.some((c) => c.op === "fillText" && c.args[0] === "not saved")).toBe(true);

    // Reload study from server -> unsaved drawing STILL preserved (N4)
    fireEvent.click(screen.getByTestId("wr-conflict-reload"));
    await waitFor(() => expect(screen.queryByTestId("wr-conflict-banner")).toBeNull());
    expect(screen.getByTestId("wr-toolbar-unsaved-count").textContent).toContain("Not saved: 1");

    // Click Save again -> succeeds and clears unsaved notice
    const retryBtn = screen.getByTestId("wr-inspector-retry");
    fireEvent.click(retryBtn);
    await waitFor(() => expect(screen.queryByTestId("wr-toolbar-unsaved-count")).toBeNull());

    // Now fail an update and verify Discard reverts cleanly
    failNextUpdate = true;
    fireEvent.click(screen.getByTestId("wr-inspector-retrospective"));
    await waitFor(() => expect(screen.getByTestId("wr-inspector-unsaved")).toBeTruthy());
    fireEvent.click(screen.getByTestId("wr-inspector-discard"));
    await waitFor(() => expect(screen.queryByTestId("wr-inspector-unsaved")).toBeNull());

    dispose();
    priceSlot.cleanupDom();
  });

  it("below 640 px (phone), toolbar is absent and drawings stay visible read-only", async () => {
    setViewportWidth(375);
    const rec = makeRecord({ drawing_id: "d-phone", kind: "vline", points: [{ t_utc: new Date(BASE_MS + 10 * DAY_MS).toISOString(), v: 30_000 }] });
    const { api, calls } = makeMockApi(makeStudy([rec]));
    let slots: Readonly<Record<string, DrawingLayerSlot>> = {};

    render(
      <DrawingLayer
        study="bullrun-2022-2025"
        instrument="BTC"
        sourceId="kraken-spot-history"
        chartMaxDateSeen="2027-01-01"
        timeframe="1d"
        api={api}
      >
        {({ paneSlots }) => {
          slots = paneSlots;
          return null;
        }}
      </DrawingLayer>,
    );
    await waitFor(() => expect(api.getStudy).toHaveBeenCalled());

    expect(screen.queryByTestId("wr-drawing-toolbar")).toBeNull();
    expect(screen.getByTestId("wr-drawing-layer").getAttribute("data-readonly")).toBe("true");

    const priceSlot = makeFakeSlotHandle({ paneId: "price", paneIndex: 0, scaleMode: "log", timeframe: "1d", pMin: 10_000, pMax: 100_000 });
    const dispose = slots.price(priceSlot.handle) as () => void;

    // Saved drawing still renders read-only
    expect(priceSlot.drawPrimitive().filter((c) => c.op === "stroke")).toHaveLength(1);

    // Tapping plot does not create or select anything
    dispatchPointer(priceSlot.plotDiv, "pointerdown", { clientX: 100, clientY: 100 });
    expect(calls.create).toHaveLength(0);
    expect(screen.queryByTestId("wr-drawing-inspector")).toBeNull();

    dispose();
    priceSlot.cleanupDom();
  });

  it("gives every button a screen-reader name, isolates owner words in data-owner-note='true', and passes F-G6 & lexical guards", async () => {
    const ownerRec = makeRecord({
      drawing_id: "d-owner",
      role: "distribution",
      text: "distribution leg 1 base",
    });
    const { api } = makeMockApi(makeStudy([ownerRec], { near_limit: true }));
    let slots: Readonly<Record<string, DrawingLayerSlot>> = {};

    const { container } = render(
      <DrawingLayer
        study="bullrun-2022-2025"
        instrument="BTC"
        sourceId="kraken-spot-history"
        chartMaxDateSeen="2027-01-01"
        timeframe="1d"
        api={api}
      >
        {({ paneSlots }) => {
          slots = paneSlots;
          return null;
        }}
      </DrawingLayer>,
    );
    await waitFor(() => expect(api.getStudy).toHaveBeenCalled());

    const priceSlot = makeFakeSlotHandle({ paneId: "price", paneIndex: 0, scaleMode: "log", timeframe: "1d", pMin: 10_000, pMax: 100_000 });
    const dispose = slots.price(priceSlot.handle) as () => void;

    // Select ownerRec so inspector + owner tag options render
    const hx = priceSlot.handle.timeToX(BASE_MS + 10 * DAY_MS)!;
    const hy = priceSlot.primarySeries.priceToCoordinate(20_000)!;
    dispatchPointer(priceSlot.plotDiv, "pointerdown", { clientX: hx, clientY: hy });
    dispatchPointer(window, "pointerup");
    expect(screen.getByTestId("wr-drawing-inspector")).toBeTruthy();

    // Every rendered button has an explicit aria-label for screen readers
    const buttons = Array.from(container.querySelectorAll("button"));
    expect(buttons.length).toBeGreaterThanOrEqual(11);
    for (const btn of buttons) {
      expect((btn.getAttribute("aria-label") ?? "").trim().length).toBeGreaterThan(0);
    }

    // Collect all DOM text outside [data-owner-note="true"]
    const collectNonOwnerText = (root: Element): string => {
      const chunks: string[] = [];
      const walk = (node: Node) => {
        if (node.nodeType === Node.ELEMENT_NODE) {
          const el = node as Element;
          if (el.getAttribute("data-owner-note") === "true") return;
          for (const child of Array.from(el.childNodes)) walk(child);
        } else if (node.nodeType === Node.TEXT_NODE && node.textContent) {
          chunks.push(node.textContent);
        }
      };
      walk(root);
      return chunks.join(" ");
    };

    const nonOwnerText = collectNonOwnerText(container);
    const phaseRe = /\b(?:base|leg\s*[1-3]|distribution)\b/i;
    const forbiddenWords = [
      "sentiment", "score", "rank", "signal", "verdict", "rating", "confidence",
      "recommend", "suggest", "pick", "leader", "laggard", "outperform", "importance",
      "pressure", "overhang", "resilien", "buying", "selling", "dumping", "accumulation",
    ];
    expect(nonOwnerText).not.toMatch(phaseRe);
    for (const w of forbiddenWords) {
      expect(nonOwnerText.toLowerCase()).not.toContain(w);
    }

    // Planted mistake check: text outside data-owner-note containing a phase word MUST fail
    expect("computed distribution stage").toMatch(phaseRe);

    // Source guard across all 4 PR 4 files: zero forbidden lexical tokens, zero unsafe browser APIs
    const labelRe = new RegExp(
      `\\b(?:${"aggres" + "sive"}|${"delta"}(?:[ \\t\\r\\n]+|-)${"neutral"}|${"pas" + "sive"}|${"bul" + "lish"}|${"bea" + "rish"})\\b`,
      "i",
    );
    const dir = path.resolve(__dirname, "..");
    for (const rel of ["DrawingLayer.tsx", "DrawingToolbar.tsx", "war-room-drawings.css", "__tests__/drawing-layer.test.tsx"]) {
      const src = fs.readFileSync(path.join(dir, rel), "utf8");
      expect(src, `${rel} contains forbidden label token`).not.toMatch(labelRe);
      if (!rel.includes("__tests__")) {
        expect(src, `${rel} uses dangerouslySetInnerHTML`).not.toContain("dangerouslySetInnerHTML");
        expect(src, `${rel} uses crypto.subtle`).not.toContain("crypto.subtle");
        expect(src, `${rel} uses navigator.clipboard`).not.toContain("navigator.clipboard");
      }
    }

    dispose();
    priceSlot.cleanupDom();
  });

  it("wires live into SyncedStack paneSlots and disposes primitives/interactive lock BEFORE chart.remove() (C6)", async () => {
    const order: string[] = [];
    const { tr: tr0 } = makeLwcRowElement(800, 260);
    const { tr: tr1 } = makeLwcRowElement(800, 140);
    const paneEls = [tr0, tr1];

    const fakeLwc = {
      createChart: vi.fn(() => {
        const paneObjs = paneEls.map((el) => ({
          setStretchFactor: vi.fn(),
          getHTMLElement: vi.fn(() => el),
        }));
        return {
          addSeries: vi.fn(() => ({
            setData: vi.fn(),
            applyOptions: vi.fn(),
            attachPrimitive: vi.fn((p: any) => {
              order.push("attachPrimitive");
              p.attached?.({ requestUpdate: vi.fn() });
            }),
            detachPrimitive: vi.fn(() => order.push("detachPrimitive")),
            priceToCoordinate: vi.fn((v: number) => 200 - v * 0.001),
            coordinateToPrice: vi.fn((y: number) => (200 - y) * 1000),
            data: vi.fn(() => []),
          })),
          removeSeries: vi.fn(),
          clearCrosshairPosition: vi.fn(),
          subscribeCrosshairMove: vi.fn(),
          timeScale: vi.fn(() => ({
            logicalToCoordinate: vi.fn((i: number) => 40 + i * 10),
            subscribeVisibleLogicalRangeChange: vi.fn(),
            fitContent: vi.fn(),
            getVisibleRange: vi.fn(() => ({ from: BASE_MS / 1000, to: (BASE_MS + 10 * DAY_MS) / 1000 })),
          })),
          priceScale: vi.fn(() => ({ applyOptions: vi.fn() })),
          panes: vi.fn(() => paneObjs),
          applyOptions: vi.fn((opts: Record<string, unknown>) => {
            if ("handleScroll" in opts) order.push(`interactive:${String(opts.handleScroll)}`);
          }),
          remove: vi.fn(() => order.push("chart.remove")),
        };
      }),
      CandlestickSeries: "CandlestickSeries",
      LineSeries: "LineSeries",
      AreaSeries: "AreaSeries",
      ColorType: { Solid: "solid" },
      CrosshairMode: { Normal: 0 },
      LineType: { WithSteps: 1 },
      PriceScaleMode: { Normal: 0, Logarithmic: 1 },
    } as unknown as typeof import("lightweight-charts");

    const panes: PaneDef[] = [
      { paneId: "price", scaleMode: "log", series: [{ refId: "btc", kind: "ohlc", label: "BTC" }] },
      { paneId: "rsi14", scaleMode: "linear", series: [{ refId: "rsi", kind: "line", label: "RSI 14" }] },
    ];
    const fetcher = vi.fn(async (_q: CatalogQuery): Promise<CatalogQueryResponse> => ({
      generated_at: "2027-01-01T00:00:00Z",
      request_sha256: "0".repeat(64),
      as_of_mode: "latest",
      as_of_ms: null,
      ingest_cutoff: null,
      panes: [
        {
          pane_id: "price",
          series: [{
            ref_id: "btc", series_id: null, ohlc_group: "ohlcv:kraken-spot-history:BTCUSD:1d", kind: "ohlc",
            state: "ok", job_id: null, cadence: "1d", native_step_ms: DAY_MS,
            timestamps_ms: [BASE_MS, BASE_MS + DAY_MS], values: null,
            ohlc: { open: [30_000, 31_000], high: [32_000, 33_000], low: [29_000, 30_000], close: [31_000, 32_000], volume: [10, 12] },
            gap_flags: [false, false], as_of_dates: ["2024-01-02T00:00:00Z", "2024-01-03T00:00:00Z"],
            transform_chain: [], causal: true, badge: null, decimation: null, extras: null, anchor_ms: null,
            chart_health: { state: "current", reasons: [] },
          }],
        },
        {
          pane_id: "rsi14",
          series: [{
            ref_id: "rsi", series_id: "ohlcv:kraken-spot-history:BTCUSD:1d:close", ohlc_group: null, kind: "line",
            state: "ok", job_id: null, cadence: "1d", native_step_ms: DAY_MS,
            timestamps_ms: [BASE_MS, BASE_MS + DAY_MS], values: [48, 52], ohlc: null,
            gap_flags: [false, false], as_of_dates: ["2024-01-02T00:00:00Z", "2024-01-03T00:00:00Z"],
            transform_chain: [], causal: true, badge: null, decimation: null, extras: null, anchor_ms: null,
            chart_health: { state: "current", reasons: [] },
          }],
        },
      ],
      markers: [],
      problems: {},
    }));

    const { api } = makeMockApi(makeStudy([]));
    const { unmount } = render(
      <EpochSyncProvider>
        <DrawingLayer
          study="bullrun-2022-2025"
          instrument="BTC"
          sourceId="kraken-spot-history"
          chartMaxDateSeen="2027-01-01"
          timeframe="1d"
          api={api}
        >
          {({ paneSlots }) => (
            <SyncedStack
              panes={panes}
              fromMs={BASE_MS}
              toMs={BASE_MS + 10 * DAY_MS}
              paneSlots={paneSlots}
              loadCharts={async () => fakeLwc}
              queryFetcher={fetcher}
            />
          )}
        </DrawingLayer>
      </EpochSyncProvider>,
    );

    await waitFor(() => {
      expect(tr0.querySelectorAll("canvas.wr-drawing-overlay")).toHaveLength(1);
      expect(tr1.querySelectorAll("canvas.wr-drawing-overlay")).toHaveLength(1);
    });

    // Start placing a line on price pane (locks interactive), then unmount SyncedStack mid-gesture
    fireEvent.click(screen.getByTestId("wr-tool-line"));
    const plotDiv0 = tr0.querySelector("td:nth-child(2) > div") as HTMLElement;
    dispatchPointer(plotDiv0, "pointerdown", { clientX: 60, clientY: 120 });
    expect(order).toContain("interactive:false");

    unmount();
    const removeIdx = order.indexOf("chart.remove");
    const restoreIdx = order.lastIndexOf("interactive:true");
    const detachIdx = order.lastIndexOf("detachPrimitive");
    expect(removeIdx).toBeGreaterThan(-1);
    expect(restoreIdx).toBeGreaterThan(-1);
    expect(restoreIdx).toBeLessThan(removeIdx);
    expect(detachIdx).toBeLessThan(removeIdx);
    expect(tr0.querySelectorAll("canvas.wr-drawing-overlay")).toHaveLength(0);
    expect(tr1.querySelectorAll("canvas.wr-drawing-overlay")).toHaveLength(0);
  });

  it("supports ellipse, price_range, undo/redo, and validated study creation/switching", async () => {
    const { api, calls } = makeMockApi(makeStudy([]));
    let slots: Readonly<Record<string, DrawingLayerSlot>> = {};

    render(
      <DrawingLayer
        study="bullrun-2022-2025"
        instrument="BTC"
        sourceId="kraken-spot-history"
        chartMaxDateSeen="2027-01-01"
        timeframe="1d"
        api={api}
      >
        {({ paneSlots }) => {
          slots = paneSlots;
          return null;
        }}
      </DrawingLayer>,
    );
    await waitFor(() => expect(api.getStudy).toHaveBeenCalledWith("bullrun-2022-2025", expect.any(Object)));

    const priceSlot = makeFakeSlotHandle({ paneId: "price", paneIndex: 0, scaleMode: "log", timeframe: "1d", pMin: 10_000, pMax: 100_000 });
    const dispose = slots.price(priceSlot.handle) as () => void;

    // Ellipse (click-move-click)
    fireEvent.click(screen.getByTestId("wr-tool-ellipse"));
    dispatchPointer(priceSlot.plotDiv, "pointerdown", { clientX: 100, clientY: 180 });
    dispatchPointer(window, "pointerup", { clientX: 100, clientY: 180 });
    dispatchPointer(window, "pointermove", { clientX: 200, clientY: 100 });
    dispatchPointer(priceSlot.plotDiv, "pointerdown", { clientX: 200, clientY: 100 });
    await waitFor(() => expect(calls.create).toHaveLength(1));
    expect(calls.create[0].body.kind).toBe("ellipse");

    // Price range (press-drag-release)
    fireEvent.click(screen.getByTestId("wr-tool-price_range"));
    dispatchPointer(priceSlot.plotDiv, "pointerdown", { clientX: 150, clientY: 200 });
    dispatchPointer(window, "pointermove", { clientX: 260, clientY: 90 });
    dispatchPointer(window, "pointerup", { clientX: 260, clientY: 90 });
    await waitFor(() => expect(calls.create).toHaveLength(2));
    expect(calls.create[1].body.kind).toBe("price_range");

    // Undo deletes the price_range on server; Redo recreates it
    fireEvent.click(screen.getByTestId("wr-action-undo"));
    await waitFor(() => expect(calls.del).toHaveLength(1));
    fireEvent.click(screen.getByTestId("wr-action-redo"));
    await waitFor(() => expect(calls.create).toHaveLength(3));

    // New study validation rejects invalid slug, accepts valid slug
    fireEvent.click(screen.getByTestId("wr-study-new-btn"));
    fireEvent.change(screen.getByTestId("wr-study-new-input"), { target: { value: "Bad Name!" } });
    fireEvent.click(screen.getByTestId("wr-study-new-confirm"));
    expect(screen.getByTestId("wr-study-slug-error")).toBeTruthy();

    fireEvent.change(screen.getByTestId("wr-study-new-input"), { target: { value: "cycle-2026" } });
    fireEvent.click(screen.getByTestId("wr-study-new-confirm"));
    await waitFor(() => expect(calls.getStudy).toContain("cycle-2026"));

    dispose();
    priceSlot.cleanupDom();
  });

  it("Review #1–#4 in DrawingLayer: late save answer, reload mid-save, undo after save, and delete of in-flight create", async () => {
    const recA = makeRecord({ drawing_id: "d-a", text: "start" });
    const { api, calls } = makeMockApi(makeStudy([recA], { revision: 1 }));
    const realCreate = api.createDrawing;
    const realUpdate = api.updateDrawing;

    // 1. Late answer for edit A while edit B is staged and B later fails
    let resolveEditA!: (res: DrawingMutationResponse) => void;
    let updateCall = 0;
    api.updateDrawing = vi.fn(async (study, drawingId, body) => {
      updateCall += 1;
      if (updateCall === 1) {
        return await new Promise<DrawingMutationResponse>((resolve) => {
          resolveEditA = resolve;
        });
      }
      if (updateCall === 2) {
        throw new ObservationsApiError("Network dropped", 503, "busy");
      }
      return realUpdate(study, drawingId, body);
    });

    // 2 & 4. Configurable create hook for in-flight create + reload / delete
    let holdNextCreate = false;
    let heldCreateCalls = 0;
    let resolveCreate!: (res: DrawingMutationResponse) => void;
    api.createDrawing = vi.fn(async (study, body) => {
      if (holdNextCreate) {
        holdNextCreate = false;
        heldCreateCalls += 1;
        return await new Promise<DrawingMutationResponse>((resolve) => {
          resolveCreate = resolve;
        });
      }
      return realCreate(study, body);
    });

    let slots: Readonly<Record<string, DrawingLayerSlot>> = {};
    render(
      <DrawingLayer
        study="bullrun-2022-2025"
        instrument="BTC"
        sourceId="kraken-spot-history"
        chartMaxDateSeen="2027-01-01"
        timeframe="1d"
        api={api}
      >
        {({ paneSlots }) => {
          slots = paneSlots;
          return null;
        }}
      </DrawingLayer>,
    );
    await waitFor(() => expect(api.getStudy).toHaveBeenCalledTimes(1));

    const priceSlot = makeFakeSlotHandle({ paneId: "price", paneIndex: 0, scaleMode: "log", timeframe: "1d", pMin: 10_000, pMax: 100_000 });
    const dispose = slots.price(priceSlot.handle) as () => void;

    // Select d-a
    const hx = priceSlot.handle.timeToX(BASE_MS + 10 * DAY_MS)!;
    const hy = priceSlot.primarySeries.priceToCoordinate(20_000)!;
    dispatchPointer(priceSlot.plotDiv, "pointerdown", { clientX: hx, clientY: hy });
    dispatchPointer(window, "pointerup");

    // Stage edit A ("edit A") and wait until edit A is in flight
    const noteInput = screen.getByTestId("wr-inspector-text") as HTMLInputElement;
    fireEvent.change(noteInput, { target: { value: "edit A" } });
    fireEvent.blur(noteInput);
    await waitFor(() => expect(updateCall).toBe(1));

    // Stage newer edit B ("edit B") while edit A is still in flight
    fireEvent.change(noteInput, { target: { value: "edit B" } });
    fireEvent.blur(noteInput);

    // Edit A answers late -> edit B runs and fails -> edit B MUST remain in the input marked Not saved
    const savedA = makeRecord({ drawing_id: "d-a", text: "edit A", rev: 2 });
    await act(async () => {
      resolveEditA({ drawing: savedA, study: makeStudy([savedA], { revision: 2 }) });
    });
    await waitFor(() => expect(screen.getByTestId("wr-inspector-unsaved")).toBeTruthy());
    expect((screen.getByTestId("wr-inspector-text") as HTMLInputElement).value).toBe("edit B");

    // Retry B (succeeds via realUpdate -> rev 3), then Undo MUST send an update back to "edit A" on server
    fireEvent.click(screen.getByTestId("wr-inspector-retry"));
    await waitFor(() => expect(screen.queryByTestId("wr-inspector-unsaved")).toBeNull());
    fireEvent.click(screen.getByTestId("wr-action-undo"));
    await waitFor(() => expect(calls.update.some((u) => u.drawingId === "d-a" && u.body.text === "edit A")).toBe(true));

    // 4. Delete a brand-new drawing while its create request is still in flight -> server MUST delete it after create answers
    holdNextCreate = true;
    fireEvent.click(screen.getByTestId("wr-tool-vline"));
    dispatchPointer(priceSlot.plotDiv, "pointerdown", { clientX: 240, clientY: 120 });
    dispatchPointer(window, "pointerup");
    await waitFor(() => expect(heldCreateCalls).toBe(1));

    // Delete it immediately while create is still in flight
    fireEvent.click(screen.getByTestId("wr-inspector-delete"));
    const srvOrphan = makeRecord({ drawing_id: "srv-in-flight", kind: "vline", points: [{ t_utc: new Date(BASE_MS + 24 * DAY_MS).toISOString(), v: 30_000 }] });
    await act(async () => {
      resolveCreate({ drawing: srvOrphan, study: makeStudy([savedA, srvOrphan], { revision: 5 }) });
    });
    await waitFor(() => expect(calls.del.some((d) => d.drawingId === "srv-in-flight")).toBe(true));

    // 3b. Saved create -> undo -> redo never duplicates local-1 beside server drawing
    fireEvent.click(screen.getByTestId("wr-tool-vline"));
    dispatchPointer(priceSlot.plotDiv, "pointerdown", { clientX: 260, clientY: 120 });
    dispatchPointer(window, "pointerup");
    await waitFor(() => expect(calls.create).toHaveLength(1));
    fireEvent.click(screen.getByTestId("wr-action-undo"));
    await waitFor(() => expect(calls.del).toHaveLength(2));
    fireEvent.click(screen.getByTestId("wr-action-redo"));
    await waitFor(() => expect(calls.create).toHaveLength(2));
    expect(priceSlot.drawPrimitive().filter((c) => c.op === "stroke")).toHaveLength(2); // d-a + single recreated vline

    dispose();
    priceSlot.cleanupDom();
  });
});
