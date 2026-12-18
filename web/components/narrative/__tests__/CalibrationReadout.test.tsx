import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { CalibrationReadout } from "@/components/narrative/CalibrationReadout";
import type { CalibrationReportResponse } from "@/lib/types/discovery";

const DIAG_FIXTURE: CalibrationReportResponse = {
  run_id: "cal_2026-12-20",
  run_date: "2026-12-20",
  status: "diagnostics-only",
  canary_status: "leak-refused",
  m_trials: 96,
  date_start: "2026-12-16",
  date_end: "2026-12-19",
  horizons: [
    {
      horizon: 7,
      status: "diagnostics-only",
      clean_days: 4,
      t_eff: 0.57,
      m_trials: 96,
      mean_ic: 0.05,
      dsr: 0.12,
      bh_q: 0.9,
      pbo: null,
      gates: {
        gate_1_teff: false,
        gate_2_bootstrap: false,
        gate_3_dsr: false,
        gate_4_bh: false,
        gate_5_pbo: false,
      },
      weights: [
        { source: "telegram_channels", current_weight: 16.0, suggested_weight: 16.0, change_points: 0.0 },
        { source: "perp_oi", current_weight: 12.0, suggested_weight: 12.5, change_points: 0.5 },
      ],
    },
  ],
};

describe("CalibrationReadout", () => {
  it("renders diagnostics-only state, gates 1-5, M, T_eff, and weight table", async () => {
    const fetchCalibration = vi.fn().mockResolvedValue(DIAG_FIXTURE);
    render(<CalibrationReadout fetchCalibration={fetchCalibration} />);

    expect(await screen.findByTestId("calibration-readout")).toBeInTheDocument();
    expect(screen.getByTestId("calibration-summary")).toHaveTextContent("diagnostics only");
    expect(screen.getByTestId("calibration-summary")).toHaveTextContent("M=96");
    expect(screen.getByTestId("calibration-gates-7")).toHaveTextContent("G1 T_eff>=26: fail");
    expect(screen.getByTestId("calibration-weight-7-perp_oi")).toHaveTextContent("+0.50");
  });

  it("renders no-data state cleanly", async () => {
    const fetchCalibration = vi.fn().mockResolvedValue({
      status: "no-data",
      m_trials: 0,
      horizons: [],
    });
    render(<CalibrationReadout fetchCalibration={fetchCalibration} />);
    expect(await screen.findByTestId("calibration-readout-empty")).toBeInTheDocument();
  });

  it("renders error state on fetch failure", async () => {
    const fetchCalibration = vi.fn().mockRejectedValue(new Error("boom"));
    render(<CalibrationReadout fetchCalibration={fetchCalibration} />);
    expect(await screen.findByTestId("calibration-readout-error")).toBeInTheDocument();
  });
});
