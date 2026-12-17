"""Owner switches for PC attention refresh steps (deploy/run-attention-refresh.ps1).

- Default (no argument or `--system mysite_collector`): the creator pause of `mysite_collector`
  ("X & Reddit Social Collector", api/data/dataset_registry.py).
- `--system attention_perp_oi` / `--system attention_dex_activity`: per-source P1a owner switch,
  enabled only when the dataset toggle is on AND every required row in `sources.json` permits `collect`.

    python api/scripts/social_gate.py
    python api/scripts/social_gate.py --system attention_perp_oi

Exit codes: 0 enabled (run the step), 3 disabled by the owner (skip it). Prints one line, never a value.
"""
from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

if __package__ in (None, ""):  # direct invocation
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from api.data import dataset_registry  # noqa: E402
from api.data.pair_trading import sources as pt_sources  # noqa: E402

SYSTEM_ID = "mysite_collector"
DISABLED_EXIT = 3

SOURCE_REQUIRED_ROWS: dict[str, tuple[str, ...]] = {
    "attention_perp_oi": ("binance-usdm-activity", "hyperliquid-activity"),
    "attention_dex_activity": ("dexscreener-pairs",),
    "attention_telegram_channels": ("telegram-preview",),
    "attention_news_gov": ("news-feeds", "discourse-forums", "hn-algolia"),
    "attention_dex_volume_ctx": ("defillama-dex-volume",),
    "attention_github_dev": ("github-graphql",),
    "attention_youtube_channels": ("youtube-data-api",),
    "attention_farcaster": ("neynar",),
    "attention_tiktok_rotated": ("monid",),
}


def social_enabled(*, toggles_path: Path | None = None, disabled_env: str | None = None) -> tuple[bool, str]:
    state = dataset_registry.resolve_system_states(toggles_path=toggles_path, disabled_env=disabled_env)[SYSTEM_ID]
    return state.enabled, state.reason or ("enabled by owner" if state.enabled else "turned off by creator")


def source_enabled(
    system_id: str,
    *,
    toggles_path: Path | None = None,
    disabled_env: str | None = None,
    rows: Mapping | None = None,
) -> tuple[bool, str]:
    """Return `(enabled, reason)` for a P1a per-source system (`attention_perp_oi` or `attention_dex_activity`)."""
    if system_id not in SOURCE_REQUIRED_ROWS:
        raise ValueError(f"unsupported attention source system: {system_id!r}")
    states = dataset_registry.resolve_system_states(toggles_path=toggles_path, disabled_env=disabled_env)
    state = states.get(system_id)
    if state is None or not state.enabled:
        return False, "disabled by owner"
    loaded = rows if rows is not None else pt_sources.load()
    for sid in SOURCE_REQUIRED_ROWS[system_id]:
        if not pt_sources.permits(sid, "collect", loaded):
            return False, "no terms record"
    return True, "enabled by owner"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--system", default=None)
    args, _ = parser.parse_known_args(list(argv) if argv is not None else None)
    if args.system is None or args.system == SYSTEM_ID:
        enabled, reason = social_enabled()
        print(f"social steps: {'enabled' if enabled else 'disabled by owner'} ({reason})")
        return 0 if enabled else DISABLED_EXIT
    if args.system not in SOURCE_REQUIRED_ROWS:
        print(f"{args.system}: disabled by owner (unknown system)")
        return DISABLED_EXIT
    enabled, reason = source_enabled(args.system)
    print(f"{args.system}: {'enabled' if enabled else 'disabled'} ({reason})")
    return 0 if enabled else DISABLED_EXIT


if __name__ == "__main__":
    sys.exit(main())
