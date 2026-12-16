"""Pure GitHub GraphQL query builder, commit author parser, and 28-day window aggregator (P2, D2-4).

No network I/O, no filesystem I/O, no hour/minute reads.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

REPOS_PER_QUERY = 15
WINDOW_DAYS = 28
REPO_SLUG_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")

BOT_LOGINS = frozenset({
    "dependabot",
    "renovate",
    "github-actions",
    "codecov",
    "mergify",
    "snyk-bot",
    "pre-commit-ci",
    "allcontributors",
    "greenkeeper",
    "imgbotapp",
    "stale",
    "web-flow",
    "bors",
    "kodiak-robot",
    "semantic-release-bot",
    "changeset-bot",
    "vercel",
    "netlify",
})


@dataclass(frozen=True)
class RateLimitInfo:
    cost: int
    remaining: int
    reset_at: str = ""


@dataclass(frozen=True)
class RepoPage:
    alias: str
    skipped: bool
    authors_by_day: dict[date, set[str]]
    has_next_page: bool
    end_cursor: str | None


def is_human_login(login: str | None) -> bool:
    """True iff `login` is a non-empty non-bot GitHub login."""
    if not isinstance(login, str):
        return False
    low = login.strip().lower()
    if not low or low.endswith("[bot]") or low in BOT_LOGINS:
        return False
    return True


def split_repo(slug: str | Mapping[str, object]) -> tuple[str, str] | None:
    raw = slug.get("url") if isinstance(slug, Mapping) else slug
    s = str(raw or "").strip()
    for prefix in ("https://github.com/", "http://github.com/"):
        if s.lower().startswith(prefix):
            s = s[len(prefix):]
            break
    s = s.strip("/")
    if s.endswith(".git"):
        s = s[:-4]
    if not REPO_SLUG_RE.fullmatch(s):
        return None
    owner, name = s.split("/", 1)
    return owner, name


def build_batch_query(
    repos: Iterable[tuple[str, str, str | None]],
    *,
    since_day: date,
    until_day: date,
) -> str:
    """Build one aliased GraphQL query for up to `REPOS_PER_QUERY` `(owner, name, cursor)` tuples."""
    items = list(repos)[:REPOS_PER_QUERY]
    since_iso = f"{since_day.isoformat()}T00:00:00Z"
    until_exclusive = f"{(until_day + timedelta(days=1)).isoformat()}T00:00:00Z"
    parts = ["query {", "  rateLimit { cost remaining resetAt }"]
    for idx, (owner, name, cursor) in enumerate(items):
        after_arg = f", after: {json.dumps(cursor)}" if cursor else ""
        parts.append(
            f"  r{idx}: repository(owner: {json.dumps(owner)}, name: {json.dumps(name)}) {{"
            f" isFork isArchived"
            f" defaultBranchRef {{ target {{ ... on Commit {{"
            f" history(first: 100, since: {json.dumps(since_iso)}, until: {json.dumps(until_exclusive)}{after_arg}) {{"
            f" pageInfo {{ hasNextPage endCursor }}"
            f" nodes {{ committedDate author {{ user {{ login }} email }} }}"
            f" }} }} }} }}"
            f" }}"
        )
    parts.append("}")
    return "\n".join(parts)


def parse_batch_response(payload: object, count: int) -> tuple[list[RepoPage], RateLimitInfo | None, bool]:
    """Parse a GraphQL response into `(pages, rate_limit, rate_limited_error)`."""
    if not isinstance(payload, dict):
        return [], None, False
    errors = payload.get("errors")
    rate_limited = False
    if isinstance(errors, list):
        for err in errors:
            if not isinstance(err, dict):
                continue
            etype = str(err.get("type") or "").upper()
            msg = str(err.get("message") or "").lower()
            if etype == "RATE_LIMITED" or "rate limit" in msg:
                rate_limited = True
    data = payload.get("data")
    if not isinstance(data, dict):
        return [], None, rate_limited

    rl_raw = data.get("rateLimit")
    rl: RateLimitInfo | None = None
    if isinstance(rl_raw, dict):
        try:
            rl = RateLimitInfo(
                cost=max(1, int(rl_raw.get("cost") or 1)),
                remaining=max(0, int(rl_raw.get("remaining") or 0)),
                reset_at=str(rl_raw.get("resetAt") or ""),
            )
        except (TypeError, ValueError):
            rl = None

    pages: list[RepoPage] = []
    for idx in range(count):
        alias = f"r{idx}"
        node = data.get(alias)
        if not isinstance(node, dict) or node.get("isFork") or node.get("isArchived"):
            pages.append(RepoPage(alias=alias, skipped=True, authors_by_day={}, has_next_page=False, end_cursor=None))
            continue
        ref = node.get("defaultBranchRef")
        target = ref.get("target") if isinstance(ref, dict) else None
        history = target.get("history") if isinstance(target, dict) else None
        if not isinstance(history, dict):
            pages.append(RepoPage(alias=alias, skipped=False, authors_by_day={}, has_next_page=False, end_cursor=None))
            continue
        pinfo = history.get("pageInfo") if isinstance(history.get("pageInfo"), dict) else {}
        has_next = bool(pinfo.get("hasNextPage"))
        cursor = pinfo.get("endCursor") if isinstance(pinfo.get("endCursor"), str) else None
        authors_by_day: dict[date, set[str]] = {}
        for commit in history.get("nodes") or ():
            if not isinstance(commit, dict):
                continue
            raw_dt = commit.get("committedDate")
            if not isinstance(raw_dt, str):
                continue
            try:
                dt = datetime.fromisoformat(raw_dt.replace("Z", "+00:00")).astimezone(timezone.utc)
            except ValueError:
                continue
            author = commit.get("author")
            user = author.get("user") if isinstance(author, dict) else None
            login = user.get("login") if isinstance(user, dict) else None
            if not is_human_login(login):
                continue
            authors_by_day.setdefault(dt.date(), set()).add(str(login).strip().lower())
        pages.append(
            RepoPage(
                alias=alias,
                skipped=False,
                authors_by_day=authors_by_day,
                has_next_page=has_next,
                end_cursor=cursor,
            )
        )
    return pages, rl, rate_limited


def rolling_28d_authors(
    authors_by_day: Mapping[date, set[str]],
    target_days: Iterable[date],
) -> dict[date, int]:
    """For each target day D, return distinct human authors across `[D - 27 days, D]` inclusive."""
    out: dict[date, int] = {}
    for d in target_days:
        start = d - timedelta(days=WINDOW_DAYS - 1)
        union: set[str] = set()
        for cday, logins in authors_by_day.items():
            if start <= cday <= d:
                union.update(logins)
        out[d] = len(union)
    return out
