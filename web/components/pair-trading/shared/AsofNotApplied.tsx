"use client";

// The live-only note (PT-UI-2a D-P2-5; UI spec 4.1): while `tl_asof` is set, a block that reads only live data says
// so in its head, next to its `ChartStatus`, never in a popover. Nothing while live. `tl_asof` through `view-params.ts`.
import { useSearchParams } from "next/navigation";
import { readAsof } from "@/lib/pair-trading/view-params";

export const ASOF_NA_TEXT = "live values; 'as known on' does not apply here";

export function AsofNotApplied() {
  const { asof } = readAsof(useSearchParams());
  if (!asof) return null;
  return <span className="pt-asof-na" data-testid="pt-asof-na">{ASOF_NA_TEXT}</span>;
}
