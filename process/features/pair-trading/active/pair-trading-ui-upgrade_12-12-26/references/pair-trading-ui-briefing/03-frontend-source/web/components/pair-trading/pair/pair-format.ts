// Text for the Pair view (Phase 04 Step E3). Formatting only: every number comes from the server. Wording rule: no
// verdict word (api/tests/pair_trading/no_verdict.py); "profit or loss" appears only in the ratio sentence.
import type { AnchorOut } from "@/lib/types/pair-trading/screen";
import type { SourceStatus } from "@/lib/types/pair-trading/common";
import type { PairLeg } from "@/lib/types/pair-trading/pair";

export const TFS = ["15m", "1h", "4h", "1d"] as const;
export const COSTS_LINE = "before fees, funding, borrowing and slippage";
export const RATIO_SENTENCE = "The ratio change is a price relation, not the profit or loss of a position.";
export const EVENTS_SENTENCE =
  "Unlocks, headlines, listings, delistings and governance votes are added by later steps; nothing is collected for this box yet.";
export const EMPTY_TEXT = "Choose a long and a short leg on Screen to see the pair.";
export const PAST_ONLY = "Past data only; not a forecast.";

const usd2 = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** "$95.43", "$2,252.94"; under one dollar four significant digits ("$0.004235"). */
export function fmtUsd(v: number): string {
  const a = Math.abs(v);
  const body = a >= 1 || a === 0 ? usd2.format(a) : String(Number(a.toPrecision(4)));
  return `${v < 0 ? "−" : ""}$${body}`;
}

/** "$259.66 M", "$1.40 B", "$23,976.00" (below a million in full). */
export function fmtUsdCompact(v: number): string {
  const a = Math.abs(v);
  if (a >= 1e9) return `${v < 0 ? "−" : ""}$${usd2.format(a / 1e9)} B`;
  if (a >= 1e6) return `${v < 0 ? "−" : ""}$${usd2.format(a / 1e6)} M`;
  return fmtUsd(v);
}

export function fmtSignedUsd(v: number): string {
  const s = fmtUsd(Math.abs(v));
  if (Number(Math.abs(v).toFixed(2)) === 0) return s;
  return `${v > 0 ? "+" : "−"}${s}`;
}

/** Signed percent with `d` decimals ("+0.059%"). */
export function fmtSignedPctDigits(f: number, d: number): string {
  const p = f * 100;
  const s = Math.abs(p).toFixed(d);
  if (Number(s) === 0) return `${(0).toFixed(d)}%`;
  return `${p > 0 ? "+" : "−"}${s}%`;
}

export function fmtCoins(v: number): string {
  return new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 }).format(v);
}

/** "Long 50% / Short 50%". */
export function splitText(wl: number): string {
  const l = Math.round(wl * 1000) / 10;
  return `Long ${l}% / Short ${Math.round((100 - l) * 10) / 10}%`;
}

/** "50 / 50" for the box. */
export function splitPair(wl: number): string {
  const l = Math.round(wl * 1000) / 10;
  return `${l} / ${Math.round((100 - l) * 10) / 10}`;
}

const ANCHOR_WORD: Record<AnchorOut["kind"], (a: AnchorOut) => string> = {
  day: () => "Today",
  week: () => "This week",
  month: () => "This month",
  bars: (a) => `Last ${a.requested.slice(5)} bars`,
  custom: () => "Custom",
};

/** "2026-11-01T00:00:00Z" -> "2026-11-01 00:00 UTC". */
export function utc(iso: string): string {
  return `${iso.slice(0, 10)} ${iso.slice(11, 16)} UTC`;
}

function fxLabel(fx: string | null, quote: string | null, sources: SourceStatus[]): string {
  if (!quote || quote === "USD") return "quoted in US dollars";
  const label = sources.find((s) => s.source_id === fx)?.label ?? fx ?? "no conversion source";
  return `→ US dollars via ${label} ${quote}/USD`;
}

/** Header line: anchor and where both legs' prices come from. */
export function headerLine(anchor: AnchorOut, long: PairLeg, short: PairLeg, sources: SourceStatus[]): string {
  const a = `Anchor ${ANCHOR_WORD[anchor.kind](anchor)} = ${utc(anchor.instant)}`;
  if (long.source_label && long.source_label === short.source_label && long.quote === short.quote) {
    return `${a} · both legs ${long.source_label}, quote ${long.quote} ${fxLabel(long.fx_source_id, long.quote, sources)}`;
  }
  const leg = (role: string, l: PairLeg) =>
    l.source_label ? `${role} ${l.symbol} ${l.source_label}, quote ${l.quote} ${fxLabel(l.fx_source_id, l.quote, sources)}`
      : `${role} ${l.symbol}: no price source`;
  return `${a} · ${leg("long", long)}; ${leg("short", short)}`;
}

/** "Volatility scaled by √24 (1h bars). Log returns in US dollars." */
export function scalingLine(tf: string): string {
  const f = tf === "1h" ? "√24 (1h bars)" : tf === "4h" ? "√6 (4h bars)" : "1 (1d bars)";
  return `Volatility scaled by ${f}. Log returns in US dollars.`;
}
