import { FreshnessStrip } from "@/components/screener/FreshnessStrip";
import { RegimeDashboard } from "@/components/regime/RegimeDashboard";

export const metadata = { title: "Regime" };

export default function RegimePage() {
  return (
    <main>
      <h1>Regime dashboard</h1>
      <FreshnessStrip domain="regime" />
      <RegimeDashboard />
    </main>
  );
}
