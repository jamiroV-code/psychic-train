import { Suspense, type CSSProperties, type ReactNode } from "react";
import { CoinGeckoAttribution } from "@/components/pair-trading/CoinGeckoAttribution";
import { SectionNav } from "@/components/pair-trading/SectionNav";
import { SelectionBar } from "@/components/pair-trading/SelectionBar";
import { UniverseProvider } from "@/components/pair-trading/coins/UniverseProvider";
import { HeadlineCountLine } from "@/components/pair-trading/headlines/HeadlineCountLine";
import { AsofBanner, AsofControl, AsofProvider } from "@/components/pair-trading/shared/AsofControl";
import { HatchDefs } from "@/components/pair-trading/shared/HatchDefs";
import { MarkDefs } from "@/components/pair-trading/timeline/MarkDefs";
import { QuantModeToggle } from "@/components/pair-trading/shared/QuantModeToggle";
import { ScrollHints } from "@/components/pair-trading/shared/ScrollHints";
import { SectionKeys } from "@/components/pair-trading/shared/SectionKeys";
import { SectionDataProvider, SectionStatus } from "@/components/pair-trading/status/SectionStatus";
import { FreshnessStrip } from "@/components/screener/FreshnessStrip";
import { inkVars } from "@/lib/pair-trading/chart-ink";
import { QUANT_MODE_BOOT_SCRIPT } from "@/lib/pair-trading/quant-mode";
import "./pair-trading.css";

export const metadata = { title: "Pair Trading" };

// Section shell (UI spec 4.1; every row that is not the view stays one line high): the Quant Mode boot script first
// (it applies the stored mode before the section paints), then the title with the view tabs and the Quant Mode pill,
// the FreshnessStrip (its own line; in Quant Mode its bar sits on the title line), the leg selection bar with the "As known on" control, the section status with the headline
// count (PT-UI-2a: the lanes moved to the Headlines tab, QU-3) and, while `tl_asof` is set, its banner; then the view
// and the one CoinGecko attribution.
// One `/section` request feeds the section status and the count line. The section keymap (`?` lists it) and the jump
// palette wrap it all. Components that read the URL (useSearchParams) render inside <Suspense>; next build requires it.
// The leg and chart identities are set here once as --pt-ink-* (lib/pair-trading/chart-ink.ts).
export default function PairTradingLayout({ children }: { children: ReactNode }) {
  return (
    <main data-testid="pt-section" className="pt-section" style={inkVars() as CSSProperties}>
      <script dangerouslySetInnerHTML={{ __html: QUANT_MODE_BOOT_SCRIPT }} />
      <HatchDefs />
      <ScrollHints />
      <MarkDefs />
      <UniverseProvider>
        <SectionDataProvider>
          <AsofProvider>
            <SectionKeys>
              <div className="pt-shell-top">
                <h1>Pair Trading</h1>
                <SectionNav />
                <QuantModeToggle />
                <FreshnessStrip domain="pair_trading" />
              </div>
              <div className="pt-shell-row">
                <Suspense fallback={null}>
                  <SelectionBar />
                </Suspense>
                <Suspense fallback={null}>
                  <AsofControl />
                </Suspense>
              </div>
              <div className="pt-shell-meta">
                <SectionStatus />
                <Suspense fallback={null}>
                  <HeadlineCountLine />
                </Suspense>
              </div>
              <Suspense fallback={null}>
                <AsofBanner />
              </Suspense>
              {children}
            </SectionKeys>
          </AsofProvider>
        </SectionDataProvider>
      </UniverseProvider>
      <CoinGeckoAttribution />
    </main>
  );
}
