// Fixtures equal to the owner-approved Pair mockup's real-data numbers (SOL / ETH, anchor 2026-11-01, 1h).
import type { Sourced, SourceStatus } from "@/lib/types/pair-trading/common";
import type {
  ActivityRow, PairActivityResponse, PairContextResponse, PairLeg, PairResponse,
} from "@/lib/types/pair-trading/pair";

const AT = "2026-11-20T20:00:00Z";

export function ok(value: number, unit = "fraction since the anchor", label = "Binance spot"): Sourced<number> {
  return { value, state: "ok", reason: "", unavailable_since: null,
           prov: { source_id: "binance-spot", source_label: label, venue: label, observed_at: AT, fetched_at: null, unit,
                   quote: "USDT", fx_source_id: "kraken-spot", fx_observed_at: AT } };
}

export function none(state: Sourced<number>["state"], reason = ""): Sourced<number> {
  return { value: null, state, reason, prov: null, unavailable_since: null };
}

const SOURCES: SourceStatus[] = [
  { source_id: "kraken-spot", label: "Kraken", family: "conversion", state: "ok", last_success_at: AT,
    unavailable_since: null, covered: 2, total: 2 },
];

function leg(symbol: string, p0: number, last: number, change: number): PairLeg {
  return { symbol, coin_id: symbol.toLowerCase(), state: "ok", reason: "", source_id: "binance-spot",
           source_label: "Binance spot", market: `${symbol}USDT`, quote: "USDT", fx_source_id: "kraken-spot",
           fx_observed_at: AT, first_bar: "2025-01-01T00:00:00Z", observed_at: AT, unavailable_since: null,
           baseline_state: "ok", p0_usd: p0, last_usd: last, last_at: AT, changes: [0, change / 2, change] };
}

export function pairResponse(wl = 0.5, n = 1000): PairResponse {
  const fraction = wl * -0.28611 - (1 - wl) * -0.28729;
  return {
    generated_at: AT, sources: SOURCES,
    anchor_resolved: { instant: "2026-11-01T00:00:00Z", kind: "month", requested: "month", rounded: false, tf: "1h" },
    tf: "1h", wl, n,
    ratio: { times: ["2026-11-01T00:00:00Z", "2026-11-01T01:00:00Z", AT], values: [0.042356, 0.0424, 0.042426],
             gaps: [] },
    inset: { tf: "15m", times: ["2026-11-18T20:15:00Z", AT], values: [0.0424, 0.042426], gaps: [] },
    legs: { long: leg("SOL", 95.43, 68.12, -0.28611), short: leg("ETH", 2252.94, 1605.69, -0.28729) },
    ratio_change: ok(0.00166), fixed_amount_result_usd: ok(n * fraction, "US dollars"),
    fixed_amount_result_fraction: ok(fraction, "fraction of the amount"), fixed_amount_label_key: "before-costs",
    long_change: ok(-0.28611), short_change: ok(-0.28729),
  };
}

function corr(r: number, low: number | null = null, high: number | null = null) {
  return { ...ok(0, "correlation of returns"), value: { r, low, high } };
}

const SPAN = { start: "2026-10-21T19:00:00Z", end: AT, bars_expected: 720, bars_used: 720, first_bar: null };

export function contextResponse(wl = 0.5): PairContextResponse {
  const ctxLeg = (symbol: string, c: [number, number, number], c7: number, c90: number, beta: number, resid: number) => ({
    symbol, coin_id: symbol.toLowerCase(), state: "ok" as const, reason: "", corr_btc: corr(...c), corr_btc_7d: corr(c7),
    corr_btc_90d: corr(c90), beta_btc: ok(beta, "beta to BTC"), residual_vol_per_day: ok(resid, "per day"), span: SPAN,
    quote: "USDT", source_id: "binance-spot", market: `${symbol}USDT`, fx_source_id: "kraken-spot" });
  return {
    generated_at: AT, sources: SOURCES, tf: "1h", window: "30d", coverage_rule: "80% of expected returns",
    reference: { ...ok(0), value: SPAN },
    legs: { long: ctxLeg("SOL", [0.8836, 0.8664, 0.8986], 0.8988, 0.8416, 1.2414, 0.01586),
            short: ctxLeg("ETH", [0.9217, 0.91, 0.932], 0.9427, 0.8959, 1.2219, 0.01239) },
    corr_legs: corr(0.8859, 0.87, 0.9), corr_legs_span: SPAN, pair_spread_vol_per_day: ok(0.015835, "per day"),
    spread_span: SPAN, btc_exposure_at_split: ok(wl * 1.2414 - (1 - wl) * 1.2219, "beta to BTC"), wl,
    beta_long: 1.2414, beta_short: 1.2219,
  };
}

function row(kind: ActivityRow["row_kind"], venue: string, label: string, market: string | null,
             cells: Partial<ActivityRow>): ActivityRow {
  const nc = none("not-covered", "not measured on this row");
  return { row_kind: kind, venue, label, market, source_id: "binance-spot", quote: "USDT", last_close_usd: nc,
           volume: nc, buyer_initiated_volume: nc, seller_initiated_volume: nc, open_interest: nc, funding_rate: nc,
           perp_spot_gap: none("not-covered", "spot market"), spread: nc, depth_up_usd: nc, depth_down_usd: nc, ...cells };
}

export function activityResponse(): PairActivityResponse {
  const long = [
    row("venue-bars", "Binance", "Binance spot", "SOLUSDT", { last_close_usd: ok(68.123, "US dollars per coin"),
      volume: ok(259.66e6, "US dollars, 24 h"), buyer_initiated_volume: ok(14400, "coins"), seller_initiated_volume: ok(9600, "coins") }),
    row("coingecko-ticker", "Binance", "Binance via CoinGecko", "SOL/USDT", { spread: ok(0.0147, "percent"),
      depth_up_usd: ok(1.5e6, "US dollars"), depth_down_usd: ok(1.4e6, "US dollars"), volume: ok(2.6e8, "US dollars") }),
    row("venue-bars", "Bybit", "Bybit spot", "SOLUSDT", { volume: ok(47952, "US dollars, 24 h"),
      buyer_initiated_volume: none("missing", "Bybit klines carry no taker-buy volume"),
      seller_initiated_volume: none("missing", "Bybit klines carry no taker-buy volume") }),
    row("coingecko-ticker", "Bybit", "Bybit via CoinGecko", null, { spread: none("missing", "not on CoinGecko's first ticker page") }),
    row("coingecko-derivative", "Binance USD-M perp", "Binance USD-M perp via CoinGecko", "SOLUSDT", {
      funding_rate: ok(0.0098, "percent"), open_interest: ok(5.5e8, "US dollars"), perp_spot_gap: ok(-0.29, "basis") }),
  ];
  return {
    generated_at: AT, sources: SOURCES,
    legs: {
      long: { symbol: "SOL", coin_id: "solana", state: "ok", reason: "", rows: long,
              other_coingecko_tickers: [row("coingecko-ticker", "OKX", "OKX via CoinGecko", "SOL/USDT", {})] },
      short: { symbol: "ETH", coin_id: "ethereum", state: "no-market-data-source",
               reason: "no verified spot market on an approved source", rows: [], other_coingecko_tickers: [] },
    },
  };
}
