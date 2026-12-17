"""PC-local approved-choices files for LLM narrative onboarding (D-PLAN-3, FR-13, FR-18, FR-22, AC-24).

Root: `cache.data_root() / "llm_onboarding"` (outside the checkout on the PC, never committed by a workflow) with
`approved/` (read by the site loaders), `state/` (the bot's store) and `log/`. The owner's repo files always win:
the loaders merge these files only on their default-path call, after the owner file is validated, and every merge
here never raises. A file that fails validation is ignored in favour of the last valid copy seen in this process
(logged; `invalid_files()` lets the bot alert). Reads are keyed on (mtime, size), so an approval shows on the next
request with no restart. No subprocess, no network, no repository commands; all writes go through the cache atomic
helpers.
"""
from __future__ import annotations

import copy
import hashlib
import ipaddress
import json
import logging
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from api.data import cache

logger = logging.getLogger(__name__)

# Tests point this at an empty tmp dir (autouse fixture) so no test reads the owner's real approved files.
ROOT_OVERRIDE: Path | None = None

DISCOVERY = "discovery_placements.json"
HISTORY = "history_narratives.json"
COIN_METADATA = "coin_metadata.json"
PAIR_IDENTITY = "pair_identity.json"
TRENDS = "trends_keywords.json"
WIKI = "wiki_articles.json"
QUERIES = "attention_queries.json"
DEFINITIONS = "definitions.json"
TELEGRAM_CHANNELS = "telegram_channels.json"
NEWS_SOURCES = "news_sources.json"
YOUTUBE_CHANNELS = "youtube_channels.json"
FARCASTER_CHANNELS = "farcaster_channels.json"
FILES = (
    DEFINITIONS, DISCOVERY, HISTORY, COIN_METADATA, PAIR_IDENTITY, TRENDS, WIKI, QUERIES,
    TELEGRAM_CHANNELS, NEWS_SOURCES, YOUTUBE_CHANNELS, FARCASTER_CHANNELS,
)   # fixed apply order
SCHEMAS = {DISCOVERY: "llm-approved-discovery-v1", HISTORY: "llm-approved-history-v1",
           COIN_METADATA: "llm-approved-coin-metadata-v1", PAIR_IDENTITY: "llm-approved-pair-identity-v1",
           TRENDS: "llm-approved-trends-v1", WIKI: "llm-approved-wiki-v1", QUERIES: "llm-approved-queries-v1",
           DEFINITIONS: "llm-approved-definitions-v1",
           TELEGRAM_CHANNELS: "llm-approved-telegram-channels-v1",
           NEWS_SOURCES: "llm-approved-news-sources-v1",
           YOUTUBE_CHANNELS: "llm-approved-youtube-channels-v1",
           FARCASTER_CHANNELS: "llm-approved-farcaster-channels-v1"}
TG_HANDLE_RE = re.compile(r"[a-z0-9_]{4,32}")
TG_NICHE_RE = re.compile(r"[a-z0-9 -]{2,40}")
NEWS_ID_RE = re.compile(r"[a-z0-9-]{2,24}")
YT_CHANNEL_ID_RE = re.compile(r"UC[A-Za-z0-9_-]{10,40}")
FC_CHANNEL_ID_RE = re.compile(r"[a-z0-9_-]{2,40}")
TG_KINDS = frozenset({
    "news-wire", "research", "onchain", "trader", "defi",
    "memecoin", "airdrop", "ecosystem-community", "asia-desk", "aggregator",
})
TG_MAX_ENTRIES = 50
YT_MAX_ENTRIES = 80
FC_MAX_ENTRIES = 20
TG_KIND_CAPS = {"news-wire": 5, "aggregator": 20}
TG_DEFAULT_KIND_CAP = 20
NEWS_KIND_CAPS = {"rss": 15, "newsletter": 40, "discourse": 15}
MAX_BYTES = 1_000_000
MAX_BYTES_BY_FILE = {COIN_METADATA: 4_000_000, PAIR_IDENTITY: 4_000_000}
CLASS_VALUES = frozenset({"normal", "stablecoin", "wrapped_staked", "commodity_backed", "tokenized_fund"})
CLASS_KINDS = frozenset({"confirmed", "excluded"})
MAX_CONTRACTS = 12
MAX_REPOS = 8
TEXT_MAX = 200
SYMBOL_RE = re.compile(r"[A-Z0-9_]{1,24}")
ID_RE = re.compile(r"[a-z0-9-]{1,40}")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _max_bytes(name: str) -> int:
    return MAX_BYTES_BY_FILE.get(name, MAX_BYTES)

