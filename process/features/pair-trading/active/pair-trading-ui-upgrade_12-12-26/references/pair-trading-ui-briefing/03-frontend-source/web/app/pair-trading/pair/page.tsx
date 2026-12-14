import { Suspense } from "react";
import { PairView } from "@/components/pair-trading/pair/PairView";
import { ConditionsStrip } from "@/components/pair-trading/conditions/ConditionsStrip";
import { LegEvidencePanel } from "@/components/pair-trading/evidence/LegEvidencePanel";
import "./pair-view.css";

export const metadata = { title: "Pair Trading · Pair" };

export default function PairTradingPairPage() {
  return (
    <Suspense fallback={<p>Loading the pair…</p>}>
      <ConditionsStrip />
      <PairView />
      <LegEvidencePanel />
    </Suspense>
  );
}
