"use client";

// L1b co-movement strip (frozen 3.4, 5.2; PLAN step 8): 48 px, one channel or a stack of up to three at 16 px each.
// Measures only: references at 0 (`corr`) and 1 (the ratios and `hedge-ratio`), a log axis for the ratios, breaks at
// nulls, hatched gaps with their phrase; no band, no threshold line, no colour by value, no classified state. The
// paths sit in the timetable's SVG world group (no render during a gesture). Each label names the window, the tier
// and the return type (D2-6).
import { ChartStatus } from "@/components/chart/ChartStatus";
import { ContextPaths, contextGeometry, gapLabels, type ContextGeom } from "@/components/pair-trading/timeline/TimelineContextLayer";
import type { MergedChannel } from "@/components/pair-trading/timeline/context-tiles";
import type { Win } from "@/components/pair-trading/timeline/layout";
import type { ChartHealth } from "@/lib/types/screener";

export const L1B_HEIGHT = 48;
export const MAX_STACK = 3;

export interface StripGeom {
  rows: { channel: MergedChannel; geom: ContextGeom; top: number; height: number }[];
}

/** One 48 px band, or up to three 16 px rows stacked in it. */
export function stripGeometry(channels: readonly MergedChannel[], win: Win, width: number): StripGeom {
  const shown = channels.slice(0, MAX_STACK);
  const h = shown.length > 1 ? L1B_HEIGHT / MAX_STACK : L1B_HEIGHT;
  return { rows: shown.map((channel, i) => ({ channel, geom: contextGeometry(channel, win, width, h), top: i * h, height: h })) };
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

const NAME: Readonly<Record<string, string>> = {
  corr: "correlation", "vol-ratio": "volatility ratio", "volume-relative": "volume vs the 20 days before", "hedge-ratio": "hedge ratio β",
};

export function TimelineCoMovementStrip({ strip, health, asOf, top }: {
  strip: StripGeom; health: ChartHealth | null; asOf: string | null; top: number;
}) {
  return (
    <div className="pt-tl-ctx-band pt-tl-ctx-band--strip" data-testid="pt-tl-l1b" style={{ top, height: L1B_HEIGHT }}>
      <ChartStatus health={health} source="Pair Trading co-movement strip" asOf={asOf} testId="pt-tl-l1b-status" />
      {strip.rows.map((r) => (
        <div key={r.channel.key} className="pt-tl-strip-row" style={{ top: r.top, height: r.height }}
             data-testid={`pt-tl-l1b-row-${r.channel.key}`}>
          <span className="pt-tl-strip-label" title={`${NAME[r.channel.key] ?? r.channel.key}${r.channel.window ? ` · ${r.channel.window}` : ""}`}
                data-testid={`pt-tl-l1b-label-${r.channel.key}`}>
            {NAME[r.channel.key] ?? r.channel.key}{r.channel.window ? ` · ${r.channel.window}` : ""}
          </span>
          {gapLabels(r.geom.gaps).map((g) => (
            <span key={`${g.left}-${g.phrase}`} className={g.drawn ? "pt-tl-gap pt-tl-ctx-gap-label" : "visually-hidden"}
                  style={g.drawn ? { left: g.left } : undefined}>{g.phrase}</span>
          ))}
        </div>
      ))}
    </div>
  );
}
