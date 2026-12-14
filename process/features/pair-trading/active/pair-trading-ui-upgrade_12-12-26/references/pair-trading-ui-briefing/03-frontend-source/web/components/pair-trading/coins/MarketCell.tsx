import { VALUE_STATE_PHRASE } from "@/lib/pair-trading/format-value-state";
import type { UniverseMarket } from "@/lib/types/pair-trading/universe";

/** One coin on one source: the state, and only for a verified identity the market name, quote and unit factor. */
export function MarketCell({ symbol, cell }: { symbol: string; cell: UniverseMarket }) {
  const legacy = cell.registry_status === "legacy" && cell.state === "identity-unverified";
  return (
    <td data-testid={`pt-cell-${symbol}-${cell.source_id}`} data-state={cell.state}>
      {cell.state === "ok" && cell.market ? (
        <>
          <span>{cell.market}</span>{" "}
          <span className="pt-muted">
            {cell.kind} · {cell.quote}
          </span>
          {cell.multiplier !== null && cell.multiplier !== 1 && (
            <span data-testid={`pt-unit-factor-${symbol}-${cell.source_id}`}>
              {" "}
              · unit factor {cell.multiplier} (shown per coin)
            </span>
          )}
        </>
      ) : (
        <span className="pt-muted">{legacy ? "legacy market, identity unverified" : VALUE_STATE_PHRASE[cell.state]}</span>
      )}
    </td>
  );
}
