"""Pure voice-day syndication deduplication and aggregation (P1b WP2, FR-2, FR-3, FR-11).

Pure module: no network, no file I/O, no logging, no .hour/.minute.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
import hashlib
import re
from urllib.parse import urlparse

from api.data.attention import coin_matcher, density

SHORT_TOKENS = 6
BUCKET_MAX = 50
SKETCH_K = 16
CONTAINMENT_MIN_SMALL = 8
CONTAINMENT_MAX_RATIO = 4

_URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
_TOKEN_RE = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True)
class Mention:
    source_id: str
    voice_ref: str = field(repr=False)
    time: datetime
    text: str = field(repr=False)
    title: str = field(default="", repr=False)
    link: str | None = field(default=None, repr=False)
    views: int | None = None
    reactions: int | None = None


@dataclass(frozen=True)
class SyndItem:
    coin: str
    voice_hash: str
    time: datetime
    tokens: tuple[str, ...] = field(repr=False)
    link_digest: bytes | None = field(default=None, repr=False)
    views: int | None = None
    reactions: int | None = None


@dataclass(frozen=True)
class DayValue:
    value: float
    voices: int
    top3_share: float
    mentions: int
    views: int | None
    reactions: int | None
    sketch: tuple[str, ...]


@dataclass(frozen=True)
class Median:
    value: float | None
    state: str  # "ok" | "no-history" | "unreadable"


def normalise(text: str) -> tuple[str, ...]:
    """Strip URLs, punctuation, case and symbols into a tuple of lowercase alphanumeric tokens."""
    if not text:
        return ()
    cleaned = _URL_RE.sub(" ", text).casefold()
    return tuple(_TOKEN_RE.findall(cleaned))


def link_digest(url: str | None) -> bytes | None:
    """Return an 8-byte in-memory blake2s digest of lowercased host + path (no scheme/query/fragment)."""
    if not url:
        return None
    p = urlparse(url.strip())
    host = (p.hostname or "").lower()
    if not host:
        return None
    path = (p.path or "/").lower().rstrip("/") or "/"
    return hashlib.blake2s(f"{host}{path}".encode("utf-8"), digest_size=8).digest()


def _token_tie_key(token: str) -> bytes:
    return hashlib.blake2s(token.encode("utf-8"), digest_size=4).digest()


def _is_similar(a: frozenset[str], b: frozenset[str]) -> bool:
    inter = len(a & b)
    if inter == 0:
        return False
    union = len(a) + len(b) - inter
    # Jaccard >= 7/10 (0.70)
    if inter * 10 >= union * 7:
        return True
    # Containment >= 17/20 (0.85) only when smaller >= 8 and larger <= 4 * smaller
    small, big = (len(a), len(b)) if len(a) <= len(b) else (len(b), len(a))
    if small >= CONTAINMENT_MIN_SMALL and big <= CONTAINMENT_MAX_RATIO * small:
        if inter * 20 >= small * 17:
            return True
    return False


def merge_syndicated(
    items: Iterable[SyndItem],
    *,
    comparisons_out: list[int] | None = None,
) -> tuple[SyndItem, ...]:
    """Deterministically drop syndicated cross-voice duplicates per coin.

    Processing order is (time, voice_hash, link_digest, tokens). Earliest voice keeps the mention.
    Same-voice repeats are never merged.
    """
    by_coin: dict[str, list[SyndItem]] = defaultdict(list)
    for it in items:
        by_coin[it.coin].append(it)

    kept_all: list[SyndItem] = []
    comparisons = 0

    for coin in sorted(by_coin.keys()):
        group = sorted(
            by_coin[coin],
            key=lambda x: (x.time, x.voice_hash, x.link_digest or b"", x.tokens),
        )
        # Document frequency over long items (>= SHORT_TOKENS) for rare-token bucket selection
        doc_freq: Counter[str] = Counter()
        token_sets: list[frozenset[str]] = []
        for it in group:
            tset = frozenset(it.tokens)
            token_sets.append(tset)
            if len(it.tokens) >= SHORT_TOKENS:
                doc_freq.update(tset)

        seen_links: dict[bytes, set[str]] = defaultdict(set)
        seen_short: dict[tuple[str, ...], set[str]] = defaultdict(set)
        buckets: dict[str, list[int]] = defaultdict(list)
        kept_indices: list[int] = []
        kept_group: list[SyndItem] = []

        for idx, it in enumerate(group):
            # Key 1: same link_digest from a different voice
            if it.link_digest is not None:
                prev_voices = seen_links.get(it.link_digest)
                if prev_voices and any(v != it.voice_hash for v in prev_voices):
                    continue

            # Key 2: text similarity
            merged = False
            if len(it.tokens) < SHORT_TOKENS:
                if it.tokens:
                    prev_short = seen_short.get(it.tokens)
                    if prev_short and any(v != it.voice_hash for v in prev_short):
                        merged = True
            else:
                tset = token_sets[idx]
                shared_toks = [t for t in tset if doc_freq[t] >= 2]
                keys = sorted(shared_toks, key=lambda t: (doc_freq[t], _token_tie_key(t)))[:3]
                cand_seen: set[int] = set()
                checked = 0
                for k in keys:
                    for k_idx in buckets.get(k, ()):
                        if k_idx in cand_seen:
                            continue
                        cand_seen.add(k_idx)
                        if checked >= BUCKET_MAX:
                            break
                        cand = group[k_idx]
                        if cand.voice_hash == it.voice_hash:
                            continue
                        checked += 1
                        comparisons += 1
                        if _is_similar(tset, token_sets[k_idx]):
                            merged = True
                            break
                    if merged or checked >= BUCKET_MAX:
                        break

            if merged:
                continue

            kept_indices.append(idx)
            kept_group.append(it)
            if it.link_digest is not None:
                seen_links[it.link_digest].add(it.voice_hash)
            if len(it.tokens) < SHORT_TOKENS:
                if it.tokens:
                    seen_short[it.tokens].add(it.voice_hash)
            else:
                shared_toks = [t for t in token_sets[idx] if doc_freq[t] >= 2]
                keys = sorted(shared_toks, key=lambda t: (doc_freq[t], _token_tie_key(t)))[:3]
                for k in keys:
                    buckets[k].append(idx)

        kept_all.extend(kept_group)

    if comparisons_out is not None:
        comparisons_out[0] = comparisons
    return tuple(kept_all)


def aggregate_day(
    mentions: Iterable[Mention],
    table: coin_matcher.AliasTable,
    hasher: coin_matcher.VoiceHasher,
    *,
    universe_counts: Mapping[str, int] | None,
    symbols: Iterable[str],
) -> dict[str, DayValue | None] | None:
    """Match mentions, deduplicate syndicated posts, and compute per-symbol DayValue or None."""
    if universe_counts is None:
        return None

    table_syms = {e.symbol.upper() for e in table.entries}
    unique_syms = {s.upper() for s, c in universe_counts.items() if c == 1}
    eligible = sorted({s.upper() for s in symbols} & unique_syms & table_syms)
    eligible_set = set(eligible)

    synd_items: list[SyndItem] = []
    for m in mentions:
        body = m.text if m.text.strip() else m.title
        if not body.strip():
            continue
        matched = coin_matcher.match(table, body)
        if not matched:
            continue
        vh = hasher.hash_voice(m.source_id, m.voice_ref)
        toks = normalise(body)
        ld = link_digest(m.link)
        for hit in matched:
            sym = hit.symbol.upper()
            if sym in eligible_set:
                synd_items.append(
                    SyndItem(
                        coin=sym,
                        voice_hash=vh,
                        time=m.time,
                        tokens=toks,
                        link_digest=ld,
                        views=m.views,
                        reactions=m.reactions,
                    )
                )

    kept = merge_syndicated(synd_items)
    by_sym: dict[str, list[SyndItem]] = defaultdict(list)
    for it in kept:
        by_sym[it.coin].append(it)

    out: dict[str, DayValue | None] = {}
    for sym in eligible:
        items = by_sym.get(sym, [])
        if not items:
            out[sym] = None
            continue
        raw_counts: Counter[str] = Counter(it.voice_hash for it in items)
        eff = coin_matcher.effective_attention(raw_counts)
        assert eff is not None
        a_eff, voices, top3_share = eff

        # Per-voice cap of density.MAX_PER_AUTHOR (3) for mentions, views, reactions
        per_voice_kept: Counter[str] = Counter()
        counted: list[SyndItem] = []
        for it in sorted(items, key=lambda x: (x.time, x.voice_hash)):
            if per_voice_kept[it.voice_hash] >= density.MAX_PER_AUTHOR:
                continue
            per_voice_kept[it.voice_hash] += 1
            counted.append(it)

        views_vals = [it.views for it in counted if it.views is not None]
        rx_vals = [it.reactions for it in counted if it.reactions is not None]
        sketch = tuple(sorted(raw_counts.keys())[:SKETCH_K])

        out[sym] = DayValue(
            value=a_eff,
            voices=voices,
            top3_share=top3_share,
            mentions=len(counted),
            views=sum(views_vals) if views_vals else None,
            reactions=sum(rx_vals) if rx_vals else None,
            sketch=sketch,
        )
    return out


def coverage_ok(reached: int, listed_effective: int, floor: int) -> bool:
    """Integer 90% coverage check with minimum effective-list floor."""
    return listed_effective >= floor and listed_effective > 0 and reached * 10 >= listed_effective * 9


def zero_ok(canary_ok: bool, coverage: bool, median: Median) -> bool:
    """Decide whether a zero mention count may be stored as a measured 0.0."""
    if not canary_ok or not coverage:
        return False
    if median.state == "no-history":
        return True
    if median.state == "ok" and median.value is not None:
        return median.value < density.ZERO_MEDIAN_MAX
    return False
