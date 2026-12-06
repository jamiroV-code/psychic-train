import { PairsTable } from "@/components/pairs/PairsTable";
import { FreshnessStrip } from "@/components/screener/FreshnessStrip";

export const metadata = { title: "Pair screener" };

export default function PairsPage() {
  return (
    <main>
      <h1>Pair screener</h1>
      <FreshnessStrip domain="pairs" />
      <PairsTable />
    </main>
  );
}
