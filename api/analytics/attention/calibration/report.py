"""Weekly offline calibration orchestrator, report writer, and Telegram note formatter (D5-7, D5-8, AC-15).

Read-only with respect to all live weight configs; writes ONLY under `<DataRoot>/attention/calibration/`.
"""
from __future__ import annotations

import json
import math
from collections.abc import Callable, Mapping
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import mean

from api.analytics.attention import discovery
from api.analytics.attention.calibration import HORIZONS, LAMBDA_0, MIN_TEFF, clean_days, folds, gates, labels, objective, register, stats
from api.data import cache, telegram_notifier
from api.data.attention import registry, scoring_settings
from api.data.attention.types import SourceSeries

FeatureTable = dict[tuple[date, str], float]


def report_path(run_date: date, base_dir: Path | None = None) -> Path:
    return (base_dir or register.calibration_dir()) / f"report_{run_date.isoformat()}.json"


def _report_files(base_dir: Path | None = None) -> list[Path]:
    d = base_dir or register.calibration_dir()
    return sorted(d.glob("report_*.json")) if d.exists() else []


def latest_report(base_dir: Path | None = None) -> dict | None:
    """Read the newest stored `report_<YYYY-MM-DD>.json` under `<DataRoot>/attention/calibration/`."""
    for p in reversed(_report_files(base_dir)):
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(doc, dict) and "run_date" in doc:
                return doc
        except (OSError, ValueError):
            continue
    return None


def compute_cell_features(
    rows: list[clean_days.CleanCoinDay],
    cfg: dict,
    *,
    today: date,
    window: int = 30,
    cells: tuple[objective.GridCell, ...] = objective.GRID_CELLS,
    probe_path: Path | None = None,
    breadth: Callable[[str, str, date], int] | None = None,
) -> list[FeatureTable]:
    """Per grid cell, the engine-scored feature of every clean coin-day (P5 B-1). Store only; no network.

    Each cell re-scores the coin-day with the discovery engine (`discovery.cell_config` + `_coin_full`), over the
    stored series cut at that day. One table per cell, keyed `(day, symbol)`.
    """
    recent = int(cfg["recent_days"])
    max_lag = int(cfg["max_source_lag_days"])
    stores = sorted(discovery.series_names(cfg))
    owners = discovery.store_owner_map(cfg)
    cell_cfgs = [
        discovery.cell_config(cfg, k=c.k, rising_pct=c.rising_pct, trigger_pct=c.trigger_pct, b_min=c.b_min)
        for c in cells
    ]
    breadth_base = breadth if breadth is not None else discovery._breadth_for_day
    breadth_memo: dict[tuple[str, str, date], int] = {}

    def _breadth(store_name: str, sym: str, day: date) -> int:
        key = (store_name, sym, day)
        if key not in breadth_memo:
            breadth_memo[key] = breadth_base(store_name, sym, day)
        return breadth_memo[key]

    full: dict[tuple[str, str], SourceSeries] = {}

    def _full(store_name: str, sym: str) -> SourceSeries:
        key = (store_name, sym)
        if key not in full:
            full[key] = registry.read_series(store_name, sym, today, probe_path, known_at_time=True, min_days=1)
        return full[key]

    out: list[FeatureTable] = [dict() for _ in cells]
    day_data: dict[tuple[date, str], dict] = {}
    for r in rows:
        key = (r.day, r.symbol)
        if key in out[0]:
            continue
        if has_settings := discovery.has_source_settings_for_day(cfg, r.day):
            day_settings = discovery.settings_for_day(cfg, r.day)
        else:
            day_settings = {}
        if key not in day_data:
            data: dict[tuple[str, str], SourceSeries] = {}
            for st in stores:
                sr = _full(st, r.symbol)
                pts = [p for p in sr.points if p[0] <= r.day]
                state = sr.state
                if state in ("ok", "insufficient-history"):
                    owner = owners.get(st, st)
                    gate = (
                        scoring_settings.gate_points(day_settings[owner].history_gate, window)
                        if (has_settings and owner in day_settings)
                        else registry.MIN_HISTORY_DAYS
                    )
                    state = "ok" if len(pts) >= gate else "insufficient-history"
                data[(st, r.symbol)] = SourceSeries(st, r.symbol, pts, state)
            day_data[key] = data
        data = day_data[key]
        for i, cc in enumerate(cell_cfgs):
            out[i][key] = discovery.cell_feature(
                r.symbol, cc, data, r.day, recent, window, max_lag, breadth=_breadth
            )
    return out