_lock = threading.Lock()
_seen: dict[str, tuple[tuple, dict | None]] = {}   # path -> ((mtime_ns, size), doc or None when invalid)
_last_good: dict[str, dict] = {}
_invalid: dict[str, str] = {}


def default_root() -> Path:
    return cache.data_root() / "llm_onboarding"


def root() -> Path:
    return ROOT_OVERRIDE if ROOT_OVERRIDE is not None else default_root()


def approved_dir() -> Path:
    return root() / "approved"


def approved_path(name: str) -> Path:
    if name not in FILES:
        raise ValueError("llm overlay: unknown approved file")
    return approved_dir() / name


def state_dir() -> Path:
    return root() / "state"


def log_dir() -> Path:
    return root() / "log"


def empty(name: str) -> dict:
    schema = SCHEMAS[name]
    if name == DISCOVERY:
        return {"schema": schema, "entries": []}
    if name == HISTORY:
        return {"schema": schema, "coins": {}, "keywords": {}, "provenance": {}}
    if name == DEFINITIONS:
        return {"schema": schema, "definitions": {}}
    return {"schema": schema, "entries": {}}


# --- validation ---------------------------------------------------------------------------------------------

def _text(v, limit: int = TEXT_MAX) -> bool:
    return isinstance(v, str) and bool(v.strip()) and len(v) <= limit and v.isprintable()


def _bad(what: str):
    raise ValueError(f"llm overlay: {what}")


def _check_keyed(doc: dict, value_ok) -> None:
    entries = doc.get("entries")
    if not isinstance(entries, dict):
        _bad("entries must be an object")
    for sym, e in entries.items():
        if not isinstance(sym, str) or not SYMBOL_RE.fullmatch(sym) or not value_ok(e):
            _bad("invalid entry")


def _trends_ok(e) -> bool:
    from api.data.attention import trends_keywords as tk
    if not isinstance(e, dict) or not _text(e.get("source")) or not isinstance(e.get("resolved_at"), str):
        return False
    core = {k: v for k, v in e.items() if k not in ("source", "resolved_at")}
    if "no-keyword" in core or ("approved" in core and core.get("approved") != core.get("term")):
        return False
    try:
        tk._check_entry("approved", core, anchor=False)
    except tk.KeywordFileError:
        return False
    return True


def _wiki_ok(e) -> bool:
    return (isinstance(e, dict) and set(e) == {"title", "source", "resolved_at"} and _text(e["title"])
            and _text(e["source"]) and isinstance(e["resolved_at"], str))


def _query_ok(e) -> bool:
    from api.data.attention import web_queries
    return (isinstance(e, dict) and set(e) == {"name", "cashtag_only", "source", "resolved_at"}
            and _text(e["source"]) and isinstance(e["resolved_at"], str)
            and web_queries.overlay_entry_ok("A", {"name": e["name"], "cashtag_only": e["cashtag_only"]}))


