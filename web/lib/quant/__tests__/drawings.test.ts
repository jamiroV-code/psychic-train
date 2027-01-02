import { describe, expect, it } from "vitest";
import type { DrawingFields, DrawingMutationResponse, DrawingRecord, DrawingScale, StudyResponse } from "@/lib/api/observations";
import { createGridCoordinateMapper, GRID_ORIGIN_SEC } from "@/lib/quant/stack/grid";
import {
  beginRetrySave,
  createDrawingEditorState,
  discardUnsaved,
  filterDrawingsForPane,
  formatPointTimeUtc,
  hitTestDrawings,
  hydrateStudy,
  interpolateLineValue,
  markSaveFailed,
  markSaveSucceeded,
  projectDrawing,
  redoDrawingState,
  snapToLine,
  snapToOhlc,
  stageCreate,
  stageDelete,
  stageUpdate,
  toDrawingPayload,
  undoDrawingState,
  type OhlcSnapBar,
  type PaneCoordMapper,
  type ScreenPoint,
} from "@/lib/quant/stack/drawings";

function mulberry32(seed: number) {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function makeMapper(opts: {
  scaleMode: DrawingScale;
  stepSec: number;
  firstSlotMs: number;
  x0?: number;
  dx: number;
  width?: number;
  height?: number;
  pMin: number;
  pMax: number;
}): PaneCoordMapper {
  const width = opts.width ?? 1200;
  const height = opts.height ?? 500;
  const x0 = opts.x0 ?? 40;
  const grid = createGridCoordinateMapper(
    Math.floor(opts.firstSlotMs / 1000),
    opts.stepSec,
    (logical) => x0 + logical * opts.dx,
  );
  const lnMin = Math.log(opts.pMin);
  const lnSpan = Math.log(opts.pMax) - lnMin;
  const linSpan = opts.pMax - opts.pMin;

  return {
    scaleMode: opts.scaleMode,
    width,
    height,
    timeToX: grid.timeToX,
    xToTime: grid.xToTime,
    priceToY(v: number): number | null {
      if (!Number.isFinite(v)) return null;
      if (opts.scaleMode === "log") {
        if (v <= 0) return null;
        return height * (1 - (Math.log(v) - lnMin) / lnSpan);
      }
      return height * (1 - (v - opts.pMin) / linSpan);
    },
    yToPrice(py: number): number | null {
      if (!Number.isFinite(py)) return null;
      const frac = 1 - py / height;
      if (opts.scaleMode === "log") return Math.exp(lnMin + frac * lnSpan);
      return opts.pMin + frac * linSpan;
    },
  };
}

/** Evaluate rendered polyline y at a given screen x by linear interpolation between bracketing vertices. */
function polylineYAtX(poly: readonly ScreenPoint[], x: number): number | null {
  if (poly.length < 2) return null;
  for (let i = 1; i < poly.length; i++) {
    const a = poly[i - 1];
    const b = poly[i];
    const minX = Math.min(a.x, b.x) - 1e-6;
    const maxX = Math.max(a.x, b.x) + 1e-6;
    if (x >= minX && x <= maxX) {
      const dx = b.x - a.x;
      if (Math.abs(dx) < 1e-9) return (a.y + b.y) / 2;
      const t = (x - a.x) / dx;
      return a.y + t * (b.y - a.y);
    }
  }
  return null;
}

function makeRecord(overrides: Partial<DrawingRecord> = {}): DrawingRecord {
  return {
    drawing_id: "d-1",
    rev: 1,
    prev_sha256: null,
    sha256: "abc",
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
      { t_utc: "2022-11-21", v: 15_700 },
      { t_utc: "2025-10-06", v: 126_000 },
    ],
    extend_right: false,
    role: "leg",
    leg_number: 1,
    text: "",
    retrospective_reference: false,
    ...overrides,
  };
}

