import type { ReactNode } from "react";
import { valueReason } from "@/lib/pair-trading/format-value-state";
import { Figure } from "@/components/pair-trading/pair/Figure";
import { PAST_ONLY, scalingLine } from "@/components/pair-trading/pair/pair-format";
import type { CorrValue } from "@/lib/types/pair-trading/co-movement";
import type { Sourced } from "@/lib/types/pair-trading/common";
import type { ContextLeg, PairContextResponse } from "@/lib/types/pair-trading/pair";

const two = (v: number) => v.toFixed(2);
const pct = (v: number) => `${(v * 100).toFixed(2)}% per day`;

function asNumber(c: Sourced<CorrValue>): Sourced<number> {
  return { ...c, value: c.value ? c.value.r : null };
}

function corrText(c: CorrValue): string {
  return c.low !== null && c.high !== null ? `${two(c.r)} (${two(c.low)}–${two(c.high)})` : two(c.r);
}

function Corr({ value, testId, range = false }: { value: Sourced<CorrValue>; testId: string; range?: boolean }) {
  const text = value.value && range ? corrText(value.value) : null;
  if (value.state === "not-covered" && value.reason) {
    return <span data-testid={testId} data-state={value.state} className="pt-muted">{valueReason(value.reason)}</span>;
  }
  return <Figure value={asNumber(value)} format={(r) => text ?? two(r)} testId={testId} />;
}

/** The measures as rows and the two legs as columns: seven measures side by side were wider than the evidence column
 *  and hid the last ones behind a sideways scroll (19-12-26). */
const MEASURES: { name: string; cell: (leg: ContextLeg, role: "long" | "short") => ReactNode }[] = [
  { name: "Corr with BTC (95% range)", cell: (l, r) => <Corr value={l.corr_btc} testId={`pt-context-${r}-corr`} range /> },
  { name: "Beta to BTC", cell: (l, r) => <Figure value={l.beta_btc} format={two} testId={`pt-context-${r}-beta`} /> },
  { name: "Residual vol", cell: (l, r) => <Figure value={l.residual_vol_per_day} format={pct} testId={`pt-context-${r}-resid`} /> },
  { name: "7d corr", cell: (l, r) => <Corr value={l.corr_btc_7d} testId={`pt-context-${r}-7d`} /> },
  { name: "90d corr", cell: (l, r) => <Corr value={l.corr_btc_90d} testId={`pt-context-${r}-90d`} /> },
  { name: "Bars used", cell: (l) => <span className="pt-meta">{l.span.bars_used}/{l.span.bars_expected} returns</span> },
];

/** Leg context: co-movement with BTC per leg (the Screen's own row numbers), the legs' correlation, the pair's
 *  spread volatility and the BTC exposure at the split with its arithmetic (REF 17; owner decision 2026-11-20). */
export function ContextBlock({ data }: { data: PairContextResponse }) {
  const { long, short } = data.legs;
  const e = data.btc_exposure_at_split;
  const s = data.spread_span;
  const arithmetic = data.beta_long !== null && data.beta_short !== null
    ? ` = ${data.wl.toFixed(2)} × ${data.beta_long.toFixed(3)} (beta ${long.symbol}) − ${(1 - data.wl).toFixed(2)} × `
      + `${data.beta_short.toFixed(3)} (beta ${short.symbol})` : "";
  return (
    <section className="pt-pair-box" data-testid="pt-context" aria-label="Leg context">
      <h3>Leg context: co-movement with BTC ({data.tf}, {data.window})</h3>
      <div className="pt-table-scroll" tabIndex={0} role="region" aria-label="Leg context table">
        <table className="pt-pair-table">
          <thead>
            <tr>
              <th scope="col">Measure</th>
              {([["long", long], ["short", short]] as const).map(([role, leg]) => (
                <th key={role} scope="col" data-testid={`pt-context-${role}`}>
                  <span className={`pt-leg__swatch pt-leg__swatch--${role}`} aria-hidden="true" />{leg.symbol}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {MEASURES.map((m) => (
              <tr key={m.name}>
                <th scope="row">{m.name}</th>
                <td>{m.cell(long, "long")}</td>
                <td>{m.cell(short, "short")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p data-testid="pt-context-spread">
        Pair spread volatility, 30d{" "}
        <Figure value={data.pair_spread_vol_per_day} format={pct} testId="pt-context-spread-value" />{" "}
        ({s.bars_used}/{s.bars_expected} returns)
      </p>
      <p data-testid="pt-context-legs">
        Correlation {long.symbol} with {short.symbol}, {data.window}{" "}
        <Corr value={data.corr_legs} testId="pt-context-legs-value" />
      </p>
      <p data-testid="pt-context-exposure">
        BTC exposure at this split{" "}
        <Figure value={e} format={(v) => `${v >= 0 ? "+" : "−"}${Math.abs(v).toFixed(3)}`} testId="pt-context-exposure-value" />
        {e.value !== null ? arithmetic : ""}
      </p>
      <p className="pt-meta" data-testid="pt-context-scaling">{scalingLine(data.tf)}</p>
      <p className="pt-meta">{PAST_ONLY}</p>
    </section>
  );
}
