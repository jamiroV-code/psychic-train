import { PairTradingFetchError } from "@/lib/api/pair-trading/client";
import type { SourceStatus, Sourced } from "@/lib/types/pair-trading/common";
import type {
  IdentityResponse,
  SectionResponse,
  UniverseCoin,
  UniverseMarket,
  UniverseResponse,
} from "@/lib/types/pair-trading/universe";

// Same lists as api/tests/pair_trading/no_verdict.py (VALUE_WORDS); case-insensitive substring.
export const FORBIDDEN_WORDS = [
  "sentiment", "score", "rank", "signal", "verdict", "rating", "confidence", "bullish", "bearish", "recommend",
  "suggest", "pick", "leader", "laggard", "outperform", "importance", "pressure", "overhang", "resilien",
  "aggressive", "passive", "buying", "selling", "dumping", "accumulation",
  // Countdown wording (TT-46, D-C-5): a scheduled item is stated by its date, never by time left.
  "days until", "days left", "day left", "countdown", "t-minus",
];
/** Countdown as a pattern (TT-46): "in 3 days". */
export const COUNTDOWN_PATTERN = /\bin \d+ days?\b/i;

/** Rendered text minus `data-source-text` (headline source text) and `data-user-text` (the journal's own words, UI
 *  spec 8.4, UI-44) elements, checked against the forbidden list and the countdown pattern. */
export function forbiddenIn(root: HTMLElement): string[] {
  const copy = root.cloneNode(true) as HTMLElement;
  copy.querySelectorAll("[data-source-text], [data-user-text]").forEach((el) => el.remove());
  const text = (copy.textContent ?? "").toLowerCase();
  const countdown = text.match(COUNTDOWN_PATTERN);
  return [...FORBIDDEN_WORDS.filter((w) => text.includes(w)), ...(countdown ? [countdown[0]] : [])];
}

const PROV = {
  source_id: "attention-universe",
  source_label: "Narrative universe snapshot",
  venue: null,
  observed_at: "2026-11-16",
  fetched_at: null,
  unit: null,
  quote: null,
  fx_source_id: null,
  fx_observed_at: null,
};

const ok = (value: string): Sourced<string> => ({ value, state: "ok", reason: "", prov: PROV, unavailable_since: null });
const NO_MARKET: Sourced<string> = {
  value: null,
  state: "no-market-data-source",
  reason: "no verified market on an approved price source",
  prov: null,
  unavailable_since: null,
};

const SOURCES = [
  ["binance-usdm", "Binance USD-M"],
  ["binance-spot", "Binance spot"],
  ["hyperliquid-perp", "Hyperliquid perps"],
] as const;

function cells(over: Partial<Record<string, Partial<UniverseMarket>>> = {}): UniverseMarket[] {
  return SOURCES.map(([source_id, label]) => ({
    source_id,
    label,
    kind: null,
    state: source_id === "hyperliquid-perp" ? "source-not-approved" : "no-market-data-source",
    registry_status: null,
    market: null,
    quote: null,
    multiplier: null,
    ...over[source_id],
  }));
}

function coin(symbol: string, over: Partial<UniverseCoin>): UniverseCoin {
  return {
    coin_id: symbol.toLowerCase(),
    symbol,
    name: ok(symbol),
    market_cap_rank: 1,
    narratives: [],
    primary_narrative: null,
    unassigned: false,
    price_source: NO_MARKET,
    markets: cells(),
    lineage: [],
    ...over,
  };
}

export const STATUS: SourceStatus[] = [
  { source_id: "attention-universe", label: "Narrative universe snapshot", family: "universe", state: "ok",
    last_success_at: "2026-11-16", unavailable_since: null, covered: 5, total: 5 },
  { source_id: "binance-usdm", label: "Binance USD-M", family: "bars", state: "unavailable",
    last_success_at: "2026-11-17T05:00:00Z", unavailable_since: "2026-11-17T05:30:00Z", covered: 1, total: 5 },
  { source_id: "hyperliquid-perp", label: "Hyperliquid perps", family: "bars", state: "not-approved",
    last_success_at: null, unavailable_since: null, covered: 0, total: 5 },
];