describe("stack/drawings — F-G3 coordinate fidelity & planted mistakes", () => {
  it("projects 500 seeded pairs across log/linear and daily/weekly within <= 1 px after JSON reload", () => {
    const rand = mulberry32(20270102);
    const firstSlotMs = Date.UTC(2021, 0, 4); // Monday
    const dayMs = 86_400_000;
    const mappers: Record<string, PaneCoordMapper> = {
      "1d-log": makeMapper({ scaleMode: "log", stepSec: 86_400, firstSlotMs, dx: 0.7, pMin: 1_000, pMax: 150_000 }),
      "1d-linear": makeMapper({ scaleMode: "linear", stepSec: 86_400, firstSlotMs, dx: 0.7, pMin: 1_000, pMax: 150_000 }),
      "1w-log": makeMapper({ scaleMode: "log", stepSec: 7 * 86_400, firstSlotMs, dx: 4.9, pMin: 1_000, pMax: 150_000 }),
      "1w-linear": makeMapper({ scaleMode: "linear", stepSec: 7 * 86_400, firstSlotMs, dx: 4.9, pMin: 1_000, pMax: 150_000 }),
    };

    for (let i = 0; i < 500; i++) {
      const d0 = Math.floor(rand() * 1_100);
      const spanDays = 5 + Math.floor(rand() * 450);
      const t0 = firstSlotMs + d0 * dayMs + (i % 2 === 0 ? 0 : 12 * 3_600_000); // mix on-grid & off-grid
      const t1 = t0 + spanDays * dayMs;
      // Wide positive price span ($1,200 .. $140,000)
      const v0 = Math.exp(Math.log(1_200) + rand() * (Math.log(140_000) - Math.log(1_200)));
      const v1 = Math.exp(Math.log(1_200) + rand() * (Math.log(140_000) - Math.log(1_200)));
      const drawingScale: DrawingScale = i % 2 === 0 ? "log" : "linear";

      // Simulate persistence round-trip through JSON
      const saved = makeRecord({
        scale: drawingScale,
        points: [
          { t_utc: formatPointTimeUtc(t0), v: v0 },
          { t_utc: formatPointTimeUtc(t1), v: v1 },
        ],
      });
      const reloaded = JSON.parse(JSON.stringify(saved)) as DrawingRecord;

      for (const mapper of Object.values(mappers)) {
        const projected = projectDrawing(reloaded, mapper);
        expect(projected).not.toBeNull();
        expect(projected!.kind).toBe("line");
        if (projected!.kind !== "line") continue;

        // Anchors round-trip within <= 1 px
        expect(Math.abs(projected!.handles[0].x - mapper.timeToX(t0)!)).toBeLessThanOrEqual(1);
        expect(Math.abs(projected!.handles[0].y - mapper.priceToY(v0)!)).toBeLessThanOrEqual(1);
        expect(Math.abs(projected!.handles[1].x - mapper.timeToX(t1)!)).toBeLessThanOrEqual(1);
        expect(Math.abs(projected!.handles[1].y - mapper.priceToY(v1)!)).toBeLessThanOrEqual(1);

        // Interior samples along polyline match exact mathematical v(t) within <= 1 px
        for (const frac of [0.15, 0.5, 0.85]) {
          const tTest = t0 + frac * (t1 - t0);
          const xTest = mapper.timeToX(tTest)!;
          if (xTest < 0 || xTest > mapper.width) continue;
          const vExpected = interpolateLineValue({ tMs: t0, v: v0 }, { tMs: t1, v: v1 }, drawingScale, tTest)!;
          const yExpected = mapper.priceToY(vExpected)!;
          const yRendered = polylineYAtX(projected!.polyline, xTest);
          expect(yRendered).not.toBeNull();
          expect(Math.abs(yRendered! - yExpected)).toBeLessThanOrEqual(1);
        }
      }
    }
  });

  it("distinguishes log vs linear lines (> 5 px midpoint delta across 5x span) and fails the planted straight-pixel mistake", () => {
    const firstSlotMs = Date.UTC(2022, 0, 3);
    const t0 = Date.UTC(2022, 10, 21);
    const t1 = Date.UTC(2025, 9, 6);
    const v0 = 16_000;
    const v1 = 100_000; // > 6x span
    const tMid = (t0 + t1) / 2;

    const logDrawing = makeRecord({
      scale: "log",
      points: [
        { t_utc: formatPointTimeUtc(t0), v: v0 },
        { t_utc: formatPointTimeUtc(t1), v: v1 },
      ],
    });
    const linDrawing = makeRecord({ ...logDrawing, scale: "linear" });

    for (const viewScale of ["log", "linear"] as const) {
      const mapper = makeMapper({
        scaleMode: viewScale,
        stepSec: 7 * 86_400,
        firstSlotMs,
        dx: 5,
        pMin: 10_000,
        pMax: 130_000,
      });
      const xMid = mapper.timeToX(tMid)!;
      const projLog = projectDrawing(logDrawing, mapper)!;
      const projLin = projectDrawing(linDrawing, mapper)!;
      expect(projLog.kind).toBe("line");
      expect(projLin.kind).toBe("line");
      if (projLog.kind !== "line" || projLin.kind !== "line") continue;

      const yLog = polylineYAtX(projLog.polyline, xMid)!;
      const yLin = polylineYAtX(projLin.polyline, xMid)!;
      expect(Math.abs(yLog - yLin)).toBeGreaterThan(5);

      // Exact geometric vs arithmetic midpoint parity
      expect(Math.abs(yLog - mapper.priceToY(Math.sqrt(v0 * v1))!)).toBeLessThanOrEqual(1);
      expect(Math.abs(yLin - mapper.priceToY((v0 + v1) / 2)!)).toBeLessThanOrEqual(1);

      // Planted mistake: drawing a straight pixel chord ignoring drawing.scale fails > 5 px on cross-scale view
      const crossDrawing = viewScale === "linear" ? logDrawing : linDrawing;
      const crossProj = viewScale === "linear" ? projLog : projLin;
      const naiveMidY = (crossProj.handles[0].y + crossProj.handles[1].y) / 2;
      const trueMidV = interpolateLineValue({ tMs: t0, v: v0 }, { tMs: t1, v: v1 }, crossDrawing.scale, tMid)!;
      const trueMidY = mapper.priceToY(trueMidV)!;
      expect(Math.abs(naiveMidY - trueMidY)).toBeGreaterThan(5);
    }
  });

  it("planted mistake: bar-only timeToCoordinate drops off-grid 1d dates on 1w and extend_right, while timeToX projects them", () => {
    const mondayMs = Date.UTC(2024, 0, 1); // Monday
    const wednesdayMs = Date.UTC(2024, 0, 3); // Wednesday (off-grid on weekly bars)
    const nextWedMs = Date.UTC(2024, 0, 17);
    const futureMs = Date.UTC(2024, 5, 1); // past last bar
    const weeklyBarMs = new Set([mondayMs, mondayMs + 7 * 86_400_000, mondayMs + 14 * 86_400_000]);

    const realMapper = makeMapper({
      scaleMode: "log",
      stepSec: 7 * 86_400,
      firstSlotMs: mondayMs,
      dx: 12,
      pMin: 20_000,
      pMax: 100_000,
    });
    const brokenBarOnlyMapper: PaneCoordMapper = {
      ...realMapper,
      timeToX: (ms) => (weeklyBarMs.has(ms) ? realMapper.timeToX(ms) : null),
      xToTime: () => null,
    };

    const dailyLineOnWeekly = makeRecord({
      timeframe: "1d",
      extend_right: true,
      points: [
        { t_utc: formatPointTimeUtc(wednesdayMs), v: 42_000 },
        { t_utc: formatPointTimeUtc(nextWedMs), v: 48_000 },
      ],
    });

    // Planted mistake fails (returns null for off-grid dates)
    expect(projectDrawing(dailyLineOnWeekly, brokenBarOnlyMapper)).toBeNull();
    // Real grid mapper projects both anchors and future extend_right cleanly
    const projected = projectDrawing(dailyLineOnWeekly, realMapper);
    expect(projected).not.toBeNull();
    expect(projected!.kind).toBe("line");
    if (projected!.kind === "line") {
      const last = projected!.polyline[projected!.polyline.length - 1];
      expect(last.x).toBeGreaterThan(projected!.handles[1].x);
      expect(realMapper.timeToX(futureMs)).not.toBeNull();
    }
  });
});

