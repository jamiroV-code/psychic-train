"use client";

// Co-movement matrix stage (UI spec 5.2, 6.8; P1-7). Canvas cells under an SVG overlay for the focus and the legs'
// outlines, keyboard cell navigation, and a twin table that holds every value (SC 1.4.1). Mounted by the Co-movement
// tab in PT-UI-3.
//
// Fill: magnitude by lightness on one warm-neutral hue, five fixed equal-width bins stated in the legend (|r|, or |Δr|
// in difference mode). They are positions, not thresholds: no bin is named or judged. Sign: a 135° 1 px hatch at 3 px
// pitch over a negative cell, in the ink that keeps it visible on that step. Missing: no fill, the 45° 6 px hatch on
// the bare ground and the closed-code phrase in the readout and the table. Hue stays reserved for the legs.
import { useEffect, useRef, useState, useSyncExternalStore, type KeyboardEvent } from "react";
import { legStroke } from "@/components/pair-trading/shared/LegEdge";
import { readPalette, subscribePalette } from "@/lib/palette";

export type Theme = "paper" | "dusk";

/** UI spec 5.2 (owner decision QU-1; `references/prototypes/ramp.py`), step 0 to 4. */
export const MATRIX_RAMP: Readonly<Record<Theme, readonly string[]>> = {
  paper: ["#fffdf8", "#cecac4", "#a09a92", "#736c63", "#4a4138"],
  dusk: ["#1d1b18", "#45413b", "#726c62", "#a39a8c", "#d6cab9"],
};
/** The plot inks the hatches use (`--an-ink-1`, `--an-bg` on a Dusk plot surface), per theme. */
export const MATRIX_INK: Readonly<Record<Theme, { ink: string; ground: string; faint: string }>> = {
  paper: { ink: "#27211c", ground: "#fffdf8", faint: "#65594d" },
  dusk: { ink: "#f6eee3", ground: "#1d1b18", faint: "#b8aa98" },
};
/** Lower edge of steps 1 to 4: |r| bins of 0.2, |Δr| bins of 0.15 (UI spec 5.2). */
export const BIN_EDGES = { r: [0.2, 0.4, 0.6, 0.8], diff: [0.15, 0.3, 0.45, 0.6] } as const;

export interface CellPaint {
  step: number | null;
  fill: string | null;
  hatch: "sign" | "missing" | null;
  hatchInk: string;
}

/** How one cell is drawn. Steps 0 to 2 take the dark hatch ink, steps 3 and 4 the ground (UI spec 5.2 hatch table). */
export function cellPaint(v: number | null, diff: boolean, theme: Theme): CellPaint {
  const ink = MATRIX_INK[theme];
  if (v === null || !Number.isFinite(v)) return { step: null, fill: null, hatch: "missing", hatchInk: ink.faint };
  const edges = diff ? BIN_EDGES.diff : BIN_EDGES.r;
  const step = edges.filter((e) => Math.abs(v) >= e).length;
  return { step, fill: MATRIX_RAMP[theme][step], hatch: v < 0 ? "sign" : null, hatchInk: step <= 2 ? ink.ink : ink.ground };
}

function hatchCell(ctx: CanvasRenderingContext2D, x: number, y: number, size: number, pitch: number, angle: 45 | 135,
                   ink: string) {
  ctx.save();
  ctx.beginPath();
  ctx.rect(x, y, size, size);
  ctx.clip();
  ctx.strokeStyle = ink;
  ctx.lineWidth = 1;
  ctx.beginPath();
  for (let o = -size; o <= size * 2; o += pitch) {
    if (angle === 45) {
      ctx.moveTo(x + o, y + size);
      ctx.lineTo(x + o + size, y);
    } else {
      ctx.moveTo(x + o, y);
      ctx.lineTo(x + o + size, y + size);
    }
  }
  ctx.stroke();
  ctx.restore();
}

export interface MatrixCanvasProps {
  /** Row and column order as served. */
  symbols: readonly string[];
  /** values[i][j]: served r (or Δr); null where missing. */
  values: readonly (readonly (number | null)[])[];
  /** Closed-code phrase of each missing cell. */
  missing: (i: number, j: number) => string;
  diff?: boolean;
  legs?: { long: string | null; short: string | null };
  format?: (v: number) => string;
  cell?: number;
  label: string;
  /** The focused cell, for the readout strip; called on focus moves. */
  onFocusCell?: (cell: { i: number; j: number } | null) => void;
  testId?: string;
}

