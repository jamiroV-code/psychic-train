"""DEX contract platform bootstrap, candidate verification, and overlay merge (WP5 steps 34-35, catch 1)."""

from __future__ import annotations

import copy
import math
import os
import time
from collections.abc import Callable, Iterable, Mapping
from datetime import date, datetime

import httpx

from api.data.attention import (
    coingecko_attention as cg,
    dex_fetch,
    dex_pools,
    http_retry,
    llm_onboarding_overlay as ov,
    onboarding_store,
    store,
)
from api.data.pair_trading import budget, sources

DEX_PLATFORMS_FILE = "dex_platforms.json"
DEX_PLATFORMS_PER_RUN = 40
DEX_PLATFORMS_BUDGET_S = 120
MAX_CLOSE_AGE_DAYS = 3
COINGECKO_DETAIL_SOURCE_ID = "coingecko-coin-detail"
USER_AGENT = "my-site-dex-contracts/1.0 (+https://github.com/jamiroV-code/psychic-train)"


def _default_cg_factory() -> httpx.Client:
    return httpx.Client(timeout=15.0, headers={"User-Agent": USER_AGENT})


def _gated_cg_client(
    factory: Callable[[], httpx.Client] | None,
    key: str,
    key_header: str,
) -> httpx.Client | None:
    """Build a Demo-keyed CoinGecko client strictly through `sources.gated_client("coingecko-coin-detail", "collect")`."""
    base_factory = factory or _default_cg_factory

    def _mk_keyed() -> httpx.Client:
        c = base_factory()
        c.headers[key_header] = key
        return c

    return sources.gated_client(COINGECKO_DETAIL_SOURCE_ID, "collect", _mk_keyed)


def collect_platforms(
    placed: Iterable[str],
    client: httpx.Client | None,
    sleep,
    today: date,
    *,
    budget_s: float = DEX_PLATFORMS_BUDGET_S,
    cap: int = DEX_PLATFORMS_PER_RUN,
    ledger: Mapping | None = None,
    factory: Callable[[], httpx.Client] | None = None,
    monotonic: Callable[[], float] | None = None,
) -> dict:
    """Fetch CoinGecko `asset_platform_id` and `platforms` for placed coins (capped per run, resumable)."""
    from api.scripts import pair_trading_identity_probe as probe_mod

    key = os.environ.get(probe_mod.COINGECKO_KEY_ENV) or None
    prev = onboarding_store.read_json(DEX_PLATFORMS_FILE)
    coins_map: dict[str, dict] = dict((prev or {}).get("coins") or {}) if isinstance(prev, dict) else {}

    if not key:
        return {"fetched": 0, "complete": False, "skipped_keyless": True, "coins": coins_map}

    placed_set = {str(s).strip().upper() for s in placed if str(s).strip()}
    if ledger is None:
        led, _ = onboarding_store.read_ledger()
        ledger = led or {}
    led_coins = ledger.get("coins") if isinstance(ledger, Mapping) else {}
    if not isinstance(led_coins, Mapping):
        led_coins = {}

    approved = ov.read_approved(ov.COIN_METADATA) or {}
    approved_entries = approved.get("entries") if isinstance(approved, Mapping) else {}
    if not isinstance(approved_entries, Mapping):
        approved_entries = {}

    # Count symbol occurrences in ledger to skip non-unique symbols
    sym_counts: dict[str, int] = {}
    for _, meta in led_coins.items():
        if isinstance(meta, Mapping):
            s = str(meta.get("symbol") or "").strip().upper()
            if s:
                sym_counts[s] = sym_counts.get(s, 0) + 1

    todo: list[tuple[str, str]] = []
    for cid, meta in sorted(led_coins.items()):
        if not isinstance(meta, Mapping):
            continue
        sym = str(meta.get("symbol") or "").strip().upper()
        if not sym or sym not in placed_set or sym_counts.get(sym, 0) > 1:
            continue
        # A coin is fetched once; an entry stored before repos were kept (21-12-26) is fetched again for them.
        if cid in coins_map and "repos" in (coins_map.get(cid) or {}):
            continue
        existing_meta = approved_entries.get(sym)
        if isinstance(existing_meta, Mapping) and existing_meta.get("contracts") and "repos" in existing_meta:
            continue
        todo.append((str(cid), sym))

    if not todo:
        doc = {"as_of": today.isoformat(), "complete": True, "coins": coins_map}
        onboarding_store.write_json(DEX_PLATFORMS_FILE, doc)
        return {"fetched": 0, "complete": True, "coins": coins_map}

    clock = monotonic or time.monotonic
    deadline = clock() + float(budget_s)
    sleep_fn = sleep or (lambda _: None)

    cg_pacer = http_retry.Pacer(probe_mod.KEYED_PAUSE)
    # F-1 / R-1: strictly gate through `coingecko-coin-detail` with no ungated fallback.
    cg_client = _gated_cg_client(factory, key, probe_mod.COINGECKO_KEY_HEADER)
    if cg_client is None:
        return {"fetched": 0, "complete": False, "skipped_gate": True, "coins": coins_map}

    fetched = 0
    stopped = False
    try:
        for cid, sym in todo:
            if fetched >= int(cap) or clock() >= deadline:
                break
            left = max(0.0, deadline - clock())
            g = budget.acquire("api.coingecko.com", 1, caller="dex_contracts", timeout_s=min(60.0, left))
            if isinstance(g, budget.Refused):
                stopped = True
                break
            detail, dst = cg.fetch_coin_detail(
                cid,
                client=cg_client,
                sleep=sleep_fn,
                retry_after_cap=min(cg.RETRY_AFTER_CAP_SECONDS, max(1.0, deadline - clock())),
                pacer=cg_pacer,
                extras=True,
            )
            budget.report(
                "api.coingecko.com",
                used_weight_header=None,
                status=429 if dst == "capped" else (200 if detail else 503),
            )
            if dst == "capped":
                stopped = True
                break
            if detail is None:
                continue
            raw_plat = detail.get("platforms") if isinstance(detail, Mapping) else {}
            clean_plat = {
                str(k).strip().lower(): str(v).strip()
                for k, v in (raw_plat.items() if isinstance(raw_plat, Mapping) else ())
                if str(k).strip() and str(v or "").strip()
            }
            ap = detail.get("asset_platform_id") if isinstance(detail, Mapping) else None
            raw_repos = detail.get("repos") if isinstance(detail, Mapping) else None
            coins_map[cid] = {
                "symbol": sym,
                "asset_platform_id": str(ap).strip() if ap else None,
                "platforms": clean_plat,
                "repos": [str(u) for u in (raw_repos or []) if isinstance(u, str)],
            }
            fetched += 1
    finally:
        cg_client.close()

    remaining = [cid for cid, _ in todo if cid not in coins_map]
    complete = (len(remaining) == 0) and not stopped
    doc = {"as_of": today.isoformat(), "complete": complete, "coins": coins_map}
    onboarding_store.write_json(DEX_PLATFORMS_FILE, doc)
    return {"fetched": fetched, "complete": complete, "coins": coins_map}