describe("stack/drawings — geometry, extend_right, hit-testing, Alt-snap, and timeframe filter", () => {
  const firstSlotMs = GRID_ORIGIN_SEC * 1000 + 20_000 * 86_400_000;
  const mapper = makeMapper({
    scaleMode: "log",
    stepSec: 86_400,
    firstSlotMs,
    dx: 10,
    width: 1000,
    height: 400,
    pMin: 10_000,
    pMax: 100_000,
  });
  const tA = firstSlotMs + 10 * 86_400_000;
  const tB = firstSlotMs + 30 * 86_400_000;

  it("projects all 5 drawing kinds, clamps steep extend_right, and guards null/non-positive coordinates", () => {
    const vline = projectDrawing(
      makeRecord({ kind: "vline", points: [{ t_utc: formatPointTimeUtc(tA), v: 30_000 }] }),
      mapper,
    );
    expect(vline?.kind).toBe("vline");

    const text = projectDrawing(
      makeRecord({ kind: "text", text: "base", points: [{ t_utc: formatPointTimeUtc(tA), v: 30_000 }] }),
      mapper,
    );
    expect(text?.kind).toBe("text");

    const ellipse = projectDrawing(
      makeRecord({
        kind: "ellipse",
        points: [
          { t_utc: formatPointTimeUtc(tA), v: 20_000 },
          { t_utc: formatPointTimeUtc(tB), v: 50_000 },
        ],
      }),
      mapper,
    );
    expect(ellipse?.kind).toBe("ellipse");
    if (ellipse?.kind === "ellipse") {
      expect(ellipse.rx).toBeGreaterThan(0);
      expect(ellipse.ry).toBeGreaterThan(0);
    }

    const range = projectDrawing(
      makeRecord({
        kind: "price_range",
        points: [
          { t_utc: formatPointTimeUtc(tA), v: 20_000 },
          { t_utc: formatPointTimeUtc(tB), v: 50_000 },
        ],
      }),
      mapper,
    );
    expect(range?.kind).toBe("price_range");
    if (range?.kind === "price_range") {
      expect(range.delta).toBeCloseTo(30_000);
      expect(range.pctChange).toBeCloseTo(150);
    }

    // Steep downward linear line extended right on a log view clamps safely before v <= 0
    const steepLinear = projectDrawing(
      makeRecord({
        kind: "line",
        scale: "linear",
        extend_right: true,
        points: [
          { t_utc: formatPointTimeUtc(tA), v: 80_000 },
          { t_utc: formatPointTimeUtc(tB), v: 15_000 },
        ],
      }),
      mapper,
    );
    expect(steepLinear?.kind).toBe("line");
    if (steepLinear?.kind === "line") {
      expect(steepLinear.polyline.length).toBeGreaterThan(2);
      for (const pt of steepLinear.polyline) {
        expect(Number.isFinite(pt.x) && Number.isFinite(pt.y)).toBe(true);
      }
    }

    // Null coordinate guard (never ?? 0) and non-positive log price guard
    const nullMapper: PaneCoordMapper = { ...mapper, timeToX: () => null };
    expect(projectDrawing(makeRecord(), nullMapper)).toBeNull();
    expect(
      projectDrawing(
        makeRecord({
          scale: "log",
          points: [
            { t_utc: formatPointTimeUtc(tA), v: 0 },
            { t_utc: formatPointTimeUtc(tB), v: 50_000 },
          ],
        }),
        mapper,
      ),
    ).toBeNull();
  });

  it("hit-tests handles before bodies and topmost drawing first across shapes", () => {
    const line = makeRecord({
      drawing_id: "line-1",
      kind: "line",
      points: [
        { t_utc: formatPointTimeUtc(tA), v: 25_000 },
        { t_utc: formatPointTimeUtc(tB), v: 50_000 },
      ],
    });
    const vline = makeRecord({
      drawing_id: "vline-1",
      kind: "vline",
      points: [{ t_utc: formatPointTimeUtc(tA), v: 25_000 }],
    });
    const xA = mapper.timeToX(tA)!;
    const yA = mapper.priceToY(25_000)!;

    // Topmost vline wins at shared anchor
    const hitTop = hitTestDrawings([line, vline], mapper, xA, yA);
    expect(hitTop?.drawingId).toBe("vline-1");
    expect(hitTop?.handleIndex).toBe(0);

    // Handle 1 on line
    const xB = mapper.timeToX(tB)!;
    const yB = mapper.priceToY(50_000)!;
    const hitHandle = hitTestDrawings([line], mapper, xB + 2, yB - 2);
    expect(hitHandle).toMatchObject({ drawingId: "line-1", handleIndex: 1 });

    // Body hit at midpoint
    const hitBody = hitTestDrawings([line], mapper, (xA + xB) / 2, (yA + yB) / 2);
    expect(hitBody).toMatchObject({ drawingId: "line-1", handleIndex: null });

    // Miss far away
    expect(hitTestDrawings([line], mapper, xB + 150, yB + 150)).toBeNull();
  });

  it("Alt-snaps to nearest OHLC high/low/close and RSI line point", () => {
    const bars: OhlcSnapBar[] = [
      { timeMs: tA, open: 28_000, high: 32_000, low: 25_000, close: 30_000 },
      { timeMs: tA + 86_400_000, open: 30_000, high: 35_000, low: 29_000, close: 34_000 },
    ];
    const x0 = mapper.timeToX(tA)!;
    const snapHigh = snapToOhlc(x0 + 2, mapper.priceToY(32_000)! + 1, bars, mapper);
    expect(snapHigh).toEqual({ tMs: tA, v: 32_000, field: "high" });

    const snapLow = snapToOhlc(x0 - 2, mapper.priceToY(25_000)! - 1, bars, mapper);
    expect(snapLow).toEqual({ tMs: tA, v: 25_000, field: "low" });

    const snapClose = snapToOhlc(x0 + 1, mapper.priceToY(30_000)!, bars, mapper);
    expect(snapClose).toEqual({ tMs: tA, v: 30_000, field: "close" });

    // Too far horizontally -> null
    expect(snapToOhlc(x0 + 200, mapper.priceToY(30_000)!, bars, mapper, 20)).toBeNull();

    // RSI line snap
    const rsiMapper = makeMapper({
      scaleMode: "linear",
      stepSec: 86_400,
      firstSlotMs,
      dx: 10,
      pMin: 0,
      pMax: 100,
    });
    const snappedRsi = snapToLine(
      rsiMapper.timeToX(tA)! + 3,
      rsiMapper.priceToY(62.4)!,
      [{ timeMs: tA, value: 62.4 }],
      rsiMapper,
    );
    expect(snappedRsi).toEqual({ tMs: tA, v: 62.4, field: "value" });
  });

  it("applies §2.4 timeframe rule: price drawings cross 1d<->1w, RSI drawings stay on their own timeframe", () => {
    const drawings = [
      makeRecord({ drawing_id: "p-1d", target: "price", timeframe: "1d" }),
      makeRecord({ drawing_id: "p-1w", target: "price", timeframe: "1w" }),
      makeRecord({ drawing_id: "r-1d", target: "rsi14", timeframe: "1d" }),
      makeRecord({ drawing_id: "r-1w", target: "rsi14", timeframe: "1w" }),
      makeRecord({ drawing_id: "p-del", target: "price", timeframe: "1d", deleted: true }),
    ];

    expect(filterDrawingsForPane(drawings, "price", "1d").map((d) => d.drawing_id)).toEqual(["p-1d", "p-1w"]);
    expect(filterDrawingsForPane(drawings, "price", "1w").map((d) => d.drawing_id)).toEqual(["p-1d", "p-1w"]);
    expect(filterDrawingsForPane(drawings, "rsi14", "1d").map((d) => d.drawing_id)).toEqual(["r-1d"]);
    expect(filterDrawingsForPane(drawings, "rsi14", "1w").map((d) => d.drawing_id)).toEqual(["r-1w"]);
  });
});

