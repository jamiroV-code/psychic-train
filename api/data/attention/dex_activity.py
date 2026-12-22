"""DexScreener daily DEX activity collector (WP4 steps 32-33, AC-3, AC-4, AC-10)."""

from __future__ import annotations

import time
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from datetime import date, datetime, timedelta, timezone

import httpx

from api.data.attention import (
    dex_fetch,
    dex_pools,
    llm_onboarding_overlay as ov,
    source_halt,
    web_evidence,
)
from api.data.attention.perp_fetch import SourceStopped

STORE_DEX_ACTIVITY = "dex_activity"
DEX_ACTIVITY_TIME_BUDGET_S = 180
_VALID_STOPPED = frozenset({"none", "http-429", "budget"})


def _unique_symbols(
    symbols: Iterable[str],
    universe_counts: Mapping[str, int] | None,
) -> list[str]:
    cleaned = [str(s).strip().upper() for s in symbols if str(s).strip()]
    counts = universe_counts if universe_counts is not None else Counter(cleaned)
    out: list[str] = []
    seen: set[str] = set()
    for sym in cleaned:
        if sym in seen:
            continue
        seen.add(sym)
        if counts.get(sym, 1) > 1:
            continue
        out.append(sym)
    return out


def _approved_contracts_by_symbol() -> dict[str, list[tuple[str, str]]]:
    """Read mapped `(dexscreener_chain, address)` pairs strictly from approved `coin_metadata.json`."""
    doc = ov.read_approved(ov.COIN_METADATA)
    entries = doc.get("entries") if isinstance(doc, Mapping) else None
    if not isinstance(entries, Mapping):
        return {}
    out: dict[str, list[tuple[str, str]]] = {}
    for sym, entry in entries.items():
        if not isinstance(entry, Mapping):
            continue
        contracts = entry.get("contracts")
        if not isinstance(contracts, list):
            continue
        mapped: list[tuple[str, str]] = []
        for c in contracts:
            if not isinstance(c, Mapping):
                continue
            ds_chain = dex_pools.map_chain(str(c.get("chain") or ""))
            addr = str(c.get("address") or "").strip()
            if ds_chain and addr:
                mapped.append((ds_chain, addr))
        if mapped:
            out[str(sym).strip().upper()] = mapped
    return out


def _maybe_propose_contracts(
    eligible_symbols: list[str],
    approved: Mapping[str, list[tuple[str, str]]],
    today: date,
    now_dt: datetime,
    *,
    client: httpx.Client | None,
    sleep,
    universe_counts: Mapping[str, int] | None = None,
) -> str:
    """Map verified contracts for coins that have none, straight into `coin_metadata.json` (owner 21-12-26: it
    should go automatically; no card). Only contracts `dex_contracts.build_proposal` verifies are written: a
    DexScreener pool with at least $50k liquidity whose price matches the coin's reference price."""
    from api.data.attention import coverage_filler, dex_contracts, onboarding_store

    missing = [s for s in eligible_symbols if s not in approved]
    if not missing:
        return "none"
    platforms_doc = onboarding_store.read_json(dex_contracts.DEX_PLATFORMS_FILE)
    if not isinstance(platforms_doc, Mapping):
        return "none"                                  # coins not fetched yet are simply not proposed today

    enr_doc = onboarding_store.read_json("enrichment.json")
    approved_doc = ov.read_approved(ov.COIN_METADATA)
    proposal = dex_contracts.build_proposal(
        platforms_doc,
        today=today,
        approved_metadata=approved_doc,
        enrichment_doc=enr_doc if isinstance(enr_doc, Mapping) else None,
        universe_counts=universe_counts,
        client=client,
        sleep=sleep,
        now=now_dt,
    )
    if proposal is None:
        return "none"
    try:
        return coverage_filler.apply_contracts(proposal, now_dt)
    except Exception as exc:  # noqa: BLE001 - mapping never hides the pool points written this run
        return f"unavailable-{type(exc).__name__}"


def run(
    symbols: Iterable[str],
    client: httpx.Client | None,
    today: date,
    sleep,
    *,
    now: datetime | None = None,
    monotonic: Callable[[], float] | None = None,
    universe_counts: Mapping[str, int] | None = None,
    budget_s: float = DEX_ACTIVITY_TIME_BUDGET_S,
) -> str:
    """Collect rolling 24h DEX activity for approved-contract coins and return a fixed-token summary."""
    now_dt = now or datetime(today.year, today.month, today.day, 7, 30, tzinfo=timezone.utc)
    if universe_counts is None:
        return "skipped coins=0/0 pools=0 na=0 stopped=none proposal=none"
    halted, halt_reason = source_halt.is_halted("dex_activity", now=now_dt)
    if halted:
        tok = halt_reason if halt_reason in _VALID_STOPPED else "none"
        return f"skipped coins=0/0 pools=0 na=0 stopped={tok} proposal=none"

    clock = monotonic or time.monotonic
    deadline = clock() + float(budget_s)
    yesterday = today - timedelta(days=1)
    now_iso = now_dt.astimezone(timezone.utc).isoformat()

    uniq = _unique_symbols(symbols, universe_counts)
    approved = _approved_contracts_by_symbol()

    written = 0
    eligible = 0
    total_pools = 0
    na = 0
    stopped = "none"

    for sym in uniq:
        contracts = approved.get(sym)
        if not contracts:
            na += 1
            continue
        eligible += 1
        coin_pools: list[dex_pools.DexPool] = []
        any_capped = False
        coin_failed = False
        try:
            by_chain: dict[str, list[str]] = {}
            for ds_chain, addr in contracts:
                by_chain.setdefault(ds_chain, []).append(addr)
            for ds_chain, addrs in by_chain.items():
                fetched = dex_fetch.fetch_pools_with_cap(
                    ds_chain,
                    addrs,
                    client=client,
                    sleep=sleep,
                    now=now_dt,
                    deadline=deadline,
                    monotonic=clock,
                )
                if fetched is None:
                    coin_failed = True
                    break
                raw_pairs, resp_capped = fetched
                if resp_capped:
                    any_capped = True
                for addr in addrs:
                    coin_pools.extend(dex_pools.qualifying_pools(raw_pairs, addr, ds_chain))
        except SourceStopped as exc:
            stopped = exc.reason if exc.reason in _VALID_STOPPED else "budget"
            break

        if coin_failed:
            continue
        day = dex_pools.aggregate(coin_pools, pools_capped=any_capped)
        if day is None:
            continue
        extra = {
            "window_end_utc": now_iso,
            "buy_share": day.buy_share,
            "liquidity_usd": day.liquidity_usd,
            "pools": day.pools,
            "buys": day.buys,
            "sells": day.sells,
            "pools_capped": day.pools_capped,
        }
        w = web_evidence.commit_points(
            STORE_DEX_ACTIVITY,
            sym,
            [(yesterday, day.value, False, "dexscreener", extra)],
            now=now_dt,
            method="dexscreener-pools-24h",
            positive=True,
        )
        if w:
            written += w
            total_pools += day.pools

    if stopped == "none":
        proposal_tok = _maybe_propose_contracts(uniq, approved, today, now_dt, client=client, sleep=sleep,
                                              universe_counts=universe_counts)
    else:
        proposal_tok = "none"
    status = "partial" if stopped != "none" else "ok"
    return (
        f"{status} coins={written}/{eligible} pools={total_pools} "
        f"na={na} stopped={stopped} proposal={proposal_tok}"
    )
