import { Suspense, type ReactNode } from "react";
import { CoinGeckoAttribution } from "@/components/pair-trading/CoinGeckoAttribution";
import { SectionNav } from "@/components/pair-trading/SectionNav";
import { SelectionBar } from "@/components/pair-trading/SelectionBar";
import { UniverseProvider } from "@/components/pair-trading/coins/UniverseProvider";
import { SectionStatus } from "@/components/pair-trading/status/SectionStatus";

export const metadata = { title: "Pair Trading" };

// Section shell: title, list count and date with the source status panel, the leg selection bar, then the view.
// Components that read the selection (useSearchParams) render inside <Suspense>; next build requires it.
export default function PairTradingLayout({ children }: { children: ReactNode }) {
  return (
    <main data-testid="pt-section">
      <h1>Pair Trading</h1>
      <SectionStatus />
      <SectionNav />
      <UniverseProvider>
        <Suspense fallback={null}>
          <SelectionBar />
        </Suspense>
        {children}
      </UniverseProvider>
      <CoinGeckoAttribution />
    </main>
  );
}
