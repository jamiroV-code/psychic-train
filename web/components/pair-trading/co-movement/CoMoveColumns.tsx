"use client";

import type { ReactNode } from "react";
import { RangeTrack } from "@/components/pair-trading/shared/RangeTrack";
import { barsUsed, fmt2, fmtVol, statePhrase } from "@/lib/pair-trading/co-movement";
import { VALUE_STATE_PHRASE } from "@/lib/pair-trading/format-value-state";
import { trackCount, trackDist } from "@/lib/pair-trading/screen-columns";
import type { Sourced } from "@/lib/types/pair-trading/common";
import type { CoMoveResponse, CoMoveRow, CorrValue } from "@/lib/types/pair-trading/co-movement";

export interface CmColumn {
  key: string;
  header: string;
  /** Column group of the Screen table (UI spec 7.1): 2 co-movement, 3 liquidity and volatility. */
  group: "2" | "3";
  /** The served `distribution` key its track places the row on (PT-UI-2b2 D-P2b2-3); none: no track. */
  dist?: string;
  /** The server number the column sorts on (null: no value, sorted last). */
  value: (r: CoMoveRow) => number | null;
  /** Formats `value` for the scatter readout and the track's label. */
  format?: (x: number) => string;
  cell: (r: CoMoveRow) => ReactNode;
}

/** A missing value reads its short phrase; the full reason is in the title and in the footnotes under the list. */
function missing(v: Sourced<unknown>): ReactNode {
  return <span data-state={v.state} title={statePhrase(v)}>{VALUE_STATE_PHRASE[v.state]}</span>;
}

/** The row's value on its column's served cross-section (UI spec 6.4, 8.2; PT-UI-2b2 D-P2b2-3): a `RangeTrack` for an
 *  `ok` value of a row inside the cross-section, with the count of coins beside it; any other value reads as text. */
function onTrack(data: CoMoveResponse, distKey: string | undefined, v: Sourced<number>, text: string,
                 r: CoMoveRow, key: string, f: (x: number) => string, extra = ""): ReactNode {
  const dist = distKey ? trackDist(data.distribution?.[distKey]) : undefined;
  if (!dist || v.state !== "ok" || v.value === null || r.is_btc_reference) {
    return <span data-state={v.state}>{text}{extra}</span>;
  }
  return (
    <span data-state={v.state} className="pt-tracked">
      <RangeTrack dist={dist} value={v.value} missing={VALUE_STATE_PHRASE[v.state]} format={f}
                  label={`${r.symbol} ${key}`} width={84} testId={`pt-track-${key}-${r.symbol}`} />
      {extra}
      <span className="pt-range-n"> · {trackCount(data.distribution?.[distKey!])}</span>
    </span>
  );
}

function corrCell(data: CoMoveResponse, distKey: string | undefined, v: Sourced<CorrValue>, full: boolean,
                  r: CoMoveRow, key: string): ReactNode {
  if (v.value === null) return missing(v);
  const c = v.value;
  const range = full && c.low !== null && c.high !== null ? ` (${fmt2(c.low)}–${fmt2(c.high)})` : "";
  const asNumber = { ...v, value: c.r } as Sourced<number>;
  return onTrack(data, distKey, asNumber, fmt2(c.r), r, key, fmt2, range);
}

