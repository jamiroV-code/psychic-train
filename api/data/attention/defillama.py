"""DefiLlama daily fees per coin, for the Discovery `defillama` source (DeFi, L1 and L2 coins only).

The series is the daily fees (USD) users paid to the coin's protocol or chain: a deliberate on-chain act, so a rising
line reads as rising use. Fees, not TVL, because TVL moves with the coin's own price. Keyless public API
(`api.llama.fi`).

A coin is matched on its CoinGecko id, which the Discovery universe rows carry and DefiLlama lists as `gecko_id` on
both protocols (`/protocols`) and chains (`/v2/chains`), and on parent groups (`/lite/protocols2` parentProtocols).
Many big protocols now carry their gecko_id only on the parent group (Uniswap, Ethena, Chainlink, Sky), or on one old
child (Aave on aave-v2, Jupiter on its aggregator), so the parent group is a candidate too: its fees summary under the
plain parent slug covers every child (checked from the owner's PC 25-12-26; `parent%23x` answers 400). The candidate
with the most fees over its last 30 completed days wins, and that choice is saved in `attention/defillama_map.json`
so a coin never switches series (and scales) halfway through its history. The whole history is read again each day,
so a re-resolved choice replaces the series as a whole. Choices saved before parents were read (no `"v": 2`) are
resolved once more. A coin with no match, or whose matches paid no fees in 30 days, is `no protocol`: a fact about
the coin, not an outage, but it is checked again every `NONE_RECHECK_DAYS` days, since DefiLlama adds and regroups
protocols. Fetchers never raise.
"""
from __future__ import annotations

import json
import re
import threading
import time
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote

import httpx

from api.data import cache
from api.data.attention.types import MIN_HISTORY_DAYS, SourceSeries

SOURCE = "defillama"
BASE = "https://api.llama.fi"
TIMEOUT = 30.0
DIRECTORY_TTL_SECONDS = 6 * 3600
MAX_CANDIDATES = 4
RECENT_DAYS = 30
NONE_RECHECK_DAYS = 7
MAP_VERSION = 2

_lock = threading.Lock()
_directory_cache: tuple[float, dict, dict] | None = None
_ids_cache: dict[str, str] | None = None


def map_path():
    return cache.CACHE_ROOT / "attention" / "defillama_map.json"


def _failure_reason(exc: Exception) -> str:
    m = re.search(r"\b([45]\d\d)\b", str(exc))
    return f"fetch-failed: {type(exc).__name__}" + (f" HTTP {m.group(1)}" if m else "")


def _day(ts: float) -> date:
    return datetime.fromtimestamp(ts, tz=timezone.utc).date()


def _directory(client: httpx.Client) -> tuple[dict, dict, dict | None]:
    """(protocols by gecko_id, chains by gecko_id, parent slug by gecko_id), cached for `DIRECTORY_TTL_SECONDS`."""
    global _directory_cache
    with _lock:
        if _directory_cache and time.monotonic() - _directory_cache[0] < DIRECTORY_TTL_SECONDS:
            return _directory_cache[1], _directory_cache[2], _directory_cache[3]
    protocols: dict[str, list[str]] = {}
    parent_slugs: dict[str, str] = {}
    for p in sorted(_get_json(client, "/protocols"), key=lambda p: -(p.get("tvl") or 0)):
        if p.get("gecko_id") and p.get("slug"):
            protocols.setdefault(p["gecko_id"], []).append(p["slug"])
        pid, pslug = p.get("parentProtocol"), p.get("parentProtocolSlug")
        if isinstance(pid, str) and isinstance(pslug, str) and pslug:
            parent_slugs.setdefault(pid, pslug)
    chains: dict[str, str] = {}
    for c in _get_json(client, "/v2/chains"):
        if c.get("gecko_id") and c.get("name"):
            chains.setdefault(c["gecko_id"], c["name"])
    parents: dict[str, str] | None = {}
    try:
        lite = _get_json(client, "/lite/protocols2")
    except (httpx.HTTPError, ValueError):
        lite = None
    if not isinstance(lite, dict) or not isinstance(lite.get("parentProtocols"), list):
        parents = None  # unknown this time: children still resolve, but the choice is not final (see fetch_series)
    for pp in lite["parentProtocols"] if parents is not None else []:
        pid, gecko = pp.get("id"), pp.get("gecko_id")
        if not (isinstance(pid, str) and pid.startswith("parent#") and gecko):
            continue
        # The fees summary takes the plain slug; children name it (Sky's group is parent#maker, so never guess
        # from the coin's name).
        parents.setdefault(gecko, parent_slugs.get(pid) or pid.removeprefix("parent#"))
    if parents is None:
        return protocols, chains, None  # not cached, so the parent list is asked again on the next coin
    with _lock:
        _directory_cache = (time.monotonic(), protocols, chains, parents)
    return protocols, chains, parents


def _get_json(client: httpx.Client, path: str):
    resp = client.get(BASE + path, timeout=TIMEOUT)
    resp.raise_for_status()
    return resp.json()