def _cell_daily_ics(
    rows: list[clean_days.CleanCoinDay],
    horizon: int,
    features: Mapping[tuple[date, str], float],
    source_ids: list[str],
) -> tuple[list[float], dict[str, list[float]]]:
    """Per-day cross-sectional Spearman ICs of one cell's engine feature (fold-local winsorising)."""
    by_day: dict[date, list[clean_days.CleanCoinDay]] = {}
    for r in rows:
        if horizon in r.label_by_horizon and (r.day, r.symbol) in features:
            by_day.setdefault(r.day, []).append(r)

    ordered_days = sorted(by_day)
    wf_folds = folds.purged_walk_forward_folds(ordered_days, horizon)

    def _day_ics(day_rows: list[clean_days.CleanCoinDay], lo: float, hi: float, src_ics: dict[str, list[float]]):
        if len(day_rows) < 3:
            return None
        raw_s = [features[(r.day, r.symbol)] for r in day_rows]
        capped = folds.apply_winsor_bounds(raw_s, lo, hi)
        ys = [r.label_by_horizon[horizon] for r in day_rows]
        for s in source_ids:
            pairs = [(r.source_changes[s], r.label_by_horizon[horizon]) for r in day_rows if s in r.source_changes]
            if len(pairs) >= 3:
                sic = stats.spearman_ic([a for a, _ in pairs], [b for _, b in pairs])
                if sic is not None:
                    src_ics[s].append(sic)
        return stats.spearman_ic(capped, ys)

    src_ics: dict[str, list[float]] = {s: [] for s in source_ids}
    ics: list[float] = []
    if not wf_folds:
        for d in ordered_days:
            ic = _day_ics(by_day[d], -math.inf, math.inf, src_ics)
            if ic is not None:
                ics.append(ic)
        return ics, src_ics

    for fold in wf_folds:
        train_scores = [features[(r.day, r.symbol)] for d in fold.train_days for r in by_day.get(d, ())]
        lo, hi = folds.fit_winsor_bounds(train_scores, pct=95.0)
        for d in fold.test_days:
            ic = _day_ics(by_day.get(d, []), lo, hi, src_ics)
            if ic is not None:
                ics.append(ic)
    return ics, src_ics


def format_telegram_note(report_doc: Mapping[str, object]) -> str:
    """D5-8: numbers-only Telegram note (plain statistics and gate counts only)."""
    run_date = str(report_doc.get("run_date") or "")
    overall = str(report_doc.get("status") or "diagnostics-only")
    m_trials = int(report_doc.get("m_trials") or 0)
    lines = [f"Calibration {run_date} | status={overall} | M={m_trials}"]
    for h_row in (report_doc.get("horizons") or []):
        h = h_row.get("horizon")
        st = h_row.get("status")
        teff = h_row.get("t_eff")
        ic = h_row.get("mean_ic")
        ic_str = f"{ic:+.4f}" if isinstance(ic, (int, float)) else "n/a"
        lines.append(f"H={h}d: {st} | T_eff={teff} | IC={ic_str} | DSR={h_row.get('dsr')} | q={h_row.get('bh_q')}")
    return "\n".join(lines)


def send_calibration_note(
    report_doc: Mapping[str, object],
    *,
    now_utc: datetime | None = None,
    sender: Callable[[str], object] | None = None,
) -> dict:
    """Send exactly one Telegram note per report, held during Brussels quiet hours (23:00–07:00)."""
    now = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    text = format_telegram_note(report_doc)
    if telegram_notifier.is_quiet_hours_brussels(now):
        return {"sent": False, "action": "held_quiet_hours", "text": text}
    if sender is not None:
        sender(text)
        return {"sent": True, "action": "sent", "text": text}
    try:
        notifier = telegram_notifier.TelegramNotifier(store=None)  # type: ignore[arg-type]
        if not notifier.configured:
            return {"sent": False, "action": "unconfigured", "text": text}
        res = notifier.send_text(text)
    except Exception as exc:
        return {"sent": False, "action": "send_failed", "error": type(exc).__name__, "text": text}
    return {"sent": bool(res.get("sent")), "action": "sent" if res.get("sent") else "send_failed", "text": text}


