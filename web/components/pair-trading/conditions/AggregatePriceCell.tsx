"use client";

import { useEffect, useState } from "react";
import { ValueCell } from "@/components/pair-trading/ValueCell";
import { useLiveData } from "@/components/screener/LiveProvider";
import { fetchAggregatePrices } from "@/lib/api/pair-trading/conditions";
import { formatWhen, unavailableSince } from "@/lib/pair-trading/format-value-state";
import type { AggregatePricesResponse } from "@/lib/types/pair-trading/conditions";

type Fetch = () => Promise<AggregatePricesResponse>;

// One request per data version for every cell of the coin list (not one per row).
const shared = new WeakMap<Fetch, Map<number, Promise<AggregatePricesResponse>>>();

function load(fetchData: Fetch, version: number): Promise<AggregatePricesResponse> {
  let byVersion = shared.get(fetchData);
  if (!byVersion) {
    byVersion = new Map();
    shared.set(fetchData, byVersion);
  }
  let p = byVersion.get(version);
  if (!p) {
    p = fetchData();
    byVersion.clear();
    byVersion.set(version, p);
    p.catch(() => byVersion?.delete(version));
  }
  return p;
}

/**
 * The CoinGecko aggregate daily price for a coin without a verified market (row 5), with its date and its stale
 * state past 24 h. Renders nothing for a coin with a market: the aggregate never stands in for a venue price.
 */
export function AggregatePriceCell({ symbol, fetchData = fetchAggregatePrices }: { symbol: string; fetchData?: Fetch }) {
  const { dataVersion } = useLiveData();
  const [data, setData] = useState<AggregatePricesResponse | null>(null);
  useEffect(() => {
    let live = true;
    load(fetchData, dataVersion)
      .then((d) => live && setData(d))
      .catch(() => undefined);                       // the last loaded price stays shown with its own date
    return () => {
      live = false;
    };
  }, [fetchData, dataVersion]);
  const row = data?.coins.find((c) => c.symbol === symbol);
  if (!row) return null;
  const p = row.price_usd;
  const note = p.value === null ? "" : unavailableSince(p);
  return (
    <span data-testid={`pt-cg-aggregate-${symbol}`} data-state={p.state} className="pt-muted"
      style={{ display: "block", fontSize: 12 }}>
      CoinGecko aggregate:{" "}
      {p.value === null ? <ValueCell value={p} /> : <span className="pt-cond-value">${p.value.toPrecision(6)}</span>}
      {p.state === "stale" ? " (stale)" : note ? ` (${note})` : ""}
      {p.prov?.observed_at ? `, ${formatWhen(p.prov.observed_at)}` : ""}
      {row.history_days ? ` · ${row.history_days} dated days via CoinGecko` : ""}
    </span>
  );
}
