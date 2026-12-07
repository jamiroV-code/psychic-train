"""Owner switch for the PC attention refresh's Reddit and X steps (deploy/run-attention-refresh.ps1).

The switch is the existing creator pause of the `mysite_collector` system ("X & Reddit Social Collector",
api/data/dataset_registry.py): off by default, turned on only by the owner through
`<data root>/state/system_toggles.json` (`{"mysite_collector": true}`), and turned off again by removing that entry,
setting it to false or listing it in SCREENER_DISABLED_SYSTEMS. API keys alone never turn the steps on.

    python api/scripts/social_gate.py

Exit codes: 0 enabled (run the steps), 3 disabled by the owner (skip them). Prints one line, never a value.
"""
from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):  # direct invocation
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from api.data import dataset_registry  # noqa: E402

SYSTEM_ID = "mysite_collector"
DISABLED_EXIT = 3


def social_enabled(*, toggles_path: Path | None = None, disabled_env: str | None = None) -> tuple[bool, str]:
    state = dataset_registry.resolve_system_states(toggles_path=toggles_path, disabled_env=disabled_env)[SYSTEM_ID]
    return state.enabled, state.reason or ("enabled by owner" if state.enabled else "turned off by creator")


def main() -> int:
    enabled, reason = social_enabled()
    print(f"social steps: {'enabled' if enabled else 'disabled by owner'} ({reason})")
    return 0 if enabled else DISABLED_EXIT


if __name__ == "__main__":
    sys.exit(main())
