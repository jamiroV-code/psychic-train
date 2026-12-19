import { COMPUTED_TIMEOUT_MS, getJson } from "@/lib/api/pair-trading/client";
import type {
  AggregatePricesResponse,
  ConditionsMarketResponse,
  ConditionsResponse,
} from "@/lib/types/pair-trading/conditions";

/** GET /api/pair-trading/conditions?tf=: dated market-condition numbers at one interval. */
export function fetchConditions(tf: string | null, signal?: AbortSignal): Promise<ConditionsResponse> {
  return getJson<ConditionsResponse>(`/api/pair-trading/conditions${tf ? `?tf=${encodeURIComponent(tf)}` : ""}`,
    { signal, timeoutMs: COMPUTED_TIMEOUT_MS });
}

/** GET /api/pair-trading/conditions/market: CoinGecko global and category figures, dated. */
export function fetchConditionsMarket(signal?: AbortSignal): Promise<ConditionsMarketResponse> {
  return getJson<ConditionsMarketResponse>("/api/pair-trading/conditions/market", signal);
}

/** GET /api/pair-trading/conditions/aggregate-prices: CoinGecko aggregate price for coins without a verified market. */
export function fetchAggregatePrices(): Promise<AggregatePricesResponse> {
  return getJson<AggregatePricesResponse>("/api/pair-trading/conditions/aggregate-prices");
}
