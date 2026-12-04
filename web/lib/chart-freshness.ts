import { formatDateTimeZone } from "@/lib/brussels-time";
import type { ChartSeries, Timeframe } from "@/lib/types/screener";

/** Server-relative age shared by refresh strips and chart details. */
export function formatAge(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 60) return "<1 min";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 120) return `${minutes} min`;
  const hours = Math.floor(seconds / 3600);
  if (hours < 48) return `${hours} h`;
  return `${Math.floor(seconds / 86400)} d`;
}

export function chartStatusDetails(chart: ChartSeries, timeframe?: Timeframe, nowMs?: number | null): string {
  const info = chart.source_info;
  const facts = [
    `Source: ${chart.source ?? "unknown"}`,
    `Meaning: ${info?.kind ?? "unknown"}; ${info?.asset_class ?? "unknown"}`,
    `Clock: ${info?.clock ?? "unknown"}`,
    timeframe ? `Interval: ${timeframe}` : null,
    info?.market_id ? `Market: ${info.market_id}` : null,
    info?.kind === "perpetual"
      ? info.asset_class === "equity"
        ? "Perpetual prices, not cash-stock trades; trades continuously"
        : "Perpetual prices; trades continuously"
      : null,
    info?.kind === "reconstructed" ? "Reconstructed reference prices, not exchange trades" : null,
    chart.is_partial ? "Current candle is forming" : null,
    ...((chart.health?.reasons ?? []).map((reason) => reason.replaceAll("-", " "))),
    chart.reason ? `Unavailable: ${chart.reason.replaceAll("-", " ")}` : null,
  ];
  const server = nowMs ?? (chart.server_time ? Date.parse(chart.server_time) : NaN);
  for (const [label, value] of [["Bar opened", chart.last_bar_ts], ["Fetched", chart.fetched_at]] as const) {
    const ms = value ? Date.parse(value) : NaN;
    if (Number.isFinite(ms)) facts.push(`${label}: ${formatDateTimeZone(new Date(ms))}${Number.isFinite(server) ? ` (${formatAge((server - ms) / 1000)} ago, server clock)` : ""}`);
  }
  return facts.filter(Boolean).join(". ");
}

