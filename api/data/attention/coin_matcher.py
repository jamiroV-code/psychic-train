"""Pure coin matcher, effective attention, and salted voice hashing (P0-1.7, FR-2, FR-16, AC-5).

Pure module: re, hmac, hashlib, dataclasses, collections.abc only; no I/O, no network, no logging.
"""
from __future__ import annotations

import hashlib
import hmac
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

UNAMBIGUOUS_MAJORS: frozenset[str] = frozenset({"BTC", "ETH", "XRP"})

COMMON_WORDS: frozenset[str] = frozenset({
    "one", "op", "ton", "dot", "gas", "flow", "atom", "sky", "rain", "near", "link",
    "pi", "lit", "night", "stable", "gram", "apt", "sol", "cro", "hype", "ice", "cat",
    "dog", "sun", "sea", "red", "blue", "gold", "time", "work", "play", "open", "close",
    "high", "low", "fast", "slow", "new", "old", "big", "small", "all", "any", "are",
    "art", "ask", "bad", "bag", "bar", "bat", "bed", "bet", "bit", "box", "boy", "bus",
    "buy", "can", "cap", "car", "cut", "day", "end", "far", "fee", "few", "fit", "fix",
    "fly", "for", "fun", "get", "got", "gun", "hat", "hit", "hot", "how", "job", "key",
    "law", "let", "lot", "man", "map", "max", "may", "men", "met", "min", "mix", "net",
    "now", "odd", "off", "out", "own", "pay", "pen", "per", "pet", "pop", "pot", "pro",
    "put", "ran", "raw", "rid", "row", "run", "sat", "saw", "say", "set", "she", "sit",
    "six", "ten", "the", "top", "try", "two", "use", "van", "war", "way", "wet", "who",
    "why", "win", "yes", "yet", "you", "zero", "zone", "plus", "core", "base", "edge",
    "gate", "hash", "mint", "node", "pool", "pump", "rank", "root", "seed", "swap",
    "wave", "wing", "wolf", "bear", "bull", "cake", "coin", "cash", "dash", "mask",
    "sand", "mana", "gala", "rose", "rune", "reef", "vela", "blur", "beam", "bonk",
    "pepe", "doge", "shib", "ondo", "mina", "tia", "fil", "aave", "arb", "sui", "ens",
})

CRYPTO_CONTEXT: tuple[str, ...] = (
    "crypto", "token", "coin", "defi", "blockchain", "altcoin", "bullish", "bearish",
    "airdrop", "staking", "perp", "spot", "binance", "bybit", "coinbase", "hyperliquid",
    "dex", "swap", "wallet", "onchain", "marketcap", "ticker", "hodl",
    "breakout", "trading",
)
_CONTEXT_RE = re.compile(r"(?<![A-Za-z0-9_])(?:" + "|".join(re.escape(w) for w in CRYPTO_CONTEXT) + r")(?![A-Za-z0-9_])",
                         re.IGNORECASE)
_URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)


@dataclass(frozen=True)
class AliasEntry:
    symbol: str
    names: tuple[str, ...]
    ambiguous: bool = False
    scored: bool = True


@dataclass(frozen=True)
class Match:
    symbol: str
    scored: bool


@dataclass(frozen=True)
class AliasTable:
    entries: tuple[AliasEntry, ...]
    pattern: re.Pattern[str] | None
    alias_map: dict[str, tuple[tuple[str, bool, bool], ...]]

    @classmethod
    def from_entries(cls, entries: Iterable[AliasEntry]) -> AliasTable:
        ent_tuple = tuple(entries)
        alias_map: dict[str, list[tuple[str, bool, bool]]] = {}
        all_names: set[str] = set()
        for entry in ent_tuple:
            for raw in entry.names:
                name = raw.strip()
                if not name:
                    continue
                low = name.lower()
                needs_ctx = (
                    entry.ambiguous
                    or low in COMMON_WORDS
                    or (len(low) <= 3 and entry.symbol.upper() not in UNAMBIGUOUS_MAJORS)
                )
                alias_map.setdefault(low, []).append((entry.symbol, entry.scored, needs_ctx))
                all_names.add(name)
        if not all_names:
            return cls(ent_tuple, None, {})
        alts = "|".join(re.escape(n) for n in sorted(all_names, key=lambda s: (-len(s), s.lower())))
        pat = re.compile(rf"(?<![A-Za-z0-9_])(\$?)({alts})(?![A-Za-z0-9_])", re.IGNORECASE)
        frozen_map = {k: tuple(v) for k, v in alias_map.items()}
        return cls(ent_tuple, pat, frozen_map)


def match(table: AliasTable, text: str) -> tuple[Match, ...]:
    if not text or table.pattern is None:
        return ()
    cleaned = _URL_RE.sub(" ", text)
    has_ctx = bool(_CONTEXT_RE.search(cleaned))
    seen: dict[str, bool] = {}
    for m in table.pattern.finditer(cleaned):
        cashtag = bool(m.group(1))
        key = m.group(2).lower()
        for sym, scored, needs_ctx in table.alias_map.get(key, ()):
            if needs_ctx and not (cashtag or has_ctx):
                continue
            if sym not in seen:
                seen[sym] = scored
    return tuple(Match(sym, scored) for sym, scored in seen.items())


def effective_attention(mentions_by_voice: Mapping[str, int]) -> tuple[float, int, float] | None:
    counts = sorted((int(v) for v in mentions_by_voice.values() if int(v) > 0), reverse=True)
    u = len(counts)
    if u == 0:
        return None
    total = sum(counts)
    c3 = sum(counts[:3]) / total
    if u <= 3:
        return 0.0, u, c3
    return u * (1.0 - c3), u, c3


class VoiceHasher:
    """Domain-separated HMAC-SHA256 voice hasher (first 16 hex chars, salt >= 16 bytes)."""

    def __init__(self, salt: bytes) -> None:
        if not isinstance(salt, (bytes, bytearray)) or len(salt) < 16:
            raise ValueError("VoiceHasher salt must be at least 16 bytes")
        self._salt = bytes(salt)

    def hash_voice(self, source_id: str, voice_ref: str) -> str:
        msg = f"{source_id}\x00{voice_ref}".encode("utf-8")
        return hmac.new(self._salt, msg, hashlib.sha256).hexdigest()[:16]

    def __repr__(self) -> str:
        return "VoiceHasher(<redacted>)"
