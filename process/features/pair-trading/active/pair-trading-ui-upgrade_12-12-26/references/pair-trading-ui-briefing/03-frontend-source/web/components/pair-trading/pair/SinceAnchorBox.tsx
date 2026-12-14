import { Figure } from "@/components/pair-trading/pair/Figure";
import {
  COSTS_LINE, RATIO_SENTENCE, fmtSignedPctDigits, fmtSignedUsd, fmtUsd, splitPair, utc,
} from "@/components/pair-trading/pair/pair-format";
import { fmtRatio } from "@/components/pair-trading/pair/ratio-geometry";
import type { PairResponse } from "@/lib/types/pair-trading/pair";

function amount(n: number): string {
  return Number.isInteger(n) ? `$${n.toLocaleString("en-US")}` : fmtUsd(n);
}

/** "Since anchor" box: three separately labelled figures (each leg's change, the ratio change, the fixed dollar
 *  amounts result), the costs line and the ratio sentence (REF 8.5; AC-7, C-4). */
export function SinceAnchorBox({ data }: { data: PairResponse }) {
  const { long, short } = data.legs;
  const lastRatio = [...data.ratio.values].reverse().find((v) => v !== null) ?? null;
  const end = long.last_at ?? short.last_at;
  const wl = data.wl;
  const n = amount(data.n);
  const w = (x: number) => String(Math.round(x * 1000) / 1000);
  return (
    <section className="pt-pair-box" data-testid="pt-since-box" aria-label="Since anchor">
      <h3>Since anchor ({utc(data.anchor_resolved.instant).replace(" UTC", "")} → {end ? utc(end).slice(5) : "no joined bar"})</h3>
      <dl>
        <div data-testid="pt-fig-long">
          <dt>Long {long.symbol}</dt>
          <dd>
            {long.p0_usd !== null && long.last_usd !== null ? `${fmtUsd(long.p0_usd)} → ${fmtUsd(long.last_usd)} ` : ""}
            <Figure value={data.long_change} format={(v) => fmtSignedPctDigits(v, 2)} testId="pt-long-change" />
          </dd>
        </div>
        <div data-testid="pt-fig-short">
          <dt>Short {short.symbol}</dt>
          <dd>
            {short.p0_usd !== null && short.last_usd !== null ? `${fmtUsd(short.p0_usd)} → ${fmtUsd(short.last_usd)} ` : ""}
            <Figure value={data.short_change} format={(v) => fmtSignedPctDigits(v, 2)} testId="pt-short-change" />
          </dd>
        </div>
        <div data-testid="pt-fig-ratio">
          <dt>Ratio {long.symbol}/{short.symbol}</dt>
          <dd>
            {data.ratio.values[0] !== null && lastRatio !== null
              ? `${fmtRatio(data.ratio.values[0])} → ${fmtRatio(lastRatio)} ` : ""}
            <Figure value={data.ratio_change} format={(v) => fmtSignedPctDigits(v, 2)} testId="pt-ratio-change" />
          </dd>
        </div>
        <div data-testid="pt-fig-fixed">
          <dt>Fixed dollar amounts, {n} split {splitPair(wl)}</dt>
          <dd>
            <Figure value={data.fixed_amount_result_usd} format={fmtSignedUsd} testId="pt-fixed-usd" />{" "}
            (<Figure value={data.fixed_amount_result_fraction} format={(v) => fmtSignedPctDigits(v, 3)}
                     testId="pt-fixed-fraction" /> of {n})
          </dd>
        </div>
      </dl>
      <p className="pt-meta" data-testid="pt-costs">
        {n} × ({w(wl)} × r_{long.symbol} − {w(1 - wl)} × r_{short.symbol}); {COSTS_LINE}.
      </p>
      <p className="pt-meta" data-testid="pt-ratio-sentence">{RATIO_SENTENCE}</p>
    </section>
  );
}
