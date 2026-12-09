"""Normaliser and clustering (Phase 05a Step C; design decisions 6-7). A stated rule, not a model.

`id` = hash of the canonical link (an instruments-diff item adds its event key, since one trade page carries several
events). Items of different sources join one story when they sit in the same lane and either (a) are exchange
announcements of the same `listing`/`delisting` type naming the same single coin within `EVENT_WINDOW`, or (b) have
the same normalised title within `TITLE_WINDOW`. Service-status items never join a story. The earliest item leads
(`story_id` = its id) and every member carries `other_source_count` = sources in the story minus one.
"""
from __future__ import annotations

import hashlib
import re
from datetime import datetime, timedelta
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from api.analytics.pair_trading.headline_tagging import TagRules

TRACKING_PARAMS = frozenset({"ref", "source", "fbclid", "gclid", "mc_cid", "mc_eid", "igshid"})
TRACKING_PREFIXES = ("utm_",)
ID_HEX = 16
EVENT_WINDOW = timedelta(days=7)
TITLE_WINDOW = timedelta(hours=48)
STORY_EVENTS = ("listing", "delisting")
NEVER_CLUSTERED_LANES = ("service-status",)


def canonical_link(url: str) -> str:
    parts = urlsplit(url.strip())
    query = sorted((k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
                   if k.lower() not in TRACKING_PARAMS and not k.lower().startswith(TRACKING_PREFIXES))
    path = parts.path.rstrip("/") or ""
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, urlencode(query), ""))


def item_id(url: str, *, key: str = "") -> str:
    base = canonical_link(url) + (f"#{key}" if key else "")
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:ID_HEX]


def normalise_title(title: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", title.lower()).split())


def _t(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def _coins(item: dict) -> frozenset[str]:
    return frozenset(t["coin_id"] for t in item.get("coins") or [])


def _match(lead: dict, item: dict) -> bool:
    if lead["lane"] != item["lane"] or item["lane"] in NEVER_CLUSTERED_LANES:
        return False
    gap = abs(_t(item["published_at"]) - _t(lead["published_at"]))
    if (item["lane"] == "exchange-announcement" and item.get("event_type") in STORY_EVENTS
            and item.get("event_type") == lead.get("event_type") and len(_coins(item)) == 1
            and _coins(item) == _coins(lead) and gap <= EVENT_WINDOW):
        return True
    return gap <= TITLE_WINDOW and normalise_title(item["title"]) == normalise_title(lead["title"])


def assign_stories(items: list[dict]) -> list[dict]:
    """Copies of `items` with `story_id` and `other_source_count` set; input order kept."""
    order = sorted(range(len(items)), key=lambda i: (items[i]["published_at"], items[i]["id"]))
    stories: list[tuple[dict, list[int], set[str]]] = []
    member_of: dict[int, int] = {}
    for i in order:
        it = items[i]
        for s, (lead, members, srcs) in enumerate(stories):
            if it["publisher_id"] not in srcs and _match(lead, it):
                members.append(i)
                srcs.add(it["publisher_id"])
                member_of[i] = s
                break
        else:
            member_of[i] = len(stories)
            stories.append((it, [i], {it["publisher_id"]}))
    out = []
    for i, it in enumerate(items):
        lead, _, srcs = stories[member_of[i]]
        out.append({**it, "story_id": lead["id"], "other_source_count": len(srcs) - 1})
    return out


def is_roundup(tags: list[dict], categories: list[str], rules: TagRules) -> bool:
    coins = {t["coin_id"] if isinstance(t, dict) else t.coin_id for t in tags}
    wanted = {c.lower() for c in rules.roundup_categories}
    return len(coins) >= rules.roundup_min_coins or any(c.lower() in wanted for c in categories)
