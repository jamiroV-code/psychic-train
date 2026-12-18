"""Weekly offline calibration orchestrator, report writer, and Telegram note formatter (D5-7, D5-8, AC-15).

Never writes `discovery.json`, `discovery_v4.json`, `discovery_shadow/*`, or any weights file.
Writes ONLY under `<DataRoot>/attention/calibration/`.
"""
from __future__ import annotations

import json
import math
from collections.abc import Callable, Mapping
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import mean

from api.analytics.attention import discovery
from api.analytics.attention.calibration import HORIZONS, LAMBDA_0, clean_days, folds, gates, labels, objective, register, stats
from api.data import cache, telegram_notifier


def report_path(run_date: date, base_dir: Path | None = None) -> Path:
    return (base_dir or register.calibration_dir()) / f"report_{run_date.isoformat()}.json"


def latest_report(base_dir: Path | None = None) -> dict | None:
    """Read the newest stored `report_<YYYY-MM-DD>.json` under `<DataRoot>/attention/calibration/`."""
    d = base_dir or register.calibration_dir()
    if not d.exists():
        return None
    files = sorted(d.glob("report_*.json"))
    for p in reversed(files):
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(doc, dict) and "run_date" in doc:
                return doc
        except (OSError, ValueError):
            continue
    return None


def _cell_daily_ics(
    rows: list[clean_days.CleanCoinDay],
    horizon: int,
    cell: objective.GridCell,
    source_ids: list[str],
    weights_norm: Mapping[str, float],
) -> tuple[list[float], dict[str, list[float]]]:
    """Compute per-day cross-sectional Spearman ICs for a grid cell using fold-local winsorising."""
    by_day: dict[date, list[clean_days.CleanCoinDay]] = {}
    for r in rows:
        if horizon in r.label_by_horizon:
            by_day.setdefault(r.day, []).append(r)

    ordered_days = sorted(by_day)
    wf_folds = folds.purged_walk_forward_folds(ordered_days, horizon)
    if not wf_folds:
        # Fallback to plain per-day ICs when too few days for multi-fold walk-forward (will stay diagnostics-only)
        day_ics: list[float] = []
        src_ics: dict[str, list[float]] = {s: [] for s in source_ids}
        for d in ordered_days:
            day_rows = by_day[d]
            scores = [_cell_score(r, cell, weights_norm) for r in day_rows]
            ys = [r.label_by_horizon[horizon] for r in day_rows]
            ic = stats.spearman_ic(scores, ys)
            if ic is not None:
                day_ics.append(ic)
            for s in source_ids:
                pairs = [(r.source_changes[s], r.label_by_horizon[horizon]) for r in day_rows if s in r.source_changes]
                if len(pairs) >= 3:
                    sic = stats.spearman_ic([a for a, _ in pairs], [b for _, b in pairs])
                    if sic is not None:
                        src_ics[s].append(sic)
        return day_ics, src_ics

    oos_ics: list[float] = []
    src_ics = {s: [] for s in source_ids}
    for fold in wf_folds:
        train_scores = [
            _cell_score(r, cell, weights_norm)
            for d in fold.train_days
            for r in by_day.get(d, ())
        ]
        lo, hi = folds.fit_winsor_bounds(train_scores, pct=95.0)
        for d in fold.test_days:
            day_rows = by_day.get(d, ())
            if len(day_rows) < 3:
                continue
            raw_s = [_cell_score(r, cell, weights_norm) for r in day_rows]
            capped_s = folds.apply_winsor_bounds(raw_s, lo, hi)
            ys = [r.label_by_horizon[horizon] for r in day_rows]
            ic = stats.spearman_ic(capped_s, ys)
            if ic is not None:
                oos_ics.append(ic)
            for s in source_ids:
                pairs = [(r.source_changes[s], r.label_by_horizon[horizon]) for r in day_rows if s in r.source_changes]
                if len(pairs) >= 3:
                    sic = stats.spearman_ic([a for a, _ in pairs], [b for _, b in pairs])
                    if sic is not None:
                        src_ics[s].append(sic)
    return oos_ics, src_ics


def _cell_score(row: clean_days.CleanCoinDay, cell: objective.GridCell, weights_norm: Mapping[str, float]) -> float:
    """Weighted composite score for a coin-day under grid cell smoothing shift."""
    num = 0.0
    den = 0.0
    damp = 1.0 / (1.0 + cell.k * 0.02)
    for src, chg in row.source_changes.items():
        w = float(weights_norm.get(src, 0.0))
        if w <= 0:
            continue
        num += w * (chg * damp)
        den += w
    return (num / den) if den > 0 else row.score


def format_telegram_note(report_doc: Mapping[str, object]) -> str:
    """D5-8: numbers-only Telegram note (no verdict words: no alpha/buy/signal/triggered/confirmed)."""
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
    sample_labels = [
        val
        for r in dataset.rows
        for val in r.label_by_horizon.values()
    ][:50]
    canary = gates.run_leakage_canary(sample_labels)

    reg_path = register.register_path(base_dir=base_dir)
    run_id = f"cal_{today.isoformat()}"
    horizon_results: list[dict] = []

    for h in horizons:
        clean_n = dataset.clean_days_by_horizon.get(h, 0)
        t_eff = stats.effective_sample_size(clean_n, h)
        cell_ics_list: list[list[float]] = []
        cell_p_vals: list[float] = []
        cell_t_stats: list[float | None] = []
        cell_src_ics: list[dict[str, list[float]]] = []

        for cell in objective.GRID_CELLS:
            ics, src_ics = _cell_daily_ics(dataset.rows, h, cell, source_ids, prior_w0)
            mean_ic, _, t_stat = stats.newey_west_tstat(ics, lag=max(h - 1, 0))
            p_val = stats.one_sided_p_value(t_stat)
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
            cell_src_ics.append(src_ics)

        m_total = register.count_records(reg_path)
        best_idx = max(
            range(len(objective.GRID_CELLS)),
            key=lambda i: (cell_t_stats[i] if cell_t_stats[i] is not None else -math.inf),
        )
        best_ics = cell_ics_list[best_idx]

        # Build CSCV block score matrix (6 blocks) across all 24 cells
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

        # F-12 suggested weights (shrunk toward v4 prior, capped at 0.35 and 5 pts/quarter)
        lam = stats.lambda_ratio(clean_n, h, LAMBDA_0) if clean_n > 0 else math.inf
        mean_src = {
            s: (mean(vals) if vals else 0.0)
            for s, vals in cell_src_ics[best_idx].items()
        }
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

    out_path.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_write_json(doc, out_path)

    if send_note:
        doc["telegram_note"] = send_calibration_note(doc, now_utc=now_utc, sender=telegram_sender)
    return doc
