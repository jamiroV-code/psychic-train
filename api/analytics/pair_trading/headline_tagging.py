"""Headline disambiguator (Phase 05a Step B; contracts REF 11.1, design decisions 3-5).

Rule ladder, first match per coin wins: `source-tag`, `bracketed-ticker` (`(LINK)`, `[LINK]` and the pair-symbol
forms `LINKUSDT`, `LINK/USDT`, `LINK-USDT`), `cashtag` (`$LINK`), `full-name`, `case-sensitive-ticker`. Fail closed
per coin: every rules row states `ordinary_word_ticker` and `ordinary_word_name`; an ordinary-word ticker never fires
`case-sensitive-ticker`, an ordinary-word name fires `full-name` only through a listed supporting phrase. A coin with
no row never gets a tag and is not collectable. Pure functions: the rules are a parameter.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from api.data import pair_trading as _pair_trading_data
from api.models.pair_trading.headlines import HeadlineTag

DEFAULT_PATH = Path(_pair_trading_data.__file__).resolve().parent / "headline_tag_rules.json"
PAIR_QUOTES = ("USDT", "USDC", "USD", "BTC", "EUR")


class TagRulesError(ValueError):
    """The rules file is invalid; the message names the coin row."""


@dataclass(frozen=True)
class CoinRule:
    coin_id: str
    symbol: str
    names: tuple[str, ...]
    ordinary_word_ticker: bool
    ordinary_word_name: bool
    supporting_phrases: tuple[str, ...]
    source_tags: dict[str, tuple[str, ...]]


@dataclass(frozen=True)
class TagRules:
    coins: tuple[CoinRule, ...]
    roundup_categories: tuple[str, ...]
    roundup_min_coins: int
    raw: str                                  # canonical JSON of the document (hashed)


def _strs(v, where: str, key: str) -> tuple[str, ...]:
    if not isinstance(v, list) or not all(isinstance(s, str) and s.strip() for s in v):
        raise TagRulesError(f"{where}: {key} must be a list of non-empty strings")
    return tuple(v)


def parse_rules(doc: dict) -> TagRules:
    if not isinstance(doc, dict) or not isinstance(doc.get("coins"), list):
        raise TagRulesError("tag rules: the document must hold a 'coins' list")
    out, seen = [], set()
    for i, raw in enumerate(doc["coins"]):
        cid = raw.get("coin_id") if isinstance(raw, dict) else None
        where = f"tag rules: coin {cid!r}" if isinstance(cid, str) else f"tag rules: row #{i}"
        if not isinstance(cid, str) or not cid or cid in seen:
            raise TagRulesError(f"{where}: coin_id must be a unique non-empty string")
        seen.add(cid)
        sym = raw.get("symbol")
        if not isinstance(sym, str) or not sym.strip():
            raise TagRulesError(f"{where}: symbol must be a non-empty string")
        for key in ("ordinary_word_ticker", "ordinary_word_name"):
            if not isinstance(raw.get(key), bool):
                raise TagRulesError(f"{where}: {key} must be stated as true or false")
        st = raw.get("source_tags", {})
        if not isinstance(st, dict):
            raise TagRulesError(f"{where}: source_tags must be an object")
        out.append(CoinRule(cid, sym, _strs(raw.get("names", []), where, "names"), raw["ordinary_word_ticker"],
                            raw["ordinary_word_name"], _strs(raw.get("supporting_phrases", []), where,
                                                              "supporting_phrases"),
                            {k: _strs(v, where, f"source_tags.{k}") for k, v in st.items()}))
    n = doc.get("roundup_min_coins", 4)
    if not isinstance(n, int) or isinstance(n, bool) or n < 2:
        raise TagRulesError("tag rules: roundup_min_coins must be an integer >= 2")
    return TagRules(tuple(out), _strs(doc.get("roundup_categories", []), "tag rules", "roundup_categories"), n,
                    json.dumps(doc, sort_keys=True, separators=(",", ":")))


def load_rules(path: Path | None = None) -> TagRules:
    p = path or DEFAULT_PATH
    try:
        doc = json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise TagRulesError(f"tag rules: cannot read {p}: {exc}") from exc
    return parse_rules(doc)


def rules_hash(rules: TagRules) -> str:
    return hashlib.sha256(rules.raw.encode("utf-8")).hexdigest()


def _word(text: str, flags: int = 0) -> re.Pattern:
    return re.compile(rf"(?<![A-Za-z0-9]){re.escape(text)}(?![A-Za-z0-9])", flags)


def _first(rule: CoinRule, title: str, source_tags: list[str], source_id: str) -> HeadlineTag | None:
    def hit(name: str, text: str) -> HeadlineTag:
        return HeadlineTag(coin_id=rule.coin_id, symbol=rule.symbol, rule=name, matched_text=text)

    wanted = {t.lower() for t in rule.source_tags.get(source_id, ())}
    for t in source_tags:
        if t.strip().lower() in wanted:
            return hit("source-tag", t)
    s = re.escape(rule.symbol)
    quotes = "|".join(PAIR_QUOTES)
    m = (re.search(rf"[(\[]{s}[)\]]", title)
         or re.search(rf"(?<![A-Za-z0-9]){s}[/-]?(?:{quotes})(?![A-Za-z0-9])", title))
    if m:
        return hit("bracketed-ticker", m.group(0))
    m = re.search(rf"\${s}(?![A-Za-z0-9])", title, re.IGNORECASE)
    if m:
        return hit("cashtag", m.group(0))
    phrases = rule.supporting_phrases if rule.ordinary_word_name else rule.supporting_phrases + rule.names
    for p in sorted(phrases, key=len, reverse=True):
        m = _word(p, re.IGNORECASE).search(title)
        if m:
            return hit("full-name", m.group(0))
    if not rule.ordinary_word_ticker:
        m = _word(rule.symbol).search(title)
        if m:
            return hit("case-sensitive-ticker", m.group(0))
    return None


def tag(title: str, source_tags: list[str], rules: TagRules, *, source_id: str) -> list[HeadlineTag]:
    """Tags of one title (and the source's own tags), rules file order; at most one tag per coin."""
    return [t for r in rules.coins if (t := _first(r, title, source_tags, source_id)) is not None]


def collectable(rules: TagRules, coin_ids: list[str]) -> dict[str, bool]:
    """Per coin: a rules row exists and at least one rule can fire (a symbol always allows bracketed/cashtag)."""
    by = {r.coin_id: r for r in rules.coins}
    return {cid: cid in by and bool(by[cid].symbol.strip()) for cid in coin_ids}
