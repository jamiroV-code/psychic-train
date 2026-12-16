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
BASE_URL = "https://api.monid.io"
USER_AGENT = "my-site-tiktok-rotated/1.0 (+https://github.com/jamiroV-code/psychic-train)"
MAX_CALLS_PER_DAY = monid_parse.MAX_CALLS_PER_DAY
TIME_BUDGET_S = 600.0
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
        grant = budget.acquire(BUDGET_HOST, 1, caller="tiktok_rotated", timeout_s=5.0, clock=clk, sleep=sleep)
        if isinstance(grant, budget.Refused):
            return f"halted budget written={written} errors={errors}"

        try:
            resp = client.get(
                f"{BASE_URL}/v1/tiktok/search",
                params={"q": sym},
                headers={"User-Agent": USER_AGENT, "x-api-key": key},
                timeout=REQUEST_TIMEOUT_S,
            )
        except httpx.HTTPError:
            errors += 1
            continue

        budget.report(BUDGET_HOST, used_weight_header=None, status=resp.status_code, clock=clk)
        if resp.status_code == 401:
            return "skipped key"
        if resp.status_code in (403, 418, 429):
            reason = f"http-{resp.status_code}"
            source_halt.halt(HALT_SOURCE, now_utc, reason=reason)
            return f"halted {reason}"
        if resp.status_code != 200:
            errors += 1
            continue

        try:
            payload = resp.json()
            raw_creators = monid_parse.parse_creator_ids(payload, window_end_utc=now_utc)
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
