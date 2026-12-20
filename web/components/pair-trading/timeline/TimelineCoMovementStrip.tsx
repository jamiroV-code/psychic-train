"use client";

// L1b co-movement strip (frozen 3.4, 5.2; PLAN step 8): 48 px, one channel or a stack of up to three at 16 px each.
// Measures only: references at 0 (`corr`) and 1 (the ratios and `hedge-ratio`), a log axis for the ratios, breaks at
// nulls, hatched gaps with their phrase; no band, no threshold line, no colour by value, no classified state. The
// paths sit in the timetable's SVG world group (no render during a gesture). Each label names the window, the tier
// and the return type (D2-6).
import { useEffect, useRef } from "react";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { ContextPaths, contextGeometry, gapLabels, type ContextGeom } from "@/components/pair-trading/timeline/TimelineContextLayer";
import type { MergedChannel } from "@/components/pair-trading/timeline/context-tiles";
import type { Win } from "@/components/pair-trading/timeline/layout";
import type { ChartHealth } from "@/lib/types/screener";

export const L1B_HEIGHT = 48;
export const MAX_STACK = 3;

export interface StripGeom {
  rows: { channel: MergedChannel; geom: ContextGeom; top: number; height: number }[];
  height: number;
}

/** One line of label text. A label that wraps (a phone) adds its extra lines to its row, above the line. */
const LABEL_LINE_H = 14;
const PAD_Y = 10;
const extraOf = (labelH: number | undefined) => Math.max(0, Math.ceil(labelH ?? 0) - LABEL_LINE_H);

/** The band's height for `rows` rows with labels of these heights: 48 px, one label line per row (the label sits
 *  above its line, never over its newest values: 20-12-26) and what wrapped labels add. */
export function stripHeight(labelHeights: readonly number[], rows: number = labelHeights.length): number {
  return L1B_HEIGHT + Math.min(rows, MAX_STACK) * LABEL_LINE_H + labelHeights.reduce((a, h) => a + extraOf(h), 0);
}

/** One 48 px band, or up to three 16 px rows stacked in it; a row grows by its label's extra lines. */
export function stripGeometry(channels: readonly MergedChannel[], win: Win, width: number,
                              labelHeights: readonly number[] = []): StripGeom {
  const shown = channels.slice(0, MAX_STACK);
  const h = shown.length > 1 ? L1B_HEIGHT / MAX_STACK : L1B_HEIGHT;
  let top = 0;
  const rows = shown.map((channel, i) => {
    const extra = extraOf(labelHeights[i]) + LABEL_LINE_H;     // the label's own line above the drawn line
    const pad = shown.length > 1 ? { top: PAD_Y / 2 + extra, bottom: PAD_Y / 2 } : { top: PAD_Y + extra, bottom: PAD_Y };
    const row = { channel, geom: contextGeometry(channel, win, width, h + extra, pad), top, height: h + extra };
    top += h + extra;
    return row;
  });
  return { rows, height: top };
}

export function StripPaths({ strip, top, width }: { strip: StripGeom; top: number; width: number }) {
  return (
    <g data-testid="pt-tl-l1b-paths">
      {strip.rows.map((r) => (
        <ContextPaths key={r.channel.key} geom={r.geom} top={top + r.top} height={r.height} width={width}
                      testId={`pt-tl-l1b-${r.channel.key}`} />
      ))}
    </g>
  );
}

export const STRIP_NAME: Readonly<Record<string, string>> = {
  corr: "correlation", "vol-ratio": "volatility ratio", "volume-relative": "volume vs the 20 days before", "hedge-ratio": "hedge ratio β",
};

export function TimelineCoMovementStrip({ strip, health, asOf, top, onLabels }: {
  strip: StripGeom; health: ChartHealth | null; asOf: string | null; top: number;
  /** Reports each row label's height and the band's width whenever they change. */
  onLabels?: (labels: { heights: number[]; width: number }) => void;
}) {
  const band = useRef<HTMLDivElement>(null);
  const keys = strip.rows.map((r) => r.channel.key).join(",");
  useEffect(() => {
    const el = band.current;
    if (!el || !onLabels || typeof ResizeObserver === "undefined") return;
    const labels = () => [...el.querySelectorAll<HTMLElement>(".pt-tl-strip-label")];
    const report = () => onLabels({ heights: labels().map((l) => l.offsetHeight), width: el.offsetWidth });
    const ro = new ResizeObserver(report);
    ro.observe(el);
    labels().forEach((l) => ro.observe(l));
    report();
    return () => ro.disconnect();
  }, [onLabels, keys]);
  return (
    <div className="pt-tl-ctx-band pt-tl-ctx-band--strip" data-testid="pt-tl-l1b" ref={band} style={{ top, height: strip.height }}>
      <ChartStatus health={health} source="Pair Trading co-movement strip" asOf={asOf} testId="pt-tl-l1b-status" />
      {strip.rows.map((r) => (
        <div key={r.channel.key} className="pt-tl-strip-row" style={{ top: r.top, height: r.height }}
             data-testid={`pt-tl-l1b-row-${r.channel.key}`}>
          <span className="pt-tl-strip-label" title={`${STRIP_NAME[r.channel.key] ?? r.channel.key}${r.channel.window ? ` · ${r.channel.window}` : ""}`}
                data-testid={`pt-tl-l1b-label-${r.channel.key}`}>
            {STRIP_NAME[r.channel.key] ?? r.channel.key}{r.channel.window ? ` · ${r.channel.window}` : ""}
          </span>
          {gapLabels(r.geom.gaps).map((g) => (
            <span key={`${g.left}-${g.phrase}`} className={g.drawn ? "pt-tl-gap pt-tl-ctx-gap-label" : "visually-hidden"}
                  title={g.phrase} style={g.drawn ? { left: g.left } : undefined}>
              {g.drawn ? g.text : g.phrase}
              {g.drawn && g.text !== g.phrase && <span className="visually-hidden">: {g.phrase}</span>}
            </span>
          ))}
        </div>
      ))}
    </div>
  );
}
