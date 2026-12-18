"""P5 Steps 4–8: calibration labels (T-19), golden stats (V-11..V-16), gates/synthetic worlds (T-22),
leakage canary (T-20), and append-only hash-chained trial register (T-21)."""
from __future__ import annotations

import json
import math
import random
from datetime import UTC, date, datetime, timedelta

import pytest

from api.analytics.attention import discovery
from api.analytics.attention.calibration import (
    clean_days,
    folds,
    gates,
    labels,
    objective,
    register,
    report,
    stats,
)
from api.data.attention.web_evidence import EvidenceRow
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


# --- Step 4: Labels & Clean days (T-19) ---

def test_t19_labels_missing_close_and_delisted_per_horizon():
    d0 = date(2026, 12, 1)
    as_of = date(2026, 12, 20)
    btc = {d0 + timedelta(days=i): 100.0 for i in range(20)}
    # DELIST has closes up to d0+5 only -> H=3 valid, H=7 missing (never 0)
    delist = {d0 + timedelta(days=i): 10.0 * (1.02 ** i) for i in range(6)}
    ok_coin = {d0 + timedelta(days=i): 50.0 * (1.01 ** i) for i in range(20)}

    out = labels.build_labels(
        ["DELIST", "OKCOIN"],
        [d0],
        as_of=as_of,
        horizons=(3, 7, 14),
        closes_by_symbol={"BTC": btc, "DELIST": delist, "OKCOIN": ok_coin},
    )
    assert out[("DELIST", d0, 3)].excess_vs_btc == pytest.approx(math.log(1.02 ** 3), abs=1e-9)
    assert out[("DELIST", d0, 7)].excess_vs_btc is None
    assert out[("DELIST", d0, 14)].excess_vs_btc is None
    assert out[("OKCOIN", d0, 7)].excess_vs_btc == pytest.approx(math.log(1.01 ** 7), abs=1e-9)


def test_t19_backfilled_input_is_not_clean():
    d0 = date(2026, 12, 1)
    as_of = date(2026, 12, 20)
    rec = {
        "date": d0.isoformat(),
        "profile": "v4_live",
        "rows": [
            {
                "symbol": "CLEAN",
                "score": 20.0,
                "sources": [{"source": "telegram_channels", "change": 20.0, "as_of": d0.isoformat()}],
            },
            {
                "symbol": "BACKFILLED",
                "score": 25.0,
                "sources": [{"source": "telegram_channels", "change": 25.0, "as_of": d0.isoformat()}],
            },
        ],
    }
    ts = datetime(2026, 12, 2, 10, 0, tzinfo=UTC)
    ev = {
        ("telegram_channels", "CLEAN"): {
            d0: EvidenceRow(d0, 20.0, 10, 24.0, False, False, False, "tg", ts, False),
        },
        ("telegram_channels", "BACKFILLED"): {
            d0: EvidenceRow(d0, 25.0, 10, 24.0, False, False, False, "tg", ts, True),
        },
    }
    lbls = {
        ("CLEAN", d0, 3): labels.HorizonLabel("CLEAN", d0, 3, 0.05, 0.05, 0.0),
        ("BACKFILLED", d0, 3): labels.HorizonLabel("BACKFILLED", d0, 3, 0.08, 0.08, 0.03),
    }
    ds = clean_days.build_clean_dataset([rec], lbls, as_of=as_of, horizons=(3,), evidence_override=ev)
    assert [r.symbol for r in ds.rows] == ["CLEAN"]
    assert ds.dropped_backfilled == 1


# --- Step 5: Golden vectors V-11, V-13, V-14, V-16 ---

@pytest.mark.parametrize(
    "m, expected",
    [(1, 0.0000), (5, 1.1926), (24, 1.9798), (100, 2.5306)],
    ids=["M1", "M5", "M24", "M100"],
)
def test_v11_expected_max_normal_golden(m, expected):
    assert stats.expected_max_normal(m) == pytest.approx(expected, abs=0.0001)


@pytest.mark.parametrize(
    "h, expected",
    [(3, 2 / 3), (7, 6 / 7), (14, 13 / 14), (20, 19 / 20), (30, 29 / 30)],
    ids=["H3", "H7", "H14", "H20", "H30"],
)
def test_v14_overlap_lag1_corr_golden(h, expected):
    assert stats.overlap_lag1_corr(h) == pytest.approx(expected, abs=0.0001)


@pytest.mark.parametrize(
    "t_days, expected",
    [(100, 7), (700, 7), (701, 8), (1000, 10)],
    ids=["T100", "T700", "T701", "T1000"],
)
def test_v16_embargo_days_golden(t_days, expected):
    assert folds.embargo_days(t_days) == expected


@pytest.mark.parametrize(
    "h, expected",
    [(3, 0.4472), (7, 0.6831), (14, 0.9661), (30, 1.4142)],
    ids=["H3-180d", "H7-180d", "H14-180d", "H30-180d"],
)
def test_v13_lambda_ratios_at_180_days_golden(h, expected):
    assert stats.lambda_ratio(180, h, lambda0=1.0) == pytest.approx(expected, abs=0.0005)


# --- Step 6: Objective caps & T-22 synthetic worlds ---

