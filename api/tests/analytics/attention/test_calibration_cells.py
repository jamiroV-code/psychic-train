"""PR #316 review fixes: B-1 (engine-scored grid cells, M rule), S-1 (torn tail), S-2 (held note resend)."""
from __future__ import annotations

import json
import random
from datetime import UTC, date, datetime, timedelta

import pytest

from api.analytics.attention import discovery
from api.analytics.attention.calibration import clean_days, objective, register, report
from api.data import cache
from api.data.attention import registry, store, web_evidence
from api.data.attention.types import SourceSeries
from api.tests.network_guard import deny_network

TODAY = date(2026, 12, 18)
END = TODAY - timedelta(days=1)
N_SCORE_DAYS = 26
N_TG_DAYS = 66
N_HIST_DAYS = 130
N_COINS = 10


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _world(isolated_cache, tmp_path, monkeypatch):
    """Ten coins: Telegram (with 6/10/14 voices), DefiLlama, Wikipedia and Trends series; returns clean rows."""
    probe = tmp_path / "probe.json"
    probe.write_text(json.dumps({"wikipedia": {}, "trends": {}}), encoding="utf-8")
    monkeypatch.setattr(registry, "PROBE_RECORDS_PATH", probe)
    rng = random.Random(20261218)
    hist = [END - timedelta(days=N_HIST_DAYS - 1 - i) for i in range(N_HIST_DAYS)]
    tg_days = hist[-N_TG_DAYS:]
    syms = [f"C{i:02d}" for i in range(N_COINS)]
    rows: list[clean_days.CleanCoinDay] = []
    for ci, sym in enumerate(syms):
        base = rng.choice([0.5, 1.0, 2.0, 5.0])
        voices = [f"{ci * 100 + j:016x}" for j in range(6 + 4 * (ci % 3))]
        for src in ("defillama", "wikipedia", "trends"):
            b = rng.choice([5.0, 20.0, 80.0])
            pts = [
                (d, b * (1.0 + max(0.0, rng.gauss(0.5, 0.8)) if i >= N_HIST_DAYS - 14 else max(0.05, 1.0 + rng.gauss(0.0, 0.1))))
                for i, d in enumerate(hist)
            ]
            store.write_series(SourceSeries(src, sym, pts, "ok"), today=TODAY)
        for i, d in enumerate(tg_days):
            surge = 1.0 + max(0.0, rng.gauss(0.4, 0.7)) if i >= N_TG_DAYS - 14 else 1.0 + rng.gauss(0.0, 0.1)
            ts = datetime(d.year, d.month, d.day, 12, 0, tzinfo=UTC) + timedelta(days=1)
            web_evidence.commit_points(
                "telegram_channels", sym, [(d, base * max(0.05, surge), False, "tg", {"voice_sketch": voices})],
                now=ts, method="tg-preview",
            )
        for d in hist[-N_SCORE_DAYS:]:
            rows.append(
                clean_days.CleanCoinDay(
                    day=d, symbol=sym, profile="v4_live", window=30, score=0.0,
                    source_changes={"telegram_channels": 1.0},
                    label_by_horizon={h: rng.gauss(0.0, 0.05) for h in (3, 7, 14, 30)},
                )
            )
    return rows


def _ic_seq(rows, feats):
    ics, _ = report._cell_daily_ics(rows, 3, feats, [])
    return tuple(round(x, 9) for x in ics)


@pytest.fixture(scope="module")
def _unused():
    return None


def test_b1_each_parameter_changes_the_cell_ic_sequence_and_cells_are_not_identical(isolated_cache, tmp_path, monkeypatch):
    rows = _world(isolated_cache, tmp_path, monkeypatch)
    cfg = discovery.load_config(discovery.V4_CONFIG_PATH)
    feats = report.compute_cell_features(rows, cfg, today=TODAY)
    cells = objective.GRID_CELLS
    idx = {(c.b_min, c.k, c.rising_pct, c.trigger_pct): i for i, c in enumerate(cells)}
    seqs = [_ic_seq(rows, f) for f in feats]

    # (b) several distinct sequences over the 24 cells (was 1 before the fix)
    assert len(set(seqs)) >= 2

    # (a) changing any one parameter changes the IC sequence (checked over every pair differing in that parameter only)
    def _pairs(pos: int):
        for key, i in idx.items():
            for other, j in idx.items():
                if other[pos] != key[pos] and all(other[q] == key[q] for q in range(4) if q != pos):
                    yield i, j

    differing = {
        name: any(seqs[i] != seqs[j] for i, j in _pairs(pos))
        for pos, name in enumerate(("b_min", "k", "rising_pct", "trigger_pct"))
    }
    assert differing == {"b_min": True, "k": True, "rising_pct": True, "trigger_pct": True}


