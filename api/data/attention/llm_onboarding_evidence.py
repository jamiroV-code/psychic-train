"""Evidence packs: the ONLY data a model sees (FR-4, FR-20, FR-21, AC-2). Pure: callers fetch, this assembles.

Every pack is built from an allow-list of fields, capped to about 3K tokens (description trimmed first), hashed, and
checked for anything that must never leave the PC (local paths, URLs with keys, long secret-like tokens).
"""
from __future__ import annotations

import hashlib
import json
import re

from api.data.attention.onboarding_store import _UNSAFE

MAX_PACK_CHARS = 12_000           # ~3K tokens
DESCRIPTION_MAX = 1500
EXTRACT_MAX = 600
DEFINITION_MEMBERS = 5
COIN_FIELDS = ("symbol", "coingecko_id", "name", "coingecko", "wikipedia", "narratives", "hint", "site_class",
               "trends_candidates")
DEFINITION_FIELDS = ("narrative_id", "name", "members")
KEYWORD_FIELDS = ("history_narrative_id", "label", "definition", "candidates")
_FORBIDDEN = (re.compile(r"[A-Za-z]:\\"), re.compile(r"(?:^|\s)/(?:Users|home|var|tmp)/"),
              re.compile(r"bot[0-9]{4,}:"), re.compile(r"\b[A-Za-z0-9_-]{40,}\b"))


def _clean(text, cap: int) -> str:
    return " ".join(_UNSAFE.sub(" ", text).split())[:cap] if isinstance(text, str) else ""


def _cap(pack: dict, trim_path: tuple) -> dict:
    """Trim the named string field until the whole pack fits MAX_PACK_CHARS."""
    while len(json.dumps(pack, ensure_ascii=False)) > MAX_PACK_CHARS:
        node = pack
        for k in trim_path[:-1]:
            node = node[k]
        text = node[trim_path[-1]]
        if len(text) <= 100:
            break
        node[trim_path[-1]] = text[: max(100, len(text) - 500)]
    return pack


def build_coin_pack(symbol: str, coingecko_id: str, *, name: str, detail: dict | None, wiki: dict | None,
                    narratives: list[dict], hint: list[dict], site_class: str,
                    trends_candidates: list[str]) -> dict:
    """`narratives`: [{id, name, definition}] for narratives WITH an approved definition only."""
    detail = detail or {}
    pack = {
        "symbol": symbol,
        "coingecko_id": coingecko_id,
        "name": _clean(name, 60),
        "coingecko": {"description": _clean(detail.get("description"), DESCRIPTION_MAX),
                      "categories": [_clean(c, 80) for c in (detail.get("categories") or [])][:20]},
        "wikipedia": ({"title": _clean(wiki.get("canonical"), 200), "extract": _clean(wiki.get("extract"), EXTRACT_MAX)}
                      if wiki else None),
        "narratives": [{"id": n["id"], "name": _clean(n["name"], 60), "definition": _clean(n["definition"], 200)}
                       for n in narratives],
        "hint": [{"narrative": h.get("narrative"), "category": _clean(h.get("category"), 80)} for h in hint][:10],
        "site_class": site_class,
        "trends_candidates": [_clean(t, 40) for t in trends_candidates][:8],
    }
    return _cap(pack, ("coingecko", "description"))


def build_definition_pack(narrative_id: str, name: str, members: list[dict]) -> dict:
    """`members`: [{symbol, description, categories}] of current owner-file members; at most 5 are used."""
    pack = {"narrative_id": narrative_id, "name": _clean(name, 60),
            "members": [{"symbol": m["symbol"], "description": _clean(m.get("description"), 1200),
                         "categories": [_clean(c, 80) for c in (m.get("categories") or [])][:12]}
                        for m in members[:DEFINITION_MEMBERS]]}
    while len(json.dumps(pack, ensure_ascii=False)) > MAX_PACK_CHARS:
        longest = max(pack["members"], key=lambda m: len(m["description"]))
        if len(longest["description"]) <= 100:
            break
        longest["description"] = longest["description"][:-300]
    return pack


def build_keyword_pack(history_id: str, label: str, definition: str, candidates: list[str]) -> dict:
    return {"history_narrative_id": history_id, "label": _clean(label, 60), "definition": _clean(definition, 200),
            "candidates": [_clean(c, 40) for c in candidates][:10]}


def pack_sha256(pack: dict) -> str:
    return hashlib.sha256(json.dumps(pack, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                          .encode("utf-8")).hexdigest()


def forbidden_content(pack: dict) -> list[str]:
    """Strings in the pack that look like a local path, a bot token or a long secret (must be empty)."""
    hits: list[str] = []

    def walk(v):
        if isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
        elif isinstance(v, str):
            for rx in _FORBIDDEN:
                if rx.search(v):
                    hits.append(rx.pattern)
    walk(pack)
    return hits


def source_texts(pack: dict) -> dict[str, str]:
    """The text each quote `source` must be found in (coin packs)."""
    cg = pack.get("coingecko") or {}
    wiki = pack.get("wikipedia") or {}
    hint = " ".join(f"{h.get('narrative', '')} {h.get('category', '')}" for h in pack.get("hint") or [])
    return {"coingecko": cg.get("description", "") + " " + " ".join(cg.get("categories", [])),
            "wikipedia": wiki.get("extract", "") if wiki else "", "hint": hint}
