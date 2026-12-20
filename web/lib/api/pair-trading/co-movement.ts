import { COMPUTED_TIMEOUT_MS, getJson } from "@/lib/api/pair-trading/client";
import type { CoMoveGridResponse, CoMoveResponse } from "@/lib/types/pair-trading/co-movement";

export interface CoMoveQuery {
  /** `<tf>-<window>`, e.g. "1h-30d" (selection `cm`). */
  cm: string;
  narr: string[];
  with: string | null;
}

/** GET /api/pair-trading/screen/co-movement: correlation of returns with BTC and the related figures per coin. */
export function fetchCoMovement(q: CoMoveQuery, signal?: AbortSignal): Promise<CoMoveResponse> {
  const [tf, window] = q.cm.split("-");
  const p = new URLSearchParams({ tf, window });
  if (q.narr.length) p.set("narr", q.narr.join(","));
  if (q.with) p.set("with", q.with);
  return getJson<CoMoveResponse>(`/api/pair-trading/screen/co-movement?${p.toString().replace(/%2C/g, ",")}`,
    { signal, timeoutMs: COMPUTED_TIMEOUT_MS });
}

/** GET /api/pair-trading/screen/co-movement/grid?symbol=: one coin's 3 x 3 grid and rolling 30-day line. */
export function fetchCoMovementGrid(symbol: string): Promise<CoMoveGridResponse> {
  return getJson<CoMoveGridResponse>(`/api/pair-trading/screen/co-movement/grid?symbol=${encodeURIComponent(symbol)}`);
}
