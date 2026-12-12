"""Deterministic checks after the model (B4: V1-V15). Pure: every fact about the site comes in through a context.

A model answer is never trusted: ids must be allowed, quotes must be found verbatim in the stored evidence pack, Trends
and Wikipedia names must pass the site's own checks, and anything the owner already decided is dropped (FR-18). The
result says whether the proposal can be sent, which parts were dropped and why, and the Trends state that decides
between `sent` and `held` (V6).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

from api.data.attention import trends_keywords as tk
from api.data.attention.llm_client import schema_errors
from api.data.attention.llm_onboarding_evidence import source_texts
from api.data.attention.llm_onboarding_prompts import (COIN_SCHEMA_ID, DEFINITION_SCHEMA_ID, KEYWORD_SCHEMA_ID,
                                                       coin_schema, definition_schema, keyword_schema)
from api.data.attention.onboarding_resolver import title_key, wiki_verdict
from api.data.attention.onboarding_settings import CLASSES
from api.data.attention.onboarding_store import _UNSAFE
from api.data.attention.trends_candidates import QUALIFIERS
from api.data.attention.web_queries import SUBREDDIT_RE

QUOTE_MAX = 300
QUOTE_MIN = 20
NAME_MAX = 60
DEFINITION_MAX = 200
DEFINITION_MIN = 20
MAX_SECONDARIES = 2
CONFIRMED = ("use-term", "use-topic")


@dataclass
class Validation:
    ok: bool
    reasons: list[str] = field(default_factory=list)       # why the proposal is invalid (empty when ok)
    passed: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    dropped_parts: list[str] = field(default_factory=list)
    trends_state: str = "none"                              # confirmed | held | owner | none
    trends_verdict: str | None = None
    proposal: dict | None = None                           # the cleaned, applicable proposal


@dataclass
class CoinContext:
    symbol: str
    coingecko_id: str
    name: str
    allowed_ids: list[str]                 # merged Discovery ids WITH an approved definition, owner-file order
    placed: set[str]                       # merged view (owner + approved)
    site_class: str
    hint_ids: set[str]
    keywords: tk.KeywordMap | None         # merged keyword map (owner + approved + overlay)
    owner_trends: set[str]                 # symbols the owner keyword file lists
    wiki_titles: dict[str, str]            # merged symbol -> title (owner + approved + overlay)
    owner_wiki: set[str]                   # symbols the owner wiki file lists
    wiki_page: Callable[[str], dict | None] = lambda title: None
    trends_verdict: Callable[[str, str, str], str] = lambda symbol, kind, value: "untested"
    wiki_state: Callable[[str], str] = lambda title: "ok"


def _norm(text: str) -> str:
    return " ".join(str(text).split()).casefold()


_TRAILING = " \t\r\n.,;:!?\"'’”)]"


def _quote_core(text: str) -> str:
    """Whitespace/case-normalised, with trailing punctuation and whitespace dropped (owner decision 07-12-26)."""
    return _norm(text).rstrip(_TRAILING).lstrip(" \"'‘“([")


def _unsafe_strings(v) -> bool:
    if isinstance(v, str):
        return bool(_UNSAFE.search(v))
    if isinstance(v, dict):
        return any(_unsafe_strings(x) for x in v.values())
    if isinstance(v, list):
        return any(_unsafe_strings(x) for x in v)
    return False


def quote_ok(quote, source_text: str) -> bool:
    if not isinstance(quote, str) or not QUOTE_MIN <= len(quote.strip()) <= QUOTE_MAX:
        return False
    core = _quote_core(quote)
    return len(core) >= QUOTE_MIN and core in _norm(source_text)


def _evidence_ok(evidence, texts: dict[str, str]) -> bool:
    """At least one quote and every quote found verbatim in its named source (V4)."""
    return bool(evidence) and all(quote_ok(e.get("quote"), texts.get(e.get("source"), "")) for e in evidence)


def needs_qualifier(symbol: str, name: str, ctx_ambiguous: bool, model_says_ambiguous: bool) -> bool:
    letters = re.sub(r"[^A-Za-z]", "", name or "")
    return ctx_ambiguous or model_says_ambiguous or len(letters) < 5


def has_qualifier(term: str) -> bool:
    words = set(_norm(term).split())
    return any(q in words for q in QUALIFIERS)


def trends_static(symbol: str, name: str, gt: dict, km: tk.KeywordMap | None) -> str | None:
    """V6 static half: None when the value passes, else the reason."""
    kind, value = gt.get("kind"), gt.get("value")
    if kind == "topic" and not tk.is_valid_topic(value):
        return "trends topic is not valid"
    if kind == "term" and not tk.is_valid_term(value):
        return "trends term is not valid"
    ambiguous = km is not None and symbol in km.ambiguous
    if kind == "term" and needs_qualifier(symbol, name, ambiguous, bool(gt.get("ambiguous_name"))) \
            and not has_qualifier(value):
        return "trends term needs a qualifier word (T160)"
    for other, e in (km.entries.items() if km else ()):
        if other == symbol:
            continue
        if (kind == "topic" and e.get("topic") == value) or (
                kind == "term" and isinstance(e.get("term"), str) and e["term"].casefold() == value.casefold()):
            return "trends value already used by another coin"
    return None


def validate_coin(answer, pack: dict, ctx: CoinContext) -> Validation:
    v = Validation(ok=False)
    # V1 schema + caps
    if not isinstance(answer, dict) or schema_errors(answer, coin_schema(ctx.allowed_ids or ["-"])):
        v.reasons.append("V1 schema")
        return v
    if _unsafe_strings(answer):
        v.reasons.append("V10 control or bidi characters")
        return v
    quotes = [e["quote"] for c in [answer["primary_narrative"], *answer["secondary_narratives"],
                                   answer["coin_class"]] for e in c["evidence"]]
    sugg = answer["new_narrative_suggestion"]
    if any(len(q) > QUOTE_MAX for q in quotes) or (sugg and (len(sugg["name"]) > NAME_MAX
                                                             or len(sugg["definition"]) > DEFINITION_MAX)) \
            or len(answer["google_trends"]["value"]) > NAME_MAX or len(answer["wikipedia_title"] or "") > 200:
        v.reasons.append("V1 oversize text")
        return v
    v.passed += ["V1", "V10"]
    # V2 identity
    if answer["symbol"] != ctx.symbol or answer["coingecko_id"] != ctx.coingecko_id:
        v.reasons.append("V2 identity")
        return v
    v.passed.append("V2")
    # V12 already placed
    if ctx.symbol in ctx.placed:
        v.reasons.append("V12 coin already placed")
        return v
    # V3 narratives
    prim = answer["primary_narrative"]["id"]
    allowed = set(ctx.allowed_ids)
    deduped, seen = [], {prim}
    for s in answer["secondary_narratives"]:
        if s["id"] in seen:
            v.flags.append(f"normalized: {'primary' if s['id'] == prim else 'duplicate'} {s['id']} removed from "
                           f"secondaries")
            continue
        seen.add(s["id"])
        deduped.append(s)
    answer = {**answer, "secondary_narratives": deduped}
    secs = [s["id"] for s in deduped]
    if prim not in allowed or any(s not in allowed for s in secs):
        v.reasons.append("V3 narrative without an approved definition")
        return v
    if len(secs) > MAX_SECONDARIES:
        v.reasons.append("V3 duplicate or too many narratives")
        return v
    v.passed.append("V3")
    # V4 evidence
    texts = source_texts(pack)
    if not _evidence_ok(answer["primary_narrative"]["evidence"], texts):
        v.reasons.append("V4 primary narrative evidence not found in the pack")
        return v
    kept_secs = []
    for s in answer["secondary_narratives"]:
        if _evidence_ok(s["evidence"], texts):
            kept_secs.append(s)
        else:
            v.dropped_parts.append(f"secondary {s['id']}: evidence not found")
    v.passed.append("V4")
    # V5 class
    cls = answer["coin_class"]["value"]
    class_value = None
    if cls not in CLASSES:
        v.dropped_parts.append("class: unknown value")
    elif not _evidence_ok(answer["coin_class"]["evidence"], texts):
        v.dropped_parts.append("class: evidence not found")
    else:
        class_value = cls
        v.flags.append("class-agrees" if cls == ctx.site_class else "class-disagrees")
    v.passed.append("V5")
    # V11 hint
    if ctx.hint_ids:
        v.flags.append("hint-agrees" if prim in ctx.hint_ids else "hint-disagrees")
    # V6 Trends
    gt = answer["google_trends"]
    trends = None
    if ctx.symbol in ctx.owner_trends:
        v.trends_state = "owner"
        v.dropped_parts.append("trends: owner already decided")
    elif ctx.keywords is not None and ctx.symbol in ctx.keywords.entries:
        v.trends_state = "decided"
        v.dropped_parts.append("trends: already decided")
    else:
        why = trends_static(ctx.symbol, ctx.name, gt, ctx.keywords)
        if why:
            v.trends_state, v.trends_verdict = "unconfirmed", "invalid"
            v.flags.append(f"trends-unconfirmed: {why}")
        else:
            verdict = ctx.trends_verdict(ctx.symbol, gt["kind"], gt["value"])
            v.trends_verdict = verdict
            v.trends_state = "confirmed" if verdict in CONFIRMED else "unconfirmed"
        trends = {"kind": gt["kind"], "value": gt["value"]}
    v.passed.append("V6")
    # V7 Wikipedia
    wiki = None
    title = answer["wikipedia_title"]
    if title:
        if ctx.symbol in ctx.owner_wiki or ctx.symbol in ctx.wiki_titles:
            v.dropped_parts.append("wikipedia: already decided")
        else:
            taken = {title_key(t): s for s, t in ctx.wiki_titles.items() if t}
            verdict = wiki_verdict(ctx.symbol, ctx.name or title, ctx.wiki_page(title), taken=taken,
                                   pageview_days=0, min_days=0, fetch_state=ctx.wiki_state(title))
            if verdict.action == "applied":
                wiki = verdict.value["title"]
                v.flags.append("wikipedia-ok")
            else:
                v.dropped_parts.append(f"wikipedia: {verdict.reason or verdict.action}")
    v.passed.append("V7")
    # V8 subreddit (info only)
    sub = answer["subreddit"]
    if sub is not None and not SUBREDDIT_RE.fullmatch(sub):
        v.dropped_parts.append("subreddit: invalid")
        sub = None
    v.passed += ["V8", "V9"]
    if answer["confidence"] == "low":
        v.flags.append("low-confidence")
    v.passed.append("V12")
    v.ok = True
    v.proposal = {
        "schema": COIN_SCHEMA_ID, "symbol": ctx.symbol, "coingecko_id": ctx.coingecko_id,
        "primary_narrative": answer["primary_narrative"], "secondary_narratives": kept_secs,
        "coin_class": {"value": class_value, "evidence": answer["coin_class"]["evidence"]} if class_value else None,
        "google_trends": {**trends, "ambiguous_name": bool(gt.get("ambiguous_name")),
                          "qualifier_reason": gt.get("qualifier_reason")} if trends else None,
        "wikipedia_title": wiki, "subreddit": sub, "confidence": answer["confidence"],
        "new_narrative_suggestion": sugg,
    }
    return v


def recheck_trends(symbol: str, name: str, trends: dict | None, ctx: CoinContext) -> str:
    """Re-run V6 for a stored proposal: confirmed | owner | decided | unconfirmed | none."""
    if not trends:
        return "none"
    if symbol in ctx.owner_trends:
        return "owner"
    if ctx.keywords is not None and symbol in ctx.keywords.entries:
        return "decided"
    if trends_static(symbol, name, trends, ctx.keywords):
        return "unconfirmed"
    return "confirmed" if ctx.trends_verdict(symbol, trends["kind"], trends["value"]) in CONFIRMED else "unconfirmed"


def recheck_wiki(symbol: str, name: str, title: str | None, ctx: CoinContext) -> tuple[str | None, str | None, list[str]]:
    """Re-run V7 for a stored proposal. Returns (kept_title, dropped_reason, flags)."""
    if not title:
        return None, None, []
    if symbol in ctx.owner_wiki or symbol in ctx.wiki_titles:
        return None, "wikipedia: already decided", []
    taken = {title_key(t): s for s, t in ctx.wiki_titles.items() if t}
    verdict = wiki_verdict(symbol, name or title, ctx.wiki_page(title), taken=taken,
                           pageview_days=0, min_days=0, fetch_state=ctx.wiki_state(title))
    if verdict.action == "applied":
        return verdict.value["title"], None, ["wikipedia-ok"]
    return None, f"wikipedia: {verdict.reason or verdict.action}", []


def recheck_for_apply(proposal: dict, narratives: list[str], ctx: CoinContext, *, picked: bool = False) -> list[str]:
    """V13: V3, V7 uniqueness and V12 against the files as they are now. Empty list = OK to apply."""
    fails = []
    if ctx.symbol in ctx.placed:
        fails.append("V12 coin already placed")
    allowed = set(ctx.allowed_ids)
    if not narratives or any(n not in allowed for n in narratives) or len(set(narratives)) != len(narratives) \
            or len(narratives) > 1 + MAX_SECONDARIES:
        fails.append("V3 narratives no longer allowed")
    title = proposal.get("wikipedia_title")
    if title and ctx.symbol not in ctx.owner_wiki:
        other = {title_key(t): s for s, t in ctx.wiki_titles.items() if t}.get(title_key(title))
        if other and other != ctx.symbol:
            fails.append("V7 wikipedia title now used by another coin")
    return fails


# --- definitions (V14) -------------------------------------------------------------------------------------------

def validate_definition(answer, pack: dict, *, all_symbols: set[str]) -> Validation:
    v = Validation(ok=False)
    nid = pack["narrative_id"]
    if not isinstance(answer, dict) or schema_errors(answer, definition_schema(nid)):
        v.reasons.append("V1 schema")
        return v
    if _unsafe_strings(answer):
        v.reasons.append("V10 control or bidi characters")
        return v
    if answer["narrative_id"] != nid:
        v.reasons.append("V2 identity")
        return v
    text = answer["definition"].strip()
    if "\n" in answer["definition"] or not DEFINITION_MIN <= len(text) <= DEFINITION_MAX:
        v.reasons.append("V14 definition must be one line of 20-200 characters")
        return v
    if text.upper().strip(" .") in all_symbols:
        v.reasons.append("V14 definition names a coin ticker")
        return v
    members = {m["symbol"]: m["description"] + " " + " ".join(m["categories"]) for m in pack["members"]}
    ev = answer["evidence"]
    if not ev or not all(quote_ok(e["quote"], members.get(e["symbol"], "")) for e in ev):
        v.reasons.append("V14 evidence quote not found in the pack")
        return v
    v.ok, v.passed = True, ["V1", "V2", "V10", "V14"]
    v.proposal = {"schema": DEFINITION_SCHEMA_ID, "narrative_id": nid, "definition": text, "evidence": ev}
    return v


# --- narrative keywords (V15) -------------------------------------------------------------------------------------

def validate_keyword(answer, pack: dict, *, owner_keywords: list[str], other_keywords: set[str]) -> Validation:
    """`owner_keywords`: the owner entry's keywords (non-empty = void); `other_keywords`: casefolded keywords of every
    other history narrative (owner or approved)."""
    v = Validation(ok=False)
    hid = pack["history_narrative_id"]
    if not isinstance(answer, dict) or schema_errors(answer, keyword_schema(hid)):
        v.reasons.append("V1 schema")
        return v
    if _unsafe_strings(answer):
        v.reasons.append("V10 control or bidi characters")
        return v
    if owner_keywords:
        v.reasons.append("V15 the owner entry already has keywords")
        return v
    words = answer["keywords"]
    if not 1 <= len(words) <= 2:
        v.reasons.append("V15 one or two keywords")
        return v
    for w in words:
        ok = tk.is_valid_topic(w["value"]) if w["kind"] == "topic" else tk.is_valid_term(w["value"])
        if not ok:
            v.reasons.append("V15 keyword fails the Trends term/topic check")
            return v
        if w["value"].casefold() in other_keywords:
            v.reasons.append("V15 keyword used by another narrative")
            return v
    if len({w["value"].casefold() for w in words}) != len(words):
        v.reasons.append("V15 duplicate keyword")
        return v
    v.ok, v.passed = True, ["V1", "V10", "V15"]
    v.proposal = {"schema": KEYWORD_SCHEMA_ID, "history_narrative_id": hid, "keywords": words}
    return v
