"use client";

// The Phase 07 swim lanes for the Pair page's compact view (Timetable v2 Slice 1b, D1b-4): the same props as before,
// v1 rows mapped onto the Timetable and drawn without gestures, so the compact view gains bounded-span placement
// (DF-1), the binary-search crosshair-free lanes (DF-2) and names built once per row (DF-3).
import { useMemo } from "react";
import { Timetable, type OpenTarget } from "@/components/pair-trading/timeline/Timetable";
import { lanesFromV1 } from "@/components/pair-trading/timeline/stubs";
import type { Win } from "@/components/pair-trading/timeline/layout";
import type { LaneModel } from "@/components/pair-trading/timeline/types";
import type { ConditionsResponse } from "@/lib/types/pair-trading/conditions";

export type { OpenTarget };

export interface TimelineSwimlanesSvgProps {
  lanes: LaneModel[];
  window: Win;
  range: Win;
  width: number;
  today: number;
  selectedId: string | null;
  onOpen: (target: OpenTarget, trigger: HTMLElement) => void;
  conditions?: ConditionsResponse | null;
  compact?: boolean;
  labelWidth?: number;
}

export function TimelineSwimlanesSvg({ lanes, ...rest }: TimelineSwimlanesSvgProps) {
  const mapped = useMemo(() => lanesFromV1(lanes), [lanes]);
  return <Timetable lanes={mapped} {...rest} interactive={false} />;
}