def reference_price(
    sym: str,
    today: date,
    *,
    coin_id: str | None = None,
    enrichment_doc: Mapping | None = None,
) -> float | None:
    """Return reference USD price: fresh close_1d (<= 3 days old), else enrichment price_usd, else None."""
    pts = [(d, v) for d, v in store.read_points("close_1d", sym.upper()) if d < today]
    if pts:
        latest_day, latest_val = max(pts, key=lambda item: item[0])
        if 0 < (today - latest_day).days <= MAX_CLOSE_AGE_DAYS:
            if math.isfinite(latest_val) and latest_val > 0.0:
                return float(latest_val)

    if isinstance(enrichment_doc, Mapping):
        coins = enrichment_doc.get("coins")
        if isinstance(coins, Mapping) and coin_id and coin_id in coins:
            raw = coins[coin_id].get("coingecko_usd") if isinstance(coins[coin_id], Mapping) else None
            if raw is not None:
                try:
                    v = float(raw)
                    if math.isfinite(v) and v > 0.0:
                        return v
                except (TypeError, ValueError):
                    pass
    return None


def build_proposal(
    platforms_doc: Mapping,
    *,
    today: date,
    approved_metadata: Mapping | None = None,
    enrichment_doc: Mapping | None = None,
    universe_counts: Mapping[str, int] | None = None,
    fetch_pools_fn: Callable[[str, list[str]], list[dict] | None] | None = None,
    client: httpx.Client | None = None,
    sleep=None,
    now: datetime | None = None,
    batch_id: str | None = None,
) -> dict | None:
    """Verify contract candidates against DexScreener pools + reference price and build one batch proposal."""
    coins = platforms_doc.get("coins") if isinstance(platforms_doc, Mapping) else None
    if not isinstance(coins, Mapping):
        return None

    approved_entries = (
        approved_metadata.get("entries")
        if isinstance(approved_metadata, Mapping) and isinstance(approved_metadata.get("entries"), Mapping)
        else {}
    )
    fetcher = fetch_pools_fn or (
        lambda chain, addrs: dex_fetch.fetch_pools(chain, addrs, client=client, sleep=sleep, now=now)
    )

    items: list[dict] = []
    rejected: list[dict] = []
    unmapped = 0

    for coin_id, info in sorted(coins.items()):
        if not isinstance(info, Mapping):
            continue
        sym = str(info.get("symbol") or "").strip().upper()
        if not sym:
            continue
        if universe_counts is not None and universe_counts.get(sym, 1) > 1:
            continue
        # Native coins (asset_platform_id is None/empty) are excluded even if bridged addresses exist
        if not info.get("asset_platform_id"):
            continue
        existing = approved_entries.get(sym)
        if isinstance(existing, Mapping) and existing.get("contracts"):
            continue
        platforms = info.get("platforms")
        if not isinstance(platforms, Mapping) or not platforms:
            continue

        ref = reference_price(sym, today, coin_id=str(coin_id), enrichment_doc=enrichment_doc)
        if ref is None:
            rejected.append({"symbol": sym, "chain": "", "address": "", "reason": "no_ref_price"})
            continue

        coin_items: list[dict] = []
        for cg_platform, raw_addr in sorted(platforms.items()):
            addr = str(raw_addr or "").strip()
            if not addr:
                continue
            ds_chain = dex_pools.map_chain(str(cg_platform))
            if ds_chain is None:
                unmapped += 1
                rejected.append({"symbol": sym, "chain": str(cg_platform).strip().lower(), "address": addr, "reason": "unmapped_platform"})
                continue
            raw_pairs = fetcher(ds_chain, [addr])
            if not raw_pairs:
                rejected.append({"symbol": sym, "chain": str(cg_platform).strip().lower(), "address": addr, "reason": "no_pool"})
                continue
            qpools = dex_pools.qualifying_pools(raw_pairs, addr, ds_chain)
            if not qpools:
                rejected.append({"symbol": sym, "chain": str(cg_platform).strip().lower(), "address": addr, "reason": "below_50k"})
                continue
            good_pools = [p for p in qpools if dex_pools.price_ok(p.price_usd, ref)]
            if not good_pools:
                rejected.append({"symbol": sym, "chain": str(cg_platform).strip().lower(), "address": addr, "reason": "price_mismatch"})
                continue
            best = max(good_pools, key=lambda p: p.liquidity_usd)
            diff_pct = abs(float(best.price_usd) - ref) / ref * 100.0
            coin_items.append(
                {
                    "symbol": sym,
                    "coin_id": str(coin_id),
                    "chain": str(cg_platform).strip().lower(),
                    "address": addr,
                    "liquidity_usd": round(sum(p.liquidity_usd for p in good_pools), 2),
                    "price_diff_pct": round(diff_pct, 2),
                }
            )
            if len(coin_items) >= ov.MAX_CONTRACTS:
                break
        items.extend(coin_items)

    if not items:
        return None
    bid = batch_id or f"dex-{today.strftime('%Y%m%d')}"
    return {"batch_id": bid[:40], "unmapped": unmapped, "items": items, "rejected": rejected}


