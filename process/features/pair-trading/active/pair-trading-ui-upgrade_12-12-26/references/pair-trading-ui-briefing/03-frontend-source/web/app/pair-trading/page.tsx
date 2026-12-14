import { Suspense } from "react";
import { CoinTable } from "@/components/pair-trading/coins/CoinTable";
import { CoMoveProvider } from "@/components/pair-trading/co-movement/CoMoveProvider";
import { ScreenProvider } from "@/components/pair-trading/screen/ScreenProvider";
import { ScreenView } from "@/components/pair-trading/screen/ScreenView";
import { ConditionsStrip } from "@/components/pair-trading/conditions/ConditionsStrip";

export default function PairTradingPage() {
  return (
    <Suspense fallback={<p>Loading the coin list…</p>}>
      <ConditionsStrip withMarket />
      <ScreenProvider>
        <CoMoveProvider>
          <CoinTable chart={<ScreenView />} />
        </CoMoveProvider>
      </ScreenProvider>
    </Suspense>
  );
}
