"""Farcaster curated channels voice collector via Neynar for `farcaster` (P2, D2-6, D2-8, D2-9).

Fetches `/v2/farcaster/feed/channels` (max 3 pages per channel), hashes `fid` with
the shared P1b salt, discards cast text immediately, and treats 402/403 as `skipped plan`.
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable, Iterable, Mapping
from datetime import date, datetime, timedelta, timezone

import httpx

from api.data.attention import (
    coin_aliases,
    coin_matcher,
    fc_parse,
    reddit_items,
    source_halt,
    voice_commit,
    voice_day,
    voice_lists,
    web_evidence,
)
from api.data.pair_trading import budget, sources as pt_sources

STORE_NAME = "farcaster"
SOURCE_ID = "neynar"
BUDGET_HOST = "neynar"
HALT_SOURCE = "neynar"
ENV_KEY = "NARRATIVE_NEYNAR_KEY"
METHOD = "neynar-farcaster-channels"
PROVIDER = "neynar"
BASE_URL = "https://api.neynar.com"
USER_AGENT = "my-site-farcaster/1.0 (+https://github.com/jamiroV-code/psychic-train)"
MAX_PAGES = 3
MIN_SWITCH_ON_CHANNELS = 10
TIME_BUDGET_S = 180.0
REQUEST_TIMEOUT_S = 20.0


def _match_symbols(table: coin_matcher.AliasTable, text: str) -> set[str]:
    return {m.symbol for m in coin_matcher.match(table, text)}


def run(
    symbols: Iterable[str],
    client: httpx.Client,
    today: date,
    sleep: Callable[[float], None] = time.sleep,
    *,
    clock: Callable[[], float] | None = None,
    now: datetime | None = None,
    universe_counts: Mapping[str, int] | None = None,
) -> str:
    """Collect closed-day Farcaster voice A_eff into `farcaster`. Returns fixed-token status."""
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

    entries = voice_lists.read_farcaster().get("entries") or {}
    if len(entries) < MIN_SWITCH_ON_CHANNELS:
        return "skipped list-below-bar"

    salt = reddit_items.load_salt(create=True)
    if not salt:
        return "skipped no-salt"
    hasher = coin_matcher.VoiceHasher(salt)

    uniq = [
        s for s in dict.fromkeys(str(x).strip().upper() for x in symbols if str(x).strip())
        if universe_counts.get(s, 0) <= 1
    ]
    if not uniq:
        return "ok coins=0 written=0"

    table = coin_aliases.load_alias_table()
    yesterday = today - timedelta(days=1)
    prev = voice_commit.read_completeness(STORE_NAME, yesterday)
    if prev and prev.get("day_written") is True:   # the retry pass: the day is already complete, read nothing
        return "ok day=done written=0"
    deadline = clk() + TIME_BUDGET_S
    reached = 0
    canary_reached = 0
    canary_total = sum(1 for e in entries.values() if isinstance(e, dict) and e.get("canary"))
    coin_voices: dict[str, set[str]] = {s: set() for s in uniq}

    for cid, entry in entries.items():
        if clk() >= deadline:
            break
        if not isinstance(entry, dict):
            continue
        cursor: str | None = None
        chan_ok = False
        for _ in range(MAX_PAGES):
            grant = budget.acquire(BUDGET_HOST, 1, caller="farcaster", timeout_s=5.0, clock=clk, sleep=sleep)
            if isinstance(grant, budget.Refused):
                return "halted budget"

            params: dict[str, str | int] = {"channel_ids": cid, "limit": 100}
            if cursor:
                params["cursor"] = cursor
            try:
                resp = client.get(
                    f"{BASE_URL}/v2/farcaster/feed/channels",
                    params=params,
                    headers={"User-Agent": USER_AGENT, "x-api-key": key},
                    timeout=REQUEST_TIMEOUT_S,
                )
            except httpx.HTTPError:
                break

            budget.report(BUDGET_HOST, used_weight_header=None, status=resp.status_code, clock=clk)
            if resp.status_code == 401:
                return "skipped key"
            if resp.status_code in (402, 403):
                return "skipped plan"
            if resp.status_code in (418, 429):
                reason = f"http-{resp.status_code}"
                source_halt.halt(HALT_SOURCE, now_utc, reason=reason)
                return f"halted {reason}"
            if resp.status_code != 200:
                break

            chan_ok = True
            try:
                casts, next_cursor, cutoff = fc_parse.parse_channel_feed(
                    resp.json(), channel_id=cid, target_day=yesterday,
                )
            except ValueError:
                break

            for cast in casts:
                matched = _match_symbols(table, cast.text)
                vh = hasher.hash_voice("farcaster", cast.fid)
                for sym in matched:
                    if sym in coin_voices:
                        coin_voices[sym].add(vh)

            if cutoff or not next_cursor:
                break
            cursor = next_cursor

        if chan_ok:
            reached += 1
            if entry.get("canary"):
                canary_reached += 1

    listed_n = len(entries)
    cov_ok = voice_day.coverage_ok(reached, listed_n, floor=MIN_SWITCH_ON_CHANNELS)
    canary_ok = canary_total > 0 and canary_reached >= 1

    written = 0
    coins_written = 0
    if cov_ok and canary_ok:
        for sym in uniq:
            voices = sorted(coin_voices[sym])
            val = float(len(voices))
            if val <= 0:
                continue
            extra = {
                "voices": len(voices),
                "listed": listed_n,
                "reached": reached,
                "voice_sketch": voices[:16],
            }
            w = web_evidence.commit_points(
                STORE_NAME,
                sym,
                [(yesterday, val, False, PROVIDER, extra)],
                now=now_utc,
                method=METHOD,
                positive=True,
            )
            written += w
            if w > 0:
                coins_written += 1

    reason = "ok" if (cov_ok and canary_ok) else ("coverage" if not cov_ok else "canary")
    voice_commit.write_completeness(
        STORE_NAME,
        yesterday,
        {
            "listed_total": listed_n,
            "listed_effective": listed_n,
            "suspended": [],
            "reached": reached,
            "states": {},
            "moved_to": {},
            "canary": {"ok": canary_ok, "reached": canary_reached, "total": canary_total},
            "reason": reason,
            "day_written": bool(cov_ok and canary_ok and written > 0),
            "late": False,
            "retry": False,
        },
    )
    return f"ok coins={coins_written} written={written} reached={reached}/{listed_n}"