def resend_held_note(
    *,
    now_utc: datetime | None = None,
    base_dir: Path | None = None,
    sender: Callable[[str], object] | None = None,
) -> dict:
    """S-2: if the newest report's note was held for quiet hours and it is no longer quiet, send it once.

    Updates `note_status` in that report file (the only field ever rewritten after the first write).
    """
    files = _report_files(base_dir)
    if not files:
        return {"action": "no-report"}
    path = files[-1]
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"action": "unreadable"}
    if doc.get("note_status") != "held_quiet_hours":
        return {"action": "nothing-held"}
    res = send_calibration_note(doc, now_utc=now_utc, sender=sender)
    if res["action"] == "held_quiet_hours":
        return {"action": "still-held"}
    doc["note_status"] = res["action"]
    cache._atomic_write_json(doc, path)
    return {"action": res["action"]}


def run_calibration(
    today: date,
    *,
    force: bool = False,
    horizons: tuple[int, ...] = HORIZONS,
    dataset: clean_days.CleanDataset | None = None,
    v4_cfg: dict | None = None,
    base_dir: Path | None = None,
    now_utc: datetime | None = None,
    send_note: bool = False,
    telegram_sender: Callable[[str], object] | None = None,
    probe_path: Path | None = None,
    breadth: Callable[[str, str, date], int] | None = None,
) -> dict:
    """Run weekly offline calibration (Sundays UTC or `--force`). First write wins per date.

    NEVER modifies any live config or weights file.
    """
    if not force and today.weekday() != 6:  # 6 == Sunday
        return {"status": "skipped", "reason": "not-sunday", "run_date": today.isoformat()}

    out_path = report_path(today, base_dir=base_dir)
    if out_path.exists():
        return {"status": "exists", "run_date": today.isoformat(), "report_path": str(out_path)}

    cfg = v4_cfg or discovery.load_config(discovery.V4_CONFIG_PATH)
    prior_w0 = objective.normalise_prior(cfg["source_weights"])
    source_ids = sorted(prior_w0)
    v4_total = sum(float(cfg["source_weights"][s]) for s in source_ids)

    if dataset is None:
        end = today - timedelta(days=1)
        start = end - timedelta(days=400)
        recs = clean_days.read_profile_snapshots("v4_live", start, end, window=30)
        if not recs:
            recs = clean_days.read_profile_snapshots(None, start, end, window=30)
        syms = sorted({str(r.get("symbol")) for rec in recs for r in (rec.get("rows") or ()) if r.get("symbol")})
        rec_days = sorted({date.fromisoformat(rec["date"]) for rec in recs if rec.get("date")})
        lbls = labels.build_labels(syms, rec_days, as_of=end, horizons=horizons) if syms and rec_days else {}
        dataset = clean_days.build_clean_dataset(recs, lbls, as_of=end, horizons=horizons)

    # Mandatory leakage canary (D5-5)
    sample_labels = [val for r in dataset.rows for val in r.label_by_horizon.values()][:50]
    canary = gates.run_leakage_canary(sample_labels)

    cell_feats = compute_cell_features(dataset.rows, cfg, today=today, probe_path=probe_path, breadth=breadth)

    reg_path = register.register_path(base_dir=base_dir)
    run_id = f"cal_{today.isoformat()}"
    horizon_results: list[dict] = []

    for h in horizons:
        clean_n = dataset.clean_days_by_horizon.get(h, 0)
        t_eff = stats.effective_sample_size(clean_n, h)
        gate1 = t_eff >= MIN_TEFF
        cell_ics_list: list[list[float]] = []
        cell_p_vals: list[float] = []
        cell_t_stats: list[float | None] = []
        cell_mean_ics: list[float | None] = []
        cell_src_ics: list[dict[str, list[float]]] = []

        for ci, cell in enumerate(objective.GRID_CELLS):
            ics, src_ics = _cell_daily_ics(dataset.rows, h, cell_feats[ci], source_ids)
            mean_ic, _, t_stat = stats.newey_west_tstat(ics, lag=max(h - 1, 0))
            p_val = stats.one_sided_p_value(t_stat)
            if gate1:  # M rule: a horizon that fails Gate 1 runs no test, so it adds nothing to the register
                register.append_trial(
                    run_id=run_id,
                    horizon=h,
                    cell_id=cell.cell_id,
                    params={
                        "b_min": cell.b_min,
                        "k": cell.k,
                        "rising_pct": cell.rising_pct,
                        "trigger_pct": cell.trigger_pct,
                    },
                    mean_ic=round(mean_ic, 6) if mean_ic is not None else None,
                    t_stat=round(t_stat, 4) if t_stat is not None else None,
                    p_value=round(p_val, 6),
                    t_eff=t_eff,
                    status="recorded",
                    now_utc=now_utc,
                    path=reg_path,
                )
            cell_ics_list.append(ics)
            cell_p_vals.append(p_val)
            cell_t_stats.append(t_stat)
            cell_mean_ics.append(mean_ic)
            cell_src_ics.append(src_ics)

        m_total = register.count_records(reg_path)
        best_idx = max(
            range(len(objective.GRID_CELLS)),
            key=lambda i: (cell_t_stats[i] if cell_t_stats[i] is not None else -math.inf),
        )
        best_ics = cell_ics_list[best_idx]

        # CSCV block score matrix (6 blocks) across all 24 cells
        min_len = min((len(x) for x in cell_ics_list), default=0)
        cscv_matrix: list[list[float]] | None = None
        if min_len >= 6:
            n_blocks = 6
            blk = min_len // n_blocks
            cscv_matrix = [
                [mean(cell_ics_list[c][b * blk : (b + 1) * blk]) for c in range(len(objective.GRID_CELLS))]
                for b in range(n_blocks)
            ]

        ev = gates.evaluate_horizon_gates(
            h,
            best_ics,
            clean_days=clean_n,
            m_trials=m_total,
            all_cell_p_values=cell_p_vals,
            best_cell_idx=best_idx,
            cscv_score_matrix=cscv_matrix,
            canary=canary,
        )

        lam = stats.lambda_ratio(clean_n, h, LAMBDA_0) if clean_n > 0 else math.inf
        mean_src = {s: (mean(vals) if vals else 0.0) for s, vals in cell_src_ics[best_idx].items()}
        suggested_norm = objective.optimize_f12_weights(source_ids, mean_src, prior_w0, lam)
        weight_rows = [
            {
                "source": s,
                "current_weight": round(prior_w0[s] * v4_total, 2),
                "suggested_weight": round(suggested_norm[s] * v4_total, 2),
                "change_points": round((suggested_norm[s] - prior_w0[s]) * v4_total, 2),
            }
            for s in source_ids
        ]

        horizon_results.append(
            {
                "horizon": h,
                "status": ev.status,
                "clean_days": clean_n,
                "t_eff": ev.t_eff,
                "m_trials": ev.m_trials,
                "best_cell": objective.GRID_CELLS[best_idx].cell_id,
                "mean_ic": ev.mean_ic,
                "nw_se": ev.nw_se,
                "t_stat": ev.t_stat,
                "p_value": ev.p_value,
                "bootstrap_lo": ev.bootstrap_lo,
                "bootstrap_hi": ev.bootstrap_hi,
                "dsr": ev.dsr,
                "bh_q": ev.bh_q,
                "pbo": ev.pbo,
                "gates": ev.gates,
                "weights": weight_rows,
                # Per-cell diagnostics stay in the report even when no trial was registered (M rule)
                "cells": [
                    {
                        "cell_id": cell.cell_id,
                        "mean_ic": round(cell_mean_ics[i], 6) if cell_mean_ics[i] is not None else None,
                        "n_days": len(cell_ics_list[i]),
                    }
                    for i, cell in enumerate(objective.GRID_CELLS)
                ],
            }
        )

    dates_all = sorted({r.day for r in dataset.rows})
    statuses = [hr["status"] for hr in horizon_results]
    if canary.status != "leak-refused" or "error" in statuses:
        overall_status = "error"
    elif "suggestion" in statuses:
        overall_status = "suggestion"
    elif all(s == "diagnostics-only" for s in statuses):
        overall_status = "diagnostics-only"
    else:
        overall_status = "rejected"

    doc = {
        "run_id": run_id,
        "run_date": today.isoformat(),
        "status": overall_status,
        "canary_status": canary.status,
        "canary_reason": canary.reason,
        "mixed_freeze_timing": dataset.mixed_freeze_timing,
        "m_trials": register.count_records(reg_path),
        "date_start": dates_all[0].isoformat() if dates_all else None,
        "date_end": dates_all[-1].isoformat() if dates_all else None,
        "horizons": horizon_results,
    }
    note: dict | None = None
    if send_note:
        note = send_calibration_note(doc, now_utc=now_utc, sender=telegram_sender)
        doc["note_status"] = note["action"]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_write_json(doc, out_path)

    if note is not None:
        return {**doc, "telegram_note": note}
    return doc
