"""Data state, the second status field (spec e, plan P17).

`dataset_state.status` keeps its words; `data_state()` derives the Step R data state beside it. R1 maps the owner's
switches to `creator_disabled`, so they are never a fault; the UI keeps its labels until R3. `dual_verified` and
`fallback_active` need the second sources of R2 and are not produced yet.
"""
from __future__ import annotations

from typing import Literal

DataState = Literal[
    "creator_disabled",
    "dual_verified",
    "healthy_single",
    "fallback_active",
    "stale_last_good",
    "quarantined_broken",
]

TURNED_OFF_STATUSES: frozenset[str] = frozenset({"turned_off_manual", "turned_off_cascade"})


def data_state(status: str | None, reason: str | None = None) -> DataState:
    """Map one `dataset_state` or `dataset_subsources` row to its data state."""
    if status in TURNED_OFF_STATUSES:
        return "creator_disabled"
    if status in ("current", "ok"):
        return "healthy_single"
    if reason and reason.startswith("audit:"):
        return "quarantined_broken"
    return "stale_last_good"
