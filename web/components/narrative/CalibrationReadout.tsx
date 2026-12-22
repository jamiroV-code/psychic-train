"use client";

import { useEffect, useState } from "react";
import { fetchDiscoveryCalibration as fetchDefault } from "@/lib/api/discovery";
import type { CalibrationHorizonRow, CalibrationReportResponse } from "@/lib/types/discovery";

export interface CalibrationReadoutProps {
  fetchCalibration?: () => Promise<CalibrationReportResponse>;
}

const DASH = "\u2014";

function fmtSigned(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return DASH;
  return `${v > 0 ? "+" : ""}${v.toFixed(digits)}`;
}

function fmtNum(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return DASH;
  return v.toFixed(digits);
}

const GATE_LABELS: readonly [string, string][] = [
  ["gate_1_teff", "G1 T_eff>=26"],
  ["gate_2_bootstrap", "G2 Boot>0"],
  ["gate_3_dsr", "G3 DSR>0.95"],
  ["gate_4_bh", "G4 BH<0.05"],
  ["gate_5_pbo", "G5 PBO<0.25"],
];

function HorizonTable({ row }: { row: CalibrationHorizonRow }) {
  return (
    <div data-testid={`calibration-horizon-${row.horizon}`} style={{ marginBottom: "1rem" }}>
      <p className="basket-note">
        {`H=${row.horizon}d · status: ${row.status === "diagnostics-only" ? "diagnostics only" : row.status} · T_eff=${fmtNum(row.t_eff, 1)} (${row.clean_days} clean days) · M=${row.m_trials} · IC=${fmtSigned(row.mean_ic, 4)} · DSR=${fmtNum(row.dsr, 3)} · q=${fmtNum(row.bh_q, 3)} · PBO=${fmtNum(row.pbo, 3)}`}
      </p>
      <p className="discovery-muted" data-testid={`calibration-gates-${row.horizon}`}>
        {GATE_LABELS.map(([k, lbl]) => `${lbl}: ${row.gates[k] ? "pass" : "fail"}`).join(" · ")}
      </p>
      <div className="table-scroll" role="region" aria-label={`Calibration weights H=${row.horizon}d`} tabIndex={0}>
        <table className="discovery-coins" data-testid={`calibration-table-${row.horizon}`}>
          <thead>
            <tr>
              <th scope="col">Source</th>
              <th scope="col" className="basket-table__num">Current weight</th>
              <th scope="col" className="basket-table__num">Suggested weight</th>
              <th scope="col" className="basket-table__num">Change (pts)</th>
            </tr>
          </thead>
          <tbody>
            {row.weights.map((w) => (
              <tr key={w.source} data-testid={`calibration-weight-${row.horizon}-${w.source}`}>
                <td>{w.source}</td>
                <td className="basket-table__num">{fmtNum(w.current_weight, 2)}</td>
                <td className="basket-table__num">{fmtNum(w.suggested_weight, 2)}</td>
                <td className="basket-table__num">{fmtSigned(w.change_points, 2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

/** Plain-table offline calibration read-out (D5-9, AC-15, AC-20). No chart, no island, read-only. */
export function CalibrationReadout({ fetchCalibration = fetchDefault }: CalibrationReadoutProps) {
  const [data, setData] = useState<CalibrationReportResponse | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchCalibration()
      .then((d) => {
        if (!cancelled) setData(d);
      })
      .catch(() => {
        if (!cancelled) setError(true);
      });
    return () => {
      cancelled = true;
    };
  }, [fetchCalibration]);

  if (error) {
    return (
      <details data-testid="calibration-readout-error" className="discovery-sources">
        <summary>Calibration read-out: unavailable</summary>
        <p className="basket-note basket-note--error">Calibration report could not be loaded.</p>
      </details>
    );
  }
  if (data === null) {
    return (
      <details data-testid="calibration-readout-loading" className="discovery-sources">
        <summary>Calibration read-out: loading...</summary>
      </details>
    );
  }
  if (data.status === "no-data") {
    return (
      <details data-testid="calibration-readout-empty" className="discovery-sources">
        <summary>Calibration read-out: no report yet</summary>
        <p className="basket-note">No weekly offline calibration report has been written yet.</p>
      </details>
    );
  }

  const rangeLabel = data.date_start && data.date_end ? `${data.date_start} to ${data.date_end}` : "no clean window";
  const statusLabel = data.status === "diagnostics-only" ? "diagnostics only" : data.status;

  return (
    <details data-testid="calibration-readout" className="discovery-sources">
      <summary data-testid="calibration-summary">
        {`Calibration read-out (${data.run_date ?? DASH}): ${statusLabel} · M=${data.m_trials} · ${rangeLabel}`}
      </summary>
      <p className="discovery-muted">
        Read-only weekly offline calibration. No weight is applied automatically.
      </p>
      {data.horizons.map((h) => (
        <HorizonTable key={h.horizon} row={h} />
      ))}
    </details>
  );
}
