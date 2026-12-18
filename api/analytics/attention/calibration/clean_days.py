"""Clean coin-day selection from frozen signal snapshots (D5-3, R9.2, R9.3, AC-13). Store only; no network."""
from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from api.analytics.attention import signal_snapshots
from api.analytics.attention.calibration.labels import HorizonLabel
from api.data.attention import registry, web_evidence


@dataclass(frozen=True)
class CleanCoinDay:
    day: date
    symbol: str
    profile: str
    window: int
    score: float
    source_changes: dict[str, float]
    label_by_horizon: dict[int, float]


@dataclass(frozen=True)
class CleanDataset:
    rows: list[CleanCoinDay]
    clean_days_by_horizon: dict[int, int]
    mixed_freeze_timing: bool
    dropped_backfilled: int
    dropped_no_evidence: int
    dropped_unmatured: int
    dropped_missing_label: int


def read_profile_snapshots(profile: str | None, start: date, end: date, window: int = 30) -> list[dict]:
    """Read frozen records for `profile` (`None` = live `signals/`, else `signals_shadow/<profile>/`)."""
    base = signal_snapshots.shadow_dir(profile) if profile is not None else signal_snapshots.snapshot_dir()
    if not base.exists():
        return []
    out: list[dict] = []
    for p in sorted(base.glob(f"*_w{window}.json")):
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
            d = date.fromisoformat(rec["date"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if start <= d <= end:
            out.append(rec)
    return out


def _input_is_clean(
    src_name: str,
    symbol: str,
    as_of_day: date,
    *,
    evidence_cache: dict[tuple[str, str], dict[date, web_evidence.EvidenceRow]],
) -> tuple[bool, str]:
    """R9.3 rule 2: every input has an evidence row and passes `known_at_time` (no backfilled input)."""
    key = (src_name, symbol)
    if key not in evidence_cache:
        evidence_cache[key] = web_evidence.read_rows(src_name, symbol)
    ev = evidence_cache[key].get(as_of_day)
    if ev is None:
        return False, "no_evidence"
    lag = registry.known_lag_days(src_name)
    if ev.backfilled or ev.collected_at.date() > as_of_day + timedelta(days=lag):
        return False, "backfilled"
    return True, "ok"


def build_clean_dataset(
    records: list[dict],
    labels: Mapping[tuple[str, date, int], HorizonLabel],
    *,
    as_of: date,
    horizons: tuple[int, ...] = (3, 7, 14, 30),
    profile: str = "v4_live",
    window: int = 30,
    evidence_override: Mapping[tuple[str, str], Mapping[date, web_evidence.EvidenceRow]] | None = None,
) -> CleanDataset:
    """Apply R9.3 rules 1–4 over frozen records and matured labels.

    1. Frozen record exists for that day.
    2. Every source input in the coin's row has an evidence row and passes `known_at_time` (no backfilled input).
    3. State is `ok` (excludes `low-breadth` sources).
    4. Horizon matured (`day + H <= as_of`) with a non-missing L-1 label.
    """
    ev_cache: dict[tuple[str, str], dict[date, web_evidence.EvidenceRow]] = (
        {k: dict(v) for k, v in evidence_override.items()} if evidence_override is not None else {}
    )
    rows: list[CleanCoinDay] = []
    days_by_h: dict[int, set[date]] = {h: set() for h in horizons}
    freeze_timings: set[str] = set()
    dropped_bf = 0
    dropped_no_ev = 0
    dropped_unmatured = 0
    dropped_missing_lbl = 0

    for rec in records:
        try:
            d = date.fromisoformat(rec["date"])
        except (KeyError, ValueError, TypeError):
            continue
        timing = str(rec.get("freeze_timing") or ("shadow" if rec.get("profile") else "live"))
        freeze_timings.add(timing)
        for crow in rec.get("rows") or ():
            sym = str(crow.get("symbol") or "")
            srcs = crow.get("sources") or ()
            if not sym or not srcs:
                continue
            ok_changes: dict[str, float] = {}
            all_clean = True
            for s in srcs:
                if s.get("state") == "low-breadth":
                    continue
                sname = str(s.get("source") or "")
                s_asof_raw = s.get("as_of")
                if not sname or not s_asof_raw:
                    all_clean = False
                    dropped_no_ev += 1
                    break
                s_asof = date.fromisoformat(str(s_asof_raw))
                ok, why = _input_is_clean(sname, sym, s_asof, evidence_cache=ev_cache)
                if not ok:
                    all_clean = False
                    if why == "backfilled":
                        dropped_bf += 1
                    else:
                        dropped_no_ev += 1
                    break
                ok_changes[sname] = float(s["change"])
            if not all_clean or not ok_changes:
                continue

            lbl_map: dict[int, float] = {}
            for h in horizons:
                if d + timedelta(days=h) > as_of:
                    dropped_unmatured += 1
                    continue
                hl = labels.get((sym, d, h))
                if hl is None or hl.excess_vs_btc is None:
                    dropped_missing_lbl += 1
                    continue
                lbl_map[h] = float(hl.excess_vs_btc)
                days_by_h[h].add(d)

            if lbl_map:
                rows.append(
                    CleanCoinDay(
                        day=d,
                        symbol=sym,
                        profile=profile,
                        window=window,
                        score=float(crow["score"]),
                        source_changes=ok_changes,
                        label_by_horizon=lbl_map,
                    )
                )

    return CleanDataset(
        rows=rows,
        clean_days_by_horizon={h: len(ds) for h, ds in days_by_h.items()},
        mixed_freeze_timing=len(freeze_timings) > 1,
        dropped_backfilled=dropped_bf,
        dropped_no_evidence=dropped_no_ev,
        dropped_unmatured=dropped_unmatured,
        dropped_missing_label=dropped_missing_lbl,
    )
