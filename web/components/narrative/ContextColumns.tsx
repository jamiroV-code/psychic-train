"use client";

import type { DiscoveryCoinContext, DiscoveryCoinMetrics } from "@/lib/types/discovery";

const DASH = "\u2014";

function fmtSigned(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return DASH;
  return `${v > 0 ? "+" : ""}${v.toFixed(digits)}`;
}

function fmtPct(v: number | null | undefined, digits = 1): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return DASH;
  return `${(v * 100).toFixed(digits)}%`;
}

function fmtRatio(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return DASH;
  return v.toFixed(digits);
}

export interface ContextColumnsHeaderProps {
  expanded: boolean;
}

/** Header cells for the collapsible read-only Context column group (FR-23, FR-24, FR-25). */
export function ContextColumnsHeader({ expanded }: ContextColumnsHeaderProps) {
  if (!expanded) return null;
  return (
    <>
      <th scope="col" className="basket-table__num">Groups rising</th>
      <th scope="col" className="basket-table__num">Early vs late</th>
      <th scope="col" className="basket-table__num">7d excess vs BTC</th>
      <th scope="col">Context facts</th>
    </>
  );
}

export interface ContextColumnsCellsProps {
  expanded: boolean;
  context?: DiscoveryCoinContext | null;
  metrics?: DiscoveryCoinMetrics | null;
  symbol: string;
}

/** Read-only per-coin context cells; numbers and units only, no named buckets or verdict words. */
export function ContextColumnsCells({ expanded, context, metrics, symbol }: ContextColumnsCellsProps) {
  if (!expanded) return null;
  const breadth =
    metrics && metrics.rising_groups != null && metrics.groups_with_data != null
      ? `${metrics.rising_groups} / ${metrics.groups_with_data}`
      : DASH;
  const evl = fmtSigned(metrics?.early_vs_late, 3);
  const exc =
    metrics?.prior_7d_excess_vs_btc != null
      ? `${fmtSigned(metrics.prior_7d_excess_vs_btc * 100, 1)}% (${metrics.prior_7d_excess_range ?? ""})`
      : DASH;

  const factParts: string[] = [];
  if (context?.funding_binance != null) factParts.push(`Fund ${fmtSigned(context.funding_binance * 100, 3)}%`);
  if (context?.taker_ratio != null) factParts.push(`Taker ${fmtRatio(context.taker_ratio)}`);
  if (context?.long_short_ratio != null) factParts.push(`L/S ${fmtRatio(context.long_short_ratio)}`);
  if (context?.buy_share != null) factParts.push(`Buy ${fmtPct(context.buy_share)}`);
  if (context?.dex_share_of_volume != null) factParts.push(`DEX ${fmtPct(context.dex_share_of_volume)}`);
  if (context?.views != null) factParts.push(`Views ${Math.round(context.views)}`);

  return (
    <>
      <td className="basket-table__num" data-testid={`context-breadth-${symbol}`}>{breadth}</td>
      <td className="basket-table__num" data-testid={`context-evl-${symbol}`}>{evl}</td>
      <td className="basket-table__num" data-testid={`context-excess-${symbol}`}>{exc}</td>
      <td data-testid={`context-facts-${symbol}`}>{factParts.length > 0 ? factParts.join(" · ") : DASH}</td>
    </>
  );
}
