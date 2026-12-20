"use client";

import { statusSummary } from "@/lib/pair-trading/status-summary";
import { useEffect, useState } from "react";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { BlockFailed, BlockLoading, toError } from "@/components/pair-trading/shared/BlockState";
import { ReadoutStrip, useReadout } from "@/components/pair-trading/shared/ReadoutStrip";
import { barsUsed, fmt2, fmtCorr, fmtVol, sparklinePaths, statePhrase } from "@/lib/pair-trading/co-movement";
import { formatWhen } from "@/lib/pair-trading/format-value-state";
import type { Sourced } from "@/lib/types/pair-trading/common";
import type { CoMoveGridResponse } from "@/lib/types/pair-trading/co-movement";

/** The readout of the rolling line at x (px): the day and the exact served r, or its phrase; idle when x is null. */
export function rollingReadout(data: CoMoveGridResponse, x: number | null, width: number): Record<string, string> {
  const n = data.corr_btc_history.length;
  if (x === null || n === 0) return { day: "point at the line", r: "" };
  const i = n === 1 ? 0 : Math.max(0, Math.min(n - 1, Math.round((x / width) * (n - 1))));
  const v = data.corr_btc_history[i];
  const t = data.history_times[i];
  return { day: t ? formatWhen(t).slice(0, 10) : "no date", r: v === null ? "no value" : fmt2(v) };
}

