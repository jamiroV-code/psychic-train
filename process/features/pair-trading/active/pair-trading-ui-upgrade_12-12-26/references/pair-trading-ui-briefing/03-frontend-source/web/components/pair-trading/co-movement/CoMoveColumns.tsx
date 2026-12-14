"use client";

import type { ReactNode } from "react";
import { barsUsed, fmt2, fmtCorr, fmtVol, statePhrase } from "@/lib/pair-trading/co-movement";
import { VALUE_STATE_PHRASE } from "@/lib/pair-trading/format-value-state";
import type { Sourced } from "@/lib/types/pair-trading/common";
import type { CoMoveResponse, CoMoveRow, CorrValue } from "@/lib/types/pair-trading/co-movement";

export interface CmColumn {
  key: string;
  header: string;
  /** The server number the column sorts on (null: no value, sorted last). */
  value: (r: CoMoveRow) => number | null;
  cell: (r: CoMoveRow) => ReactNode;
}

/** A missing value reads its short phrase; the full reason is in the title and in the footnotes under the list. */
function missing(v: Sourced<unknown>): ReactNode {
  return <span data-state={v.state} title={statePhrase(v)}>{VALUE_STATE_PHRASE[v.state]}</span>;
}

function corrCell(v: Sourced<CorrValue>, full: boolean): ReactNode {
  if (v.value === null) return missing(v);
  return <span data-state={v.state}>{full ? fmtCorr(v.value) : fmt2(v.value.r)}</span>;
}

function numCell(v: Sourced<number>, f: (x: number) => string): ReactNode {
  return v.value === null ? missing(v) : <span data-state={v.state}>{f(v.value)}</span>;
}

function seriesLabel(r: CoMoveRow, labels: Map<string, string>): string {
  if (!r.source_id) return "no series";
  const src = `${labels.get(r.source_id) ?? r.source_id} ${r.market ?? ""}`.trim();
  if (r.quote === "USD") return `${src} (USD)`;
  return `${src} → ${r.fx_source_id ? `${labels.get(r.fx_source_id) ?? r.fx_source_id} ${r.quote}/USD` : "no conversion"}`;
}

/**
 * "Binance SOLUSDT": venue short name and market, one text line. The conversion is named ("→ Kraken") only when it
 * differs from the one most rows use, which the Screen header announces; a native USD market reads "(USD)".
 */
function shortSeries(r: CoMoveRow, labels: Map<string, string>, usualFx: string | null): string {
  if (!r.source_id) return "no series";
  const venue = (id: string) => (labels.get(id) ?? id).split(" ")[0];
  const src = `${venue(r.source_id)} ${r.market ?? ""}`.trim();
  if (r.quote === "USD") return `${src} (USD)`;
  if (!r.fx_source_id) return `${src} → no conversion`;
  return r.fx_source_id === usualFx ? src : `${src} → ${venue(r.fx_source_id)}`;
}

/** The conversion source most converted rows use (the one the header announces). */
function usualConversion(rows: readonly CoMoveRow[]): string | null {
  const n = new Map<string, number>();
  for (const r of rows) if (r.fx_source_id) n.set(r.fx_source_id, (n.get(r.fx_source_id) ?? 0) + 1);
  return [...n.entries()].sort((a, b) => b[1] - a[1])[0]?.[0] ?? null;
}

/**
 * The co-movement columns of the coin list (owner mockup 2026-11-21, Q-P03-3 = A): no fill or colour by value; the
 * BTC row reads "reference (1.00)" and "reference series" from `is_btc_reference`.
 */
export function cmColumns(data: CoMoveResponse, leg: string | null): CmColumn[] {
  const labels = new Map(data.sources.map((s) => [s.source_id, s.label]));
  const usualFx = usualConversion(data.rows);
  const ref = (r: CoMoveRow, node: ReactNode, text: string) => (r.is_btc_reference ? text : node);
  const cols: CmColumn[] = [
    { key: "corr", header: `Corr. of returns with BTC, ${data.window} (95% range)`,
      value: (r) => r.corr_btc.value?.r ?? null,
      cell: (r) => ref(r, corrCell(r.corr_btc, true), `reference (${fmt2(r.corr_btc.value?.r ?? 1)})`) },
    { key: "c7", header: "7d", value: (r) => r.corr_btc_7d.value?.r ?? null, cell: (r) => corrCell(r.corr_btc_7d, false) },
    { key: "c90", header: "90d", value: (r) => r.corr_btc_90d.value?.r ?? null,
      cell: (r) => corrCell(r.corr_btc_90d, false) },
    { key: "beta", header: "Beta", value: (r) => r.beta_btc.value, cell: (r) => numCell(r.beta_btc, fmt2) },
    { key: "resid", header: "Residual vol per day", value: (r) => r.residual_vol_per_day.value,
      cell: (r) => ref(r, numCell(r.residual_vol_per_day, fmtVol), "reference series") },
    { key: "ratio", header: "Ratio vol vs BTC per day", value: (r) => r.ratio_vol_per_day.value,
      cell: (r) => ref(r, numCell(r.ratio_vol_per_day, fmtVol), "reference series") },
    { key: "used", header: "Bars used", value: (r) => r.span.bars_used, cell: (r) => barsUsed(r.span) },
    { key: "series", header: "Series (quote → USD)", value: () => null,
      cell: (r) => <span title={seriesLabel(r, labels)}>{shortSeries(r, labels, usualFx)}</span> },
  ];
  if (leg && data.with_leg === leg) {
    cols.push({ key: "leg", header: `Co-movement with ${leg}`, value: (r) => r.corr_with_leg?.value?.r ?? null,
      cell: (r) => (r.corr_with_leg ? corrCell(r.corr_with_leg, true) : "not requested") });
  }
  return cols;
}

/** "BTC vol 7d x%/day · 90d y%/day", or each value's missing state (never 0). */
export function btcVolLine(data: CoMoveResponse): string {
  const part = (w: string) => {
    const v = data.reference.btc_vol_per_day[w];
    return v && v.value !== null ? `${fmtVol(v.value)}/day` : v ? statePhrase(v) : "not available";
  };
  return `BTC vol 7d ${part("7d")} · 90d ${part("90d")}`;
}

/** Footnotes under the list (owner mockup): each not-enough-history value with its counts and first stored bar. */
export function cmFootnotes(data: CoMoveResponse): string[] {
  const out: string[] = [];
  for (const r of data.rows) {
    for (const [label, v] of [[data.window, r.corr_btc], ["7d", r.corr_btc_7d], ["90d", r.corr_btc_90d]] as const) {
      if (v.state === "not-enough-history" && !(label === "7d" && data.window === "7d")
          && !(label === "90d" && data.window === "90d")) {
        out.push(`${r.symbol} ${label}: ${statePhrase(v)}`);
      }
    }
  }
  return out;
}
