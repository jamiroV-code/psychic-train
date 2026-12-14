import { Suspense, type CSSProperties, type ReactNode } from "react";
import { CoinGeckoAttribution } from "@/components/pair-trading/CoinGeckoAttribution";
import { SectionNav } from "@/components/pair-trading/SectionNav";
import { SelectionBar } from "@/components/pair-trading/SelectionBar";
import { HeadlinesLane } from "@/components/pair-trading/headlines/HeadlinesLane";
import { UniverseProvider } from "@/components/pair-trading/coins/UniverseProvider";
import { SectionStatus } from "@/components/pair-trading/status/SectionStatus";
import { FreshnessStrip } from "@/components/screener/FreshnessStrip";
import { inkVars } from "@/lib/pair-trading/chart-ink";
import "./pair-trading.css";

export const metadata = { title: "Pair Trading" };

// Section shell: title, list count and date with the source status panel, the leg selection bar, the view, then
// the headline lanes (Phase 05b, AC-10).
// Components that read the selection (useSearchParams) render inside <Suspense>; next build requires it.
// The leg and chart identities are set here once as --pt-ink-* (lib/pair-trading/chart-ink.ts).
export default function PairTradingLayout({ children }: { children: ReactNode }) {
  return (
    <main data-testid="pt-section" className="pt-section" style={inkVars() as CSSProperties}>
      <h1>Pair Trading</h1>
      <FreshnessStrip domain="pair_trading" />
      <SectionStatus />
      <SectionNav />
      <UniverseProvider>
        <Suspense fallback={null}>
          <SelectionBar />
        </Suspense>
        {children}
        <Suspense fallback={null}>
          <HeadlinesLane />
        </Suspense>
      </UniverseProvider>
      <CoinGeckoAttribution />
    </main>
  );
}
