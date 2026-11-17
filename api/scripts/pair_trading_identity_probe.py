"""Owner-PC identity probe (Phase 01 Step G5; contracts REF section 5). Read-only instrument metadata only.

Reads, for the coins in the committed `identity.json`:
  - Binance spot and USD-M `exchangeInfo`, Bybit `instruments-info` (spot and linear), Hyperliquid `meta`;
  - CoinGecko coin detail with its exchange tickers (the independent mapping), one coin at a time, throttled.

Every host is checked against `sources.json` before a client exists (`sources.gated_client`): a source that is not
approved for `collect`, or a host not listed on its row, is refused and nothing is requested. The run stops at the
first HTTP 429 and writes what it has, marked as stopped.

Output (never anything else): `cache/pair_trading/identity_probe/<UTC date>/proposal.json` (registry-shaped
proposed rows) and `report.md` (differences against the committed registry). It never edits `identity.json`; rows
enter that file only through the owner's review (Step G6).

Proposal rule (REF 5 rule 2): a venue market is proposed `verified` only when the venue lists it as trading AND the
CoinGecko tickers name the same coin id on that venue with the same base and quote; every other ticker match is
`unverified`. A market under a lineage prior symbol is `legacy`. A `multiplier` other than 1 is read from the
spelling of the venue's base-asset field (`1000SHIB`, `SHIB1000`, `kPEPE`), not from a contract field, so such
rows are always `unverified` and carry the flag `MULTIPLIER_FLAG` until an announcement or owner check confirms it.

Each run writes a new `<UTC date>/<HHMMSS>` directory and never overwrites an earlier run.

    uv run --project api python api/scripts/pair_trading_identity_probe.py [--sleep 15] [--limit N]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
from urllib.parse import urlsplit

import httpx

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from api.data import cache  # noqa: E402
from api.data.pair_trading import identity, sources  # noqa: E402

QUOTES = ("USDT", "USDC", "USD")
# probe source id -> (bar source id the rows are proposed for, URL, CoinGecko ticker identifiers for that venue)
VENUE_LISTS = {
    "binance-spot-instruments": ("binance-spot", "https://api.binance.com/api/v3/exchangeInfo", {"binance"}),
    "binance-usdm-instruments": ("binance-usdm", "https://fapi.binance.com/fapi/v1/exchangeInfo", set()),
    "bybit-instruments": (None, "https://api.bybit.com/v5/market/instruments-info", {"bybit_spot"}),
    "hyperliquid-meta": ("hyperliquid-perp", "https://api.hyperliquid.xyz/info", set()),
}
COINGECKO = "coingecko-coin-detail"
COINGECKO_URL = "https://api.coingecko.com/api/v3/coins/{id}"
MULTIPLIER_FLAG = "multiplier read from base-asset spelling; needs announcement"
_MULT = [(re.compile(r"^(1000000|10000|1000)([A-Z0-9]+)$"), 1, 2), (re.compile(r"^([A-Z0-9]+?)(1000000|10000|1000)$"), 2, 1),
         (re.compile(r"^k([A-Z0-9]+)$"), None, 1)]


class RateLimited(Exception):
    """HTTP 429: the run stops here."""


class Refused(Exception):
    """The source is not approved for collect, or the host is not on its row."""


@dataclass
class VenueMarket:
    source_id: str          # bar source id the row is proposed for
    market: str
    kind: str
    base: str               # venue base asset as given
    quote: str
    multiplier: int
    coin_symbol: str        # base with the multiplier removed
    listing_ms: int | None
    evidence_ref: str


@dataclass
class ProbeResult:
    started_at: str
    venues: dict[str, list[VenueMarket]] = field(default_factory=dict)
    mapping: dict[str, list[dict]] = field(default_factory=dict)      # coin id -> CoinGecko tickers (projected)
    mapping_symbol: dict[str, str] = field(default_factory=dict)
    refused: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    stopped: str | None = None


def split_multiplier(base: str) -> tuple[str, int]:
    """Venue base-asset field -> (coin symbol, units per contract)."""
    for rx, mult_group, sym_group in _MULT:
        m = rx.match(base)
        if m:
            return m.group(sym_group), 1000 if mult_group is None else int(m.group(mult_group))
    return base, 1


def _get(client: httpx.Client, method: str, url: str, **kw) -> dict | list:
    r = client.request(method, url, **kw)
    if r.status_code == 429:
        raise RateLimited(f"{urlsplit(url).hostname} answered 429")
    r.raise_for_status()
    return r.json()


def _client(source_id: str, url: str, factory: Callable[[], httpx.Client]) -> httpx.Client:
    host = urlsplit(url).hostname
    row = sources.load().get(source_id)
    if row is None or host not in row.hosts:
        raise Refused(f"{source_id}: host {host} is not on its approved row")
    client = sources.gated_client(source_id, "collect", factory)
    if client is None:
        raise Refused(f"{source_id}: not approved for collect")
    return client


def _binance(data: dict, source_id: str, kind: str, ref: str) -> list[VenueMarket]:
    out = []
    for s in data.get("symbols", []):
        if s.get("status") != "TRADING" or s.get("quoteAsset") not in QUOTES:
            continue
        if kind == "perp" and s.get("contractType") != "PERPETUAL":
            continue
        sym, mult = split_multiplier(s["baseAsset"])
        out.append(VenueMarket(source_id, s["symbol"], kind, s["baseAsset"], s["quoteAsset"], mult, sym,
                               s.get("onboardDate"), ref))
    return out


def _bybit(data: dict, category: str, ref: str) -> list[VenueMarket]:
    out = []
    for s in (data.get("result") or {}).get("list", []):
        if s.get("status") != "Trading" or s.get("quoteCoin") not in QUOTES:
            continue
        if category == "linear" and s.get("contractType") != "LinearPerpetual":
            continue
        sym, mult = split_multiplier(s["baseCoin"])
        launch = s.get("launchTime")
        out.append(VenueMarket("bybit-linear" if category == "linear" else "bybit-spot", s["symbol"],
                               "perp" if category == "linear" else "spot", s["baseCoin"], s["quoteCoin"], mult, sym,
                               int(launch) if launch else None, ref))
    return out


def _hyperliquid(data: dict, ref: str) -> list[VenueMarket]:
    out = []
    for a in data.get("universe", []):
        if a.get("isDelisted"):
            continue
        sym, mult = split_multiplier(a["name"])
        out.append(VenueMarket("hyperliquid-perp", a["name"], "perp", a["name"], "USDC", mult, sym, None, ref))
    return out


def probe(coin_ids: list[str], *, factory: Callable[[], httpx.Client], sleep: Callable[[float], None] = time.sleep,
          pause: float = 15.0) -> ProbeResult:
    res = ProbeResult(started_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    try:
        for sid, (_, url, _) in VENUE_LISTS.items():
            try:
                client = _client(sid, url, factory)
            except Refused as exc:
                res.refused.append(str(exc))
                continue
            with client:
                try:
                    if sid == "binance-spot-instruments":
                        res.venues[sid] = _binance(_get(client, "GET", url), "binance-spot", "spot", url)
                    elif sid == "binance-usdm-instruments":
                        res.venues[sid] = _binance(_get(client, "GET", url), "binance-usdm", "perp", url)
                    elif sid == "bybit-instruments":
                        rows = []
                        for cat in ("spot", "linear"):
                            rows += _bybit(_get(client, "GET", url, params={"category": cat, "limit": 1000}), cat,
                                           f"{url}?category={cat}")
                        res.venues[sid] = rows
                    else:
                        res.venues[sid] = _hyperliquid(_get(client, "POST", url, json={"type": "meta"}), url)
                except httpx.HTTPError as exc:
                    res.errors.append(f"{sid}: {type(exc).__name__}: {exc}")
        try:
            client = _client(COINGECKO, COINGECKO_URL.format(id="x"), factory)
        except Refused as exc:
            res.refused.append(str(exc))
            return res
        with client:
            for i, cid in enumerate(coin_ids):
                if i:
                    sleep(pause)
                try:
                    doc = _get(client, "GET", COINGECKO_URL.format(id=cid),
                               params={"localization": "false", "tickers": "true", "market_data": "false",
                                       "community_data": "false", "developer_data": "false"})
                except httpx.HTTPError as exc:
                    res.errors.append(f"{COINGECKO} {cid}: {type(exc).__name__}: {exc}")
                    continue
                res.mapping_symbol[cid] = str(doc.get("symbol", "")).upper()
                res.mapping[cid] = [{"base": str(t.get("base", "")).upper(), "target": str(t.get("target", "")).upper(),
                                     "venue": (t.get("market") or {}).get("identifier"), "coin_id": t.get("coin_id")}
                                    for t in doc.get("tickers", [])]
    except RateLimited as exc:
        res.stopped = str(exc)
    return res


def _iso_ms(ms: int | None) -> tuple[str | None, str | None]:
    if not ms:
        return None, None
    at = datetime.fromtimestamp(ms / 1000, tz=timezone.utc)
    return at.date().isoformat(), at.strftime("%Y-%m-%dT%H:%M:%SZ")


def propose(reg: identity.Registry, res: ProbeResult, today: str) -> dict:
    """Registry-shaped proposal: every venue market whose coin symbol (or a lineage prior symbol) is a registry
    coin's symbol, with a proposed status and the evidence that produced it."""
    cg_venues = {sid: ids for sid, (_, _, ids) in VENUE_LISTS.items()}
    coins = {}
    for cid, coin in reg.coins.items():
        priors = {r.prior_symbol for r in coin.lineage}
        mapped = res.mapping.get(cid, [])
        flags = []
        if cid in res.mapping_symbol and res.mapping_symbol[cid] != coin.symbol:
            flags.append(f"CoinGecko symbol {res.mapping_symbol[cid]} differs from {coin.symbol}")
        markets = []
        for probe_id, rows in res.venues.items():
            for m in rows:
                if m.coin_symbol != coin.symbol and m.coin_symbol not in priors:
                    continue
                venue_ids = cg_venues[probe_id] if m.kind == "spot" else set()
                named = any(t["venue"] in venue_ids and t["coin_id"] == cid and t["base"] == m.base
                            and t["target"] == m.quote for t in mapped)
                if m.coin_symbol in priors:
                    status, method = "legacy", "venue-field"
                elif named and m.multiplier == 1 and not flags:
                    status, method = "verified", "third-party-mapping"
                else:
                    status, method = "unverified", "venue-field"
                d, at = _iso_ms(m.listing_ms)
                basis = "venue-onboard-field" if at else "unknown"
                markets.append({"source_id": m.source_id, "market": m.market, "kind": m.kind, "quote": m.quote,
                                "multiplier": m.multiplier, "status": status,
                                "evidence": {"method": method, "ref": m.evidence_ref, "checked_at": today},
                                "listing_start": {"date": d, "at": at, "basis": basis},
                                "valid_from": None, "valid_to": None,
                                "flags": [MULTIPLIER_FLAG] if m.multiplier != 1 else []})
        coins[cid] = {"symbol": coin.symbol, "alt_ids": coin.alt_ids, "markets": markets,
                      "lineage": [r.model_dump() for r in coin.lineage], "flags": flags,
                      "mapping_read": cid in res.mapping}
    return {"as_of": today, "status": "proposed", "probe_started_at": res.started_at, "stopped": res.stopped,
            "refused": res.refused, "errors": res.errors, "coins": coins}


