import { getJson } from "@/lib/api/pair-trading/client";
import type { PairActivityResponse, PairContextResponse, PairResponse } from "@/lib/types/pair-trading/pair";

export interface PairQuery {
  long: string;
  short: string;
  anchor: string | null;
  tf: string | null;
  wl: number;
  n: number;
}

function qs(p: Record<string, string | number | null>): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(p)) if (v !== null && v !== "") q.set(k, String(v));
  return q.toString().replace(/%3A/g, ":");
}

/** GET /api/pair-trading/pair: ratio with gaps, the three figures since the anchor, each leg's change, the inset. */
export function fetchPair(p: PairQuery): Promise<PairResponse> {
  return getJson<PairResponse>(`/api/pair-trading/pair?${qs({ ...p })}`);
}

/** GET /api/pair-trading/pair/activity: per leg one row per venue market and per CoinGecko ticker or derivative. */
export function fetchPairActivity(long: string, short: string): Promise<PairActivityResponse> {
  return getJson<PairActivityResponse>(`/api/pair-trading/pair/activity?${qs({ long, short })}`);
}

/** GET /api/pair-trading/pair/context: each leg's co-movement numbers and the pair's spread volatility and
 *  BTC exposure at the split. `cm` is `<tf>-<window>` (selection `cm`). */
export function fetchPairContext(long: string, short: string, cm: string, wl: number): Promise<PairContextResponse> {
  const [tf, window] = cm.split("-");
  return getJson<PairContextResponse>(`/api/pair-trading/pair/context?${qs({ long, short, tf, window, wl })}`);
}