def _coin_metadata_ok(e) -> bool:
    from api.data.attention import coin_ledger
    if not isinstance(e, dict):
        return False
    allowed = {"coin_id", "proposal_id", "decided_at", "class", "defillama_slug", "contracts", "repos"}
    required = {"coin_id", "proposal_id", "decided_at"}
    if not required.issubset(e) or not set(e).issubset(allowed):
        return False
    if not isinstance(e["coin_id"], str) or not coin_ledger.ID_RE.fullmatch(e["coin_id"]):
        return False
    if not _text(e["proposal_id"], 40) or not _text(e["decided_at"], 40):
        return False
    cls = e.get("class")
    if cls is not None:
        if (not isinstance(cls, dict)
                or set(cls) != {"value", "kind", "reason", "decided_by", "decided_at"}
                or cls["value"] not in CLASS_VALUES
                or cls["kind"] not in CLASS_KINDS
                or not _text(cls["reason"])
                or cls["decided_by"] != "owner"
                or not _text(cls["decided_at"], 40)):
            return False
    slug = e.get("defillama_slug")
    if slug is not None and not _text(slug, 120):
        return False
    contracts = e.get("contracts", [])
    if not isinstance(contracts, list) or len(contracts) > MAX_CONTRACTS:
        return False
    for c in contracts:
        if (not isinstance(c, dict) or set(c) != {"chain", "address", "origin", "verified"}
                or not _text(c["chain"], 60) or not _text(c["address"], 128)
                or c["origin"] != "coingecko" or c["verified"] is not False):
            return False
    repos = e.get("repos", [])
    if not isinstance(repos, list) or len(repos) > MAX_REPOS:
        return False
    for r in repos:
        if (not isinstance(r, dict) or set(r) != {"url", "origin", "verified"}
                or not _text(r["url"], 200) or not r["url"].startswith("https://")
                or r["origin"] != "coingecko" or r["verified"] is not False):
            return False
    return True


def _check_pair_identity(doc: dict) -> None:
    from pydantic import ValidationError
    from api.data.attention import coin_ledger
    from api.data.pair_trading import sources
    from api.models.pair_trading.universe import Market

    entries = doc.get("entries")
    if not isinstance(entries, dict):
        _bad("entries must be an object")
    known = sources.load()
    for cid, e in entries.items():
        if not isinstance(cid, str) or not coin_ledger.ID_RE.fullmatch(cid):
            _bad("invalid pair identity coin id")
        if not isinstance(e, dict) or set(e) != {"symbol", "markets", "proposal_id", "decided_at"}:
            _bad("invalid pair identity entry")
        if (not isinstance(e["symbol"], str) or not SYMBOL_RE.fullmatch(e["symbol"])
                or not _text(e["proposal_id"], 40) or not _text(e["decided_at"], 40)
                or not isinstance(e["markets"], list)):
            _bad("invalid pair identity fields")
        for row in e["markets"]:
            if not isinstance(row, dict):
                _bad("invalid pair identity market")
            try:
                m = Market.model_validate(row)
            except ValidationError:
                _bad("invalid pair identity market")
            if m.status != "verified":
                _bad("pair identity market must be verified")
            if not m.evidence.method or not m.evidence.checked_at or not _text(m.evidence.ref, 500):
                _bad("pair identity market needs method, evidence and checked_at")
            if m.source_id not in known:
                _bad("pair identity market uses unknown source")


def _host_matches_terms(url_host: str, terms_host: str) -> bool:
    uh = url_host.lower().rstrip(".")
    th = terms_host.lower().rstrip(".")
    return bool(uh and th) and (uh == th or uh.endswith("." + th))


def _is_forbidden_host(host: str) -> bool:
    h = host.lower().rstrip(".")
    if not h or h == "localhost" or h.endswith((".local", ".internal")):
        return True
    try:
        ipaddress.ip_address(h)
        return True
    except ValueError:
        return False


