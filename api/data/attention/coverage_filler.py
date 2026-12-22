"""Automatic per-coin source mappings (owner 21-12-26: "all universe coins must have all v4 data", "it should go
automatically").

Every coin's GitHub repos and DEX contracts come from CoinGecko's coin detail, which the enrichment step already
fetches into `dex_platforms.json`. They are written straight into the approved `coin_metadata.json` overlay, with
no Telegram card:

- repos: the `owner/name` GitHub links CoinGecko lists (an org-only link names no repo and is not kept). An empty
  list records "checked, CoinGecko lists none", so the coverage table can say the data does not exist.
- contracts: only those `dex_contracts.build_proposal` verifies (a DexScreener pool with at least $50k liquidity
  whose price matches the coin's reference price), the same check the owner's card showed.

Entries keep `origin: "coingecko"` and `verified: false` (the overlay schema); an owner-confirmed class or an
earlier provenance on an entry is never changed. All writes go through `ov.apply_all` (validated, atomic).
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from datetime import date, datetime, timezone

from api.data.attention import gh_parse, llm_onboarding_overlay as ov, onboarding_store

AUTO_PREFIX = "auto-cg-"


def _entries(doc: Mapping | None) -> dict[str, dict]:
    raw = doc.get("entries") if isinstance(doc, Mapping) else None
    return copy.deepcopy(dict(raw)) if isinstance(raw, Mapping) else {}


def repo_urls(urls) -> list[str]:
    """CoinGecko GitHub links that name one repository, as canonical https URLs, de-duplicated, capped."""
    out: list[str] = []
    for u in urls or ():
        if not isinstance(u, str):
            continue
        s = u.strip()
        low = s.lower()
        for pre in ("https://www.github.com/", "http://www.github.com/", "https://github.com/", "http://github.com/"):
            if low.startswith(pre):
                s = "https://github.com/" + "/".join(s[len(pre):].strip("/").split("/")[:2])   # drop /tree/... paths
                break
        parts = gh_parse.split_repo(s)
        if parts is None:
            continue
        url = f"https://github.com/{parts[0]}/{parts[1]}"
        if url.lower() not in {x.lower() for x in out}:
            out.append(url)
        if len(out) >= ov.MAX_REPOS:
            break
    return out


def merged_repos_doc(current: Mapping | None, platforms_doc: Mapping | None, *, today: date,
                     decided_at: str) -> tuple[dict | None, int]:
    """`coin_metadata.json` with repos for every unique coin in `platforms_doc` that has none recorded yet.

    Returns (doc, changed); doc is None when nothing changes."""
    coins = platforms_doc.get("coins") if isinstance(platforms_doc, Mapping) else None
    if not isinstance(coins, Mapping):
        return None, 0
    by_sym: dict[str, list[str]] = {}
    for cid, info in coins.items():
        if isinstance(info, Mapping) and info.get("symbol"):
            by_sym.setdefault(str(info["symbol"]).strip().upper(), []).append(str(cid))
    entries = _entries(current)
    pid = f"{AUTO_PREFIX}{today.strftime('%Y%m%d')}"
    changed = 0
    for sym, cids in sorted(by_sym.items()):
        if len(cids) != 1:
            continue                                   # two coins share the ticker: never guess
        info = coins[cids[0]]
        if "repos" not in info:
            continue                                   # fetched before repos were kept: not checked yet
        entry = entries.get(sym)
        if isinstance(entry, Mapping) and "repos" in entry:
            continue
        if isinstance(entry, Mapping) and entry.get("coin_id") not in (None, cids[0]):
            continue                                   # the entry names another coin: leave it alone
        urls = repo_urls(info.get("repos"))
        if info.get("repos") and not urls:
            continue                                   # links exist but name no repository (org page): not "none"
        new = dict(entry or {"coin_id": cids[0], "proposal_id": pid, "decided_at": decided_at[:40]})
        new["repos"] = [{"url": u, "origin": "coingecko", "verified": False} for u in urls]
        entries[sym] = new
        changed += 1
    if not changed:
        return None, 0
    return {"schema": ov.SCHEMAS[ov.COIN_METADATA], "entries": entries}, changed


def fill_repos(today: date, now: datetime | None = None) -> str:
    """Write missing repos from `dex_platforms.json` into `coin_metadata.json`. One fixed token, never raises."""
    try:
        from api.data.attention import dex_contracts
        stamp = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()
        doc, n = merged_repos_doc(ov.read_approved(ov.COIN_METADATA),
                                  onboarding_store.read_json(dex_contracts.DEX_PLATFORMS_FILE),
                                  today=today, decided_at=stamp)
        if doc is None:
            return "repos=0"
        res = ov.apply_all({ov.COIN_METADATA: doc})
        return f"repos={n}" if getattr(res, "ok", False) else "repos=refused"
    except Exception as exc:  # noqa: BLE001 - a mapping failure never breaks the enrichment step
        return f"repos=unavailable-{type(exc).__name__}"


def apply_contracts(proposal: Mapping, now: datetime) -> str:
    """Write a verified `dex_contracts.build_proposal` batch into `coin_metadata.json` (no card). Fixed token."""
    from api.data.attention import dex_contracts
    stamp = now.astimezone(timezone.utc).isoformat()
    merged = dex_contracts.merged_metadata_doc(ov.read_approved(ov.COIN_METADATA), proposal, decided_at=stamp)
    res = ov.apply_all({ov.COIN_METADATA: merged})
    return "applied" if getattr(res, "ok", False) else "refused"
