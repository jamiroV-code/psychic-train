// Leg edges (UI spec 5.1, 6.7; UI-2). Hue means leg only, and every leg mark also carries its edge, so a leg reads
// without colour: a continuous 3 px edge for the long leg, a dashed 2/2 edge for the short leg, a double ring in
// --an-ink-1 for an item that is both legs. The rules live in pair-trading.css (`.pt-edge--*`).
import type { CSSProperties } from "react";

export type EdgeLeg = "long" | "short" | "both";

/** The class that draws the edge on any element (row, chip, button, swatch). */
export function legEdgeClass(leg: EdgeLeg | null): string {
  return leg ? `pt-edge pt-edge--${leg}` : "";
}

/** The same edge on an SVG mark: stroke in the leg ink, 3 px, dashed 2/2 for the short leg. */
export function legStroke(leg: EdgeLeg): Pick<CSSProperties, "stroke" | "strokeWidth" | "strokeDasharray"> {
  if (leg === "both") return { stroke: "var(--an-ink-1)", strokeWidth: 3, strokeDasharray: "none" };
  return { stroke: `var(--pt-ink-${leg})`, strokeWidth: 3, strokeDasharray: leg === "short" ? "2 2" : "none" };
}

/** A short inline mark in the leg's ink and edge, beside a leg's name. Decorative: the name says the leg. */
export function LegEdge({ leg, testId }: { leg: EdgeLeg | null; testId?: string }) {
  return (
    <span aria-hidden="true" data-testid={testId} data-leg={leg ?? "none"}
          className={`pt-leg-mark ${leg ? `pt-leg-mark--${leg}` : "pt-leg-mark--none"}`} />
  );
}
