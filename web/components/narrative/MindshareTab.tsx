"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { fetchDiscoveryMindshare as fetchDefault } from "@/lib/api/discovery";
import { loadIslands, type MindshareV2Handle, type MindshareV2Props } from "@/lib/island-loader";
import type { MindshareV2Response } from "@/lib/types/discovery";

export interface MindshareTabProps {
  fetchMindshare?: (days: number) => Promise<MindshareV2Response>;
}

const DAY_OPTIONS = [7, 30, 90] as const;
type ShareMode = "fractional" | "capital_neutral";

const PALETTE = [
  "#2563eb",
  "#0d9488",
  "#d97706",
  "#7c3aed",
  "#db2777",
  "#059669",
  "#dc2626",
  "#4f46e5",
  "#0891b2",
  "#ca8a04",
  "#64748b",
] as const;

const DASH = "\u2014";

function fmtPct(v: number | null | undefined, signed = false): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return DASH;
  const prefix = signed && v > 0 ? "+" : "";
  return `${prefix}${v.toFixed(2)}%`;
}

function fmtNum(v: number | null | undefined): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return DASH;
  return v.toFixed(2);
}

/** Mindshare v2 tab over Discovery's 11 coin narratives (FR-22, AC-12, D3-9, G-UI). */
export function MindshareTab({ fetchMindshare = fetchDefault }: MindshareTabProps) {
  const [days, setDays] = useState<number>(30);
  const [mode, setMode] = useState<ShareMode>("fractional");
  const [data, setData] = useState<MindshareV2Response | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const hostRef = useRef<HTMLDivElement | null>(null);
  const handleRef = useRef<MindshareV2Handle | null>(null);

  useEffect(() => {
    let cancelled = false;
    setData(null);
    setError(null);
    fetchMindshare(days)
      .then((d) => {
        if (!cancelled) setData(d);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : String(err));
      });
    return () => {
      cancelled = true;
    };
  }, [days, attempt, fetchMindshare]);

  const chartProps = useMemo<MindshareV2Props | null>(() => {
    if (!data || data.status !== "ok" || data.series.length === 0) return null;
    const dates = data.series.map((d) => d.date);
    const series = data.narratives.map((n, idx) => ({
      id: n.id,
      name: n.name,
      color: PALETTE[idx % PALETTE.length],
      values: data.series.map((pt) => {
        const bag = mode === "fractional" ? pt.fractional : pt.capital_neutral;
        return bag[n.id] ?? 0;
      }),
    }));
    return {
      dates,
      series,
      height: 240,
      label: mode === "fractional" ? "Fractional mindshare shares (%)" : "Capital-neutral mindshare shares (%)",
    };
  }, [data, mode]);

  useEffect(() => {
    const el = hostRef.current;
    if (!el || !chartProps) {
      if (handleRef.current) {
        handleRef.current();
        handleRef.current = null;
      }
      return;
    }
    if (handleRef.current) {
      handleRef.current.update(chartProps);
      return;
    }
    let cancelled = false;
    loadIslands()
      .then((api) => {
        if (cancelled || !hostRef.current || !api.mountMindshareV2) return;
        handleRef.current = api.mountMindshareV2(hostRef.current, chartProps);
      })
      .catch(() => {
        // Island unavailable in unit-test jsdom environments without built bundle.
      });
    return () => {
      cancelled = true;
    };
  }, [chartProps]);

  useEffect(() => {
    return () => {
      if (handleRef.current) {
        handleRef.current();
        handleRef.current = null;
      }
    };
  }, []);

  return (
    <section data-testid="mindshare-tab" aria-label="Narrative mindshare">
      <div className="discovery-controls" style={{ display: "flex", flexWrap: "wrap", gap: "0.75rem", alignItems: "center", marginBottom: "0.75rem" }}>
        <div role="group" aria-label="Mindshare window">
          {DAY_OPTIONS.map((opt) => (
            <button
              key={opt}
              type="button"
              className={`board-button${days === opt ? " is-active" : ""}`}
              data-testid={`mindshare-days-${opt}`}
              aria-pressed={days === opt}
              onClick={() => setDays(opt)}
            >
              {`${opt}d`}
            </button>
          ))}
        </div>
        <div role="group" aria-label="Mindshare view mode">
          <button
            type="button"
            className={`board-button${mode === "fractional" ? " is-active" : ""}`}
            data-testid="mindshare-mode-fractional"
            aria-pressed={mode === "fractional"}
            onClick={() => setMode("fractional")}
          >
            Fractional
          </button>
          <button
            type="button"
            className={`board-button${mode === "capital_neutral" ? " is-active" : ""}`}
            data-testid="mindshare-mode-capital-neutral"
            aria-pressed={mode === "capital_neutral"}
            onClick={() => setMode("capital_neutral")}
          >
            Capital-neutral
          </button>
        </div>
        <ChartStatus health={data?.chart_health ?? null} source="Mindshare v2" />
      </div>

      {error !== null ? (
        <div data-testid="mindshare-error" role="alert">
          <p className="basket-note basket-note--error">Mindshare data could not be loaded.</p>
          <button type="button" className="board-button" data-testid="mindshare-retry" onClick={() => setAttempt((n) => n + 1)}>
            Retry
          </button>
        </div>
      ) : data === null ? (
        <p data-testid="mindshare-loading" className="basket-note" aria-busy="true">
          Loading mindshare...
        </p>
      ) : data.status === "no-data" ? (
        <p data-testid="mindshare-nodata" className="basket-note">
          No mindshare data is stored for this window yet.
        </p>
      ) : (
        <>
          <div ref={hostRef} data-testid="mindshare-chart-host" style={{ marginBottom: "1rem" }} />
          <div className="table-scroll" role="region" aria-label="Narrative mindshare shares" tabIndex={0}>
            <table className="basket-table" data-testid="mindshare-table">
              <thead>
                <tr>
                  <th scope="col">Narrative</th>
                  <th scope="col" className="basket-table__num">Fractional (%)</th>
                  <th scope="col" className="basket-table__num">Capital-neutral (%)</th>
                  <th scope="col" className="basket-table__num">Matched change (%)</th>
                  <th scope="col" className="basket-table__num">Winsorised mean (95p)</th>
                  <th scope="col" className="basket-table__num">Median</th>
                  <th scope="col" className="basket-table__num">Coins</th>
                </tr>
              </thead>
              <tbody>
                {data.narratives.map((row) => (
                  <tr key={row.id} data-testid={`mindshare-row-${row.id}`}>
                    <td>
                      {row.name}
                      {row.low_data && (
                        <span className="discovery-tag" data-testid={`mindshare-lowdata-${row.id}`}>
                          low data
                        </span>
                      )}
                    </td>
                    <td className="basket-table__num">{fmtPct(row.fractional_share_pct)}</td>
                    <td className="basket-table__num">{fmtPct(row.capital_neutral_share_pct)}</td>
                    <td className="basket-table__num">{fmtPct(row.matched_cohort_change_pct, true)}</td>
                    <td className="basket-table__num">{fmtNum(row.winsorised_mean)}</td>
                    <td className="basket-table__num">{fmtNum(row.median_value)}</td>
                    <td className="basket-table__num">{`${row.coins_ok} / ${row.coins_total}`}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}