def _check_telegram_channels(doc: dict) -> None:
    entries = doc.get("entries")
    if not isinstance(entries, dict):
        _bad("telegram channels entries must be a dict")
    if len(entries) > TG_MAX_ENTRIES:
        _bad("telegram channels exceeds max size")
    kind_counts: dict[str, int] = {}
    canaries = 0
    allowed_keys = {"label", "kind", "niche", "terms_host", "proposal_id", "decided_at", "canary"}
    required_keys = {"label", "kind", "niche", "terms_host", "proposal_id", "decided_at"}
    for handle, e in entries.items():
        if not isinstance(handle, str) or not TG_HANDLE_RE.fullmatch(handle):
            _bad("invalid telegram handle")
        if not isinstance(e, dict) or not required_keys.issubset(e) or not set(e).issubset(allowed_keys):
            _bad("invalid telegram entry keys")
        kind = e.get("kind")
        if not isinstance(kind, str) or kind not in TG_KINDS:
            _bad("disallowed telegram channel kind (xk)")
        if not _text(e["label"], 60):
            _bad("invalid telegram label")
        if not isinstance(e["niche"], str) or not TG_NICHE_RE.fullmatch(e["niche"]):
            _bad("invalid telegram niche")
        if e["terms_host"] != "telegram.org":
            _bad("telegram terms_host must be telegram.org")
        if not _text(e["proposal_id"], 40) or not _text(e["decided_at"], 40):
            _bad("invalid telegram provenance")
        if "canary" in e:
            if type(e["canary"]) is not bool:
                _bad("telegram canary must be bool")
            if e["canary"]:
                canaries += 1
        kind_counts[kind] = kind_counts.get(kind, 0) + 1
        cap = TG_KIND_CAPS.get(kind, TG_DEFAULT_KIND_CAP)
        if kind_counts[kind] > cap:
            _bad("telegram kind cap exceeded")
    if entries and not (2 <= canaries <= 3):
        _bad("telegram channels must have 2 to 3 canaries")


def _check_news_sources(doc: dict) -> None:
    entries = doc.get("entries")
    if not isinstance(entries, dict):
        _bad("news sources entries must be a dict")
    kind_counts: dict[str, int] = {}
    rss_canaries = 0
    allowed_keys = {"label", "kind", "niche", "url", "terms_host", "origin", "proposal_id", "decided_at", "canary"}
    required_keys = {"label", "kind", "niche", "url", "terms_host", "origin", "proposal_id", "decided_at"}
    for sid, e in entries.items():
        if not isinstance(sid, str) or not NEWS_ID_RE.fullmatch(sid):
            _bad("invalid news source id")
        if not isinstance(e, dict) or not required_keys.issubset(e) or not set(e).issubset(allowed_keys):
            _bad("invalid news entry keys")
        kind = e.get("kind")
        if kind not in NEWS_KIND_CAPS:
            _bad("invalid news source kind (xk)")
        origin = e.get("origin")
        if kind in ("rss", "newsletter") and origin != "independent":
            _bad("disallowed news origin (xk)")
        if kind == "discourse" and origin != "forum":
            _bad("disallowed forum origin (xk)")
        if not _text(e["label"], 60):
            _bad("invalid news label")
        if not isinstance(e["niche"], str) or not TG_NICHE_RE.fullmatch(e["niche"]):
            _bad("invalid news niche")
        if not _text(e["proposal_id"], 40) or not _text(e["decided_at"], 40):
            _bad("invalid news provenance")
        url = e.get("url")
        if not isinstance(url, str) or len(url) > 300:
            _bad("invalid news url")
        parsed = urlsplit(url)
        if parsed.scheme != "https" or parsed.username or parsed.password or parsed.port is not None or parsed.fragment:
            _bad("invalid news url syntax")
        host = parsed.hostname or ""
        if _is_forbidden_host(host):
            _bad("forbidden news host")
        if kind == "discourse" and parsed.path not in ("", "/"):
            _bad("discourse url must have no path beyond /")
        terms_host = e.get("terms_host")
        if not isinstance(terms_host, str) or not _host_matches_terms(host, terms_host):
            _bad("news terms_host must match url host or parent domain")
        if "canary" in e:
            if type(e["canary"]) is not bool:
                _bad("news canary must be bool")
            if e["canary"] and kind == "rss":
                rss_canaries += 1
        kind_counts[kind] = kind_counts.get(kind, 0) + 1
        if kind_counts[kind] > NEWS_KIND_CAPS[kind]:
            _bad("news kind cap exceeded")
    if kind_counts.get("rss", 0) > 0 and not (2 <= rss_canaries <= 3):
        _bad("news sources must have 2 to 3 rss canaries")


