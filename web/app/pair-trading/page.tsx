import { Suspense } from "react";
import { CoinTable } from "@/components/pair-trading/coins/CoinTable";
import { CoMoveProvider } from "@/components/pair-trading/co-movement/CoMoveProvider";
import { ConditionsProvider } from "@/components/pair-trading/conditions/ConditionsProvider";
import { ScreenProvider } from "@/components/pair-trading/screen/ScreenProvider";
import { ScreenView } from "@/components/pair-trading/screen/ScreenView";
import { ScreenTabs } from "@/components/pair-trading/ScreenTabs";
import { EpochSyncProvider } from "@/components/pair-trading/shared/EpochSyncProvider";

// `/pair-trading` (UI spec 4.2, 7.1; PT-UI-2a): one `/conditions` request shared by the market context bar and the
// Conditions tab, the tab row, then only the open tab: Screen (the coin table with its chart), Conditions (market
// measures and the timetable's market series) or Headlines (the lanes). One epoch bus for the page's islands (6.3).
export default function PairTradingPage() {
  return (
    <Suspense fallback={<p>Loading the coin list…</p>}>
      <EpochSyncProvider>
        <ConditionsProvider>
          <ScreenTabs
            screen={(
              <ScreenProvider>
                <CoMoveProvider>
                  <CoinTable chart={<ScreenView />} />
                </CoMoveProvider>
              </ScreenProvider>
            )}
          />
        </ConditionsProvider>
      </EpochSyncProvider>
    </Suspense>
  );
}
