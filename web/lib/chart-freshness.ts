import { formatDateTimeZone } from "@/lib/brussels-time";
import type { ChartHealth, ChartSeries, Timeframe } from "@/lib/types/screener";

/** Server-relative age shared by refresh strips and chart details. */
export function formatAge(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 60) return "<1 min";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 120) return `${minutes} min`;
  const hours = Math.floor(seconds / 3600);
  if (hours < 48) return `${hours} h`;
  return `${Math.floor(seconds / 86400)} d`;
}

function formatMoment(value: string | null | undefined, serverMs: number): string {
  if (!value) return "n/a";
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) return value;
  const ms = Date.parse(value);
  if (!Number.isFinite(ms)) return value;
  return `${formatDateTimeZone(new Date(ms))}${Number.isFinite(serverMs) ? ` (${formatAge((serverMs - ms) / 1000)} ago, server clock)` : ""}`;
}

function cleanToken(text: string): string {
  return text.replaceAll("-", " ").replaceAll("_", " ");
}

export function chartStatusDetails(chart: ChartSeries, timeframe?: Timeframe, nowMs?: number | null): string {
  const info = chart.source_info;
  const health = chart.health;
  const server = nowMs ?? (chart.server_time ? Date.parse(chart.server_time) : NaN);
  const rawReasons = [...(health?.reasons ?? [])].map(cleanToken);
  const reasonValue = health?.reason
    ? cleanToken(health.reason)
    : chart.reason
      ? `Unavailable: ${cleanToken(chart.reason)}`
      : rawReasons.length > 0
        ? rawReasons.join(", ")
        : "none";

  const facts = [
    `Source: ${health?.source ?? chart.source ?? "unknown"}`,
    `As of: ${formatMoment(health?.as_of ?? chart.last_bar_ts, server)}`,
    `Fetched: ${formatMoment(health?.fetched_at ?? chart.fetched_at, server)}`,
    `Reason: ${reasonValue}`,
    health?.upstream_dataset ? `Upstream: ${health.upstream_dataset}` : null,
    health?.next_attempt_utc ? `Next attempt: ${formatMoment(health.next_attempt_utc, server)}` : null,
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
    ...(rawReasons.filter((r) => r !== reasonValue)),
  ];
  return facts.filter(Boolean).join(". ");
}

export interface ChartHealthDetailFallbacks {
  source?: string | null;
  asOf?: string | null;
  fetchedAt?: string | null;
  reason?: string | null;
  serverTime?: string | null;
}

export function chartHealthDetails(
  health: ChartHealth | null | undefined,
  fallbacks: ChartHealthDetailFallbacks = {},
  nowMs?: number | null,
): string {
  const server = nowMs ?? (fallbacks.serverTime ? Date.parse(fallbacks.serverTime) : NaN);
  const reasons = [...(health?.reasons ?? [])].map(cleanToken);
  const reasonValue = health?.reason
    ? cleanToken(health.reason)
    : fallbacks.reason
      ? cleanToken(fallbacks.reason)
      : reasons.length > 0
        ? reasons.join(", ")
        : "none";

  const facts = [
    `Source: ${health?.source ?? fallbacks.source ?? "unknown"}`,
    `As of: ${formatMoment(health?.as_of ?? fallbacks.asOf, server)}`,
    `Fetched: ${formatMoment(health?.fetched_at ?? fallbacks.fetchedAt, server)}`,
    `Reason: ${reasonValue}`,
    health?.upstream_dataset ? `Upstream: ${health.upstream_dataset}` : null,
    health?.next_attempt_utc ? `Next attempt: ${formatMoment(health.next_attempt_utc, server)}` : null,
  ];
  return facts.filter(Boolean).join(". ");
}
