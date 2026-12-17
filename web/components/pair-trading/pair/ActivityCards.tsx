"use client";

// Where each leg trades, as cards (UI spec 7.7; UI-65): in the evidence column and under 768 px, one card per venue
// row: venue and market as the head, the values as a two-column definition grid, each "via CoinGecko" row directly
// under its exchange row (the served order). "Show as table" opens the full table in the wide drawer, inside a
// labelled, focusable scroll region with a sticky Venue column. Nothing is added across venues.
import { useRef, useState } from "react";
import { ActivityTable } from "@/components/pair-trading/pair/ActivityTable";
import { Figure } from "@/components/pair-trading/pair/Figure";
import { fmtCoins, fmtUsd, fmtUsdCompact } from "@/components/pair-trading/pair/pair-format";
import { Drawer } from "@/components/pair-trading/shared/Drawer";
import { valueReason } from "@/lib/pair-trading/format-value-state";
import type { ActivityLeg, ActivityRow, PairActivityResponse } from "@/lib/types/pair-trading/pair";

const rate = (v: number) => `${v.toFixed(4)}`;
const spread = (v: number) => `${v.toFixed(3)}%`;

function Card({ row, id }: { row: ActivityRow; id: string }) {
  const sub = row.row_kind !== "venue-bars";
  return (
    <article className={`pt-activity-card${sub ? " pt-activity-card--sub" : ""}`} data-testid={id} data-kind={row.row_kind}>
      <h5>{row.label}{row.market ? <span className="pt-muted"> · {row.market}</span> : null}</h5>
      <dl className="pt-dl">
        <dt>Last close (USD)</dt><dd><Figure value={row.last_close_usd} format={fmtUsd} testId={`${id}-close`} /></dd>
        <dt>24h volume (USD)</dt><dd><Figure value={row.volume} format={fmtUsdCompact} testId={`${id}-volume`} /></dd>
        <dt>Buyer-initiated 24h</dt><dd><Figure value={row.buyer_initiated_volume} format={fmtCoins} testId={`${id}-buyer`} /></dd>
        <dt>Seller-initiated 24h</dt><dd><Figure value={row.seller_initiated_volume} format={fmtCoins} testId={`${id}-seller`} /></dd>
        <dt>Spread</dt><dd><Figure value={row.spread} format={spread} testId={`${id}-spread`} /></dd>
        <dt>Depth +2% / −2%</dt>
        <dd>
          <Figure value={row.depth_up_usd} format={fmtUsdCompact} testId={`${id}-depth-up`} /> /{" "}
          <Figure value={row.depth_down_usd} format={fmtUsdCompact} testId={`${id}-depth-down`} />
        </dd>
        <dt>Funding</dt><dd><Figure value={row.funding_rate} format={rate} testId={`${id}-funding`} /></dd>
        <dt>Open interest (USD)</dt><dd><Figure value={row.open_interest} format={fmtUsdCompact} testId={`${id}-oi`} /></dd>
        <dt>Basis, as CoinGecko states it</dt><dd><Figure value={row.perp_spot_gap} format={rate} testId={`${id}-basis`} /></dd>
      </dl>
    </article>
  );
}

function LegCards({ leg, role }: { leg: ActivityLeg; role: "long" | "short" }) {
  return (
    <section data-testid={`pt-activity-cards-${role}`} aria-label={`${role === "long" ? "Long" : "Short"} ${leg.symbol}`}>
      <h4><span className={`pt-leg__swatch pt-leg__swatch--${role}`} aria-hidden="true" />
        {role === "long" ? "Long" : "Short"} {leg.symbol}</h4>
      {leg.rows.length === 0
        ? <p className="pt-meta" data-testid={`pt-activity-cards-${role}-none`}>{valueReason(leg.reason) || "No venue market."}</p>
        : leg.rows.map((r, i) => <Card key={`${r.row_kind}-${r.label}-${r.market}-${i}`} row={r} id={`pt-activity-card-${role}-${i}`} />)}
    </section>
  );
}

export function ActivityCards({ data }: { data: PairActivityResponse }) {
  const [open, setOpen] = useState(false);
  const opener = useRef<HTMLButtonElement>(null);
  return (
    <section className="pt-activity-cards" data-testid="pt-activity-cards" aria-label="Where each leg trades">
      <button type="button" ref={opener} data-testid="pt-activity-show-table" onClick={() => setOpen(true)}>Show as table</button>
      <LegCards leg={data.legs.long} role="long" />
      <LegCards leg={data.legs.short} role="short" />
      <Drawer open={open} onOpenChange={setOpen} title="Where each leg trades" size="wide" testId="pt-activity-drawer"
              finalFocus={() => opener.current}>
        <div role="region" aria-label="Where each leg trades, full table" tabIndex={0} className="pt-scroll-region"
             data-testid="pt-activity-table">
          <ActivityTable data={data} />
        </div>
      </Drawer>
    </section>
  );
}
