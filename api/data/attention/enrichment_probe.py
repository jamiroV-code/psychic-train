"""Enrichment while watching: pair identity probe + metadata adapter (Slice B, AC-B5, AC-B12).

Selects watching coins first (oldest `first_seen`), then placed members without a verified bar market in the
merged registry (capped at `enrichment_max_coins_per_run` keyed, `KEYLESS_CAP` = 2 keyless). Runs the
existing `pair_trading_identity_probe.probe` and `.propose` unchanged under one run-wide `Deadline` (180 s),
then fetches CoinGecko detail (`extras=True`) and price stats using the Demo key when present (never logged
or stored) and writes `onboarding/enrichment.json` (`coin-enrichment-v1`).
"""
from __future__ import annotations

import os
import time
from datetime import date, datetime, timezone
from typing import Callable

import httpx

from api.data.attention import coingecko_attention as cg
from api.data.attention import defillama, http_retry, onboarding_store, venue_client
from api.data.pair_trading import budget, collector, identity, sources

SCHEMA = "coin-enrichment-v1"
FILENAME = "enrichment.json"
KEYLESS_CAP = 2
DEFAULT_BUDGET_S = 180.0


class Deadline:
    """Run-wide monotonic deadline compatible with `probe(..., stop=deadline, acquire_timeout_s=deadline.left)`."""

    def __init__(self, budget_s: float = DEFAULT_BUDGET_S, *, clock: Callable[[], float] = time.monotonic):
        self._budget_s = max(0.0, float(budget_s))
        self._clock = clock
        self._started = float(clock())

    def left(self) -> float:
        return max(0.0, self._budget_s - (float(self._clock()) - self._started))

    def is_set(self) -> bool:
        return self.left() <= 0.0


def _has_verified_bar_market(coin_id: str, reg, bar_sources: set[str]) -> bool:
    coin = identity._entry(reg, coin_id)
    if coin is None:
        return False
    return any(
        m.status == "verified" and m.valid_to is None and m.source_id in bar_sources
        for m in coin.markets
    )


def new_rows(entry: dict, reg, rows: dict[str, sources.SourceRow] | None = None) -> int:
    """Count proposed rows that are verified, on a non-pending source, and absent from the merged registry."""
    src_rows = sources.load() if rows is None else rows
    cid = entry.get("coin_id")
    coin = identity._entry(reg, cid) if cid else None
    existing = {(m.source_id, m.market) for m in coin.markets} if coin is not None else set()
    count = 0
    for m in entry.get("markets") or []:
        if not isinstance(m, dict) or m.get("status") != "verified":
            continue
        sid = m.get("source_id")
        srow = src_rows.get(sid)
        if srow is None or (srow.approval or {}).get("status") == "pending":
            continue
        if (sid, m.get("market")) not in existing:
            count += 1
    return count


def _registry_row_count(cid: str, reg) -> int:
    coin = identity._entry(reg, cid)
    return len(coin.markets) if coin is not None else 0


def select(ledger: dict, reg, settings, previous: dict | None = None, *, keyed: bool = True,
           placed: set[str] | None = None) -> tuple[list[tuple[str, str]], bool]:
    """Pure selection: watching coins first (oldest `first_seen`), then placed members without a verified bar market."""
    coins = (ledger or {}).get("coins") or {}
    bar_sources = collector.collected_sources()
    checked = (previous or {}).get("checked") if isinstance(previous, dict) else {}
    checked = checked if isinstance(checked, dict) else {}

    watching: list[tuple[str, str, str]] = []
    members: list[tuple[str, str, str]] = []
    for cid, e in coins.items():
        if not isinstance(e, dict):
            continue
        sym = str(e.get("symbol") or "").upper()
        fs = str(e.get("first_seen") or "")
        st = e.get("state")
        if st == "watching":
            watching.append((fs, cid, sym))
        elif st == "member":
            if placed is not None and sym not in placed:
                continue
            if _has_verified_bar_market(cid, reg, bar_sources):
                continue
            prev_chk = checked.get(cid)
            if (isinstance(prev_chk, dict) and prev_chk.get("new_rows") == 0
                    and prev_chk.get("registry_rows") == _registry_row_count(cid, reg)):
                continue
            members.append((fs, cid, sym))

    watching.sort(key=lambda x: (x[0], x[1]))
    members.sort(key=lambda x: (x[0], x[1]))
    ordered = [(cid, sym) for _, cid, sym in watching] + [(cid, sym) for _, cid, sym in members]
    cap = settings.enrichment_max_coins_per_run if keyed else min(settings.enrichment_max_coins_per_run, KEYLESS_CAP)
    limited = (not keyed) and len(ordered) > cap
    return ordered[:cap], limited


