"""TikTok rotated creator activity collector via Monid for `tiktok_rotated` (P2, D2-7, D2-9).

Rotates over the eligible universe (`ceil(N/100)`-day cycle), enforces Monid's
dual-window budget ledger (45/60 min, 200/UTC day), hashes creator IDs with the
shared P1b salt, and leaves non-slot days missing (never 0).
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable, Iterable, Mapping
from datetime import date, datetime, timedelta, timezone

import httpx

from api.data.attention import (
    coin_matcher,
    monid_client,
    monid_parse,
    reddit_items,
    source_halt,
    store,
    web_evidence,
)
from api.data.pair_trading import budget, sources as pt_sources

STORE_NAME = "tiktok_rotated"
SOURCE_ID = "monid"
BUDGET_HOST = "monid"
HALT_SOURCE = "monid"
ENV_KEY = "NARRATIVE_MONID_KEY"
METHOD = "monid-tiktok-rotated"
PROVIDER = "monid"
ENDPOINT = "/free/tiktok/search"
# Confirmed with Monid /v1/inspect on 21-12-26 (sft, price 0): query, limit (max 20), postedWithin (rolling,
# "yesterday" = the past 24 h), sortBy. Output: up to 20 videos with id, author, text, postedAt, ...; no match = 404.
QUERY_FIELD = "query"
QUERY_EXTRA = {"limit": 20, "postedWithin": "yesterday", "sortBy": "date-posted"}
USER_AGENT = monid_client.USER_AGENT
MAX_CALLS_PER_DAY = monid_parse.MAX_CALLS_PER_DAY
# Owner 22-12-26 "use the free quota": a pass keeps waiting for Monid slots as the last pass's calls leave the
# rolling hour, instead of stopping after 5 s (night 24-25 Dec: 75 of ~90 coins, the 03:30 pass got 0 calls).
# 40 minutes (plus Reddit's 15) keeps a pass inside its hour, so the next hourly trigger is not skipped.
TIME_BUDGET_S = 2400.0
ACQUIRE_WAIT_S = 300.0
REQUEST_TIMEOUT_S = 20.0


def run(
    symbols: Iterable[str],
    client: httpx.Client,
    today: date,
    sleep: Callable[[float], None] = time.sleep,
    *,
    clock: Callable[[], float] | None = None,
    now: datetime | None = None,
    universe_counts: Mapping[str, int] | None = None,
    max_per_day: int = MAX_CALLS_PER_DAY,
) -> str:
    """Collect rotated 24 h distinct hashed TikTok creators into `tiktok_rotated`."""
    now_utc = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    clk = clock or time.time

    if universe_counts is None or len(universe_counts) == 0:
        return "skipped no-universe"
    if not pt_sources.permits(SOURCE_ID, "collect"):
        return "skipped unapproved"
    key = os.environ.get(ENV_KEY, "").strip()
    if not key:
        return "skipped key"

    halted, hreason = source_halt.is_halted(HALT_SOURCE, now_utc)
    if halted:
        return f"halted {hreason or 'rate-limit'}"

    salt = reddit_items.load_salt(create=True)
    if not salt:
        return "skipped no-salt"
    hasher = coin_matcher.VoiceHasher(salt)

    uniq = [
        s for s in dict.fromkeys(str(x).strip().upper() for x in symbols if str(x).strip())
        if universe_counts.get(s, 0) <= 1
    ]
    slot = monid_parse.slot_symbols(uniq, today, max_per_day=max_per_day)
    if not slot:
        return "ok slot=0 written=0 errors=0"

    yesterday = today - timedelta(days=1)
    now_iso = now_utc.isoformat()
    deadline = clk() + TIME_BUDGET_S

    written = 0
    coins_written = 0
    skipped = 0
    errors = 0
    for sym in slot:
        if clk() >= deadline:
            break
        existing = store.read_points(STORE_NAME, sym)
        if existing and any(d == yesterday for d, _ in existing):
            skipped += 1
            continue
        grant = budget.acquire(BUDGET_HOST, 1, caller="tiktok_rotated",
                               timeout_s=min(ACQUIRE_WAIT_S, max(0.0, deadline - clk())), clock=clk, sleep=sleep)
        if isinstance(grant, budget.Refused):
            return f"halted budget written={written} errors={errors}"

        res = monid_client.run(client, key, ENDPOINT, {QUERY_FIELD: sym, **QUERY_EXTRA}, sleep=sleep)
        budget.report(BUDGET_HOST, used_weight_header=None, status=res.status or 200, clock=clk)
        if res.kind == "key":
            return "skipped key"
        if res.kind == "halt":
            source_halt.halt(HALT_SOURCE, now_utc, reason=res.reason)
            return f"halted {res.reason}"
        if res.status == 404:
            continue   # the free tool answers 404 when no video matches: no creators, not an error
        if res.kind != "ok":
            errors += 1
            continue

        try:
            raw_creators = monid_parse.parse_creator_ids(res.output, window_end_utc=now_utc)
        except ValueError:
            errors += 1
            continue

        hashed = sorted({hasher.hash_voice("tiktok", cid) for cid in raw_creators})
        if not hashed:
            continue
        extra = {
            "window_end_utc": now_iso,
            "voices": len(hashed),
            "voice_sketch": hashed[:16],
        }
        w = web_evidence.commit_points(
            STORE_NAME,
            sym,
            [(yesterday, float(len(hashed)), False, PROVIDER, extra)],
            now=now_utc,
            method=METHOD,
            positive=True,
        )
        written += w
        if w > 0:
            coins_written += 1

    return f"ok slot={len(slot)} coins={coins_written} written={written} skipped={skipped} errors={errors}"
