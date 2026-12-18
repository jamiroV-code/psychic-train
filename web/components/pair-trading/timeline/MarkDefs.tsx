// Timetable mark shapes (frozen 3.5, 3.7, 8.1; TT-40, TT-44): one <symbol> per shape, defined once per page next to
// the hatch patterns and drawn with <use>. Colour is the leg only (the glyph strokes and fills in currentColor), so
// the shape alone carries the kind: exchange listing a circle, delisting a square, market-wide notice a tick with a
// triangle cap, official notice a tick with a round cap, news a 10 px dot, protocol release a hexagon, security
// advisory a ring, one-off unlock a diamond on its cliff stem, other unlocks a diamond. Periods (votes, incidents)
// are bars, not symbols.
import type { ReactNode } from "react";
import type { MarkShape } from "@/components/pair-trading/timeline/types";

type SymbolShape = Exclude<MarkShape, "bar" | "bracket">;

/** Per symbol: its view box (width, height) and its parts. */
export const MARK_SYMBOLS: Readonly<Record<SymbolShape, { w: number; h: number }>> = {
  diamond: { w: 14, h: 14 },
  "diamond-stem": { w: 14, h: 26 },
  circle: { w: 14, h: 14 },
  square: { w: 14, h: 14 },
  tick: { w: 12, h: 24 },
  "tick-round": { w: 12, h: 24 },
  dot: { w: 14, h: 14 },
  hexagon: { w: 14, h: 14 },
  ring: { w: 14, h: 14 },
};

export const markSymbolId = (shape: SymbolShape) => `pt-tl-sym-${shape}`;

const DIAMOND = "M7 1 L13 7 L7 13 L1 7 Z";

export function MarkDefs() {
  const sym = (shape: SymbolShape, body: ReactNode) => (
    <symbol key={shape} id={markSymbolId(shape)} viewBox={`0 0 ${MARK_SYMBOLS[shape].w} ${MARK_SYMBOLS[shape].h}`}
            overflow="visible">{body}</symbol>
  );
  return (
    <svg width="0" height="0" aria-hidden="true" focusable="false" style={{ position: "absolute" }} data-testid="pt-tl-mark-defs">
      <defs>
        {sym("diamond", <path d={DIAMOND} />)}
        {sym("diamond-stem", <><path d="M7 13 V25" className="pt-tl-glyph__stem" /><path d={DIAMOND} /></>)}
        {sym("circle", <circle cx="7" cy="7" r="5.5" />)}
        {sym("square", <rect x="2" y="2" width="10" height="10" />)}
        {sym("tick", <><path d="M6 1 V23" className="pt-tl-glyph__stem" /><path d="M1 1 H11 L6 7 Z" /></>)}
        {sym("tick-round", <><path d="M6 9 V23" className="pt-tl-glyph__stem" /><circle cx="6" cy="5" r="4" /></>)}
        {sym("dot", <circle cx="7" cy="7" r="5" className="pt-tl-glyph__solid" />)}
        {sym("hexagon", <path d="M7 1 L12.2 4 V10 L7 13 L1.8 10 V4 Z" />)}
        {sym("ring", <circle cx="7" cy="7" r="4.5" className="pt-tl-glyph__ring" />)}
      </defs>
    </svg>
  );
}