def _check_youtube_channels(doc: dict) -> None:
    entries = doc.get("entries")
    if not isinstance(entries, dict):
        _bad("youtube channels entries must be a dict")
    if len(entries) > YT_MAX_ENTRIES:
        _bad("youtube channels exceeds max size")
    canaries = 0
    allowed_keys = {"label", "kind", "niche", "terms_host", "proposal_id", "decided_at", "canary", "uploads_playlist_id"}
    required_keys = {"label", "kind", "niche", "terms_host", "proposal_id", "decided_at"}
    for cid, e in entries.items():
        if not isinstance(cid, str) or not YT_CHANNEL_ID_RE.fullmatch(cid):
            _bad("invalid youtube channel id")
        if not isinstance(e, dict) or not required_keys.issubset(e) or not set(e).issubset(allowed_keys):
            _bad("invalid youtube entry keys")
        kind = e.get("kind")
        if not isinstance(kind, str) or kind not in TG_KINDS:
            _bad("disallowed youtube channel kind (xk)")
        if not _text(e["label"], 60):
            _bad("invalid youtube label")
        if not isinstance(e["niche"], str) or not TG_NICHE_RE.fullmatch(e["niche"]):
            _bad("invalid youtube niche")
        if e["terms_host"] != "youtube.com":
            _bad("youtube terms_host must be youtube.com")
        if not _text(e["proposal_id"], 40) or not _text(e["decided_at"], 40):
            _bad("invalid youtube provenance")
        if "uploads_playlist_id" in e and not isinstance(e["uploads_playlist_id"], str):
            _bad("youtube uploads_playlist_id must be str")
        if "canary" in e:
            if type(e["canary"]) is not bool:
                _bad("youtube canary must be bool")
            if e["canary"]:
                canaries += 1
    if entries and not (2 <= canaries <= 3):
        _bad("youtube channels must have 2 to 3 canaries")


def _check_farcaster_channels(doc: dict) -> None:
    entries = doc.get("entries")
    if not isinstance(entries, dict):
        _bad("farcaster channels entries must be a dict")
    if len(entries) > FC_MAX_ENTRIES:
        _bad("farcaster channels exceeds max size")
    canaries = 0
    allowed_keys = {"label", "kind", "niche", "terms_host", "proposal_id", "decided_at", "canary"}
    required_keys = {"label", "kind", "niche", "terms_host", "proposal_id", "decided_at"}
    for cid, e in entries.items():
        if not isinstance(cid, str) or not FC_CHANNEL_ID_RE.fullmatch(cid):
            _bad("invalid farcaster channel id")
        if not isinstance(e, dict) or not required_keys.issubset(e) or not set(e).issubset(allowed_keys):
            _bad("invalid farcaster entry keys")
        kind = e.get("kind")
        if not isinstance(kind, str) or kind not in TG_KINDS:
            _bad("disallowed farcaster channel kind (xk)")
        if not _text(e["label"], 60):
            _bad("invalid farcaster label")
        if not isinstance(e["niche"], str) or not TG_NICHE_RE.fullmatch(e["niche"]):
            _bad("invalid farcaster niche")
        if e["terms_host"] != "neynar.com":
            _bad("farcaster terms_host must be neynar.com")
        if not _text(e["proposal_id"], 40) or not _text(e["decided_at"], 40):
            _bad("invalid farcaster provenance")
        if "canary" in e:
            if type(e["canary"]) is not bool:
                _bad("farcaster canary must be bool")
            if e["canary"]:
                canaries += 1
    if entries and not (2 <= canaries <= 3):
        _bad("farcaster channels must have 2 to 3 canaries")


