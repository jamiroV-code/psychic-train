import { OnchainDashboard } from "@/components/onchain/OnchainDashboard";
import { FreshnessStrip } from "@/components/screener/FreshnessStrip";

export const metadata = { title: "On-chain growth" };

export default function OnchainPage() {
  return (
    <main>
      <h1>On-chain participant growth</h1>
      <FreshnessStrip domain="onchain" />
      <OnchainDashboard />
    </main>
  );
}