def test_m_rule_short_data_leaves_register_unchanged_and_gate1_pass_appends_24_per_horizon(
    isolated_cache, tmp_path, monkeypatch
):
    rows = _world(isolated_cache, tmp_path, monkeypatch)
    base = tmp_path / "cal"

    def _ds(days_by_h):
        return clean_days.CleanDataset(
            rows=rows, clean_days_by_horizon=days_by_h, mixed_freeze_timing=False,
            dropped_backfilled=0, dropped_no_evidence=0, dropped_unmatured=0, dropped_missing_label=0,
        )

    short = report.run_calibration(
        date(2026, 12, 20), force=True, dataset=_ds({3: 20, 7: 20, 14: 20, 30: 20}), base_dir=base
    )
    assert register.count_records(register.register_path(base)) == 0
    assert short["status"] == "diagnostics-only"
    assert all(len(h["cells"]) == 24 for h in short["horizons"])  # per-cell diagnostics stay in the report

    # H=3 needs 78 clean days for T_eff >= 26; the other horizons stay short
    passing = report.run_calibration(
        date(2026, 12, 27), force=True, dataset=_ds({3: 80, 7: 20, 14: 20, 30: 20}), base_dir=base
    )
    recs, _ = register.read_records(register.register_path(base))
    assert len(recs) == 24 and {r["horizon"] for r in recs} == {3}
    assert len({r["cell_id"] for r in recs}) == 24
    assert passing["m_trials"] == 24
    h3 = next(h for h in passing["horizons"] if h["horizon"] == 3)
    assert h3["gates"]["gate_1_teff"] is True
    # pure noise labels never give a suggestion
    assert h3["status"] != "suggestion"
    assert register.verify_register(register.register_path(base)).ok is True


def test_s1_torn_tail_is_cut_back_before_the_next_append(tmp_path):
    p = tmp_path / "trials.jsonl"
    ts = datetime(2026, 12, 18, 8, 0, tzinfo=UTC)

    def _add(i):
        return register.append_trial(
            run_id="r", horizon=7, cell_id=f"c{i}", params={}, mean_ic=0.0, t_stat=0.0, p_value=0.5,
            t_eff=1.0, status="recorded", now_utc=ts, path=p,
        )

    for i in range(3):
        _add(i)
    with open(p, "ab") as f:
        f.write(b'{"seq":4,"cell_id":"torn')
    assert register.verify_register(p).torn_tail is True
    _add(3)
    res = register.verify_register(p)
    assert res.ok is True and res.records == 4 and res.torn_tail is False
    recs, _ = register.read_records(p)
    assert [r["cell_id"] for r in recs] == ["c0", "c1", "c2", "c3"]
    assert b"torn" not in p.read_bytes()


def test_s2_held_note_is_sent_once_at_the_next_run_outside_quiet_hours(isolated_cache, tmp_path):
    base = tmp_path / "cal"
    empty = clean_days.CleanDataset(
        rows=[], clean_days_by_horizon={}, mixed_freeze_timing=False,
        dropped_backfilled=0, dropped_no_evidence=0, dropped_unmatured=0, dropped_missing_label=0,
    )
    sent: list[str] = []
    quiet = datetime(2026, 12, 20, 23, 30, tzinfo=UTC)
    doc = report.run_calibration(
        date(2026, 12, 20), force=True, dataset=empty, base_dir=base, now_utc=quiet,
        send_note=True, telegram_sender=sent.append,
    )
    assert doc["note_status"] == "held_quiet_hours" and sent == []
    stored = json.loads(report.report_path(date(2026, 12, 20), base).read_text(encoding="utf-8"))
    assert stored["note_status"] == "held_quiet_hours"

    # still quiet: nothing goes out
    assert report.resend_held_note(now_utc=quiet, base_dir=base, sender=sent.append)["action"] == "still-held"
    assert sent == []

    # next run outside quiet hours: exactly one note, status updated
    day = datetime(2026, 12, 21, 7, 40, tzinfo=UTC)
    assert report.resend_held_note(now_utc=day, base_dir=base, sender=sent.append)["action"] == "sent"
    assert len(sent) == 1
    stored = json.loads(report.report_path(date(2026, 12, 20), base).read_text(encoding="utf-8"))
    assert stored["note_status"] == "sent"
    assert report.resend_held_note(now_utc=day, base_dir=base, sender=sent.append)["action"] == "nothing-held"
    assert len(sent) == 1


def test_b1_cell_settings_apply_on_days_of_older_weights_versions():
    """Review recheck: a day scored under an older `weights_history` version (no source_settings) must still use the
    cell's k and b_min, or cells differing only in those are the same trial on those days."""
    cfg = discovery.load_config(discovery.V4_CONFIG_PATH)
    assert cfg.get("weights_history"), "fixture assumes v4 keeps older versions"
    old_day = date.fromisoformat(cfg["weights_history"][-1]["until"]) - timedelta(days=5)
    cc = discovery.cell_config(cfg, k=3, rising_pct=25, trigger_pct=50, b_min=12)
    assert "weights_history" not in cc and "weights_history" in cfg
    assert discovery.weights_for_day(cc, old_day)["weights_version"] == cfg["weights_version"]
    st = discovery.settings_for_day(cc, old_day)
    assert st["telegram_channels"].smoothing_k == 3 and st["telegram_channels"].breadth_floor == 12
    assert st["farcaster"].breadth_floor == 12
    assert discovery.aggregate_view(cc, old_day).source_thresholds["dex_activity"] == 25
