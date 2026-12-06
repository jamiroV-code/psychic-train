import type { BitcoinContextResponse } from "@/lib/types/bitcoin-context";
const BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
export async function fetchBitcoinContext(): Promise<BitcoinContextResponse> {
  const response = await fetch(BASE + "/api/bitcoin-context", { cache: "no-store", signal: AbortSignal.timeout(30_000) });
  if (!response.ok) throw new Error("Bitcoin Context is unavailable (" + response.status + "). No reading is inferred.");
  return response.json();
}
