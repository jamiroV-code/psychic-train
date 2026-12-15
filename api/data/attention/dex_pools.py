"""Pure DexScreener pool filtering, deduplication, and aggregation (WP4 steps 27-28, AC-3, AC-10)."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

CHAIN_TABLE: dict[str, str] = {
    "ethereum": "ethereum",
    "binance-smart-chain": "bsc",
    "solana": "solana",
    "base": "base",
    "arbitrum-one": "arbitrum",
    "polygon-pos": "polygon",
    "optimistic-ethereum": "optimism",
    "avalanche": "avalanche",
}

CASE_SENSITIVE_CHAINS: frozenset[str] = frozenset({"solana"})
LIQUIDITY_FLOOR = 50_000.0
PRICE_TOL = 0.10
CAPPED_POOL_COUNT = 30


@dataclass(frozen=True)
class DexPool:
    chain_id: str
    pair_address: str
    base_address: str
    price_usd: float | None
    liquidity_usd: float
    buys_h24: int
    sells_h24: int


@dataclass(frozen=True)
class DexDay:
    value: float
    buys: int
    sells: int
    buy_share: float
    liquidity_usd: float
    pools: int
    pools_capped: bool


def map_chain(platform: str) -> str | None:
    """Map a CoinGecko platform id to a DexScreener chain id, or None if unmapped."""
    return CHAIN_TABLE.get(str(platform or "").strip().lower())


def address_matches(a: str, b: str, chain: str) -> bool:
    """Compare token addresses: exact on Solana, case-insensitive on EVM chains."""
    sa, sb = str(a or "").strip(), str(b or "").strip()
    if not sa or not sb:
        return False
    if str(chain or "").strip().lower() in CASE_SENSITIVE_CHAINS:
        return sa == sb
    return sa.lower() == sb.lower()


def _dedup_key(chain: str, pair_address: str) -> tuple[str, str]:
    c = chain.strip().lower()
    pa = pair_address.strip()
    return (c, pa if c in CASE_SENSITIVE_CHAINS else pa.lower())


def _non_neg_int(raw: object) -> int | None:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return None
    if not math.isfinite(raw) or raw < 0:
        return None
    return int(raw)


def _pos_float(raw: object) -> float | None:
    if isinstance(raw, bool) or raw is None:
        return None
    try:
        v = float(raw)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(v) or v <= 0.0:
        return None
    return v


def is_capped(pairs: Iterable[Mapping]) -> bool:
    """Return True when a DexScreener pair response hits the 30-pool cap."""
    count = 0
    for _ in pairs:
        count += 1
        if count >= CAPPED_POOL_COUNT:
            return True
    return False


def qualifying_pools(
    pairs: Iterable[Mapping],
    contract: str,
    chain: str,
) -> list[DexPool]:
    """Filter raw DexScreener pair dicts to deduplicated base-token pools meeting the liquidity floor."""
    chain_l = str(chain or "").strip().lower()
    if not chain_l or not str(contract or "").strip():
        return []
    out: list[DexPool] = []
    seen: set[tuple[str, str]] = set()
    for row in pairs:
        if not isinstance(row, Mapping):
            continue
        row_chain = str(row.get("chainId") or "").strip().lower()
        if row_chain != chain_l:
            continue
        pair_addr = str(row.get("pairAddress") or "").strip()
        if not pair_addr:
            continue
        base_tok = row.get("baseToken")
        if not isinstance(base_tok, Mapping):
            continue
        base_addr = str(base_tok.get("address") or "").strip()
        if not address_matches(base_addr, contract, chain_l):
            continue
        liq = row.get("liquidity")
        liq_usd = _pos_float(liq.get("usd")) if isinstance(liq, Mapping) else None
        if liq_usd is None or liq_usd < LIQUIDITY_FLOOR:
            continue
        txns = row.get("txns")
        h24 = txns.get("h24") if isinstance(txns, Mapping) else None
        if not isinstance(h24, Mapping):
            continue
        buys = _non_neg_int(h24.get("buys"))
        sells = _non_neg_int(h24.get("sells"))
        if buys is None or sells is None:
            continue
        key = _dedup_key(row_chain, pair_addr)
        if key in seen:
            continue
        seen.add(key)
        out.append(
            DexPool(
                chain_id=row_chain,
                pair_address=pair_addr,
                base_address=base_addr,
                price_usd=_pos_float(row.get("priceUsd")),
                liquidity_usd=liq_usd,
                buys_h24=buys,
                sells_h24=sells,
            )
        )
    return out


def aggregate(
    pools: Iterable[DexPool],
    *,
    pools_capped: bool = False,
) -> DexDay | None:
    """Aggregate deduplicated qualifying pools into one daily DEX activity observation."""
    deduped: list[DexPool] = []
    seen: set[tuple[str, str]] = set()
    for p in pools:
        key = _dedup_key(p.chain_id, p.pair_address)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(p)
    if not deduped:
        return None
    buys = sum(p.buys_h24 for p in deduped)
    sells = sum(p.sells_h24 for p in deduped)
    total = buys + sells
    if total <= 0:
        return None
    liq = sum(p.liquidity_usd for p in deduped)
    return DexDay(
        value=float(total),
        buys=buys,
        sells=sells,
        buy_share=buys / total,
        liquidity_usd=liq,
        pools=len(deduped),
        pools_capped=bool(pools_capped or len(deduped) >= CAPPED_POOL_COUNT),
    )


def price_ok(
    price: float | None,
    ref: float | None,
    *,
    tol: float = PRICE_TOL,
) -> bool:
    """Return True iff `price` is within `tol` (10%) of positive finite `ref`."""
    p = _pos_float(price)
    r = _pos_float(ref)
    if p is None or r is None:
        return False
    return abs(p - r) / r <= float(tol) + 1e-12
