"""Owner-PC supply probe (Phase 06 Stage 2b, S2-I1). Owner-PC only; one read-only request per run.

`--source bybit-margin`: one keyless `GET /v5/spot-margin-trade/data?vipLevel=No VIP` through
`supply_borrow_bybit.fetch` (source gate, `budget.acquire/report("api.bybit.com")`): universe size, coins listed,
coins with `borrowable=true`, the universe coins not listed, and allow-list fields missing from the answer.
`--source coingecko-treasury`: one `GET /{entity}/public_treasury/{coin}` page 1 (`per_page=250`) through
`coingecko_client.get` (source gate, Demo key header only, shared ledger): entry count, top-level and entry field
names, allow-list fields missing. No CoinGecko value, holder name or key is printed or written.

A source that is not approved for `collect` (or unknown) is refused before any client exists. Nothing goes to a store;
the dated report goes to `<cache root>/pair_trading/probe_supply/<UTC date>/<HHMMSS>-<source>.json`.

    uv run --project api python -m api.scripts.pair_trading_probe_supply --source bybit-margin
    uv run --project api python -m api.scripts.pair_trading_probe_supply --source coingecko-treasury --coin bitcoin --entity companies
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Callable

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import httpx  # noqa: E402

from api.data import cache  # noqa: E402
from api.data.pair_trading import budget, coingecko_client, collector, sources  # noqa: E402
from api.data.pair_trading import supply_borrow_bybit as bybit  # noqa: E402
from api.data.pair_trading import supply_treasury_coingecko as treasury  # noqa: E402

SOURCES = (bybit.SOURCE_ID, treasury.SOURCE_ID)
EXIT_REFUSED = 3


def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _universe(today: date) -> list[tuple[str, str]]:
    from api.data.pair_trading import universe
    return [(c.coin_id, c.symbol) for c in universe.load(today).coins if c.coin_id and c.symbol]


def probe_bybit(coins: list[tuple[str, str]], *, now: datetime,
                client_factory: Callable[[], httpx.Client] | None = None) -> dict:
    res = bybit.fetch(coins, client_factory=client_factory)
    present = {k for r in res.rows for k in r}
    return {"source": bybit.SOURCE_ID, "at": _iso(now), "requests": res.requests, "reason": res.reason,
            "universe": len(coins), "listed": len(res.rows),
            "borrowable_true": sum(1 for r in res.rows if r.get("borrowable") is True),
            "not_covered": res.not_covered,
            "allow_list_missing": [f for f in bybit.FIELDS if res.rows and f not in present]}


def probe_treasury(ctx: collector.Context, coin_id: str, entity: str) -> dict:
    res = coingecko_client.get(treasury.SOURCE_ID, f"/{entity}/public_treasury/{coin_id}", dict(treasury.PARAMS),
                               ctx=ctx, transport=ctx.fetchers.get(treasury.SOURCE_ID))
    out = {"source": treasury.SOURCE_ID, "at": _iso(datetime.fromtimestamp(ctx.clock(), tz=timezone.utc)),
           "coin_id": coin_id, "entity": entity, "requests": res.requests, "status": res.status,
           "reason": res.reason, "entries": None, "top_level_fields": [], "entry_fields": [],
           "allow_list_missing": []}
    if not res.ok:
        return out
    try:
        doc = json.loads(res.body)
    except ValueError:
        return {**out, "reason": "unreadable body"}
    entries = [e for e in (doc.get(entity) or []) if isinstance(e, dict)] if isinstance(doc, dict) else []
    top = sorted(doc) if isinstance(doc, dict) else []
    names = sorted({k for e in entries for k in e})
    missing = [f for f in treasury.TOP_FIELDS if f not in top] + \
              [f for f in treasury.ENTRY_FIELDS if entries and f not in names]
    return {**out, "entries": len(entries), "top_level_fields": top, "entry_fields": names,
            "allow_list_missing": missing}


def write_report(doc: dict, *, now: datetime) -> Path:
    t = now.astimezone(timezone.utc)
    folder = cache.cache_root() / "pair_trading" / "probe_supply" / t.date().isoformat()
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / f"{t.strftime('%H%M%S')}-{doc['source']}.json"
    cache._atomic_write_json(doc, p)
    return p


def main(argv: list[str] | None = None, *, transports: dict | None = None, ledger=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--source", required=True, choices=SOURCES)
    ap.add_argument("--coin", default="bitcoin", choices=treasury.CANDIDATES)
    ap.add_argument("--entity", default="companies", choices=treasury.ENTITIES)
    a = ap.parse_args(argv)
    transports = transports or {}
    if not sources.permits(a.source, "collect"):
        print(f"{a.source}: not approved for collect; nothing sent")
        return EXIT_REFUSED
    now = datetime.now(timezone.utc)
    if a.source == bybit.SOURCE_ID:
        tp = transports.get(a.source)
        doc = probe_bybit(_universe(now.date()), now=now, client_factory=(lambda: tp) if tp is not None else None)
    else:
        ctx = collector.Context(clock=time.time, sleep=time.sleep, ledger=ledger or budget, fetchers=transports)
        doc = probe_treasury(ctx, a.coin, a.entity)
    path = write_report(doc, now=now)
    print(f"{a.source}: {doc['requests']} request(s); reason: {doc['reason'] or 'none'}; report {path}")
    return 0 if not doc["reason"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
