import { BitcoinContext } from "@/components/bitcoin-context/BitcoinContext";
import { FreshnessStrip } from "@/components/screener/FreshnessStrip";

export const metadata = { title: "Bitcoin Context" };

export default function BitcoinContextPage() {
  return (
    <main>
      <FreshnessStrip domain="bitcoin_context" />
      <BitcoinContext />
    </main>
  );
}
