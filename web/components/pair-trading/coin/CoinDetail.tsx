"use client";

import { useEffect, useState } from "react";
import { CoMoveBlock } from "@/components/pair-trading/co-movement/CoMoveBlock";
import { useCoMove } from "@/components/pair-trading/co-movement/CoMoveProvider";
import { BlockFailed, BlockLoading, toError } from "@/components/pair-trading/shared/BlockState";
import { SupplyBlock } from "@/components/pair-trading/supply/SupplyBlock";
import { fetchIdentity } from "@/lib/api/pair-trading/universe";
import type { CoMoveGridResponse } from "@/lib/types/pair-trading/co-movement";
import { MARKET_STATUS_PHRASE, VALUE_STATE_PHRASE, formatWhen } from "@/lib/pair-trading/format-value-state";
import type { IdentityResponse } from "@/lib/types/pair-trading/universe";

export interface CoinDetailProps {
  symbol: string;
  onClose: () => void;
  fetchData?: (symbol: string) => Promise<IdentityResponse>;
  /** Co-movement grid fetch (Phase 03); defaults to the page's co-movement client, absent outside the page. */
  fetchCoMoveGrid?: (symbol: string) => Promise<CoMoveGridResponse>;
}

/** Identity drawer for one coin: every registry row with its evidence, listing-start basis and lineage. */
export function CoinDetail({ symbol, onClose, fetchData = fetchIdentity, fetchCoMoveGrid }: CoinDetailProps) {
  const coMove = useCoMove();
  const fetchGrid = fetchCoMoveGrid ?? coMove?.fetchGrid;
  const [data, setData] = useState<IdentityResponse | null>(null);
  const [failure, setFailure] = useState<{ error: Error; at: number } | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    setData(null);
    setFailure(null);
    fetchData(symbol)
      .then(setData)
      .catch((err: unknown) => setFailure({ error: toError(err), at: Date.now() }));
  }, [symbol, fetchData, attempt]);

  return (
    <aside
      role="dialog"
      aria-label={`${symbol} identity`}
      data-testid="pt-coin-detail"
      className="pt-drawer"
    >
      <header className="pt-drawer__head">
        <strong>{symbol} identity</strong>
        <button type="button" onClick={onClose}>
          Close
        </button>
      </header>
      {failure && (
        <BlockFailed block="Identity" error={failure.error} at={failure.at} onRetry={() => setAttempt((n) => n + 1)}
                     testId="pt-coin-detail-error" />
      )}
      {!data && !failure && <BlockLoading block="Identity" testId="pt-coin-detail-loading" />}
      {data && (
        <>
          <p>
            CoinGecko id {data.coin_id ?? "not recorded"}
            {data.alt_ids.length > 0 && <> (also {data.alt_ids.join(", ")})</>} · registry {data.identity_status}
          </p>
          {data.markets.length === 0 ? (
            <p data-testid="pt-coin-detail-no-rows">No market rows recorded for this coin: no market data source.</p>
          ) : (
            <div className="pt-table-scroll">
            <table data-testid="pt-coin-detail-markets" className="pt-table">
              <thead>
                <tr>
                  <th>Source</th>
                  <th>Market</th>
                  <th>Registry status</th>
                  <th>State</th>
                  <th>Unit factor</th>
                  <th>Evidence</th>
                  <th>Listing start</th>
                  <th>Valid</th>
                  <th>Notes</th>
                </tr>
              </thead>
              <tbody>
                {data.markets.map((m, i) => (
                  <tr key={`${m.source_id}-${i}`} data-state={m.state} data-testid={`pt-coin-detail-row-${i}`}>
                    <td>{m.label}</td>
                    <td>
                      {m.market ?? "withheld until verified"} ({m.kind}, {m.quote})
                    </td>
                    <td>{MARKET_STATUS_PHRASE[m.registry_status]}</td>
                    <td>{VALUE_STATE_PHRASE[m.state]}</td>
                    <td>{m.multiplier ?? "not verified"}</td>
                    <td>
                      {m.evidence.method ?? "no method"} · {m.evidence.ref} · {m.evidence.checked_at ?? "undated"}
                    </td>
                    <td>
                      {m.listing_start.basis === "unknown"
                        ? "basis unknown"
                        : `${m.listing_start.at ?? m.listing_start.date ?? "undated"} (${m.listing_start.basis})`}
                    </td>
                    <td>
                      {m.valid_from ?? "open"} to {m.valid_to ?? "now"}
                    </td>
                    <td>{m.flags.join("; ")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            </div>
          )}
          {data.lineage.length > 0 && (
            <ul data-testid="pt-coin-detail-lineage">
              {data.lineage.map((l) => (
                <li key={`${l.prior_symbol}-${l.change}`}>
                  {l.change === "rename" ? "Renamed" : "Redenominated"} from {l.prior_symbol}
                  {l.effective_date ? ` on ${l.effective_date}` : ", date not recorded"}
                  {l.change === "redenomination" &&
                    (l.ratio === null ? "; ratio not recorded, earlier history is identity unverified" : `; ratio ${l.ratio}`)}
                  {" · "}
                  {l.evidence.ref}
                </li>
              ))}
            </ul>
          )}
          <p>Loaded {formatWhen(data.generated_at)}</p>
        </>
      )}
      {fetchGrid && <CoMoveBlock symbol={symbol} fetchGrid={fetchGrid} />}
      <SupplyBlock symbol={symbol} />
    </aside>
  );
}
