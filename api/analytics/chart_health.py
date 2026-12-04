"""Quality is independent of provider identity and forming-candle status."""
from __future__ import annotations

from datetime import date, datetime
from typing import Iterable

from api.data import freshness, freshness_supervisor
from api.data.supervisor_store import SupervisorStore, default_store_path
from api.models.screener import ChartHealth


def _norm_time(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, datetime):
        return freshness.iso_z(value)
    if isinstance(value, date):
        return value.isoformat()
    try:
        return freshness.iso_z(value)
    except Exception:
        return str(value)


def _norm_as_of(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, datetime):
        return freshness.iso_z(value)
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def chart_health(
    usable: bool,
    *,
    stale: bool = False,
    fetched_at=None,
    errors: Iterable[str] = (),
    gaps: bool = False,
    known_clock: bool = True,
    source: str | None = None,
    as_of=None,
    reason: str | None = None,
    upstream_dataset: str | None = None,
    next_attempt_utc: str | None = None,
) -> ChartHealth:
    fetched_iso = _norm_time(fetched_at)
    as_of_str = _norm_as_of(as_of)
    err_list = [str(e) for e in errors if e]
    if not usable:
        reasons = list(dict.fromkeys(err_list or ["no-usable-prices"]))
        return ChartHealth(
            state="unavailable",
            reasons=reasons,
            source=source,
            as_of=as_of_str,
            fetched_at=fetched_iso,
            reason=reason or reasons[0],
            upstream_dataset=upstream_dataset,
            next_attempt_utc=next_attempt_utc,
        )
    reasons = list(err_list)
    if stale:
        reasons.append("stale-data")
    if fetched_at is None or not known_clock:
        reasons.append("quality-unknown")
    if gaps:
        reasons.append("incomplete-history")
    deduped = list(dict.fromkeys(reasons))
    state = "warning" if deduped else "current"
    eff_reason = reason if reason is not None else (deduped[0] if deduped else None)
    return ChartHealth(
        state=state,
        reasons=deduped,
        source=source,
        as_of=as_of_str,
        fetched_at=fetched_iso,
        reason=eff_reason,
        upstream_dataset=upstream_dataset,
        next_attempt_utc=next_attempt_utc,
    )


def with_supervisor_overlay(health: ChartHealth, dataset_id: str | None) -> ChartHealth:
    """Enrich `ChartHealth` with upstream DAG dataset / `next_attempt_utc` from SQLite if present."""
    if not dataset_id:
        return health
    sup = freshness_supervisor.current_supervisor()
    store: SupervisorStore | None = None
    if sup is not None:
        store = sup.store
    elif default_store_path().exists():
        store = SupervisorStore()
    if store is None:
        return health

    row = store.get_dataset_state(dataset_id)
    if row is None:
        return health

    upstream = row.get("upstream_dataset_id")
    next_att = row.get("next_attempt_utc") or health.next_attempt_utc
    ds_status = row.get("status")
    ds_reason = row.get("reason")

    state = health.state
    reasons = list(health.reasons)
    reason = health.reason

    if upstream and ds_status in ("warning", "unavailable"):
        if ds_reason and ds_reason not in reasons:
            reasons.append(str(ds_reason))
        if reason is None:
            reason = str(ds_reason or "upstream-degraded")
        if state == "current":
            state = "warning" if ds_status == "warning" else "unavailable"

    return health.model_copy(
        update={
            "state": state,
            "reasons": reasons,
            "reason": reason,
            "upstream_dataset": upstream or health.upstream_dataset,
            "next_attempt_utc": next_att,
        }
    )


def chart_health_for_status(
    status: str | None,
    *,
    source: str | None = None,
    as_of=None,
    fetched_at=None,
    reason: str | None = None,
    reasons: Iterable[str] = (),
    dataset_id: str | None = None,
) -> ChartHealth:
    """Uniform additive `ChartHealth` builder across non-Screener domains."""
    norm = str(status or "unavailable").strip().lower()
    reason_list = [str(r) for r in reasons if r]
    if reason and reason not in reason_list:
        reason_list.insert(0, str(reason))

    if norm in ("ok", "current", "fresh"):
        base = ChartHealth(
            state="current",
            reasons=[],
            source=source,
            as_of=_norm_as_of(as_of),
            fetched_at=_norm_time(fetched_at),
            reason=None,
        )
    elif norm in ("stale", "warning", "empty", "not_applicable", "insufficient-history", "not-probed", "off"):
        eff = reason_list or ([norm] if norm != "warning" else ["stale-data"])
        base = ChartHealth(
            state="warning",
            reasons=eff,
            source=source,
            as_of=_norm_as_of(as_of),
            fetched_at=_norm_time(fetched_at),
            reason=reason or eff[0],
        )
    else:
        eff = reason_list or [norm or "unavailable"]
        base = ChartHealth(
            state="unavailable",
            reasons=eff,
            source=source,
            as_of=_norm_as_of(as_of),
            fetched_at=_norm_time(fetched_at),
            reason=reason or eff[0],
        )
    return with_supervisor_overlay(base, dataset_id)