def validate(name: str, doc) -> dict:
    """The document unchanged when valid for `name`, else ValueError (message names no value)."""
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMAS.get(name):
        _bad("wrong schema")
    if name == DISCOVERY:
        if set(doc) != {"schema", "entries"} or not isinstance(doc["entries"], list):
            _bad("discovery file must be {schema, entries[]}")
        seen = set()
        for e in doc["entries"]:
            if (not isinstance(e, dict) or set(e) != {"symbol", "narrative_id", "primary", "provenance"}
                    or not isinstance(e["symbol"], str) or not SYMBOL_RE.fullmatch(e["symbol"])
                    or not isinstance(e["narrative_id"], str) or not ID_RE.fullmatch(e["narrative_id"])
                    or type(e["primary"]) is not bool or not _text(e["provenance"])):
                _bad("invalid discovery entry")
            key = (e["symbol"], e["narrative_id"])
            if key in seen:
                _bad("duplicate discovery entry")
            seen.add(key)
    elif name == HISTORY:
        if set(doc) != {"schema", "coins", "keywords", "provenance"}:
            _bad("history file must be {schema, coins, keywords, provenance}")
        for k in ("coins", "keywords"):
            if not isinstance(doc[k], dict) or not all(
                    isinstance(h, str) and ID_RE.fullmatch(h) and isinstance(v, list) and all(isinstance(x, str) for x in v)
                    for h, v in doc[k].items()):
                _bad(f"history {k} must map an id to a list")
        if not all(SYMBOL_RE.fullmatch(s) for v in doc["coins"].values() for s in v):
            _bad("history coins must be symbols")
        from api.data.attention import trends_keywords as tk
        if not all(tk.is_valid_term(w) or tk.is_valid_topic(w) for v in doc["keywords"].values() for w in v):
            _bad("history keywords must be valid Trends terms or topics")
        if not isinstance(doc["provenance"], dict) or not all(
                isinstance(k, str) and _text(v) for k, v in doc["provenance"].items()):
            _bad("history provenance must map a key to a short note")
    elif name == DEFINITIONS:
        defs = doc.get("definitions")
        if set(doc) != {"schema", "definitions"} or not isinstance(defs, dict):
            _bad("definitions file must be {schema, definitions}")
        for nid, d in defs.items():
            if (not isinstance(nid, str) or not ID_RE.fullmatch(nid) or not isinstance(d, dict)
                    or set(d) != {"text", "proposal_id", "approved_at"} or not _text(d["text"])
                    or "\n" in d["text"] or not _text(d["proposal_id"], 40) or not isinstance(d["approved_at"], str)):
                _bad("invalid definition")
    elif name == COIN_METADATA:
        if set(doc) != {"schema", "entries"}:
            _bad("coin metadata file must be {schema, entries}")
        _check_keyed(doc, _coin_metadata_ok)
    elif name == PAIR_IDENTITY:
        if set(doc) != {"schema", "entries"}:
            _bad("pair identity file must be {schema, entries}")
        _check_pair_identity(doc)
    elif name == TELEGRAM_CHANNELS:
        if set(doc) != {"schema", "entries"}:
            _bad("telegram channels file must be {schema, entries}")
        _check_telegram_channels(doc)
    elif name == NEWS_SOURCES:
        if set(doc) != {"schema", "entries"}:
            _bad("news sources file must be {schema, entries}")
        _check_news_sources(doc)
    elif name == YOUTUBE_CHANNELS:
        if set(doc) != {"schema", "entries"}:
            _bad("youtube channels file must be {schema, entries}")
        _check_youtube_channels(doc)
    elif name == FARCASTER_CHANNELS:
        if set(doc) != {"schema", "entries"}:
            _bad("farcaster channels file must be {schema, entries}")
        _check_farcaster_channels(doc)
    else:
        if set(doc) != {"schema", "entries"}:
            _bad("file must be {schema, entries}")
        _check_keyed(doc, {TRENDS: _trends_ok, WIKI: _wiki_ok, QUERIES: _query_ok}[name])
    return doc


# --- reading ------------------------------------------------------------------------------------------------

def _stat_key(path: Path) -> tuple | None:
    try:
        st = path.stat()
    except OSError:
        return None
    return (st.st_mtime_ns, st.st_size)