describe("stack/drawings — editor state, undo/redo, and Note N4 unsaved edits", () => {
  const recA = makeRecord({ drawing_id: "a", text: "first" });
  const recB = makeRecord({ drawing_id: "b", text: "middle" });
  const recC = makeRecord({ drawing_id: "c", text: "last" });

  const studyResp: StudyResponse = {
    study: "bullrun-2022-2025",
    revision: 3,
    drawings: [recA, recB, recC],
    active_count: 3,
    max_active: 500,
    study_bytes: 2048,
    max_bytes: 2_097_152,
    near_limit: false,
    integrity_ok: true,
    integrity_errors: [],
  };

  it("N4: keeps a failed edit in its exact place marked as unsaved until saved again or discarded", () => {
    let state = hydrateStudy(createDrawingEditorState("bullrun-2022-2025"), studyResp);
    expect(state.items.map((i) => i.localId)).toEqual(["a", "b", "c"]);

    // Edit middle drawing -> save fails
    state = stageUpdate(state, "b", { text: "moved leg 2" });
    state = markSaveFailed(state, "b", "Network unavailable");
    expect(state.items.map((i) => i.localId)).toEqual(["a", "b", "c"]);
    expect(state.items[1]).toMatchObject({
      localId: "b",
      syncStatus: "unsaved",
      pendingOp: "update",
      saveError: "Network unavailable",
    });
    expect(state.items[1].draft.text).toBe("moved leg 2");

    // Retry save succeeds -> stays at index 1 and becomes saved
    state = beginRetrySave(state, "b");
    expect(state.items[1].syncStatus).toBe("saving");
    const savedB: DrawingRecord = { ...recB, text: "moved leg 2", rev: 2 };
    const mut: DrawingMutationResponse = {
      drawing: savedB,
      study: { ...studyResp, revision: 4, drawings: [recA, savedB, recC] },
    };
    state = markSaveSucceeded(state, "b", mut);
    expect(state.revision).toBe(4);
    expect(state.items[1]).toMatchObject({ localId: "b", syncStatus: "saved", pendingOp: null, saveError: null });

    // Edit again, fail, then discard -> restores last serverRecord in place
    state = stageUpdate(state, "b", { text: "bad edit" });
    state = markSaveFailed(state, "b", "Conflict");
    expect(state.items[1].draft.text).toBe("bad edit");
    state = discardUnsaved(state, "b");
    expect(state.items[1].syncStatus).toBe("saved");
    expect(state.items[1].draft.text).toBe("moved leg 2");
  });

  it("N4: preserves unsaved create & failed edit across 409 conflict hydrateStudy reload", () => {
    let state = hydrateStudy(createDrawingEditorState("bullrun-2022-2025"), studyResp);
    const input: DrawingFields = {
      chart_max_date_seen: "2027-01-01",
      instrument: "BTC",
      source_id: "kraken-spot-history",
      timeframe: "1d",
      target: "price",
      scale: "log",
      kind: "vline",
      points: [{ t_utc: "2023-10-17", v: 28_500 }],
      role: "break",
      text: "unsaved break",
    };
    const created = stageCreate(state, input, "2027-01-02T00:00:00.000Z");
    state = markSaveFailed(created.state, created.localId, "Revision conflict", { conflictDetected: true });
    expect(state.conflictDetected).toBe(true);

    // Reload from server's newer revision -> unsaved draft stays in state
    const newerServer: StudyResponse = { ...studyResp, revision: 5 };
    state = hydrateStudy(state, newerServer, { preserveUnsaved: true });
    expect(state.revision).toBe(5);
    const kept = state.items.find((i) => i.localId === created.localId);
    expect(kept).toMatchObject({ syncStatus: "unsaved", pendingOp: "create" });

    // Discarding an unsaved create removes it cleanly
    state = discardUnsaved(state, created.localId);
    expect(state.items.find((i) => i.localId === created.localId)).toBeUndefined();
  });

  it("supports undo/redo, failed delete preservation, and strict DrawingCreate payload projection", () => {
    let state = hydrateStudy(createDrawingEditorState("bullrun-2022-2025"), studyResp);
    state = stageUpdate(state, "a", { text: "edited" });
    expect(state.items[0].draft.text).toBe("edited");

    state = undoDrawingState(state);
    expect(state.items[0].draft.text).toBe("first");

    state = redoDrawingState(state);
    expect(state.items[0].draft.text).toBe("edited");

    // Failed delete keeps item in place marked unsaved; confirmed delete removes it
    state = stageDelete(state, "c");
    state = markSaveFailed(state, "c", "Server busy");
    expect(state.items[2]).toMatchObject({ localId: "c", syncStatus: "unsaved", pendingOp: "delete" });
    state = markSaveSucceeded(state, "c", {
      drawing: { ...recC, deleted: true, rev: 2 },
      study: { ...studyResp, revision: 4, drawings: [recA, recB], active_count: 2 },
    });
    expect(state.items.map((i) => i.localId)).toEqual(["a", "b"]);

    // Strict payload contains no server-only keys (extra="forbid" in api/models/observations.py)
    const payload = toDrawingPayload(recA, 4);
    expect(Object.keys(payload).sort()).toEqual([
      "chart_max_date_seen",
      "extend_right",
      "instrument",
      "kind",
      "leg_number",
      "points",
      "retrospective_reference",
      "revision",
      "role",
      "scale",
      "source_id",
      "target",
      "text",
      "timeframe",
    ]);
  });

  it("Review #1: a late answer for edit A never overwrites newer edit B when B later fails", () => {
    let state = hydrateStudy(createDrawingEditorState("bullrun-2022-2025"), studyResp);

    // Planted order: stage edit A (seq 1) -> stage newer edit B (seq 2) before A answers -> A answers -> B fails.
    state = stageUpdate(state, "a", { text: "edit A" });
    const seqA = state.items[0].changeSeq;
    state = stageUpdate(state, "a", { text: "edit B" });
    const seqB = state.items[0].changeSeq;
    expect(seqB).toBeGreaterThan(seqA);

    const savedA: DrawingRecord = { ...recA, text: "edit A", rev: 2 };
    state = markSaveSucceeded(
      state,
      "a",
      { drawing: savedA, study: { ...studyResp, revision: 4, drawings: [savedA, recB, recC] } },
      seqA,
    );
    // Only serverRecord and revision advance; draft and saving status remain on B.
    expect(state.revision).toBe(4);
    expect(state.items[0].serverRecord).toEqual(savedA);
    expect(state.items[0].draft.text).toBe("edit B");
    expect(state.items[0].syncStatus).toBe("saving");
    expect(state.items[0].changeSeq).toBe(seqB);

    // Now B fails -> B stays in draft marked unsaved (not overwritten by A).
    state = markSaveFailed(state, "a", "Network error", { changeSeq: seqB });
    expect(state.items[0].draft.text).toBe("edit B");
    expect(state.items[0].syncStatus).toBe("unsaved");
    expect(state.items[0].serverRecord).toEqual(savedA);
  });

  it("Review #2: hydrateStudy preserves items that are currently saving alongside unsaved ones", () => {
    let state = hydrateStudy(createDrawingEditorState("bullrun-2022-2025"), studyResp);

    // Drawing a fails with 409 (unsaved); drawing b is being edited (saving); new drawing is being created (saving).
    state = stageUpdate(state, "a", { text: "conflict edit" });
    state = markSaveFailed(state, "a", "Revision conflict", { conflictDetected: true, changeSeq: state.items[0].changeSeq });
    state = stageUpdate(state, "b", { text: "in-flight edit" });
    const created = stageCreate(state, {
      chart_max_date_seen: "2027-01-01",
      instrument: "BTC",
      source_id: "kraken-spot-history",
      timeframe: "1d",
      target: "price",
      scale: "log",
      kind: "vline",
      points: [{ t_utc: "2024-04-20", v: 64_000 }],
      text: "in-flight create",
    });
    state = created.state;

    // Reload study after the 409 conflict on a
    const serverRecA: DrawingRecord = { ...recA, text: "other tab", rev: 2 };
    const reloaded = hydrateStudy(state, { ...studyResp, revision: 6, drawings: [serverRecA, recB, recC] });

    expect(reloaded.revision).toBe(6);
    expect(reloaded.items.find((i) => i.localId === "a")).toMatchObject({
      syncStatus: "unsaved",
      draft: expect.objectContaining({ text: "conflict edit" }),
      serverRecord: serverRecA,
    });
    expect(reloaded.items.find((i) => i.localId === "b")).toMatchObject({
      syncStatus: "saving",
      draft: expect.objectContaining({ text: "in-flight edit" }),
    });
    expect(reloaded.items.find((i) => i.localId === created.localId)).toMatchObject({
      syncStatus: "saving",
      pendingOp: "create",
      draft: expect.objectContaining({ text: "in-flight create" }),
    });
  });

  it("Review #3: undo after a saved move stages an update against the server; redo after a saved create stages a new create without duplicating local-1", () => {
    let state = hydrateStudy(createDrawingEditorState("bullrun-2022-2025"), studyResp);

    // 1. Move a and save it on the server (rev 2)
    state = stageUpdate(state, "a", { text: "moved" });
    const moveSeq = state.items[0].changeSeq;
    const savedMoved: DrawingRecord = { ...recA, text: "moved", rev: 2 };
    state = markSaveSucceeded(
      state,
      "a",
      { drawing: savedMoved, study: { ...studyResp, revision: 4, drawings: [savedMoved, recB, recC] } },
      moveSeq,
    );

    // Undo MUST stage a new update under "a" with the latest serverRecord (rev 2), NOT mark it "saved" with old rev 1
    state = undoDrawingState(state);
    expect(state.items[0]).toMatchObject({
      localId: "a",
      syncStatus: "saving",
      pendingOp: "update",
      serverRecord: savedMoved,
    });
    expect(state.items[0].draft.text).toBe("first");
    expect(state.lastStagedChanges).toEqual([{ localId: "a", op: "update", changeSeq: state.items[0].changeSeq }]);

    // Confirm undo on server (rev 3)
    const savedUndone: DrawingRecord = { ...recA, text: "first", rev: 3 };
    state = markSaveSucceeded(
      state,
      "a",
      { drawing: savedUndone, study: { ...studyResp, revision: 5, drawings: [savedUndone, recB, recC] } },
      state.items[0].changeSeq,
    );

    // 2. Create a new drawing, save it as srv-new, undo (deletes srv-new), confirm delete, then redo
    const created = stageCreate(state, {
      chart_max_date_seen: "2027-01-01",
      instrument: "BTC",
      source_id: "kraken-spot-history",
      timeframe: "1d",
      target: "price",
      scale: "log",
      kind: "vline",
      points: [{ t_utc: "2024-04-20", v: 64_000 }],
      text: "halving",
    });
    state = created.state;
    const srvNew = makeRecord({ drawing_id: "srv-new", kind: "vline", text: "halving", points: [{ t_utc: "2024-04-20", v: 64_000 }] });
    state = markSaveSucceeded(
      state,
      created.localId,
      { drawing: srvNew, study: { ...studyResp, revision: 6, drawings: [savedUndone, recB, recC, srvNew] } },
      created.changeSeq,
    );
    expect(state.items.map((i) => i.localId)).toEqual(["a", "b", "c", "srv-new"]);

    // Undo stages delete under "srv-new"
    state = undoDrawingState(state);
    const delItem = state.items.find((i) => i.localId === "srv-new");
    expect(delItem).toMatchObject({ syncStatus: "saving", pendingOp: "delete", serverRecord: srvNew });
    expect(state.lastStagedChanges).toEqual([{ localId: "srv-new", op: "delete", changeSeq: delItem!.changeSeq }]);

    // Server confirms delete
    state = markSaveSucceeded(
      state,
      "srv-new",
      { drawing: { ...srvNew, deleted: true, rev: 2 }, study: { ...studyResp, revision: 7, drawings: [savedUndone, recB, recC] } },
      delItem!.changeSeq,
    );
    expect(state.items.map((i) => i.localId)).toEqual(["a", "b", "c"]);

    // Redo stages a single fresh create (not duplicating beside srv-new)
    state = redoDrawingState(state);
    expect(state.items).toHaveLength(4);
    expect(state.items.filter((i) => i.draft.text === "halving")).toHaveLength(1);
    const recreated = state.items[3];
    expect(recreated.syncStatus).toBe("saving");
    expect(recreated.pendingOp).toBe("create");
    expect(recreated.serverRecord).toBeNull();
    expect(state.lastStagedChanges).toEqual([{ localId: recreated.localId, op: "create", changeSeq: recreated.changeSeq }]);
  });

  it("Review #4: stageDelete of an in-flight create keeps the item until create answers, then deletes on server", () => {
    let state = hydrateStudy(createDrawingEditorState("bullrun-2022-2025"), studyResp);
    const created = stageCreate(state, {
      chart_max_date_seen: "2027-01-01",
      instrument: "BTC",
      source_id: "kraken-spot-history",
      timeframe: "1d",
      target: "price",
      scale: "log",
      kind: "vline",
      points: [{ t_utc: "2024-04-20", v: 64_000 }],
      text: "quick delete",
    });
    state = created.state;

    // Delete while create is still saving
    state = stageDelete(state, created.localId);
    const pendingDel = state.items.find((i) => i.localId === created.localId);
    expect(pendingDel).toMatchObject({ syncStatus: "saving", pendingOp: "delete", serverRecord: null });
    const delSeq = pendingDel!.changeSeq;
    expect(state.lastStagedChanges).toEqual([{ localId: created.localId, op: "delete", changeSeq: delSeq }]);

    // Create answer arrives -> attaches serverRecord ("srv-orphan") without dropping pending delete
    const srvOrphan = makeRecord({ drawing_id: "srv-orphan", kind: "vline", text: "quick delete" });
    state = markSaveSucceeded(
      state,
      created.localId,
      { drawing: srvOrphan, study: { ...studyResp, revision: 4, drawings: [recA, recB, recC, srvOrphan] } },
      created.changeSeq,
    );
    const readyToDelete = state.items.find((i) => i.localId === created.localId);
    expect(readyToDelete).toMatchObject({ syncStatus: "saving", pendingOp: "delete", serverRecord: srvOrphan, changeSeq: delSeq });

    // Server delete answer arrives -> item is removed cleanly
    state = markSaveSucceeded(
      state,
      created.localId,
      { drawing: { ...srvOrphan, deleted: true, rev: 2 }, study: { ...studyResp, revision: 5, drawings: [recA, recB, recC] } },
      delSeq,
    );
    expect(state.items.find((i) => i.localId === created.localId || i.localId === "srv-orphan")).toBeUndefined();
  });
});