def _coin_ids() -> dict[str, str]:
    """symbol -> CoinGecko id, from the Discovery universe rows."""
    global _ids_cache
    if _ids_cache is None:
        from api.analytics.attention.universe import load_universe_rows

        rows, _ = load_universe_rows()
        _ids_cache = {str(r["symbol"]).upper(): r["id"] for r in rows if r.get("id")}
    return _ids_cache


def _fees_path(kind: str, name: str) -> str:
    return f"/summary/fees/{quote(name)}" if kind == "protocol" else f"/overview/fees/{quote(name)}"


def _fees(client: httpx.Client, kind: str, name: str) -> list[tuple[date, float]]:
    """Daily fees for a protocol slug or chain name; [] when DefiLlama has none (HTTP 4xx)."""
    resp = client.get(BASE + _fees_path(kind, name), params={"dataType": "dailyFees"}, timeout=TIMEOUT)
    if 400 <= resp.status_code < 500:
        return []
    resp.raise_for_status()
    chart = resp.json().get("totalDataChart") or []
    return [(_day(ts), float(v)) for ts, v in chart if v is not None]


def _recent(points: list[tuple[date, float]], today: date) -> float:
    start = today - timedelta(days=RECENT_DAYS)
    return sum(v for d, v in points if start <= d < today)


def _read_map() -> dict:
    try:
        data = json.loads(map_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _is_none(choice) -> bool:
    return choice is None or (isinstance(choice, dict) and choice.get("none") is True)


def saved_choice(symbol: str) -> dict | None:
    """Read-only lookup of a symbol's stored DefiLlama protocol/chain choice; None if absent or `no protocol`.

    No network."""
    choice = _read_map().get(str(symbol).upper())
    return dict(choice) if isinstance(choice, dict) and not _is_none(choice) else None


def _needs_resolve(sym: str, saved: dict, today: date) -> bool:
    if sym not in saved:
        return True
    choice = saved[sym]
    if not isinstance(choice, dict) or choice.get("v") != MAP_VERSION:
        return True  # saved before parent groups were read, or the old bare "none"
    if choice.get("none") is True:
        try:
            checked = date.fromisoformat(str(choice.get("checked")))
        except ValueError:
            return True
        return (today - checked).days >= NONE_RECHECK_DAYS
    return False


def _save_choice(sym: str, choice: dict | None) -> None:
    saved = _read_map()
    saved[sym] = choice
    map_path().parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_write_json(saved, map_path())


def fetch_series(sym: str, client: httpx.Client, today: date) -> SourceSeries:
    sym = sym.upper()
    try:
        saved = _read_map()
        choice = saved.get(sym)
        if not _needs_resolve(sym, saved, today):
            if _is_none(choice):
                return SourceSeries(SOURCE, sym, [], "unavailable", "no protocol")
            points = _fees(client, choice["kind"], choice["name"])
        else:
            gecko = _coin_ids().get(sym)
            protocols, chains, parents = _directory(client)
            candidates = []
            final = parents is not None
            if final and gecko in parents:
                candidates.append(("protocol", parents[gecko]))
            candidates += [("protocol", s) for s in protocols.get(gecko, [])[:MAX_CANDIDATES]
                           if ("protocol", s) not in candidates]
            if gecko in chains:
                candidates.append(("chain", chains[gecko]))
            best: tuple[float, tuple[str, str], list] | None = None
            server_error = False
            for kind, name in candidates:
                try:
                    pts = _fees(client, kind, name)
                except httpx.HTTPStatusError as exc:
                    # DefiLlama answers 500 "Internal server error" for a chain it has no fees for (Bittensor EVM,
                    # checked 20-12-26): no data for this candidate, not a failed coin.
                    if exc.response is None or exc.response.status_code < 500:
                        raise
                    server_error = True
                    continue
                total = _recent(pts, today)
                if total > 0 and (best is None or total > best[0]):
                    best = (total, (kind, name), pts)
            if best is None:
                if server_error and isinstance(choice, dict) and not _is_none(choice):
                    # Keep a working old choice through a passing 5xx instead of dropping the coin.
                    points = _fees(client, choice["kind"], choice["name"])
                else:
                    if not server_error and final:  # a 5xx may be passing: ask again tomorrow, don't save "none"
                        _save_choice(sym, {"none": True, "checked": today.isoformat(), "v": MAP_VERSION})
                    return SourceSeries(SOURCE, sym, [], "unavailable", "no protocol")
            else:
                # Without the parent list the choice is kept but resolved again next time (no "v").
                _save_choice(sym, {"kind": best[1][0], "name": best[1][1]} | ({"v": MAP_VERSION} if final else {}))
                points = best[2]
    except Exception as exc:  # noqa: BLE001 - classified, never raised
        return SourceSeries(SOURCE, sym, [], "unavailable", _failure_reason(exc))
    pts = sorted({d: v for d, v in points if d < today and v == v and v >= 0}.items())
    if not pts:
        return SourceSeries(SOURCE, sym, [], "unavailable", "empty response")
    ok = len(pts) >= MIN_HISTORY_DAYS
    return SourceSeries(SOURCE, sym, pts, "ok" if ok else "insufficient-history", "" if ok else f"{len(pts)} days")
