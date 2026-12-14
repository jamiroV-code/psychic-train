"""Impure alias-table loader over committed files and Slice B overlays (P0-1.7, Pin 6)."""
from __future__ import annotations

from api.data.attention import (
    coin_matcher,
    llm_onboarding_overlay as ov,
    onboarding_store,
    trends_keywords,
    web_queries,
)


def _safe_overlay(name: str) -> dict | None:
    try:
        return ov.read_approved(name)
    except Exception:  # noqa: BLE001 - corrupt overlay falls back to committed files
        return None


def load_alias_table() -> coin_matcher.AliasTable:
    try:
        q = web_queries.load_merged()
    except Exception:  # noqa: BLE001 - corrupt overlay falls back to committed files
        q = web_queries.load()
    ambiguous: set[str] = {s.upper() for s in getattr(q, "ambiguous", {}).get("reddit_web", ())}

    try:
        km, _ = trends_keywords.safe_load_merged()
    except Exception:  # noqa: BLE001 - corrupt overlay falls back to committed files
        km = trends_keywords.load()
    if km is not None:
        ambiguous.update(s.upper() for s in getattr(km, "ambiguous", ()))

    names_by_sym: dict[str, set[str]] = {}
    for sym, aliases in getattr(q, "coins", {}).items():
        s = sym.upper()
        names_by_sym.setdefault(s, {s}).update(str(a) for a in aliases if a)

    if km is not None:
        for sym, terms in getattr(km, "terms", {}).items():
            s = sym.upper()
            names_by_sym.setdefault(s, {s}).update(str(t) for t in terms if t)

    wiki_doc = _safe_overlay(ov.WIKI)
    if isinstance(wiki_doc, dict):
        for sym, val in (wiki_doc.get("entries") or {}).items():
            s = sym.upper()
            names_by_sym.setdefault(s, {s})
            if isinstance(val, dict) and isinstance(val.get("title"), str):
                names_by_sym[s].add(val["title"])

    disc_doc = _safe_overlay(ov.DISCOVERY)
    if isinstance(disc_doc, dict):
        for item in disc_doc.get("entries") or ():
            if isinstance(item, dict) and isinstance(item.get("symbol"), str):
                s = item["symbol"].upper()
                names_by_sym.setdefault(s, {s})

    meta_doc = _safe_overlay(ov.COIN_METADATA)
    if isinstance(meta_doc, dict):
        for sym, entry in (meta_doc.get("entries") or {}).items():
            s = sym.upper()
            names_by_sym.setdefault(s, {s})
            if isinstance(entry, dict) and isinstance(entry.get("name"), str):
                names_by_sym[s].add(entry["name"])

    watching: set[str] = set()
    try:
        ledger, _ = onboarding_store.read_ledger_cached()
        for entry in ((ledger or {}).get("coins") or {}).values():
            if isinstance(entry, dict) and entry.get("state") == "watching" and entry.get("symbol"):
                s = str(entry["symbol"]).upper()
                watching.add(s)
                names_by_sym.setdefault(s, {s})
    except Exception:  # noqa: BLE001 - unreadable ledger never breaks alias loading
        pass

    entries = [
        coin_matcher.AliasEntry(
            symbol=sym,
            names=tuple(sorted(names)),
            ambiguous=(sym in ambiguous),
            scored=(sym not in watching),
        )
        for sym, names in sorted(names_by_sym.items())
    ]
    return coin_matcher.AliasTable.from_entries(entries)
