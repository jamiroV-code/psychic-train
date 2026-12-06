// Co-movement fixtures for the Phase 03 vitest files.
import type { Sourced } from "@/lib/types/pair-trading/common";
import type { CoMoveGridResponse, CoMoveResponse, CoMoveRow } from "@/lib/types/pair-trading/co-movement";

export const none = (state: Sourced<never>["state"], reason = ""): Sourced<never> =>
  ({ value: null, state, reason, prov: null, unavailable_since: null });
export const val = <T,>(value: T): Sourced<T> => ({ value, state: "ok", reason: "", prov: null, unavailable_since: null });

export function cmRow(symbol: string, r: number | null, ratio: number | null, extra: Partial<CoMoveRow> = {}): CoMoveRow {
  const corr = r === null ? none("not-enough-history", "575/720 returns (needs 576 = 80%)") : val({ r, low: r - 0.02, high: r + 0.01 });
  return {
    coin_id: symbol.toLowerCase(), symbol, state: corr.state, reason: corr.reason, corr_btc: corr,
    corr_btc_7d: corr, corr_btc_90d: corr, corr_btc_change_vs_90d: r === null ? none("not-enough-history") : val(0.01),
    beta_btc: r === null ? none("not-enough-history") : val(1.2), residual_vol_per_day: r === null ? none("not-enough-history") : val(0.03),
    ratio_vol_per_day: ratio === null ? none("not-enough-history") : val(ratio), corr_btc_history: [0.5, null, 0.6],
    corr_with_leg: null, span: { start: "2026-10-19T11:00:00Z", end: "2026-11-18T12:00:00Z", bars_expected: 720,
      bars_used: r === null ? 575 : 720, first_bar: "2026-09-24T11:00:00Z" },
    quote: "USDT", source_id: "binance-spot", market: `${symbol}USDT`, fx_source_id: "bitstamp-spot",
    is_btc_reference: false, ...extra,
  };
}


export function cmResponse(rows: CoMoveRow[], extra: Partial<CoMoveResponse> = {}): CoMoveResponse {
  return {
    generated_at: "2026-11-18T12:30:00Z",
    sources: [{ source_id: "binance-spot", label: "Binance spot", family: "bars", state: "ok", last_success_at: null,
      unavailable_since: null, covered: 1, total: 5 }, { source_id: "bitstamp-spot", label: "Bitstamp (conversion)",
      family: "conversion", state: "ok", last_success_at: null, unavailable_since: null, covered: 0, total: 5 }],
    tf: "1h", window: "30d", coverage_rule: "80% of expected returns",
    reference: { span: val({ start: "2026-10-19T11:00:00Z", end: "2026-11-18T12:00:00Z", bars_expected: 720,
      bars_used: 720, first_bar: null }), btc_vol_per_day: { "7d": val(0.0182), "90d": val(0.0241) } },
    with_leg: null, rows, coverage: { shown: rows.filter((r) => r.corr_btc.value !== null).length, hidden: 0,
      unavailable: rows.filter((r) => r.corr_btc.value === null).length, total: rows.length },
    history_times: ["2026-11-16T12:00:00Z", "2026-11-17T12:00:00Z", "2026-11-18T12:00:00Z"],
    universe_as_of: "2026-11-16", ...extra,
  };
}

export function gridResponse(symbol: string): CoMoveGridResponse {
  const cells = ["1h", "4h", "1d"].flatMap((tf) => ["7d", "30d", "90d"].map((window) => ({ tf, window,
    corr: tf === "1d" && window === "7d" ? none("not-covered", "not shown: daily returns over 7 days")
      : val({ r: 0.8, low: 0.75, high: 0.85 }),
    span: tf === "1d" && window === "7d" ? null : { start: "x", end: "2026-11-18T12:00:00Z", bars_expected: 720,
      bars_used: 700, first_bar: null } })));
  return {
    generated_at: "2026-11-18T12:30:00Z", sources: [], symbol, coin_id: symbol.toLowerCase(), cells, history_tf: "1h",
    history_times: ["2026-11-16T12:00:00Z", "2026-11-17T12:00:00Z", "2026-11-18T12:00:00Z"],
    corr_btc_history: [0.7, null, 0.8], corr_btc_change_vs_90d: val(-0.04), residual_vol_per_day: val(0.031),
    ratio_vol_per_day: val(0.042), btc_vol_per_day: { "7d": val(0.0182), "90d": val(0.0241) }, quote: "USDT",
    source_id: "binance-spot", market: `${symbol}USDT`, fx_source_id: "bitstamp-spot", is_btc_reference: false,
  };
}
