import { Suspense, type CSSProperties, type ReactNode } from "react";
import { CoinGeckoAttribution } from "@/components/pair-trading/CoinGeckoAttribution";
import { SectionNav } from "@/components/pair-trading/SectionNav";
import { SelectionBar } from "@/components/pair-trading/SelectionBar";
import { HeadlinesLane } from "@/components/pair-trading/headlines/HeadlinesLane";
import { UniverseProvider } from "@/components/pair-trading/coins/UniverseProvider";
import { HatchDefs } from "@/components/pair-trading/shared/HatchDefs";
import { QuantModeToggle } from "@/components/pair-trading/shared/QuantModeToggle";
import { SectionKeys } from "@/components/pair-trading/shared/SectionKeys";
import { SectionStatus } from "@/components/pair-trading/status/SectionStatus";
import { FreshnessStrip } from "@/components/screener/FreshnessStrip";
import { inkVars } from "@/lib/pair-trading/chart-ink";
import { QUANT_MODE_BOOT_SCRIPT } from "@/lib/pair-trading/quant-mode";
import "./pair-trading.css";

export const metadata = { title: "Pair Trading" };

// Section shell (UI spec 4.1): the Quant Mode boot script first (it applies the stored mode before the section
// paints), then one line each for the title with the Quant Mode pill, the FreshnessStrip, the section status and the
// view tabs, the leg selection bar, the view, then the headline lanes (Phase 05b AC-10; they move to a tab in
// PT-UI-2) and the one CoinGecko attribution. The section keymap (`?` lists it) and the jump palette wrap it all.
// Components that read the selection (useSearchParams) render inside <Suspense>; next build requires it.
// The leg and chart identities are set here once as --pt-ink-* (lib/pair-trading/chart-ink.ts).
export default function PairTradingLayout({ children }: { children: ReactNode }) {
  return (
    <main data-testid="pt-section" className="pt-section" style={inkVars() as CSSProperties}>
      <script dangerouslySetInnerHTML={{ __html: QUANT_MODE_BOOT_SCRIPT }} />
      <HatchDefs />
      <UniverseProvider>
        <SectionKeys>
          <div className="pt-shell-top">
            <h1>Pair Trading</h1>
            <QuantModeToggle />
          </div>
          <FreshnessStrip domain="pair_trading" />
          <SectionStatus />
          <SectionNav />
          <Suspense fallback={null}>
            <SelectionBar />
          </Suspense>
          {children}
          <Suspense fallback={null}>
            <HeadlinesLane />
          </Suspense>
        </SectionKeys>
      </UniverseProvider>
      <CoinGeckoAttribution />
    </main>
  );
}