def report(reg: identity.Registry, proposal: dict) -> str:
    lines = [f"# Identity probe {proposal['as_of']}", "",
             f"- started: {proposal['probe_started_at']}",
             f"- stopped early: {proposal['stopped'] or 'no'}",
             f"- refused sources: {', '.join(proposal['refused']) or 'none'}",
             f"- errors: {len(proposal['errors'])}", ""]
    counts = {"verified": 0, "unverified": 0, "legacy": 0}
    lines += ["| coin | symbol | committed rows | proposed rows | flags |", "|---|---|---|---|---|"]
    for cid, p in proposal["coins"].items():
        for m in p["markets"]:
            counts[m["status"]] += 1
        committed = ", ".join(f"{m.source_id}:{m.market}:{m.status}" for m in reg.coins[cid].markets) or "none"
        proposed = ", ".join(f"{m['source_id']}:{m['market']}:{m['status']}{'*' if m['flags'] else ''}"
                             for m in p["markets"]) or "none"
        mapping = "" if p["mapping_read"] else "mapping not read; "
        lines.append(f"| {cid} | {p['symbol']} | {committed} | {proposed} | {mapping}{'; '.join(p['flags'])} |")
    lines[6:6] = [f"- proposed rows: {counts['verified']} verified, {counts['unverified']} unverified, "
                  f"{counts['legacy']} legacy", ""]
    lines += ["", f"`*` = {MULTIPLIER_FLAG}.",
              "", "This file and proposal.json are a proposal only. identity.json is changed only by the owner's "
                  "review (Phase 01 Step G6)."]
    if proposal["errors"]:
        lines += ["", "## Errors", *[f"- {e}" for e in proposal["errors"]]]
    return "\n".join(lines) + "\n"