def mtime_key(name: str) -> tuple:
    """Changes whenever the approved file (or the root) changes; loaders key their caches on it."""
    path = approved_path(name)
    return (str(path), _stat_key(path))


def file_bytes(name: str) -> bytes | None:
    try:
        return approved_path(name).read_bytes()
    except OSError:
        return None


def read_approved(name: str) -> dict | None:
    """The validated approved file, the last valid copy when the current one is invalid, or None. Never raises."""
    try:
        path = approved_path(name)
        key = _stat_key(path)
        sk = str(path)
        with _lock:
            if key is None:
                _invalid.pop(name, None)
                return None
            hit = _seen.get(sk)
            if hit is not None and hit[0] == key:
                doc = hit[1]
            else:
                try:
                    raw = path.read_bytes()
                    if len(raw) > _max_bytes(name):
                        _bad("file over the size cap")
                    doc = validate(name, json.loads(raw.decode("utf-8")))
                    _last_good[sk] = doc
                    _invalid.pop(name, None)
                except (OSError, ValueError) as exc:
                    logger.warning("llm overlay: %s ignored (%s); keeping last-known-good", name,
                                   str(exc)[:80] if isinstance(exc, ValueError) else type(exc).__name__)
                    _invalid[name] = "invalid"
                    doc = None
                _seen[sk] = (key, doc)
            if doc is None:
                doc = _last_good.get(sk)
            return copy.deepcopy(doc) if doc is not None else None
    except Exception:  # noqa: BLE001 - a broken approved file must never break the owner view
        return None


def invalid_files() -> list[str]:
    return sorted(_invalid)


def approved_definitions() -> dict[str, str]:
    doc = read_approved(DEFINITIONS)
    return {k: v["text"] for k, v in (doc or {}).get("definitions", {}).items()}


# --- merges (FR-18: owner > approved > bot resolver overlay); never raise ----------------------------------

def merge_discovery(owner_doc: dict, approved: dict | None = None) -> tuple[dict, list[tuple[str, str]]]:
    """Owner `attention_narratives.json` doc plus approved symbol groups (D-PLAN-5). A group is dropped when the
    owner lists the symbol anywhere or its primary narrative is gone; a secondary whose narrative is gone is
    dropped alone. The returned doc still passes `narratives.validate`."""
    dropped: list[tuple[str, str]] = []
    try:
        approved = read_approved(DISCOVERY) if approved is None else approved
        if not approved or not approved.get("entries"):
            return owner_doc, dropped
        doc = copy.deepcopy(owner_doc)
        by_id = {n["id"]: n for n in doc["narratives"]}
        owner_syms = {c["symbol"] for n in doc["narratives"] for c in n["coins"]}
        groups: dict[str, list[dict]] = {}
        for e in approved["entries"]:
            groups.setdefault(e["symbol"], []).append(e)
        for sym, entries in groups.items():
            if sym in owner_syms:
                dropped.append((sym, "owner entry wins"))
                continue
            prim = [e for e in entries if e["primary"]]
            if len(prim) != 1:
                dropped.append((sym, "needs exactly one primary"))
                continue
            if prim[0]["narrative_id"] not in by_id:
                dropped.append((sym, "primary narrative no longer exists"))
                continue
            for e in [prim[0]] + [e for e in entries if not e["primary"]]:
                if e["narrative_id"] not in by_id:
                    dropped.append((sym, "secondary narrative no longer exists"))
                    continue
                by_id[e["narrative_id"]]["coins"].append({"symbol": sym, "primary": e["primary"]})
        for sym, why in dropped:
            logger.info("llm overlay: discovery %s dropped (%s)", sym, why)
        return doc, dropped
    except Exception:  # noqa: BLE001
        logger.warning("llm overlay: discovery merge skipped")
        return owner_doc, dropped


