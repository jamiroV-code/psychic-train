"""One-time owner-run initial voice-list seeding script (P1b WP5 step 41, Q10).

Creates initial `channel-list` and/or `feed-list` batch proposal records in the LLM onboarding store.
Never writes an overlay and never approves a record; the owner approves each card in Telegram.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
import sys

from api.data import cache
from api.data.attention import llm_onboarding_settings, llm_onboarding_store as st, voice_lists

REPO_ROOT = Path(__file__).resolve().parents[2]


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="propose_list_change",
        description="One-time initial seeding of curated voice lists into the LLM onboarding store.",
    )
    p.add_argument(
        "--initial",
        choices=("telegram", "news", "both", "youtube", "farcaster"),
        required=True,
        help="Seed initial list batch record(s) for telegram, news, both, youtube or farcaster.",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    cache.require_single_root()
    resolved_root = cache.data_root().resolve()
    if resolved_root == REPO_ROOT or REPO_ROOT in resolved_root.parents:
        print("refused: data-root must be outside the repository")
        return 2

    settings, _ = llm_onboarding_settings.current()
    if settings.mode != "live":
        print(f"refused: not-live (mode={settings.mode})")
        return 2

    targets = ("telegram", "news") if args.initial == "both" else (args.initial,)
    for list_name in targets:
        if voice_lists.has_open_record(list_name):
            print(f"refused: open-record ({list_name})")
            return 2

    now = datetime.now(timezone.utc)
    today = now.date()
    created: list[tuple[str, int]] = []
    for list_name in targets:
        try:
            batches = voice_lists.initial_batch(list_name, today=today)
        except voice_lists.BatchError as exc:
            print(f"refused: {exc.reason_code} ({list_name})")
            return 2
        kind = voice_lists.LIST_TO_KIND[list_name]
        for prop in batches:
            st.create(
                kind,
                str(prop["batch_id"]),
                now=now,
                mode=settings.mode,
                reason="initial-list-seed",
                proposal=prop,
            )
            created.append((str(prop["batch_id"]), len(prop.get("add") or {})))

    for bid, cnt in created:
        print(f"created batch={bid} count={cnt}")
    print("approve in Telegram")
    return 0


if __name__ == "__main__":
    sys.exit(main())
