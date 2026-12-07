import { ChartMarkersProvider } from "@/components/chart/ChartMarkersProvider";
import { TimeMarkersControl } from "@/components/chart/TimeMarkersControl";
import { FreshnessStrip } from "@/components/screener/FreshnessStrip";
import { ScreenerBoard } from "@/components/screener/ScreenerBoard";

export const metadata = { title: "Screener" };

export default function ScreenerPage() {
  return (
    <main>
      <h1>Screener</h1>
      <ChartMarkersProvider>
        <TimeMarkersControl />
        <FreshnessStrip domain="screener" />
        {/* T37 / S6: the board hosts the spaghetti chart, which follows its timeframe. */}
        <ScreenerBoard />
      </ChartMarkersProvider>
    </main>
  );
}