function numCell(data: CoMoveResponse, distKey: string | undefined, v: Sourced<number>, f: (x: number) => string,
                 r: CoMoveRow, key: string): ReactNode {
  return v.value === null ? missing(v) : onTrack(data, distKey, v, f(v.value), r, key, f);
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

/** The served distribution keys of the co-movement columns (2b1 D-P2b-3). */
export const CM_DIST: Readonly<Record<string, string>> = {
  corr: "corr_btc", c7: "corr_btc_7d", c90: "corr_btc_90d", chg: "corr_btc_change_vs_90d", beta: "beta_btc",
  resid: "residual_vol_per_day", ratio: "ratio_vol_per_day", leg: "corr_with_leg",
};

const signed2 = (x: number) => `${x > 0 ? "+" : ""}${fmt2(x)}`;

/**
 * The co-movement columns of the coin list (owner mockup 2026-11-21, Q-P03-3 = A): no fill or colour by value; the
 * BTC row reads "reference (1.00)" and "reference series" from `is_btc_reference`. Group 2 holds the co-movement
 * numbers, group 3 the volatility ratio and the bar coverage (UI spec 7.1; PT-UI-2b2 D-P2b2-2).
 */
export function cmColumns(data: CoMoveResponse, leg: string | null): CmColumn[] {
  const labels = new Map(data.sources.map((s) => [s.source_id, s.label]));
  const usualFx = usualConversion(data.rows);
  const ref = (r: CoMoveRow, node: ReactNode, text: string) => (r.is_btc_reference ? text : node);
  const corr = (key: string, pick: (r: CoMoveRow) => Sourced<CorrValue>, full: boolean) =>
    (r: CoMoveRow) => corrCell(data, CM_DIST[key], pick(r), full, r, key);
  const num = (key: string, pick: (r: CoMoveRow) => Sourced<number>, f: (x: number) => string) =>
    (r: CoMoveRow) => numCell(data, CM_DIST[key], pick(r), f, r, key);
  const cols: CmColumn[] = [
    { key: "corr", group: "2", dist: CM_DIST.corr, header: `Corr. of returns with BTC, ${data.window} (95% range)`,
      value: (r) => r.corr_btc.value?.r ?? null, format: fmt2,
      cell: (r) => ref(r, corr("corr", (x) => x.corr_btc, true)(r), `reference (${fmt2(r.corr_btc.value?.r ?? 1)})`) },
    { key: "c7", group: "2", dist: CM_DIST.c7, header: "7d", value: (r) => r.corr_btc_7d.value?.r ?? null, format: fmt2,
      cell: corr("c7", (x) => x.corr_btc_7d, false) },
    { key: "c90", group: "2", dist: CM_DIST.c90, header: "90d", value: (r) => r.corr_btc_90d.value?.r ?? null,
      format: fmt2, cell: corr("c90", (x) => x.corr_btc_90d, true) },
    { key: "chg", group: "2", dist: CM_DIST.chg, header: `Change vs 90d`, value: (r) => r.corr_btc_change_vs_90d.value,
      format: signed2, cell: (r) => ref(r, num("chg", (x) => x.corr_btc_change_vs_90d, signed2)(r), "reference series") },
    { key: "beta", group: "2", dist: CM_DIST.beta, header: "Beta", value: (r) => r.beta_btc.value, format: fmt2,
      cell: num("beta", (x) => x.beta_btc, fmt2) },
    { key: "resid", group: "2", dist: CM_DIST.resid, header: "Residual vol per day",
      value: (r) => r.residual_vol_per_day.value, format: fmtVol,
      cell: (r) => ref(r, num("resid", (x) => x.residual_vol_per_day, fmtVol)(r), "reference series") },
    { key: "series", group: "2", header: "Series (quote → USD)", value: () => null,
      cell: (r) => <span title={seriesLabel(r, labels)}>{shortSeries(r, labels, usualFx)}</span> },
    { key: "ratio", group: "3", dist: CM_DIST.ratio, header: "Ratio vol vs BTC per day",
      value: (r) => r.ratio_vol_per_day.value, format: fmtVol,
      cell: (r) => ref(r, num("ratio", (x) => x.ratio_vol_per_day, fmtVol)(r), "reference series") },
    { key: "used", group: "3", header: "Bars used", value: (r) => r.span.bars_used,
      cell: (r) => (
        <span className="pt-coverage-cell">
          <meter min={0} max={r.span.bars_expected} value={r.span.bars_used} className="pt-coverage-bar"
                 aria-label={`${r.symbol} bars used ${barsUsed(r.span)}`} />
          {barsUsed(r.span)}
        </span>
      ) },
  ];
  if (leg && data.with_leg === leg) {
    cols.push({ key: "leg", group: "2", dist: CM_DIST.leg, header: `Co-movement with ${leg}`,
      value: (r) => r.corr_with_leg?.value?.r ?? null, format: fmt2,
      cell: (r) => (r.corr_with_leg
        ? (r.symbol === leg ? corrCell(data, undefined, r.corr_with_leg, true, r, "leg")   // its own row: no track
          : corr("leg", (x) => x.corr_with_leg!, true)(r))
        : "not requested") });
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