const TFS = ["1h", "4h", "1d"];
const ZERO_Y = 60 - (0.2 / 1.2) * 60;                // 0 on the shared -0.2..1.0 scale, 60 px high
const CELL = { padding: "3px 10px", textAlign: "left" as const, borderBottom: "1px solid var(--sh-rule-soft)", whiteSpace: "nowrap" as const };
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
  const [failure, setFailure] = useState<{ error: Error; at: number } | null>(null);
  const [attempt, setAttempt] = useState(0);
  const readout = useReadout();
  useEffect(() => {
    let live = true;
    setData(null);
    setFailure(null);
    fetchGrid(symbol)
      .then((d) => live && setData(d))
      .catch((err: unknown) => live && setFailure({ error: toError(err), at: Date.now() }));
    return () => {
      live = false;
    };
  }, [symbol, fetchGrid, attempt]);
  useEffect(() => {
    if (data) readout.write(rollingReadout(data, null, 240), false);      // the idle phrase, never a blank slot
  }, [data, readout]);

  return (
    <section aria-label="Co-movement with BTC" data-testid="pt-cm-block">
      <h4>Co-movement with BTC</h4>
      {failure && (
        <BlockFailed block="Co-movement" error={failure.error} at={failure.at} onRetry={() => setAttempt((n) => n + 1)}
                     testId="pt-cm-block-error" />
      )}
      {!data && !failure && <BlockLoading block="Co-movement" testId="pt-cm-block-loading" />}
      {data && (
        <>
          <table data-testid="pt-cm-grid" className="pt-table" style={{ borderCollapse: "collapse", margin: "6px 0" }}>
            <thead>
              <tr>
                <th style={CELL}>Bar size</th>
                {WINDOWS.map((w) => (
                  <th key={w} colSpan={2} style={CELL}>
                    {w}{w !== "30d" && <div className="pt-muted" style={{ fontWeight: 400 }}>BTC vol {num(data.btc_vol_per_day[w], (x) => `${fmtVol(x)}/day`)}</div>}
                  </th>
                ))}
              </tr>
              <tr>
                <th style={CELL} />
                {WINDOWS.map((w) => [
                  <th key={`${w}-c`} style={CELL}>corr. (95% range)</th>,
                  <th key={`${w}-b`} style={CELL}>returns</th>,
                ])}
              </tr>
            </thead>
            <tbody>
              {TFS.map((tf) => (
                <tr key={tf}>
                  <th scope="row" style={CELL}>{tf}</th>
                  {WINDOWS.map((w) => {
                    const c = data.cells.find((x) => x.tf === tf && x.window === w);
                    if (!c || c.corr.value === null) {
                      return (
                        <td key={w} colSpan={2} style={CELL} data-testid={`pt-cm-cell-${tf}-${w}`} data-state={c?.corr.state}>
                          {c ? statePhrase(c.corr) : "not available"}
                        </td>
                      );
                    }
                    return [
                      <td key={`${w}-c`} style={CELL} data-testid={`pt-cm-cell-${tf}-${w}`} data-state={c.corr.state}>
                        {data.is_btc_reference ? "reference " : ""}{fmtCorr(c.corr.value)}
                      </td>,
                      <td key={`${w}-b`} style={CELL} data-testid={`pt-cm-used-${tf}-${w}`}>{c.span ? barsUsed(c.span) : ""}</td>,
                    ];
                  })}
                </tr>
              ))}
            </tbody>
          </table>
          <div className="pt-chart-head" style={{ margin: "6px 0 2px" }}>
            <span className="pt-chart-head__title">Rolling 30-day correlation ({data.history_tf})</span>
            <ChartStatus
              health={{
                state: data.sources.some((s) => s.state !== "ok") ? "warning" : "current",
                reasons: data.sources.filter((s) => s.state !== "ok").map((s) => `${s.source_id}:${s.state}`),
              }}
              source={data.source_id ?? (statusSummary(data.sources).source)}
              asOf={data.history_times.at(-1) ?? null}
              fetchedAt={data.generated_at}
              reason={data.sources.find((s) => s.state !== "ok")?.state ?? null}
              serverTime={data.generated_at}
              testId="pt-cm-block-chart-status"
            />
          </div>
          <p style={{ margin: "0 0 4px" }}>Rolling 30-day correlation of {data.history_tf} returns, one point per day over 90 days (scale −0.2 to 1.0):</p>
          <div className="analytic-plot pt-spark" data-board-surface="comparison" style={{ display: "flex", alignItems: "stretch", gap: 6 }}>
            <div className="pt-muted" style={{ position: "relative", width: 28, height: 60, fontSize: 12, lineHeight: 1, textAlign: "right" }}
              data-testid="pt-cm-spark-range">
              <span style={{ position: "absolute", right: 0, top: -6 }}>1.0</span>
              <span style={{ position: "absolute", right: 0, top: ZERO_Y - 6 }}>0</span>
              <span style={{ position: "absolute", right: 0, top: 60 }}>−0.2</span>
            </div>
            <div>
              <svg width={240} height={60} role="img" data-testid="pt-cm-sparkline"
                aria-label={`Rolling 30-day correlation, ${data.corr_btc_history.filter((v) => v === null).length} days without a value`}
                data-values={JSON.stringify(data.corr_btc_history)} style={{ border: "1px solid var(--an-axis)", display: "block" }}
                onPointerMove={(e) => readout.write(rollingReadout(data, e.nativeEvent.offsetX, 240), true)}
                onPointerLeave={() => readout.write(rollingReadout(data, null, 240), false)}>
                <line x1={0} x2={240} y1={ZERO_Y} y2={ZERO_Y} style={{ stroke: "var(--an-axis)" }} strokeDasharray="2 3" />
                {sparklinePaths(data.corr_btc_history, 240, 60).map((d) => (
                  <path key={d} d={d} fill="none" style={{ stroke: "var(--an-ink-1)" }} strokeWidth={1.5} />
                ))}
              </svg>
              <div className="pt-muted" style={{ display: "flex", justifyContent: "space-between", width: 240, fontSize: 12 }}>
                <span>{data.history_times.length ? formatWhen(data.history_times[0]).slice(0, 10) : ""}</span>
                <span>{data.history_times.length ? formatWhen(data.history_times[data.history_times.length - 1]).slice(0, 10) : ""}</span>
              </div>
            </div>
          </div>
          <ReadoutStrip readout={readout} testId="pt-cm-readout"
                        slots={[{ key: "day", label: "Day" }, { key: "r", label: "r" }]} />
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
