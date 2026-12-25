"""GitHub GraphQL developer activity collector for `github_dev_ev` (P2, D2-3, D2-4, D2-9).

Reads token from `NARRATIVE_GITHUB_TOKEN` (set only for this step by the night voices runner),
never logs or stores it. Counts distinct human commit authors over the 28 days ending D on
each coin's approved repos from `coin_metadata.json`.

Organisation fallback (owner 25-12-26 "keep optimizing" until every coin has data): a coin whose CoinGecko GitHub
link names only an organisation (BNB, POL, SHIB, CAKE, JUP...), or whose approved repos gave no data in the last
`STALE_DAYS` days (an old or archived repo, as for AAVE, UNI, ATOM), also reads the `ORG_TOP_REPOS` most recently
pushed public, non-fork, non-archived repos of those owners. The owner's list is cached for `ORG_RECHECK_DAYS` days
in the onboarding root's `github_org_repos.json`. Coins whose repos give data are never changed.
"""

from __future__ import annotations

import json
import os
import re
import time
from collections.abc import Callable, Iterable, Mapping
from datetime import date, datetime, timedelta, timezone

import httpx

from api.data.attention import (
    gh_parse,
    llm_onboarding_overlay as ov,
    source_halt,
    store,
    web_evidence,
)
from api.data.pair_trading import budget, sources as pt_sources

STORE_NAME = "github_dev_ev"
SOURCE_ID = "github-graphql"
BUDGET_HOST = "github_graphql"
HALT_SOURCE = "github_graphql"
ENV_KEY = "NARRATIVE_GITHUB_TOKEN"
METHOD = "github-graphql-28d"
PROVIDER = "github"
GRAPHQL_URL = "https://api.github.com/graphql"
USER_AGENT = "my-site-github-dev/1.0 (+https://github.com/jamiroV-code/psychic-train)"
MAX_PAGES = 3
FIRST_RUN_MAX_PAGES = 10
TIME_BUDGET_S = 300.0
REQUEST_TIMEOUT_S = 20.0
BACKFILL_DAYS = 27
ORG_TOP_REPOS = 3
ORG_MAX_OWNERS = 2
ORG_RECHECK_DAYS = 14
ORGS_PER_QUERY = 10
_LOGIN_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")


def _approved_repos() -> dict[str, list[tuple[str, str]]]:
    doc = ov.read_approved("coin_metadata.json")
    if not isinstance(doc, dict):
        return {}
    entries = doc.get("entries")
    if not isinstance(entries, dict):
        return {}
    out: dict[str, list[tuple[str, str]]] = {}
    for sym, entry in entries.items():
        if not isinstance(entry, dict):
            continue
        repos: list[tuple[str, str]] = []
        for slug in entry.get("repos") or ():
            pair = gh_parse.split_repo(slug)
            if pair is not None and pair not in repos:
                repos.append(pair)
        if repos:
            out[str(sym).strip().upper()] = repos
    return out


def org_login(url: object) -> str | None:
    """The owner login of a GitHub link that names no repository (`https://github.com/bnb-chain`), else None."""
    s = str(url or "").strip()
    low = s.lower()
    for pre in ("https://www.github.com/", "http://www.github.com/", "https://github.com/", "http://github.com/"):
        if low.startswith(pre):
            parts = [p for p in s[len(pre):].split("?")[0].split("#")[0].split("/") if p]
            if len(parts) == 1 and _LOGIN_RE.fullmatch(parts[0]):
                return parts[0]
            return None
    return None


