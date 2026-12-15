import { getJson } from "@/lib/api/pair-trading/client";
import type { ScreenResponse } from "@/lib/types/pair-trading/screen";

export interface ScreenQuery {
  anchor: string | null;
  tf: string | null;
  mode: string;
  narr: string[];
}

/** Query string for `/screen`: only the values the user set (the server applies the same defaults). */
export function screenQuery(q: ScreenQuery): string {
  const p = new URLSearchParams();
  if (q.anchor) p.set("anchor", q.anchor);
  if (q.tf) p.set("tf", q.tf);
  if (q.mode !== "usd") p.set("mode", q.mode);
  if (q.narr.length) p.set("narr", q.narr.join(","));
  const s = p.toString();
  return s ? `?${s}` : "";
}

/** GET /api/pair-trading/screen: percent return since the anchor per coin, in US dollars or relative to BTC. */
export function fetchScreen(q: ScreenQuery, signal?: AbortSignal): Promise<ScreenResponse> {
  return getJson<ScreenResponse>(`/api/pair-trading/screen${screenQuery(q)}`, signal);
}