def merge_history(entries: list[dict], approved: dict | None = None) -> tuple[list[dict], list[tuple[str, str]]]:
    """Parsed `narratives.json` entries plus approved coins and keywords. Owner keywords win (warning). Entries name
    only existing ids; a keyword used by another narrative is dropped. Pending entries keep `pending_keyword` until
    an approved keyword makes them live."""
    dropped: list[tuple[str, str]] = []
    try:
        approved = read_approved(HISTORY) if approved is None else approved
        if not approved:
            return entries, dropped
        out = copy.deepcopy(entries)
        by_id = {n["id"]: n for n in out}
        for hid, words in approved["keywords"].items():
            n = by_id.get(hid)
            if n is None:
                dropped.append((hid, "history narrative no longer exists"))
                continue
            if n["keywords"]:
                logger.warning("llm overlay: history %s keeps the owner keywords; approved keyword ignored", hid)
                dropped.append((hid, "owner keywords win"))
                continue
            taken = {k.casefold() for m in out if m["id"] != hid for k in m["keywords"]}
            keep = [w for w in words if w.casefold() not in taken]
            if len(keep) != len(words):
                dropped.append((hid, "keyword used by another narrative"))
            if keep:
                n["keywords"] = keep
                n.pop("pending_keyword", None)
        for hid, syms in approved["coins"].items():
            n = by_id.get(hid)
            if n is None:
                dropped.append((hid, "history narrative no longer exists"))
                continue
            for s in syms:
                if s not in n["coins"]:
                    n["coins"].append(s)
        for key, why in dropped:
            logger.info("llm overlay: history %s dropped (%s)", key, why)
        return out, dropped
    except Exception:  # noqa: BLE001
        logger.warning("llm overlay: history merge skipped")
        return entries, dropped


# --- apply (FR-13): all-or-nothing ---------------------------------------------------------------------------

@dataclass
class ApplyResult:
    ok: bool
    files: list[dict] = field(default_factory=list)   # {name, before_sha256, after_sha256}
    error: str | None = None


def _sha(data: bytes | None) -> str | None:
    return hashlib.sha256(data).hexdigest() if data is not None else None


def encode(doc: dict) -> bytes:
    return json.dumps(doc, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _write_bytes(data: bytes, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_write_bytes(data, path)


def apply_all(changes: dict[str, dict], *, writer=None) -> ApplyResult:
    """Write every changed approved file in FILES order, or none. On any failure the before-images are restored
    (a file absent before is removed) and verified by hash. No subprocess, no network."""
    write = writer or _write_bytes
    encoded: dict[str, bytes] = {}
    try:
        for name, doc in changes.items():
            validate(name, doc)
            data = encode(doc)
            if len(data) > _max_bytes(name):
                return ApplyResult(False, error=f"file over the size cap: {name}")
            encoded[name] = data
    except ValueError as exc:
        return ApplyResult(False, error=f"invalid change: {exc}")
    order = [n for n in FILES if n in changes]
    for name in order:
        read_approved(name)
    bad = [n for n in order if n in invalid_files()]
    if bad:
        return ApplyResult(False, error=f"target file invalid: {', '.join(bad)}")
    before = {n: file_bytes(n) for n in order}
    written: list[str] = []
    try:
        for name in order:
            write(encoded[name], approved_path(name))
            written.append(name)
    except Exception as exc:  # noqa: BLE001 - restore, then report
        restore_failed = []
        for name in written:
            try:
                if before[name] is None:
                    approved_path(name).unlink(missing_ok=True)
                else:
                    _write_bytes(before[name], approved_path(name))
            except Exception:  # noqa: BLE001
                restore_failed.append(name)
            if _sha(file_bytes(name)) != _sha(before[name]):
                restore_failed.append(name)
        err = f"write failed ({type(exc).__name__})"
        if restore_failed:
            err += "; restore incomplete for " + ", ".join(sorted(set(restore_failed)))
        return ApplyResult(False, error=err)
    files = [{"name": n, "before_sha256": _sha(before[n]), "after_sha256": _sha(file_bytes(n))} for n in order]
    return ApplyResult(True, files=files)


def reset_caches() -> None:
    """Forget cached reads (tests)."""
    with _lock:
        _seen.clear()
        _last_good.clear()
        _invalid.clear()
