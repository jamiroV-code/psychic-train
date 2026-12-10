// One plain phrase per state. Wording rule: no verdict word (see api/tests/pair_trading/no_verdict.py).
import type { SourceState, ValueState } from "@/lib/types/pair-trading/common";
import type { MarketStatus } from "@/lib/types/pair-trading/universe";

export const VALUE_STATE_PHRASE: Record<ValueState, string> = {
  ok: "available",
  stale: "stale",
  "source-unavailable": "source unavailable",
  "identity-unverified": "identity unverified",
  "no-market-data-source": "no market data source",
  "not-covered": "not covered",
  missing: "missing",
  "unavailable-input": "input unavailable",
  "not-enough-history": "not enough history",
  "not-collected-yet": "not collected yet",
  "anchor-not-covered": "anchor not covered",
  "conversion-unavailable": "conversion unavailable",
  "source-not-approved": "source not approved",
};

export const SOURCE_STATE_PHRASE: Record<SourceState, string> = {
  ok: "ok",
  stale: "stale",
  unavailable: "unavailable",
  "not-approved": "not approved",
  "not-collected-yet": "not collected yet",
};

export const MARKET_STATUS_PHRASE: Record<MarketStatus, string> = {
  verified: "verified",
  unverified: "unverified",
  legacy: "legacy",
  none: "none",
};

/** "2026-11-17T06:00:00Z" -> "2026-11-17 06:00 UTC"; a bare date stays as it is. */
export function formatWhen(iso: string | null): string {
  if (!iso) return "never";
  const m = /^(\d{4}-\d{2}-\d{2})(?:T(\d{2}:\d{2}))?/.exec(iso);
  if (!m) return iso;
  return m[2] ? `${m[1]} ${m[2]} UTC` : m[1];
}

/** A carried value of a failed source: "source unavailable since 2026-12-10 09:00 UTC"; "" for any other state. */
export function unavailableSince(v: { state: ValueState; unavailable_since: string | null }): string {
  return v.state === "source-unavailable" && v.unavailable_since
    ? `${VALUE_STATE_PHRASE["source-unavailable"]} since ${formatWhen(v.unavailable_since)}` : "";
}