def test_objective_grid_is_24_cells_and_enforces_caps_and_quarterly_move():
    assert len(objective.GRID_CELLS) == 24
    v4 = discovery.load_config(discovery.V4_CONFIG_PATH)
    prior = objective.normalise_prior(v4["source_weights"])
    srcs = sorted(prior)
    # Extreme positive IC on one source must respect max_weight=0.35 and 5-pt quarterly move
    extreme_ics = {s: (10.0 if s == srcs[0] else -10.0) for s in srcs}
    w = objective.optimize_f12_weights(srcs, extreme_ics, prior, lam=0.5)
    assert sum(w.values()) == pytest.approx(1.0, abs=1e-4)
    for s in srcs:
        assert 0.0 <= w[s] <= 0.35 + 1e-6
        assert abs(w[s] - prior[s]) <= 0.05 + 1e-5


def test_t22_synthetic_noise_never_suggests_and_planted_lead_passes_and_short_is_diagnostics_only():
    rng = random.Random(42)
    # 1. Pure noise over 24 cells (240 days, H=3 -> T_eff=80 >= 26)
    noise_ics = [rng.gauss(0.0, 0.15) for _ in range(240)]
    noise_pvals = [stats.one_sided_p_value(stats.newey_west_tstat([rng.gauss(0.0, 0.15) for _ in range(240)], 2)[2]) for _ in range(24)]
    noise_matrix = [[rng.gauss(0.0, 0.15) for _ in range(24)] for _ in range(6)]
    ev_noise = gates.evaluate_horizon_gates(
        3,
        noise_ics,
        clean_days=240,
        m_trials=24,
        all_cell_p_values=noise_pvals,
        best_cell_idx=0,
        cscv_score_matrix=noise_matrix,
        canary=gates.CanaryResult("leak-refused", "ok"),
    )
    assert ev_noise.status != "suggestion"

    # 2. Planted strong lead (mean IC ~ +0.30, low noise, consistent winner in CSCV -> PBO = 0)
    planted_ics = [0.30 + rng.gauss(0.0, 0.05) for _ in range(240)]
    planted_pvals = [0.00001] + [0.5] * 23
    planted_matrix = [[0.30 if c == 0 else rng.gauss(0.0, 0.02) for c in range(24)] for _ in range(6)]
    ev_planted = gates.evaluate_horizon_gates(
        3,
        planted_ics,
        clean_days=240,
        m_trials=24,
        all_cell_p_values=planted_pvals,
        best_cell_idx=0,
        cscv_score_matrix=planted_matrix,
        canary=gates.CanaryResult("leak-refused", "ok"),
    )
    assert ev_planted.status == "suggestion"
    assert all(ev_planted.gates.values())

    # 3. Short data (30 clean days at H=7 -> T_eff=4.28 < 26) -> diagnostics-only
    ev_short = gates.evaluate_horizon_gates(
        7,
        planted_ics[:30],
        clean_days=30,
        m_trials=24,
        all_cell_p_values=planted_pvals,
        best_cell_idx=0,
        cscv_score_matrix=planted_matrix,
        canary=gates.CanaryResult("leak-refused", "ok"),
    )
    assert ev_short.status == "diagnostics-only"
    assert ev_short.gates["gate_1_teff"] is False


# --- Step 7: Leakage canary (T-20) ---

def test_t20_leakage_canary_refused_and_breach_forces_error():
    res = gates.run_leakage_canary([0.05, -0.02, 0.10, -0.04, 0.03])
    assert res.status == "leak-refused"

    # If a canary breach ever happened, evaluate_horizon_gates forces status="error"
    ev = gates.evaluate_horizon_gates(
        3,
        [0.3] * 100,
        clean_days=100,
        m_trials=24,
        all_cell_p_values=[0.0001] * 24,
        best_cell_idx=0,
        canary=gates.CanaryResult("canary-breach", "forced test"),
    )
    assert ev.status == "error"


# --- Step 8: Trial register (T-21) ---

def test_t21_register_hash_chain_detects_edit_deletion_and_torn_tail(tmp_path):
    p = tmp_path / "trials.jsonl"
    ts = datetime(2026, 12, 18, 8, 0, tzinfo=UTC)
    for i in range(3):
        register.append_trial(
            run_id="run1",
            horizon=7,
            cell_id=f"c{i}",
            params={"b_min": 5},
            mean_ic=0.05,
            t_stat=1.2,
            p_value=0.11,
            t_eff=10.0,
            status="recorded",
            now_utc=ts,
            path=p,
        )
    v_ok = register.verify_register(p)
    assert v_ok.ok is True and v_ok.records == 3 and v_ok.torn_tail is False

    # 1. Torn tail: append partial bytes without newline -> detected, and next append recovers cleanly
    with open(p, "ab") as f:
        f.write(b'{"seq":4,"truncated')
    v_torn = register.verify_register(p)
    assert v_torn.ok is False and v_torn.torn_tail is True and "torn-tail" in v_torn.issues

    # Clean file for edit & deletion checks
    lines = p.read_text(encoding="utf-8").splitlines()[:3]
    p_edit = tmp_path / "edited.jsonl"
    rec1 = json.loads(lines[1])
    rec1["mean_ic"] = 0.99  # tamper!
    p_edit.write_text("\n".join([lines[0], json.dumps(rec1), lines[2]]) + "\n", encoding="utf-8")
    v_edit = register.verify_register(p_edit)
    assert v_edit.ok is False and any("hash-mismatch" in x for x in v_edit.issues)

    # 2. Deletion of middle record -> detected via seq-mismatch and prev-hash-mismatch
    p_del = tmp_path / "deleted.jsonl"
    p_del.write_text("\n".join([lines[0], lines[2]]) + "\n", encoding="utf-8")
    v_del = register.verify_register(p_del)
    assert v_del.ok is False and any("prev-hash-mismatch" in x for x in v_del.issues)
