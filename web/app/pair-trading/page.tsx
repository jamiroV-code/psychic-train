import { Suspense } from "react";
import { CoinTable } from "@/components/pair-trading/coins/CoinTable";

export default function PairTradingPage() {
  return (
    <Suspense fallback={<p>Loading the coin list…</p>}>
      <CoinTable />
    </Suspense>
  );
}