export function MatrixCanvas({ symbols, values, missing, diff = false, legs = { long: null, short: null },
                               format = (v) => v.toFixed(2), cell = 14, label, onFocusCell, testId = "pt-matrix" }:
                               MatrixCanvasProps) {
  const canvas = useRef<HTMLCanvasElement | null>(null);
  const [focusState, setFocus] = useState<{ i: number; j: number } | null>(null);
  const n = symbols.length;
  const size = n * cell;
  // A focused cell outside a shrunk matrix is dropped, not drawn off the stage.
  const focus = focusState && focusState.i < n && focusState.j < n ? focusState : null;
  const theme: Theme = useSyncExternalStore(subscribePalette, readPalette, () => "paper");

  useEffect(() => {
    if (focusState && !focus) {
      setFocus(null);
      onFocusCell?.(null);
    }
  }, [focusState, focus, onFocusCell]);

  useEffect(() => {
    const el = canvas.current;
    const ctx = el?.getContext?.("2d");
    if (!el || !ctx) return;
    ctx.clearRect(0, 0, size, size);
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < n; j++) {
        const p = cellPaint(values[i]?.[j] ?? null, diff, theme);
        const x = j * cell;
        const y = i * cell;
        if (p.fill) {
          ctx.fillStyle = p.fill;
          ctx.fillRect(x, y, cell, cell);
        }
        if (p.hatch === "sign") hatchCell(ctx, x, y, cell, 3, 135, p.hatchInk);
        if (p.hatch === "missing") hatchCell(ctx, x, y, cell, 6, 45, p.hatchInk);
      }
    }
  }, [values, diff, n, cell, size, theme]);

  const text = (i: number, j: number) => {
    const v = values[i]?.[j] ?? null;
    return `${symbols[i]} × ${symbols[j]} · ${diff ? "Δr" : "r"} ${v === null ? missing(i, j) : format(v)}`;
  };

  const move = (e: KeyboardEvent<HTMLDivElement>) => {
    if (!n) return;
    const cur = focus ?? { i: 0, j: 0 };
    const next = { ...cur };
    if (e.key === "ArrowRight") next.j = Math.min(n - 1, cur.j + 1);
    else if (e.key === "ArrowLeft") next.j = Math.max(0, cur.j - 1);
    else if (e.key === "ArrowDown") next.i = Math.min(n - 1, cur.i + 1);
    else if (e.key === "ArrowUp") next.i = Math.max(0, cur.i - 1);
    else if (e.key === "Home") next.j = 0;
    else if (e.key === "End") next.j = n - 1;
    else return;
    e.preventDefault();
    setFocus(next);
    onFocusCell?.(next);
  };

  const legLines = (["long", "short"] as const).flatMap((leg) => {
    const k = legs[leg] ? symbols.indexOf(legs[leg]!) : -1;
    if (k < 0) return [];
    const style = { ...legStroke(leg), fill: "none", strokeWidth: 2 };
    return [
      <rect key={`${leg}-row`} x={1} y={k * cell + 1} width={size - 2} height={cell - 2} style={style} data-leg={leg} />,
      <rect key={`${leg}-col`} x={k * cell + 1} y={1} width={cell - 2} height={size - 2} style={style} data-leg={leg} />,
    ];
  });

  return (
    <div className="pt-matrix" data-testid={testId} data-board-surface="comparison">
      <div className="pt-matrix__stage analytic-plot" role="group" aria-label={`${label}; arrow keys move between cells`}
           tabIndex={0} onKeyDown={move} onFocus={() => { if (!focus && n) { setFocus({ i: 0, j: 0 }); onFocusCell?.({ i: 0, j: 0 }); } }}
           data-testid={`${testId}-stage`} style={{ position: "relative", width: size, height: size }}>
        <canvas ref={canvas} width={size} height={size} aria-hidden="true" />
        <svg width={size} height={size} aria-hidden="true" style={{ position: "absolute", inset: 0 }}>
          {legLines}
          {focus && (
            <rect x={focus.j * cell} y={focus.i * cell} width={cell} height={cell} className="pt-matrix__focus"
                  data-testid={`${testId}-focus`} data-i={focus.i} data-j={focus.j} />
          )}
        </svg>
      </div>
      <p className="pt-meta" aria-live="polite" data-testid={`${testId}-readout`}>{focus ? text(focus.i, focus.j) : ""}</p>
      <details className="pt-matrix__twin">
        <summary>Table of values</summary>
        <div className="pt-table-scroll">
          <table className="pt-table" data-testid={`${testId}-table`}>
            <thead>
              <tr>
                <th scope="col"><span className="visually-hidden">Coin</span></th>
                {symbols.map((s) => <th key={s} scope="col">{s}</th>)}
              </tr>
            </thead>
            <tbody>
              {symbols.map((row, i) => (
                <tr key={row}>
                  <th scope="row">{row}</th>
                  {symbols.map((col, j) => {
                    const v = values[i]?.[j] ?? null;
                    const p = cellPaint(v, diff, "paper");
                    return (
                      <td key={col} data-step={p.step ?? "none"} data-hatch={p.hatch ?? "none"}>
                        {v === null ? missing(i, j) : format(v)}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  );
}