def merged_metadata_doc(
    current_doc: Mapping | None,
    proposal: Mapping,
    *,
    decided_at: str,
) -> dict:
    """Merge a `dex-contracts` batch proposal into `coin_metadata.json` preserving existing fields."""
    base_entries = (
        copy.deepcopy(dict(current_doc.get("entries") or {}))
        if isinstance(current_doc, Mapping) and isinstance(current_doc.get("entries"), Mapping)
        else {}
    )
    batch_id = str(proposal.get("batch_id") or "dex-batch")[:40]
    decided = str(decided_at)[:40]

    for item in proposal.get("items") or ():
        if not isinstance(item, Mapping):
            continue
        sym = str(item.get("symbol") or "").strip().upper()
        cid = str(item.get("coin_id") or "").strip()
        chain = str(item.get("chain") or "").strip()
        addr = str(item.get("address") or "").strip()
        if not (sym and cid and chain and addr):
            continue

        entry = dict(base_entries.get(sym) or {})
        if entry.get("coin_id") not in (None, cid):
            continue                                   # the ticker's entry names another coin: never mix them
        entry.setdefault("coin_id", cid)
        entry["proposal_id"] = batch_id
        entry["decided_at"] = decided
        contracts = list(entry.get("contracts") or [])
        existing_keys = {(str(c.get("chain")), str(c.get("address"))) for c in contracts if isinstance(c, Mapping)}
        if (chain, addr) not in existing_keys and len(contracts) < ov.MAX_CONTRACTS:
            contracts.append(
                {
                    "chain": chain,
                    "address": addr,
                    "origin": "coingecko",
                    "verified": False,
                }
            )
        entry["contracts"] = contracts
        base_entries[sym] = entry

    return {
        "schema": ov.SCHEMAS[ov.COIN_METADATA],
        "entries": base_entries,
    }
