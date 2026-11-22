"use client";

import { useEffect, useState } from "react";
import { barsUsed, fmt2, fmtCorr, fmtVol, sparklinePaths, statePhrase } from "@/lib/pair-trading/co-movement";
import { formatWhen } from "@/lib/pair-trading/format-value-state";
import type { Sourced } from "@/lib/types/pair-trading/common";
import type { CoMoveGridResponse } from "@/lib/types/pair-trading/co-movement";

const TFS = ["1h", "4h", "1d"];
const WINDOWS = ["7d", "30d", "90d"];

function num(v: Sourced<number> | undefined, f: (x: number) => string): string {
  if (!v) return "not available";
  return v.value === null ? statePhrase(v) : f(v.value);
}

/** Co-movement with BTC in the coin drawer (REF 17.3): 3 x 3 grid, rolling 30-day line, change vs 90d. */
export function CoMoveBlock({ symbol, fetchGrid }: {
  symbol: string; fetchGrid: (symbol: string) => Promise<CoMoveGridResponse>;
}) {
  const [data, setData] = useState<CoMoveGridResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    setData(null);
    setError(null);
    fetchGrid(symbol)
      .then((d) => live && setData(d))
      .catch((err: unknown) => live && setError(err instanceof Error ? err.message : String(err)));
    return () => {
      live = false;
    };
  }, [symbol, fetchGrid]);

  return (
    <section aria-label="Co-movement with BTC" data-testid="pt-cm-block">
      <h4>Co-movement with BTC</h4>
      {error && <p data-testid="pt-cm-block-error">Co-movement could not be loaded: {error}</p>}
      {!data && !error && <p>Loading co-movement…</p>}
      {data && (
        <>
          <table data-testid="pt-cm-grid" style={{ borderSpacing: "12px 2px" }}>
            <thead>
              <tr>
                <th>Bar size</th>
                {WINDOWS.map((w) => <th key={w}>{w}{w !== "30d" && ` (BTC vol ${num(data.btc_vol_per_day[w], (x) => `${fmtVol(x)}/day`)})`}</th>)}
              </tr>
            </thead>
            <tbody>
              {TFS.map((tf) => (
                <tr key={tf}>
                  <th scope="row">{tf}</th>
                  {WINDOWS.map((w) => {
                    const c = data.cells.find((x) => x.tf === tf && x.window === w);
                    return (
                      <td key={w} data-testid={`pt-cm-cell-${tf}-${w}`} data-state={c?.corr.state}>
                        {!c ? "not available" : c.corr.value === null ? statePhrase(c.corr)
                          : `${data.is_btc_reference ? "reference " : ""}${fmtCorr(c.corr.value)} · ${c.span ? barsUsed(c.span) : ""}`}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
          <p>
            Rolling 30-day correlation of {data.history_tf} returns, one point per day over 90 days
            {data.history_times.length > 0 && ` (${formatWhen(data.history_times[0])} → ${formatWhen(data.history_times[data.history_times.length - 1])})`}:
          </p>
          <svg width={270} height={48} role="img" data-testid="pt-cm-sparkline"
            aria-label={`Rolling 30-day correlation, ${data.corr_btc_history.filter((v) => v === null).length} days without a value`}
            data-values={JSON.stringify(data.corr_btc_history)} style={{ border: "1px solid #6b7280" }}>
            <line x1={0} x2={270} y1={48 - (0.2 / 1.2) * 48} y2={48 - (0.2 / 1.2) * 48} stroke="#6b7280" strokeDasharray="2 3" />
            {sparklinePaths(data.corr_btc_history, 270, 48).map((d) => (
              <path key={d} d={d} fill="none" stroke="currentColor" strokeWidth={1.5} />
            ))}
          </svg>
          <p data-testid="pt-cm-change">
            Change vs 90d ({data.history_tf}, 30d − 90d): {num(data.corr_btc_change_vs_90d, (x) => `${x >= 0 ? "+" : ""}${fmt2(x)}`)}
          </p>
          <p data-testid="pt-cm-vols">
            Residual vol per day {data.is_btc_reference ? "reference series" : num(data.residual_vol_per_day, fmtVol)} ·
            ratio vol vs BTC per day {data.is_btc_reference ? "reference series" : num(data.ratio_vol_per_day, fmtVol)} ·
            BTC vol 7d {num(data.btc_vol_per_day["7d"], (x) => `${fmtVol(x)}/day`)} · 90d{" "}
            {num(data.btc_vol_per_day["90d"], (x) => `${fmtVol(x)}/day`)}
          </p>
          <p data-testid="pt-cm-series">
            Series: {data.source_id ?? "none"} {data.market ?? ""} ({data.quote ?? "no quote"}
            {data.quote && data.quote !== "USD" ? ` → USD via ${data.fx_source_id ?? "no conversion"}` : ""})
          </p>
          <p>Past data only; not a forecast.</p>
        </>
      )}
    </section>
  );
}
