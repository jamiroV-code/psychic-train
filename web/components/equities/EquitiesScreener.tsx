"use client";

import { ChartMarkersProvider } from "@/components/chart/ChartMarkersProvider";
import { TimeMarkersControl } from "@/components/chart/TimeMarkersControl";
import { FreshnessStrip } from "@/components/screener/FreshnessStrip";
import { LiveProvider } from "@/components/screener/LiveProvider";
import { ScreenerBoard } from "@/components/screener/ScreenerBoard";
import { VariantProvider } from "@/components/screener/VariantProvider";
import {
  addEquity,
  fetchEquitiesBoard,
  fetchEquitiesChart,
  fetchEquitiesLayout,
  fetchEquitiesSpaghetti,
  fetchEquitiesStatus,
  removeEquity,
  saveEquitiesLayout,
} from "@/lib/api/equities";
import { equitiesStripModel } from "@/lib/equities-strip";
import { EQUITIES_VARIANT } from "@/lib/screener-variant";

export const PRIVATE_USE_NOTE =
  "Private use only. Charts identify the actual selected source: Hyperliquid perpetuals, London Strategic Edge cash prices under a personal licence, or reconstructed references. These sources have different clocks and are not interchangeable. LSE prices are split-adjusted only; delisted tickers have no data.";

/**
 * T47 / S9C: the equities board, the crypto board's components with the
 * equities variant and clients. One live poller re-reads the equities status
 * every 60 s; the strip says how fresh it is.
 *
 * T50 / S9E: the strip uses the equities words (latest daily bar, next
 * expected market-close refresh).
 */
export function EquitiesScreener() {
  return (
    <VariantProvider variant={EQUITIES_VARIANT}>
      <LiveProvider fetchStatus={fetchEquitiesStatus}>
        <ChartMarkersProvider>
        <TimeMarkersControl />
        <FreshnessStrip model={equitiesStripModel} />
        <p data-testid="equities-note">{PRIVATE_USE_NOTE}</p>
        <ScreenerBoard
          fetchBoard={fetchEquitiesBoard}
          fetchChart={fetchEquitiesChart}
          fetchSpaghetti={fetchEquitiesSpaghetti}
          fetchLayout={fetchEquitiesLayout}
          saveLayout={saveEquitiesLayout}
          addCoin={addEquity}
          removeCoin={removeEquity}
        />
        </ChartMarkersProvider>
      </LiveProvider>
    </VariantProvider>
  );
}
