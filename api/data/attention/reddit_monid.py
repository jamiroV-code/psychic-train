"""Reddit voices through Monid's free Reddit tool for the v4 `reddit` source (SPEC Q6 B, owner 20-12-26).

Once a day it reads 50 subreddits (owner 22-12-26): the general crypto subreddits, then the coins' own. Each read
gives the 25 newest posts; the first 34 also read the top 25 of the past day (84 Monid calls) (Monid's free tool has no cursor and returns at most 25 posts a call), through
`monid_client` (`POST https://api.monid.ai/v1/run`). It never calls a Reddit host itself (PL-13, guard 12 narrow
exemption). Posts created on the scored UTC day are matched to coins with the Reddit matching rules
(`reddit_metrics`), and the value for a coin is the number of distinct hashed authors that mentioned it.

Pages are kept in a day file until every page is read, so a pass stopped by Monid's hourly cap (45 an hour, shared
with TikTok) resumes on the next pass; the coin values are written only once the sweep is complete, and then as a
full cross-section (a coin no author mentioned gets 0, because the whole sweep was read). Author names are hashed at
once with the shared voice salt and are never stored, logged or returned.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable, Iterable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx

from api.data.attention import (
    coin_matcher,
    monid_client,
    reddit_items,
    reddit_metrics,
    source_halt,
    store,
    web_evidence,
    web_queries,
)
from api.data.pair_trading import budget, sources as pt_sources

STORE_NAME = "reddit_monid"
SOURCE_ID = "monid"
BUDGET_HOST = "monid"
HALT_SOURCE = "monid"
ENV_KEY = "NARRATIVE_MONID_KEY"
METHOD = "monid-reddit-subreddits"
PROVIDER = "monid"   # provenance label in the store; the Monid tool provider is monid_client.PROVIDER ("sft")
ENDPOINT = "/free/reddit/subreddit-posts"
# Input fields confirmed with Monid /v1/inspect on 21-12-26 (sft, price 0): subreddit, sort (hot|new|top),
# limit (max 25), postedWithin (yesterday|this-week|...). Output: {"subreddit", "posts": [{id, url, author:
# {handle}, title, subreddit, text, likes, comments, postedAt}]}; there is no cursor.
INPUT_SUBREDDIT = "subreddit"
INPUT_SORT = "sort"
INPUT_LIMIT = "limit"
INPUT_WINDOW = "postedWithin"
PAGE_LIMIT = 25
# One free read per view: the newest posts, then the top posts of the past day.
VIEWS: tuple[dict, ...] = ({INPUT_SORT: "new"}, {INPUT_SORT: "top", INPUT_WINDOW: "yesterday"})
PAGES = len(VIEWS)
SUBREDDIT_COUNT = 50
# Owner 22-12-26 (card "Yes, up to 50 subreddits"; "use the free daily quota to the full"): the coins' own
# subreddits join the sweep. Monid's free tier is 200 calls a day shared with TikTok (~99 a night), and the night job
# runs hourly, so the first TOP_PAGE_COUNT subreddits read both views and the rest the newest posts only:
# 34 x 2 + 16 x 1 = 84 calls a night (TikTok retries take the rest of the 190).
TOP_PAGE_COUNT = 34
DEFAULT_SUBREDDITS = (
    "CryptoCurrency", "CryptoMarkets", "altcoin", "CryptoMoonShots", "SatoshiStreetBets", "defi",
    "CryptoTechnology", "ethtrader", "ethereum", "solana", "Bitcoin", "binance", "BitcoinMarkets", "ethfinance",
    "CryptoCurrencyTrading", "cardano", "dogecoin", "Ripple", "XRP", "Chainlink", "cosmosnetwork", "avax",
    "SUI", "Polkadot", "litecoin", "algorand", "hyperliquid",
)
# The coins' own communities (newest posts only).
COIN_SUBREDDITS = (
    "Hedera", "Stellar", "Tronix", "TONCoin", "nearprotocol", "Aptos", "Arbitrum", "Monero", "EthereumClassic",
    "BitcoinCash", "SHIBArmy", "Uniswap", "Aave", "Crypto_com", "KaspaCurrency", "RenderToken", "filecoin",
    "dfinity", "Vechain", "0xPolygon", "worldcoin", "injective", "bittensor_",
)


def views_for(index: int) -> tuple[dict, ...]:
    """Both views for the first TOP_PAGE_COUNT subreddits of the sweep, the newest posts only after that."""
    return VIEWS if index < TOP_PAGE_COUNT else VIEWS[:1]


TIME_BUDGET_S = 900.0
# The night passes are an hour apart, so the previous pass's calls leave the rolling hour a few minutes into this
# one: wait for them rather than give up after 5 s (PC night 23-12: the 02:30 and 04:30 passes got 0 and 1 calls).
ACQUIRE_WAIT_S = 120.0


def subreddits(q_subs: Iterable[str] = ()) -> list[str]:
    """The owner's list first, then the general defaults, then the coin subreddits; deduplicated
    case-insensitively, capped at SUBREDDIT_COUNT."""
    out: list[str] = []
    seen: set[str] = set()
    for s in (*q_subs, *DEFAULT_SUBREDDITS, *COIN_SUBREDDITS):
        name = str(s).strip()
        if name and name.lower() not in seen:
            seen.add(name.lower())
            out.append(name)
    return out[:SUBREDDIT_COUNT]


def day_path(day: date) -> Path:
    return store.store_path("reddit_monid_days", day.isoformat()).with_suffix(".json")


def _load_day(day: date) -> dict:
    p = day_path(day)
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"pages": {}, "posts": {}}
    if not isinstance(doc, dict):
        return {"pages": {}, "posts": {}}
    doc.setdefault("pages", {})
    doc.setdefault("posts", {})
    return doc


def _save_day(day: date, doc: dict) -> None:
    p = day_path(day)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, sort_keys=True), encoding="utf-8")
    tmp.replace(p)


def _ts(raw: object) -> datetime | None:
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        try:
            return datetime.fromtimestamp(float(raw), tz=timezone.utc)
        except (ValueError, OverflowError, OSError):
            return None
    if isinstance(raw, str) and raw.strip():
        try:
            dt = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    return None



def reduce_posts(output: object, day: date, coins: list[reddit_metrics.CoinTerms],
                 hash_author: Callable[[str], str]) -> dict[str, dict]:
    """Posts created on `day` (UTC) that mention a coin: {post id: {"a": author hash, "c": [coins]}}.

    Raises ValueError("invalid-monid-shape") when the output holds no list of posts."""
    out: dict[str, dict] = {}
    for raw in monid_client.items(output):
        item = raw.get("data") if isinstance(raw, dict) and isinstance(raw.get("data"), dict) else raw
        if not isinstance(item, dict):
            continue
        created = _ts(item.get("postedAt") or item.get("created_utc") or item.get("created")
                      or item.get("createdAt") or item.get("created_at"))
        if created is None or created.date() != day:
            continue
        who = item.get("author")
        if isinstance(who, dict):
            who = who.get("handle") or who.get("name") or who.get("username")
        who = str(who or "").strip()
        if who.lower() in {"", "[deleted]", "[removed]", "automoderator"}:
            continue
        text = " ".join(str(item.get(k) or "") for k in ("title", "selftext", "body", "text"))
        matched = reddit_metrics.matched_coins(text, coins)
        if not matched:
            continue
        pid = str(item.get("id") or item.get("name") or item.get("permalink") or "").strip()
        if not pid:
            continue
        out[pid] = {"a": hash_author(who), "c": list(matched)}
    return out


def _page_failed(state: dict, reason: str) -> None:
    """One failed page ends this subreddit for the day. After the first page was read the subreddit is partial
    (its newest posts count); with no page read it is failed. The reason is kept for the run line."""
    state["done"] = True
    state["reason"] = reason
    state["partial" if state.get("read", 0) > 0 else "failed"] = True


def _reason_counts(states: Iterable[dict]) -> str:
    """` reasons=a:2,b:1` over the failed or partial subreddits, or "" when none failed."""
    tally: dict[str, int] = {}
    for st in states:
        r = st.get("reason")
        if r:
            tally[r] = tally.get(r, 0) + 1
    if not tally:
        return ""
    return " reasons=" + ",".join(f"{k.replace(' ', '_')}:{v}" for k, v in sorted(tally.items()))


def voices(posts: dict[str, dict], symbols: Iterable[str]) -> dict[str, int]:
    """Distinct author hashes per coin over the day's matched posts (0 for a coin nobody mentioned)."""
    per: dict[str, set[str]] = {s: set() for s in symbols}
    for row in posts.values():
        for c in row.get("c", ()):
            if c in per:
                per[c].add(row.get("a"))
    return {s: len(v) for s, v in per.items()}