def _org_links() -> dict[str, list[str]]:
    """symbol -> owner logins from CoinGecko's org-only GitHub links (`dex_platforms.json`); shared tickers skipped."""
    from api.data.attention import dex_contracts, onboarding_store

    doc = onboarding_store.read_json(dex_contracts.DEX_PLATFORMS_FILE)
    coins = doc.get("coins") if isinstance(doc, Mapping) else None
    if not isinstance(coins, Mapping):
        return {}
    by_sym: dict[str, list[Mapping]] = {}
    for info in coins.values():
        if isinstance(info, Mapping) and info.get("symbol"):
            by_sym.setdefault(str(info["symbol"]).strip().upper(), []).append(info)
    out: dict[str, list[str]] = {}
    for sym, infos in by_sym.items():
        if len(infos) != 1:
            continue
        logins = list(dict.fromkeys(x for x in map(org_login, infos[0].get("repos") or ()) if x))
        if logins:
            out[sym] = logins
    return out


ORG_CACHE_FILE = "github_org_repos.json"


def _read_org_cache() -> dict:
    from api.data.attention import onboarding_store

    return onboarding_store.read_json(ORG_CACHE_FILE) or {}


def _org_cache_fresh(entry: object, today: date) -> bool:
    if not isinstance(entry, dict) or not isinstance(entry.get("repos"), list):
        return False
    try:
        return (today - date.fromisoformat(str(entry.get("checked")))).days < ORG_RECHECK_DAYS
    except ValueError:
        return False


def _org_query(logins: list[str]) -> str:
    parts = ["query {", "  rateLimit { cost remaining resetAt }"]
    for idx, login in enumerate(logins):
        parts.append(
            f"  o{idx}: repositoryOwner(login: {json.dumps(login)}) {{ repositories(first: {ORG_TOP_REPOS + 3},"
            " isFork: false, privacy: PUBLIC, ownerAffiliations: OWNER,"
            " orderBy: {field: PUSHED_AT, direction: DESC}) { nodes { nameWithOwner isArchived } } }"
        )
    parts.append("}")
    return "\n".join(parts)


def _resolve_orgs(
    logins: list[str], *, today: date, client: httpx.Client, tok: str, clk: Callable[[], float],
    sleep: Callable[[float], None], deadline: float, now_utc: datetime,
) -> tuple[dict[str, list[tuple[str, str]]], str | None]:
    """owner login -> its most recently pushed live repos, from the cache or one aliased query per 10 owners."""
    saved = _read_org_cache()
    out: dict[str, list[tuple[str, str]]] = {}
    todo: list[str] = []
    for login in dict.fromkeys(logins):
        entry = saved.get(login.lower())
        if _org_cache_fresh(entry, today):
            out[login] = [p for p in map(gh_parse.split_repo, entry["repos"]) if p]
        else:
            todo.append(login)
    changed = False
    for i in range(0, len(todo), ORGS_PER_QUERY):
        if clk() >= deadline:
            break
        chunk = todo[i : i + ORGS_PER_QUERY]
        grant = budget.acquire(BUDGET_HOST, 1, caller="github_dev", timeout_s=5.0, clock=clk, sleep=sleep)
        if isinstance(grant, budget.Refused):
            break
        try:
            resp = client.post(GRAPHQL_URL, json={"query": _org_query(chunk)},
                               headers={"User-Agent": USER_AGENT, "Authorization": f"bearer {tok}"},
                               timeout=REQUEST_TIMEOUT_S)
        except httpx.HTTPError:
            continue
        budget.report(BUDGET_HOST, used_weight_header=None, status=resp.status_code, clock=clk)
        if resp.status_code == 401:
            return out, "skipped key"
        if resp.status_code in (418, 429) or (resp.status_code == 403 and _is_rate_limit_403(resp)):
            reason = f"http-{resp.status_code}"
            source_halt.halt(HALT_SOURCE, now_utc, reason=reason)
            return out, f"halted {reason}"
        if resp.status_code != 200:
            continue
        try:
            data = resp.json().get("data")
        except (ValueError, AttributeError):
            continue
        if not isinstance(data, dict):
            continue
        for idx, login in enumerate(chunk):
            node = data.get(f"o{idx}")
            nodes = ((node or {}).get("repositories") or {}).get("nodes") if isinstance(node, dict) else None
            repos = [str(n["nameWithOwner"]) for n in (nodes or [])
                     if isinstance(n, dict) and not n.get("isArchived") and isinstance(n.get("nameWithOwner"), str)
                     and gh_parse.split_repo(n["nameWithOwner"])][:ORG_TOP_REPOS]
            saved[login.lower()] = {"checked": today.isoformat(), "repos": repos}  # [] = no live repos: a fact
            out[login] = [p for p in map(gh_parse.split_repo, repos) if p]
            changed = True
    if changed:
        from api.data.attention import onboarding_store

        onboarding_store.write_json(ORG_CACHE_FILE, saved)
    return out, None