def out_dir(started: datetime) -> Path:
    """`<date>/<HHMMSS>` of the run start: a re-run never replaces an earlier proposal."""
    return (cache.CACHE_ROOT / "pair_trading" / "identity_probe" / started.date().isoformat()
            / started.strftime("%H%M%S"))


def run(*, factory: Callable[[], httpx.Client], sleep: Callable[[float], None] = time.sleep, pause: float = 15.0,
        limit: int | None = None, started: datetime | None = None) -> Path:
    reg = identity.load_registry()
    started = started or datetime.now(timezone.utc)
    d = out_dir(started)
    d.mkdir(parents=True, exist_ok=False)
    today = started.date().isoformat()
    ids = list(reg.coins)[:limit] if limit else list(reg.coins)
    res = probe(ids, factory=factory, sleep=sleep, pause=pause)
    proposal = propose(reg, res, today)
    cache._atomic_write_json(proposal, d / "proposal.json")
    (d / "report.md").write_text(report(reg, proposal), encoding="utf-8")
    return d


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sleep", type=float, default=15.0, help="seconds between CoinGecko coin requests")
    ap.add_argument("--limit", type=int, default=None, help="probe only the first N registry coins")
    args = ap.parse_args()
    d = run(factory=lambda: httpx.Client(timeout=20.0, headers={"User-Agent": "my_site identity probe"}),
            pause=args.sleep, limit=args.limit)
    print(f"proposal and report written to {d}")
    print(json.dumps({k: v for k, v in json.loads((d / "proposal.json").read_text()).items()
                      if k in ("stopped", "refused")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
