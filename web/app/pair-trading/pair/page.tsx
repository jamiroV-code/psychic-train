import { Suspense } from "react";
import { PairView } from "@/components/pair-trading/pair/PairView";
import { ContextBar } from "@/components/pair-trading/ScreenTabs";
import { ConditionsProvider } from "@/components/pair-trading/conditions/ConditionsProvider";
import { LegEvidencePanel } from "@/components/pair-trading/evidence/LegEvidencePanel";
import { EpochSyncProvider } from "@/components/pair-trading/shared/EpochSyncProvider";
import "./pair-view.css";

export const metadata = { title: "Pair Trading · Pair" };

// The Pair workbench (UI spec 7.7): the one-line market context bar (not `ConditionsStrip`), then the workbench with
// the leg evidence and its compact timetable slot under the canvas. One epoch bus per page (6.3).
export default function PairTradingPairPage() {
  return (
    <Suspense fallback={<p>Loading the pair…</p>}>
      <EpochSyncProvider>
        <ConditionsProvider>
          <ContextBar />
          <PairView canvasFoot={<LegEvidencePanel />} />
        </ConditionsProvider>
      </EpochSyncProvider>
    </Suspense>
  );
}