def _defillama_slug(symbol: str) -> str | None:
    choice = defillama.saved_choice(symbol)
    if not isinstance(choice, dict):
        return None
    slug = choice.get("slug") or choice.get("name")
    return str(slug).strip() if isinstance(slug, str) and slug.strip() else None


def _attach_price_diffs(markets: list[dict], prices: dict[str, dict[str, float]], cg_usd: float | None) -> list[dict]:
    out = []
    for m in markets:
        row = dict(m)
        if cg_usd and cg_usd > 0:
            vprice = (prices.get(row.get("source_id") or "") or {}).get(row.get("market") or "")
            mult = row.get("multiplier") or 1
            if isinstance(vprice, (int, float)) and mult > 0:
                per_coin = float(vprice) / float(mult)
                row["price_diff_pct"] = round(((per_coin - cg_usd) / cg_usd) * 100.0, 2)
        out.append(row)
    return out


GATE_REFUSED = "coingecko gate refused"


def _build_cg_client(factory: Callable[[], httpx.Client], key: str | None, key_header: str) -> httpx.Client | None:
    def _mk() -> httpx.Client:
        c = factory()
        if key:
            c.headers[key_header] = key
        return c

    return sources.gated_client("coingecko-coin-detail", "collect", _mk)


def run(ledger: dict, settings, *, today: date, factory: Callable[[], httpx.Client] | None = None,
        sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic,
        utc_clock: Callable[[], datetime] | None = None, budget_s: float = DEFAULT_BUDGET_S,
        placed: set[str] | None = None) -> dict:
    """Run one enrichment pass and persist `enrichment.json`. Never logs or stores the Demo key."""
    from api.scripts import pair_trading_identity_probe as probe_mod

    key = os.environ.get(probe_mod.COINGECKO_KEY_ENV) or None
    keyed = bool(key)
    reg_merged = identity.load_registry()
    previous = onboarding_store.read_json(FILENAME)
    prev_checked = dict((previous or {}).get("checked") or {}) if isinstance(previous, dict) else {}

    selected, limited = select(ledger, reg_merged, settings, previous, keyed=keyed, placed=placed)
    coins_map = dict(selected)
    deadline = Deadline(budget_s, clock=clock)
    mk = factory or venue_client.make_client
    now_fn = utc_clock or (lambda: datetime.now(timezone.utc))

    if not coins_map:
        doc = {
            "schema": SCHEMA,
            "as_of": today.isoformat(),
            "probe_started_at": now_fn().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "stopped": None,
            "keyed": keyed,
            "limited": limited,
            "coins": {},
            "checked": prev_checked,
        }
        onboarding_store.write_json(FILENAME, onboarding_store.sanitize(doc))
        return doc

    cg_client = _build_cg_client(mk, key, probe_mod.COINGECKO_KEY_HEADER)
    if cg_client is None:
        return {
            "schema": SCHEMA,
            "as_of": today.isoformat(),
            "probe_started_at": now_fn().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "stopped": GATE_REFUSED,
            "keyed": keyed,
            "limited": limited,
            "coins": {},
            "checked": prev_checked,
        }

    try:
        reg_committed = identity.load_registry(overlay=False)
        res = probe_mod.probe(
            coins_map,
            factory=mk,
            sleep=sleep,
            clock=now_fn,
            stop=deadline,
            acquire_timeout_s=deadline.left,
        )
        new_coins = {cid: sym for cid, sym in coins_map.items() if cid not in reg_committed.coins}
        prop = probe_mod.propose(reg_committed, res, today.isoformat(), new_coins=new_coins)

        stopped = res.stopped
        out_coins: dict[str, dict] = {}
        checked = {cid: v for cid, v in prev_checked.items() if cid in (ledger.get("coins") or {})}

        cg_pacer = http_retry.Pacer(probe_mod.KEYED_PAUSE) if keyed else cg.PACER
        for cid, sym in selected:
            led_entry = (ledger.get("coins") or {}).get(cid) or {}
            prop_coin = (prop.get("coins") or {}).get(cid) or {}
            raw_markets = list(prop_coin.get("markets") or [])

            detail = None
            prices = None
            if not stopped:
                if deadline.is_set():
                    stopped = probe_mod.STOPPED
                else:
                    left = deadline.left()
                    g = budget.acquire("api.coingecko.com", 1, caller="enrichment", timeout_s=min(120.0, left))
                    if isinstance(g, budget.Refused):
                        stopped = f"ledger refused api.coingecko.com: {g.reason}"
                    else:
                        detail, dst = cg.fetch_coin_detail(
                            cid, client=cg_client, sleep=sleep,
                            retry_after_cap=min(cg.RETRY_AFTER_CAP_SECONDS, deadline.left()),
                            pacer=cg_pacer, extras=True,
                        )
                        budget.report("api.coingecko.com", used_weight_header=None,
                                      status=429 if dst == "capped" else (200 if detail else 503))
                        if dst == "capped":
                            stopped = "api.coingecko.com answered 429"
            if not stopped:
                if deadline.is_set():
                    stopped = probe_mod.STOPPED
                else:
                    left = deadline.left()
                    g = budget.acquire("api.coingecko.com", 1, caller="enrichment", timeout_s=min(120.0, left))
                    if isinstance(g, budget.Refused):
                        stopped = f"ledger refused api.coingecko.com: {g.reason}"
                    else:
                        prices, pst = cg.fetch_price_stats(
                            cid, client=cg_client, sleep=sleep,
                            retry_after_cap=min(cg.RETRY_AFTER_CAP_SECONDS, deadline.left()),
                            pacer=cg_pacer,
                        )
                        budget.report("api.coingecko.com", used_weight_header=None,
                                      status=429 if pst == "capped" else (200 if prices else 503))
                        if pst == "capped":
                            stopped = "api.coingecko.com answered 429"

            cg_usd = prices.get("last_price") if isinstance(prices, dict) else None
            markets = _attach_price_diffs(raw_markets, res.prices, cg_usd)
            contracts = [
                {"chain": ch, "address": addr, "origin": "coingecko", "verified": False}
                for ch, addr in ((detail or {}).get("platforms") or {}).items()
            ]
            repos = [
                {"url": u, "origin": "coingecko", "verified": False}
                for u in ((detail or {}).get("repos") or [])
            ]
            entry = {
                "coin_id": cid,
                "symbol": sym,
                "state": led_entry.get("state", "watching"),
                "class": led_entry.get("class", "unknown"),
                "coingecko_usd": cg_usd,
                "defillama_slug": _defillama_slug(sym),
                "contracts": contracts,
                "repos": repos,
                "markets": markets,
                "read_at": res.started_at,
            }
            if led_entry.get("state") == "member" and new_rows(entry, reg_merged) == 0:
                checked[cid] = {"new_rows": 0, "registry_rows": _registry_row_count(cid, reg_merged)}
                continue
            out_coins[cid] = entry
    finally:
        cg_client.close()

    doc = {
        "schema": SCHEMA,
        "as_of": today.isoformat(),
        "probe_started_at": res.started_at,
        "stopped": stopped,
        "keyed": keyed,
        "limited": limited,
        "coins": out_coins,
        "checked": checked,
    }
    clean = onboarding_store.sanitize(doc)
    onboarding_store.write_json(FILENAME, clean)
    return clean
