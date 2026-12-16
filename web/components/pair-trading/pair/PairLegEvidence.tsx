"use client";

// The Pair page's leg evidence with the compact timetable in its Q4 slot (Timetable v2 Slice 5, TT-49). A client
// module, so the page (a server component) passes no component reference across the client boundary.
import { LegEvidencePanel } from "@/components/pair-trading/evidence/LegEvidencePanel";
import { PairTimetable } from "@/components/pair-trading/pair/PairTimetable";

export function PairLegEvidence() {
  return <LegEvidencePanel slot={PairTimetable} />;
}
