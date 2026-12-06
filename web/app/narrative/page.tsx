import { NarrativeDashboard } from "@/components/narrative/NarrativeDashboard";
import { FreshnessStrip } from "@/components/screener/FreshnessStrip";

export const metadata = { title: "Narrative" };

export default function NarrativePage() {
  return (
    <main>
      <h1>Narrative dashboard</h1>
      <FreshnessStrip domain="narrative" />
      <NarrativeDashboard />
    </main>
  );
}
