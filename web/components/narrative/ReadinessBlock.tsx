"use client";

import { useEffect, useState } from "react";
import { fetchDiscoveryReadiness as fetchDefault } from "@/lib/api/discovery";
import type { DiscoveryReadinessResponse, DiscoveryWindow } from "@/lib/types/discovery";

export interface ReadinessBlockProps {
  window?: DiscoveryWindow;
  fetchReadiness?: (window: DiscoveryWindow) => Promise<DiscoveryReadinessResponse>;
}

function fmtPct(share: number | null | undefined): string {
  if (share === null || share === undefined || !Number.isFinite(share)) return "\u2014";
  return `${(share * 100).toFixed(1)}%`;
}

function fmtNum(val: number | null | undefined): string {
  if (val === null || val === undefined || !Number.isFinite(val)) return "\u2014";
  return val.toFixed(1);
}

/** Read-only v4 shadow readiness summary inside the Discovery Sources panel (FR-8, AC-8, D3-9). */
export function ReadinessBlock({ window = 30, fetchReadiness = fetchDefault }: ReadinessBlockProps) {
  const [data, setData] = useState<DiscoveryReadinessResponse | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchReadiness(window)
      .then((d) => {
        if (!cancelled) setData(d);
      })
      .catch(() => {
        if (!cancelled) setError(true);
      });
    return () => {
      cancelled = true;
    };
  }, [window, fetchReadiness]);

  if (error) {
    return (
      <section data-testid="readiness-block-error" className="discovery-readiness">
        <p className="basket-note basket-note--error">v4 readiness could not be loaded.</p>
      </section>
    );
  }
  if (data === null) {
    return (
      <section data-testid="readiness-block-loading" className="discovery-readiness" aria-busy="true">
        <p className="basket-note">Loading v4 shadow readiness...</p>
      </section>
    );
  }

  return (
    <section data-testid="readiness-block" className="discovery-readiness" aria-label="v4 shadow readiness">
      <h3 className="discovery-unranked__title">
        {`v4 shadow readiness (floor ${data.min_covered_weight} weight): ${data.coins_reaching_floor} of ${data.total_coins} coins (${fmtPct(data.share_reaching_floor)})`}
      </h3>
      <div className="table-scroll" role="region" aria-label="v4 readiness by coin type" tabIndex={0}>
        <table className="discovery-coins" data-testid="readiness-table">
          <thead>
            <tr>
              <th scope="col">Coin type</th>
              <th scope="col" className="basket-table__num">Coins</th>
              <th scope="col" className="basket-table__num">Max weight</th>
              <th scope="col" className="basket-table__num">Median weight</th>
              <th scope="col" className="basket-table__num">{`>= ${data.min_covered_weight} weight`}</th>
            </tr>
          </thead>
          <tbody>
            {data.by_coin_type.map((row) => (
              <tr key={row.coin_type} data-testid={`readiness-row-${row.coin_type}`}>
                <td>{row.label}</td>
                <td className="basket-table__num">{row.coin_count}</td>
                <td className="basket-table__num">{fmtNum(row.max_coverable_weight)}</td>
                <td className="basket-table__num">{fmtNum(row.median_coverable_weight)}</td>
                <td className="basket-table__num">{`${row.coins_reaching_floor} (${fmtPct(row.share_reaching_floor)})`}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
