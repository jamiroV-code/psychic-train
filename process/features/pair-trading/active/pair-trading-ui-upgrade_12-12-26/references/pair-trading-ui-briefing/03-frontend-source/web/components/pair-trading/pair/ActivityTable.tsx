import { Figure } from "@/components/pair-trading/pair/Figure";
import { fmtCoins, fmtUsd, fmtUsdCompact } from "@/components/pair-trading/pair/pair-format";
import type { ActivityLeg, ActivityRow, PairActivityResponse } from "@/lib/types/pair-trading/pair";

const rate = (v: number) => `${v.toFixed(4)}`;
const spread = (v: number) => `${v.toFixed(3)}%`;

/** Where each leg trades: one row per venue market (own bars) and, directly under it, its "via CoinGecko" row;
 *  perp rows from CoinGecko; every measure a dated value or a named state. No totals row: nothing is added across
 *  venues (AC-8; owner Q-P04-2 = A). */
function Row({ row, role, i }: { row: ActivityRow; role: string; i: number }) {
  const t = `pt-activity-${role}-${i}`;
  return (
    <tr data-testid={t} data-kind={row.row_kind} className={row.row_kind === "venue-bars" ? undefined : "pt-pair-subrow"}>
      <th scope="row">{row.label}</th>
      <td>{row.market ?? ""}</td>
      <td><Figure value={row.last_close_usd} format={fmtUsd} testId={`${t}-close`} /></td>
      <td><Figure value={row.volume} format={fmtUsdCompact} testId={`${t}-volume`} /></td>
      <td><Figure value={row.buyer_initiated_volume} format={fmtCoins} testId={`${t}-buyer`} /></td>
      <td><Figure value={row.seller_initiated_volume} format={fmtCoins} testId={`${t}-seller`} /></td>
      <td><Figure value={row.spread} format={spread} testId={`${t}-spread`} /></td>
      <td>
        <Figure value={row.depth_up_usd} format={fmtUsdCompact} testId={`${t}-depth-up`} /> /{" "}
        <Figure value={row.depth_down_usd} format={fmtUsdCompact} testId={`${t}-depth-down`} />
      </td>
      <td><Figure value={row.funding_rate} format={rate} testId={`${t}-funding`} /></td>
      <td><Figure value={row.open_interest} format={fmtUsdCompact} testId={`${t}-oi`} /></td>
      <td><Figure value={row.perp_spot_gap} format={rate} testId={`${t}-basis`} /></td>
    </tr>
  );
}

const HEAD = (
  <thead>
    <tr>
      <th>Venue</th><th>Market</th><th>Last close (USD)</th><th>24h volume (USD)</th>
      <th>Buyer-initiated 24h (coins)</th><th>Seller-initiated 24h (coins)</th><th>Spread</th>
      <th>Depth +2% / −2% (USD)</th><th>Funding</th><th>Open interest (USD)</th>
      <th>Basis: perp price vs its index, as CoinGecko states it</th>
    </tr>
  </thead>
);

function LegTable({ leg, role }: { leg: ActivityLeg; role: "long" | "short" }) {
  return (
    <div data-testid={`pt-activity-${role}`} className="pt-pair-scroll">
      <h4><span className={`pt-leg__swatch pt-leg__swatch--${role}`} aria-hidden="true" />
        {role === "long" ? "Long" : "Short"} {leg.symbol}</h4>
      {leg.rows.length === 0 ? (
        <p className="pt-meta" data-testid={`pt-activity-${role}-none`}>{leg.reason || "No venue market."}</p>
      ) : (
        <table className="pt-pair-table">
          {HEAD}
          <tbody>{leg.rows.map((r, i) => <Row key={`${r.row_kind}-${r.label}-${r.market}-${i}`} row={r} role={role} i={i} />)}</tbody>
        </table>
      )}
      {leg.other_coingecko_tickers.length > 0 && (
        <details data-testid={`pt-activity-${role}-other`}>
          <summary>Other venues listed by CoinGecko ({leg.other_coingecko_tickers.length})</summary>
          <table className="pt-pair-table">
            {HEAD}
            <tbody>
              {leg.other_coingecko_tickers.map((r, i) => <Row key={`o-${i}`} row={r} role={`${role}-other`} i={i} />)}
            </tbody>
          </table>
        </details>
      )}
    </div>
  );
}

export function ActivityTable({ data }: { data: PairActivityResponse }) {
  return (
    <section className="pt-pair-box" data-testid="pt-activity" aria-label="Where each leg trades">
      <h3>Where each leg trades</h3>
      <LegTable leg={data.legs.long} role="long" />
      <LegTable leg={data.legs.short} role="short" />
      <p className="pt-meta">
        Volume = quote volume × the USDT/USD or USDC/USD close of the same hour, over the 24 hourly bars ending at the
        venue&apos;s newest bar. Seller-initiated = base volume minus buyer-initiated (taker-buy). &quot;via
        CoinGecko&quot; rows are CoinGecko&apos;s own figures, dated by their last trade; depth is the cost to move
        the price 2%. Each row stands alone; nothing is added across venues.
      </p>
    </section>
  );
}
