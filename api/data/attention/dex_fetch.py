"""Keyless HTTP fetcher for DexScreener pair pools (WP4 steps 29-31, AC-6, FR-13).

P-05 note: P-05 not run yet; shipped defaults are DEX_ENDPOINT_MODE = "token-pairs"
and budget share 240/60s (documented limit 300/60s).
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from datetime import datetime, timezone
from urllib.parse import quote, urlsplit

import httpx

from api.data.attention import dex_pools, http_retry, source_halt
from api.data.attention.ledger_pacer import LedgerPacer, LedgerRefused
from api.data.attention.perp_fetch import SourceStopped
from api.data.pair_trading import sources

DEX_ENDPOINT_MODE = "token-pairs"  # "token-pairs" | "tokens"
DEX_SOURCE_ID = "dexscreener-pairs"
DEX_LEDGER_KEY = "dexscreener"
DEX_BATCH_SIZE = 30
DEX_BASE_URL = "https://api.dexscreener.com"

USER_AGENT = "my-site-dex-activity/1.0 (+https://github.com/jamiroV-code/psychic-train)"
_RETRY_STATUSES = (500, 502, 503)


def _gated_client(
    url: str,
    client: httpx.Client | None,
) -> tuple[httpx.Client | None, bool]:
    host = urlsplit(url).hostname
    row = sources.load().get(DEX_SOURCE_ID)
    if row is None or host not in row.hosts:
        return None, False
    own = client is None
    factory = (lambda: httpx.Client(timeout=15.0)) if own else (lambda: client)
    gated = sources.gated_client(DEX_SOURCE_ID, "collect", factory)
    if gated is None:
        return None, False
    return gated, own


def _normalize_pairs(payload: object) -> list[dict] | None:
    if isinstance(payload, list):
        return [r for r in payload if isinstance(r, dict)]
    if isinstance(payload, dict) and isinstance(payload.get("pairs"), list):
        return [r for r in payload["pairs"] if isinstance(r, dict)]
    return None


def _fetch_one(
    url: str,
    *,
    client: httpx.Client | None,
    sleep,
    now: datetime | None,
    deadline: float | None,
    monotonic: Callable[[], float] | None,
    notes: list[str] | None,
) -> list[dict] | None:
    if deadline is not None:
        clock = monotonic or time.monotonic
        if clock() >= deadline:
            raise SourceStopped("budget")
    gated, own = _gated_client(url, client)
    if gated is None:
        if notes is not None:
            notes.append(f"{DEX_SOURCE_ID}: host gate refused")
        return None

    sleep_fn = sleep or (lambda _: None)
    now_dt = now or datetime.now(timezone.utc)
    pacer_clock = (lambda: now_dt.timestamp()) if now is not None else time.time
    pacer = LedgerPacer(DEX_LEDGER_KEY, weight=1, caller="dex_activity", timeout_s=60.0, clock=pacer_clock)
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    try:
        resp = http_retry.get_with_retry(
            gated,
            url,
            headers=headers,
            retries=2,
            base=1.0,
            timeout=15.0,
            retry_statuses=_RETRY_STATUSES,
            sleep=sleep_fn,
            pacer=pacer,
        )
    except LedgerRefused:
        raise SourceStopped("budget")
    except httpx.HTTPError:
        return None
    finally:
        if own:
            gated.close()

    if resp.status_code == 429:
        source_halt.halt("dex_activity", now=now_dt, reason="http-429")
        raise SourceStopped("http-429")
    if resp.status_code != 200:
        return None
    ctype = (resp.headers.get("content-type") or "").lower()
    if ctype and "json" not in ctype:
        return None
    try:
        payload = resp.json()
    except ValueError:
        return None
    return _normalize_pairs(payload)


def fetch_pools_with_cap(
    chain: str,
    addresses: Sequence[str],
    *,
    client: httpx.Client | None = None,
    sleep=None,
    now: datetime | None = None,
    deadline: float | None = None,
    monotonic: Callable[[], float] | None = None,
    mode: str | None = None,
    notes: list[str] | None = None,
) -> tuple[list[dict], bool] | None:
    """Fetch DexScreener pairs for `addresses` on `chain` and track per-response 30-pool capping.

    All-or-nothing per call: if any address or batch request fails (5xx, non-JSON, wrong shape),
    returns None so the caller never commits a partial pool set as a full day (C-2).
    """
    clean_chain = str(chain or "").strip().lower()
    clean_addrs = [str(a).strip() for a in addresses if str(a).strip()]
    if not clean_chain or not clean_addrs:
        return [], False

    active_mode = DEX_ENDPOINT_MODE if mode is None else mode
    if active_mode not in ("token-pairs", "tokens"):
        raise ValueError(f"unsupported DexScreener mode: {active_mode!r}")

    urls: list[str] = []
    if active_mode == "token-pairs":
        for addr in clean_addrs:
            urls.append(f"{DEX_BASE_URL}/token-pairs/v1/{quote(clean_chain, safe='')}/{quote(addr, safe='')}")
    else:
        for i in range(0, len(clean_addrs), DEX_BATCH_SIZE):
            chunk = ",".join(quote(a, safe="") for a in clean_addrs[i : i + DEX_BATCH_SIZE])
            urls.append(f"{DEX_BASE_URL}/tokens/v1/{quote(clean_chain, safe='')}/{chunk}")

    out: list[dict] = []
    any_capped = False
    for url in urls:
        pairs = _fetch_one(
            url,
            client=client,
            sleep=sleep,
            now=now,
            deadline=deadline,
            monotonic=monotonic,
            notes=notes,
        )
        if pairs is None:
            return None
        if dex_pools.is_capped(pairs):
            any_capped = True
        out.extend(pairs)
    return out, any_capped


def fetch_pools(
    chain: str,
    addresses: Sequence[str],
    *,
    client: httpx.Client | None = None,
    sleep=None,
    now: datetime | None = None,
    deadline: float | None = None,
    monotonic: Callable[[], float] | None = None,
    mode: str | None = None,
    notes: list[str] | None = None,
) -> list[dict] | None:
    """Fetch DexScreener pairs for `addresses` on `chain` using the active endpoint mode."""
    res = fetch_pools_with_cap(
        chain,
        addresses,
        client=client,
        sleep=sleep,
        now=now,
        deadline=deadline,
        monotonic=monotonic,
        mode=mode,
        notes=notes,
    )
    return None if res is None else res[0]