def run(symbols: Iterable[str], client: httpx.Client, today: date, sleep: Callable[[float], None] = time.sleep, *,
        clock: Callable[[], float] | None = None, now: datetime | None = None,
        queries: web_queries.Queries | None = None) -> str:
    """Read the day's subreddit pages (resumable) and, once all are read, write yesterday's voices per coin."""
    now_utc = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    clk = clock or time.time
    syms = [s for s in dict.fromkeys(str(x).strip().upper() for x in symbols if str(x).strip())]
    if not syms:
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
    q = queries or web_queries.load_runtime_merged()
    coins = reddit_metrics.coin_terms(q)

    day = today - timedelta(days=1)
    doc = _load_day(day)
    if doc.get("committed"):
        return "ok already-written"
    subs = subreddits(q.subreddits)
    deadline = clk() + TIME_BUDGET_S
    calls = errors = 0
    for i, sub in enumerate(subs):
        state = doc["pages"].setdefault(sub, {"read": 0, "done": False})
        views = views_for(i)
        while not state["done"] and state["read"] < len(views):
            if clk() >= deadline:
                _save_day(day, doc)
                return f"partial time calls={calls} errors={errors}"
            grant = budget.acquire(BUDGET_HOST, 1, caller="reddit_monid", timeout_s=ACQUIRE_WAIT_S, clock=clk,
                                   sleep=sleep)
            if isinstance(grant, budget.Refused):
                _save_day(day, doc)
                return f"partial budget calls={calls} errors={errors}"
            payload = {INPUT_SUBREDDIT: sub, INPUT_LIMIT: PAGE_LIMIT, **views[state["read"]]}
            res = monid_client.run(client, key, ENDPOINT, payload, sleep=sleep)
            calls += 1
            budget.report(BUDGET_HOST, used_weight_header=None, status=res.status or 200, clock=clk)
            if res.kind == "key":
                _save_day(day, doc)
                return "skipped key"
            if res.kind == "halt":
                source_halt.halt(HALT_SOURCE, now_utc, reason=res.reason)
                _save_day(day, doc)
                return f"halted {res.reason}"
            if res.kind != "ok":
                _page_failed(state, res.reason or f"http-{res.status}")
                errors += 1
                break
            try:
                doc["posts"].update(reduce_posts(res.output, day, coins, lambda a: hasher.hash_voice("reddit", a)))
            except ValueError as exc:
                _page_failed(state, str(exc))
                errors += 1
                break
            state["read"] += 1
            if state["read"] >= len(views):
                state["done"] = True

    failed = sum(1 for s in subs if doc["pages"].get(s, {}).get("failed"))
    partial = sum(1 for s in subs if doc["pages"].get(s, {}).get("partial"))
    reasons = _reason_counts(doc["pages"].get(s, {}) for s in subs)
    if failed * 2 > len(subs):
        _save_day(day, doc)
        return f"error sweep failed={failed} calls={calls}{reasons}"
    counts = voices(doc["posts"], syms)
    extra_base = {"window_end_utc": now_utc.isoformat()}
    written = 0
    for sym, n in counts.items():
        written += web_evidence.commit_points(STORE_NAME, sym, [(day, float(n), False, PROVIDER,
                                                                 {**extra_base, "voices": n})],
                                              now=now_utc, method=METHOD)
    doc["committed"] = True
    doc["posts"] = {}  # hashes are not kept once the day is written
    _save_day(day, doc)
    return f"ok subreddits={len(subs)} coins={sum(1 for n in counts.values() if n)} written={written} " \
           f"calls={calls} failed={failed} partial={partial} errors={errors}{reasons}"
