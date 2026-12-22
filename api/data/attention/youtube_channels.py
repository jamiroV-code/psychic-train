"""YouTube curated channels voice collector for `youtube_channels` (P2, D2-5, D2-8, D2-9).

Uses `channels` (contentDetails), `playlistItems`, and `videos` endpoints only.
Enforces a hard 2,000-unit quota cap per run, 90% coverage + canary rule, and
never stores video titles or descriptions.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable, Iterable, Mapping
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx

from api.data import cache
from api.data.attention import (
    coin_aliases,
    coin_matcher,
    reddit_items,
    source_halt,
    voice_commit,
    voice_day,
    voice_lists,
    web_evidence,
    yt_parse,
)
from api.data.pair_trading import budget, sources as pt_sources

STORE_NAME = "youtube_channels"
SOURCE_ID = "youtube-data-api"
BUDGET_HOST = "youtube"
HALT_SOURCE = "youtube"
ENV_KEY = "NARRATIVE_YOUTUBE_KEY"
METHOD = "youtube-channels-v3"
PROVIDER = "youtube"
BASE_URL = "https://www.googleapis.com/youtube/v3"
USER_AGENT = "my-site-youtube-channels/1.0 (+https://github.com/jamiroV-code/psychic-train)"
MAX_QUOTA_PER_RUN = 2000
MAX_PAGES = 2
VIDEOS_BATCH = 50
MIN_SWITCH_ON_CHANNELS = 20
TIME_BUDGET_S = 300.0
REQUEST_TIMEOUT_S = 20.0


def _match_symbols(table: coin_matcher.AliasTable, text: str) -> set[str]:
    return {m.symbol for m in coin_matcher.match(table, text)}


def _uploads_cache_path() -> Path:
    return cache.cache_root() / "attention" / STORE_NAME / "_meta" / "_uploads_cache.json"


def _read_uploads_cache() -> dict[str, str]:
    path = _uploads_cache_path()
    if not path.is_file():
        return {}
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(doc, dict):
        return {}
    return {str(k): str(v) for k, v in doc.items() if isinstance(k, str) and isinstance(v, str) and v.strip()}


def _write_uploads_cache(mapping: Mapping[str, str]) -> None:
    path = _uploads_cache_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_write_json(dict(sorted(mapping.items())), path)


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
    """Collect closed-day YouTube voice A_eff into `youtube_channels`. Returns fixed-token status."""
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

    entries = voice_lists.read_youtube().get("entries") or {}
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
    quota_used = 0
    reached = 0
    canary_reached = 0
    canary_total = sum(1 for e in entries.values() if isinstance(e, dict) and e.get("canary"))
    channel_by_video: dict[str, str] = {}
    video_ids: list[str] = []

    def _get(endpoint: str, params: dict[str, str | int]) -> tuple[httpx.Response | None, str | None]:
        nonlocal quota_used
        if quota_used + 1 > MAX_QUOTA_PER_RUN:
            return None, "halted quota"
        grant = budget.acquire(BUDGET_HOST, 1, caller="youtube_channels", timeout_s=5.0, clock=clk, sleep=sleep)
        if isinstance(grant, budget.Refused):
            return None, "halted budget"
        quota_used += 1
        assert quota_used <= MAX_QUOTA_PER_RUN
        try:
            resp = client.get(
                f"{BASE_URL}/{endpoint}",
                params=params,
                headers={"User-Agent": USER_AGENT, "X-Goog-Api-Key": key},
                timeout=REQUEST_TIMEOUT_S,
            )
        except httpx.HTTPError:
            return None, None
        budget.report(BUDGET_HOST, used_weight_header=None, status=resp.status_code, clock=clk)
        if resp.status_code == 401:
            return None, "skipped key"
        if resp.status_code in (403, 418, 429):
            reason = f"http-{resp.status_code}"
            source_halt.halt(HALT_SOURCE, now_utc, reason=reason)
            return None, f"halted {reason}"
        if resp.status_code != 200:
            return None, None
        return resp, None

    uploads_cache = _read_uploads_cache()
    uploads_dirty = False
    for cid, entry in entries.items():
        if clk() >= deadline:
            break
        if not isinstance(entry, dict):
            continue
        uploads = str(entry.get("uploads_playlist_id") or uploads_cache.get(cid) or "").strip()
        if not uploads:
            resp, stop_msg = _get("channels", {"part": "contentDetails", "id": cid})
            if stop_msg:
                if uploads_dirty:
                    _write_uploads_cache(uploads_cache)
                return stop_msg
            if resp is None:
                continue
            try:
                uploads = yt_parse.parse_uploads_playlist(resp.json()) or ""
            except ValueError:
                continue
            if not uploads:
                continue
            uploads_cache[cid] = uploads
            uploads_dirty = True

        page_token: str | None = None
        chan_ok = False
        for _ in range(MAX_PAGES):
            params: dict[str, str | int] = {"part": "snippet,contentDetails", "playlistId": uploads, "maxResults": 50}
            if page_token:
                params["pageToken"] = page_token
            resp, stop_msg = _get("playlistItems", params)
            if stop_msg:
                return stop_msg
            if resp is None:
                break
            chan_ok = True
            try:
                body = resp.json()
            except ValueError:
                break
            vids, cutoff = yt_parse.parse_playlist_items(body, target_day=yesterday)
            for vid, _ in vids:
                if vid not in channel_by_video:
                    channel_by_video[vid] = cid
                    video_ids.append(vid)
            next_tok = body.get("nextPageToken") if isinstance(body, dict) else None
            if cutoff or not isinstance(next_tok, str) or not next_tok:
                break
            page_token = next_tok

        if chan_ok:
            reached += 1
            if entry.get("canary"):
                canary_reached += 1

    # Fetch video snippets in batches of 50, match coins, and discard text immediately.
    coin_voices: dict[str, set[str]] = {s: set() for s in uniq}
    for i in range(0, len(video_ids), VIDEOS_BATCH):
        if clk() >= deadline:
            break
        batch = video_ids[i : i + VIDEOS_BATCH]
        resp, stop_msg = _get("videos", {"part": "snippet", "id": ",".join(batch)})
        if stop_msg:
            return stop_msg
        if resp is None:
            continue
        try:
            items = yt_parse.parse_videos(resp.json(), channel_by_video=channel_by_video, target_day=yesterday)
        except ValueError:
            continue
        for item in items:
            matched = _match_symbols(table, item.text)
            vh = hasher.hash_voice("youtube", item.channel_id)
            for sym in matched:
                if sym in coin_voices:
                    coin_voices[sym].add(vh)

    if uploads_dirty:
        _write_uploads_cache(uploads_cache)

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
    return f"ok coins={coins_written} written={written} reached={reached}/{listed_n} quota={quota_used}"
