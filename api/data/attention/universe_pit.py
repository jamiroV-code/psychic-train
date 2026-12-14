"""Point-in-time universe record and dropped-coin staging (Slice B, FR-B13).

Step 20 introduces `stage_dropped` (first-write-wins staging of watching coins dropped on a given day).
Step 54 adds `build`, `write`, and `PIT_SCHEMA` to this module.
"""
from __future__ import annotations

from api.data.attention import onboarding_store


def stage_dropped(day: str, rows: list[dict]) -> bool:
    """Persist dropped watching-coin rows for `day`, first-write-wins. Returns True when written."""
    rel = f"pit_staging/{day}.json"
    if onboarding_store.read_json(rel) is not None:
        return False
    onboarding_store.write_json(rel, {"date": day, "rows": list(rows)})
    return True