export function universeResponse(): UniverseResponse {
  return {
    generated_at: "2026-11-17T06:00:00Z",
    sources: STATUS,
    as_of: ok("2026-11-16"),
    narratives_as_of: ok("2026-10-18"),
    count: 5,
    coins: [
      coin("SHIB", {
        market_cap_rank: 11,
        narratives: ["memecoins"],
        primary_narrative: "memecoins",
        markets: cells({
          "binance-usdm": { state: "ok", registry_status: "verified", market: "1000SHIBUSDT", kind: "perp",
                            quote: "USDT", multiplier: 1000 },
        }),
        price_source: { ...ok("Binance USD-M 1000SHIBUSDT") },
      }),
      coin("PUMP", {
        market_cap_rank: 19,
        narratives: ["memecoins"],
        markets: cells({ "binance-usdm": { state: "identity-unverified", registry_status: "unverified" } }),
      }),
      coin("POL", {
        market_cap_rank: 17,
        narratives: ["layer-2"],
        markets: cells({
          "binance-spot": { state: "identity-unverified", registry_status: "legacy" },
        }),
        lineage: [{ prior_symbol: "MATIC", change: "rename", ratio: null, effective_date: "2024-09-10",
                    evidence: { method: null, ref: "fixture notice", checked_at: null } }],
      }),
      coin("MNT", { market_cap_rank: 15, narratives: ["layer-2"] }),
      coin("QZX", { market_cap_rank: 25, unassigned: true, name: { value: null, state: "missing",
                    reason: "the snapshot row has no name", prov: null, unavailable_since: null } }),
    ],
    narratives: [
      { id: "memecoins", name: "Memecoins", count: 2 },
      { id: "layer-2", name: "Layer 2", count: 2 },
    ],
    coverage_by_source: SOURCES.map(([source_id, label]) => ({ source_id, label, verified: 0, unverified: 0,
                                                               absent: 5, total: 5 })),
    parity: { narrative_eligible_count: 5, count: 5, match: true, reason: "" },
  };
}

export function sectionResponse(): SectionResponse {
  return {
    generated_at: "2026-11-17T06:00:00Z",
    sources: STATUS,
    universe_as_of: ok("2026-11-16"),
    eligible_count: { value: 5, state: "ok", reason: "", prov: PROV, unavailable_since: null },
    identity_status: "proposed",
    headlines_24h: {
      stored: { value: 14, state: "ok", reason: "", prov: { ...PROV, source_id: "gdelt-crypto", source_label: "GDELT" },
                unavailable_since: null },
      window_start: "2026-11-16T06:00:00Z", window_end: "2026-11-17T06:00:00Z", lanes_collected: 3, lanes_approved: 5,
    },
  };
}

export function identityResponse(): IdentityResponse {
  const ev = { method: "venue-announcement" as const, ref: "fixture notice", checked_at: "2026-11-17" };
  return {
    generated_at: "2026-11-17T06:00:00Z",
    sources: STATUS,
    coin_id: "polygon-ecosystem-token",
    symbol: "POL",
    name: ok("POL (ex-MATIC)"),
    alt_ids: ["matic-network"],
    identity_status: "proposed",
    markets: [
      { source_id: "binance-spot", label: "Binance spot", state: "ok", registry_status: "verified", kind: "spot",
        quote: "USDT", market: "POLUSDT", multiplier: 1, evidence: ev,
        listing_start: { date: "2024-09-13", at: "2024-09-13T10:00:00Z", basis: "venue-announcement" },
        valid_from: null, valid_to: null, flags: [] },
      { source_id: "binance-spot", label: "Binance spot", state: "identity-unverified", registry_status: "legacy",
        kind: "spot", quote: "USDT", market: null, multiplier: null, evidence: ev,
        listing_start: { date: null, at: null, basis: "unknown" }, valid_from: null, valid_to: "2024-09-10",
        flags: [] },
      { source_id: "binance-usdm", label: "Binance USD-M", state: "identity-unverified", registry_status: "unverified",
        kind: "perp", quote: "USDT", market: null, multiplier: null, evidence: ev,
        listing_start: { date: null, at: null, basis: "unknown" }, valid_from: null, valid_to: null,
        flags: ["multiplier read from base-asset spelling; needs announcement"] },
    ],
    lineage: [{ prior_symbol: "MATIC", change: "rename", ratio: null, effective_date: "2024-09-10",
                evidence: { method: null, ref: "fixture notice", checked_at: null } }],
  };
}

/** A typed client failure, as `getJson` throws it (UI spec 5.3). */
export function fetchError(kind: "timeout" | "http" | "network", path = "/api/pair-trading/x", status: number | null = null,
                           detail: string | null = null): PairTradingFetchError {
  const message = kind === "timeout" ? `API request timed out after 10000ms: ${path}`
    : kind === "http" ? `API request failed: ${path} -> ${status}${detail ? `: ${detail}` : ""}` : "Failed to fetch";
  return new PairTradingFetchError({ kind, path, status, detail, timeoutMs: 10_000 }, message);
}

/** Text outside every closed disclosure (what a reader sees without opening "Technical details"). */
export function shownText(el: HTMLElement): string {
  const copy = el.cloneNode(true) as HTMLElement;
  copy.querySelectorAll("details:not([open])").forEach((d) => d.querySelectorAll(":scope > :not(summary)").forEach((n) => n.remove()));
  return copy.textContent ?? "";
}