def _is_rate_limit_403(resp: httpx.Response) -> bool:
    if resp.headers.get("X-RateLimit-Remaining") == "0":
        return True
    try:
        body = resp.json()
        msg = str(body.get("message") or "").lower() if isinstance(body, dict) else ""
    except ValueError:
        msg = ""
    return "rate limit" in msg or "abuse" in msg


def _fetch_repos(
    repos: list[tuple[str, str]],
    *,
    since_day: date,
    until_day: date,
    max_pages: int,
    client: httpx.Client,
    tok: str,
    clk: Callable[[], float],
    sleep: Callable[[float], None],
    deadline: float,
    now_utc: datetime,
) -> tuple[dict[tuple[str, str], dict[date, set[str]]], set[tuple[str, str]], str | None]:
    repo_authors: dict[tuple[str, str], dict[date, set[str]]] = {r: {} for r in repos}
    repo_incomplete: set[tuple[str, str]] = set()
    pending: dict[tuple[str, str], str | None] = {r: None for r in repos}

    for _page_num in range(max_pages):
        if not pending:
            break
        batch_list = list(pending.items())
        next_pending: dict[tuple[str, str], str | None] = {}
        for i in range(0, len(batch_list), gh_parse.REPOS_PER_QUERY):
            if clk() >= deadline:
                for pair, _ in batch_list[i:]:
                    repo_incomplete.add(pair)
                break
            chunk = batch_list[i : i + gh_parse.REPOS_PER_QUERY]
            grant = budget.acquire(BUDGET_HOST, 1, caller="github_dev", timeout_s=5.0, clock=clk, sleep=sleep)
            if isinstance(grant, budget.Refused):
                return repo_authors, repo_incomplete, "halted budget"

            query = gh_parse.build_batch_query(
                [(o, n, cur) for (o, n), cur in chunk],
                since_day=since_day,
                until_day=until_day,
            )
            try:
                resp = client.post(
                    GRAPHQL_URL,
                    json={"query": query},
                    headers={
                        "User-Agent": USER_AGENT,
                        "Authorization": f"bearer {tok}",
                    },
                    timeout=REQUEST_TIMEOUT_S,
                )
            except httpx.HTTPError:
                for pair, _ in chunk:
                    repo_incomplete.add(pair)
                continue

            budget.report(BUDGET_HOST, used_weight_header=None, status=resp.status_code, clock=clk)
            if resp.status_code == 401:
                return repo_authors, repo_incomplete, "skipped key"
            if resp.status_code in (418, 429) or (resp.status_code == 403 and _is_rate_limit_403(resp)):
                reason = f"http-{resp.status_code}"
                source_halt.halt(HALT_SOURCE, now_utc, reason=reason)
                return repo_authors, repo_incomplete, f"halted {reason}"
            if resp.status_code != 200:
                for pair, _ in chunk:
                    repo_incomplete.add(pair)
                continue

            try:
                payload = resp.json()
            except ValueError:
                for pair, _ in chunk:
                    repo_incomplete.add(pair)
                continue

            pages, rl, rl_err = gh_parse.parse_batch_response(payload, len(chunk))
            if rl_err or (rl is not None and rl.remaining <= 10):
                source_halt.halt(HALT_SOURCE, now_utc, reason="rate-limit")
                return repo_authors, repo_incomplete, "halted rate-limit"

            for (pair, _), page in zip(chunk, pages):
                if page.skipped:
                    continue
                dest = repo_authors[pair]
                for cday, logins in page.authors_by_day.items():
                    dest.setdefault(cday, set()).update(logins)
                if page.has_next_page and page.end_cursor:
                    next_pending[pair] = page.end_cursor
                elif page.has_next_page:
                    repo_incomplete.add(pair)
        pending = next_pending

    for pair in pending:
        repo_incomplete.add(pair)
    return repo_authors, repo_incomplete, None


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
    """Collect 28-day distinct human commit authors into `github_dev_ev`. Returns fixed-token status."""
    now_utc = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    clk = clock or time.time

    if universe_counts is None or len(universe_counts) == 0:
        return "skipped no-universe"
    if not pt_sources.permits(SOURCE_ID, "collect"):
        return "skipped unapproved"
    tok = os.environ.get(ENV_KEY, "").strip()
    if not tok:
        return "skipped key"

    halted, hreason = source_halt.is_halted(HALT_SOURCE, now_utc)
    if halted:
        return f"halted {hreason or 'rate-limit'}"

    repo_map = _approved_repos()
    org_links = _org_links()
    yesterday = today - timedelta(days=1)
    deadline = clk() + TIME_BUDGET_S

    uniq = list(dict.fromkeys(str(s).strip().upper() for s in symbols if str(s).strip()))
    eligible: list[tuple[str, list[tuple[str, str]], bool]] = []
    org_only: list[tuple[str, list[str], bool]] = []
    na_count = 0
    for sym in uniq:
        if universe_counts.get(sym, 0) > 1:
            continue
        repos = repo_map.get(sym)
        existing = store.read_points(STORE_NAME, sym)
        if any(d == yesterday for d, _ in existing):   # hourly night passes: the coin's day is already written
            continue
        first_run = len(existing) == 0
        if repos:
            eligible.append((sym, list(repos), first_run))
        elif org_links.get(sym):
            org_only.append((sym, org_links[sym][:ORG_MAX_OWNERS], first_run))
        else:
            na_count += 1

    if not eligible and not org_only:
        return f"ok coins=0 written=0 na={na_count}"

    # Determine the earliest day needed across all coins (first-run coins need 27+27 days).
    any_first = any(fr for _, _, fr in eligible) or any(fr for _, _, fr in org_only)
    plain_since = yesterday - timedelta(days=gh_parse.WINDOW_DAYS - 1)
    since_day = yesterday - timedelta(days=BACKFILL_DAYS + gh_parse.WINDOW_DAYS - 1) if any_first else plain_since
    max_pages = FIRST_RUN_MAX_PAGES if any_first else MAX_PAGES
    fetch = dict(since_day=since_day, until_day=yesterday, max_pages=max_pages, client=client, tok=tok, clk=clk,
                 sleep=sleep, deadline=deadline, now_utc=now_utc)

    all_repos = list(dict.fromkeys(pair for _, repos, _ in eligible for pair in repos))
    repo_authors, repo_incomplete, stop_msg = _fetch_repos(all_repos, **fetch) if all_repos else ({}, set(), None)
    if stop_msg:
        return stop_msg

    # Organisation fallback: coins whose own repos gave no author at all in the window (old or archived repos),
    # and coins whose CoinGecko link names only an organisation.
    fallback_owners: dict[str, list[str]] = {}
    for sym, repos, _ in eligible:
        if any(pair in repo_incomplete for pair in repos):
            continue
        if any(repo_authors.get(pair) for pair in repos):
            continue                                    # the coin's own repos give data: never changed
        owners = list(dict.fromkeys([o for o, _ in repos] + org_links.get(sym, [])))[:ORG_MAX_OWNERS]
        fallback_owners[sym] = owners
    for sym, owners, _ in org_only:
        fallback_owners[sym] = owners
    if fallback_owners:
        org_repos, org_stop = _resolve_orgs([o for ow in fallback_owners.values() for o in ow], today=today,
                                            client=client, tok=tok, clk=clk, sleep=sleep, deadline=deadline,
                                            now_utc=now_utc)
        if org_stop:
            return org_stop
        added: dict[str, list[tuple[str, str]]] = {}
        for sym, owners in fallback_owners.items():
            extra = [pair for o in owners for pair in org_repos.get(o, [])]
            if extra:
                added[sym] = list(dict.fromkeys(extra))
        new_pairs = [p for p in dict.fromkeys(p for ps in added.values() for p in ps) if p not in repo_authors]
        if new_pairs:
            more_authors, more_incomplete, stop_msg = _fetch_repos(new_pairs, **fetch)
            if stop_msg:
                return stop_msg
            repo_authors.update(more_authors)
            repo_incomplete |= more_incomplete
        firsts = {sym: fr for sym, _, fr in org_only}
        merged_eligible = []
        for sym, repos, fr in eligible:
            extra = [p for p in added.get(sym, []) if p not in repos]
            merged_eligible.append((sym, (repos + extra)[: max(len(repos), ov.MAX_REPOS)], fr))
        for sym, _, _ in org_only:
            if added.get(sym):
                merged_eligible.append((sym, added[sym][: ov.MAX_REPOS], firsts[sym]))
            else:
                na_count += 1
        eligible = merged_eligible

    # S-1 fallback: retry incomplete first-run coins on the plain 28-day window (no backfill).
    fallback_authors: dict[tuple[str, str], dict[date, set[str]]] = {}
    fallback_incomplete: set[tuple[str, str]] = set()
    fallback_syms: set[str] = set()
    if any_first:
        fb_repos: list[tuple[str, str]] = []
        fb_seen: set[tuple[str, str]] = set()
        for sym, repos, first_run in eligible:
            if first_run and any(pair in repo_incomplete for pair in repos):
                fallback_syms.add(sym)
                for pair in repos:
                    if pair not in fb_seen:
                        fb_seen.add(pair)
                        fb_repos.append(pair)
        if fb_repos:
            fallback_authors, fallback_incomplete, fb_stop = _fetch_repos(
                fb_repos,
                since_day=plain_since,
                until_day=yesterday,
                max_pages=FIRST_RUN_MAX_PAGES,
                client=client,
                tok=tok,
                clk=clk,
                sleep=sleep,
                deadline=deadline,
                now_utc=now_utc,
            )
            if fb_stop:
                return fb_stop

    written = 0
    coins_written = 0
    partial_skipped = 0
    for sym, repos, first_run in eligible:
        used_fallback = sym in fallback_syms
        if used_fallback:
            if any(pair in fallback_incomplete for pair in repos):
                partial_skipped += 1
                continue
            source_map = fallback_authors
            target_days = [yesterday]
        else:
            if any(pair in repo_incomplete for pair in repos):
                partial_skipped += 1
                continue
            source_map = repo_authors
            target_days = (
                [yesterday - timedelta(days=k) for k in range(BACKFILL_DAYS, -1, -1)]
                if first_run
                else [yesterday]
            )
        merged: dict[date, set[str]] = {}
        for pair in repos:
            for cday, logins in source_map.get(pair, {}).items():
                merged.setdefault(cday, set()).update(logins)

        counts = gh_parse.rolling_28d_authors(merged, target_days)
        rows = [
            (d, float(val), d < yesterday, PROVIDER, {})
            for d, val in sorted(counts.items())
            if val > 0
        ]
        if rows:
            w = web_evidence.commit_points(STORE_NAME, sym, rows, now=now_utc, method=METHOD, positive=True)
            written += w
            if w > 0:
                coins_written += 1

    return f"ok coins={coins_written} written={written} na={na_count} partial={partial_skipped}"
