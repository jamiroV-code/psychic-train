import { Suspense } from "react";
import { TimelineSection } from "@/components/pair-trading/timeline/TimelineSection";

export const metadata = { title: "Pair Trading · Timeline" };

// Third view (Phase 07, CR-P07-6): dated events of the coins on one time axis. The section layout around it holds
// the selection bar, the headline lanes and the one CoinGecko attribution.
export default function PairTradingTimelinePage() {
  return (
    <Suspense fallback={<p>Loading the timeline…</p>}>
      <TimelineSection />
    </Suspense>
  );
}
