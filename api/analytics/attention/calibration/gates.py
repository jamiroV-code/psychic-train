"""Calibration gates 1–5 and mandatory leakage canary (D5-4, D5-5, AC-13, AC-14, T-20, T-22)."""
from __future__ import annotations

import math
from dataclasses import dataclass

from api.analytics.attention.calibration import MIN_TEFF
from api.analytics.attention.calibration import stats

LEAKAGE_CANARY_FEATURE = "__future_label_canary__"
LEAKAGE_CORR_LIMIT = 0.995


@dataclass(frozen=True)
class CanaryResult:
    status: str  # "leak-refused" | "canary-breach"
    reason: str


@dataclass(frozen=True)
class GateEvaluation:
    horizon: int
    status: str  # "suggestion" | "diagnostics-only" | "rejected" | "error"
    t_eff: float
    m_trials: int
    mean_ic: float | None
    nw_se: float | None
    t_stat: float | None
    p_value: float
    bootstrap_lo: float | None
    bootstrap_hi: float | None
    dsr: float
    bh_q: float
    pbo: float | None
    gates: dict[str, bool]


def check_feature_for_leakage(
    feature_name: str,
    feature_values: list[float],
    future_labels: list[float],
) -> tuple[bool, str]:
    """Fold-local leakage guard: refuses reserved future-label features or near-exact future label copies."""
    if feature_name == LEAKAGE_CANARY_FEATURE or "future_label" in feature_name.lower():
        return True, "reserved future-label canary feature refused"
    ic = stats.spearman_ic(feature_values, future_labels)
    if ic is not None and abs(ic) >= LEAKAGE_CORR_LIMIT:
        return True, f"feature {feature_name!r} has |IC|={abs(ic):.4f} >= {LEAKAGE_CORR_LIMIT} (leakage)"
    return False, "ok"


def run_leakage_canary(future_labels: list[float]) -> CanaryResult:
    """D5-5 / T-20: inject a feature equal to `future_labels`; must be refused every run."""
    if len(future_labels) < 3:
        sample = [0.01, -0.02, 0.03, 0.04, -0.01]
    else:
        sample = list(future_labels)
    canary_feat = list(sample)
    refused, reason = check_feature_for_leakage(LEAKAGE_CANARY_FEATURE, canary_feat, sample)
    # Also test an unnamed copy of the future label so the correlation check itself is exercised
    refused_corr, reason_corr = check_feature_for_leakage("canary_unnamed_probe", canary_feat, sample)
    if refused and refused_corr:
        return CanaryResult(status="leak-refused", reason=f"{reason}; {reason_corr}")
    return CanaryResult(status="canary-breach", reason="leakage canary was not refused")


def evaluate_horizon_gates(
    horizon: int,
    daily_ics: list[float],
    *,
    clean_days: int,
    m_trials: int,
    all_cell_p_values: list[float],
    best_cell_idx: int,
    cscv_score_matrix: list[list[float]] | None = None,
    canary: CanaryResult | None = None,
    bootstrap_seed: int = 20261218,
) -> GateEvaluation:
    """Evaluate Gates 1–5 for one horizon (D5-4, T-22).

    - Gate 1 (`teff`): `T_eff = clean_days / horizon >= 26.0` (if false -> `diagnostics-only`)
    - Gate 2 (`bootstrap`): circular block bootstrap 95% CI lower bound > 0
    - Gate 3 (`dsr`): Deflated Sharpe Ratio (using M = register record count) > 0.95
    - Gate 4 (`bh`): Benjamini-Hochberg q-value (using M = register record count) < 0.05
    - Gate 5 (`pbo`): CSCV PBO < 0.25
    """
    t_eff = stats.effective_sample_size(clean_days, horizon)
    mean_ic, nw_se, t_stat = stats.newey_west_tstat(daily_ics, lag=max(horizon - 1, 0))
    p_val = stats.one_sided_p_value(t_stat)
    boot_lo, boot_hi = stats.circular_block_bootstrap_ci(
        daily_ics, block_length=horizon, n_resamples=300, sig_level=0.05, seed=bootstrap_seed + horizon
    )
    dsr_val = stats.deflated_sharpe_ratio(t_stat, m_trials)
    q_vals = stats.benjamini_hochberg_qvalues(all_cell_p_values or [p_val], m_trials=m_trials)
    bh_q = q_vals[best_cell_idx] if 0 <= best_cell_idx < len(q_vals) else 1.0
    pbo_val = stats.pbo_cscv(cscv_score_matrix) if cscv_score_matrix else None

    g1 = t_eff >= MIN_TEFF
    g2 = boot_lo is not None and boot_lo > 0.0
    g3 = dsr_val > 0.95
    g4 = bh_q < 0.05
    g5 = pbo_val is not None and pbo_val < 0.25

    gates = {
        "gate_1_teff": g1,
        "gate_2_bootstrap": g2,
        "gate_3_dsr": g3,
        "gate_4_bh": g4,
        "gate_5_pbo": g5,
    }

    if canary is not None and canary.status != "leak-refused":
        status = "error"
    elif not g1:
        status = "diagnostics-only"
    elif all(gates.values()):
        status = "suggestion"
    else:
        status = "rejected"

    return GateEvaluation(
        horizon=horizon,
        status=status,
        t_eff=round(t_eff, 4),
        m_trials=m_trials,
        mean_ic=round(mean_ic, 6) if mean_ic is not None and math.isfinite(mean_ic) else None,
        nw_se=round(nw_se, 6) if nw_se is not None and math.isfinite(nw_se) else None,
        t_stat=round(t_stat, 4) if t_stat is not None and math.isfinite(t_stat) else None,
        p_value=round(p_val, 6),
        bootstrap_lo=round(boot_lo, 6) if boot_lo is not None else None,
        bootstrap_hi=round(boot_hi, 6) if boot_hi is not None else None,
        dsr=round(dsr_val, 6),
        bh_q=round(bh_q, 6),
        pbo=round(pbo_val, 6) if pbo_val is not None else None,
        gates=gates,
    )
