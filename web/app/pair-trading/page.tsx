import { Suspense } from "react";
import { CoinTable } from "@/components/pair-trading/coins/CoinTable";
import { CoMoveProvider } from "@/components/pair-trading/co-movement/CoMoveProvider";
import { ScreenProvider } from "@/components/pair-trading/screen/ScreenProvider";
import { ScreenView } from "@/components/pair-trading/screen/ScreenView";

export default function PairTradingPage() {
  return (
    <Suspense fallback={<p>Loading the coin list…</p>}>
      <ScreenProvider>
        <CoMoveProvider>
          <ScreenView />
          <CoinTable />
        </CoMoveProvider>
      </ScreenProvider>
    </Suspense>
  );
}
