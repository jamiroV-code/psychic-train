import { Suspense } from "react";
import { PairView } from "@/components/pair-trading/pair/PairView";
import "./pair-view.css";

export const metadata = { title: "Pair Trading · Pair" };

export default function PairTradingPairPage() {
  return (
    <Suspense fallback={<p>Loading the pair…</p>}>
      <PairView />
    </Suspense>
  );
}
