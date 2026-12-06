"""CoinGecko derivatives, row 3 (`coingecko-derivatives`; Phase 04 Step CG3; contracts REF 16.1-16.4, R-P04-5).

Every 4 h one filtered request per page: `GET /derivatives?coin_ids=<CoinGecko ids of coins with a verified perp
row>&exchange_ids=<the CoinGecko derivatives exchanges mapped to binance-usdm, bybit-linear,
hyperliquid-perp>&contract_type=perpetual&per_page=250&page=<n>`, a next page only while a page holds 250 rows.
Rows are projected to the row 3 allow-list (with `exchange_id`, without CoinGecko's `coin_id`) and stored encrypted
(`coingecko_store.write`, then `prune`: older than 48 h, never the newest). At most `MAX_PAGES` pages per run; a
full last page marks the copy `capped`, and a verified perp market without a row then reads a named state. A row attaches to a leg only when
(`exchange_id` mapped to a source, `symbol`) equals a verified perp row of that coin (read side, `activity.py`).
`open_interest` and `volume_24h` are US dollars (docs); `funding_rate` and `basis` are shown as CoinGecko states them.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timezone

from api.data.pair_trading import coingecko_client, coingecko_store, collector, identity

SOURCE_ID = "coingecko-derivatives"
FIELDS = ("market", "exchange_id", "symbol", "index_id", "contract_type", "price", "index", "basis", "funding_rate",
          "open_interest", "volume_24h", "last_traded_at")
# CoinGecko derivatives `exchange_id` -> perp source, and the symbol suffix CoinGecko adds to the identity market
# (pinned at CG6, 2026-12-04: Binance and Bybit symbols equal the identity market, Hyperliquid "<market>-USD").
EXCHANGE_SOURCE = {"binance_futures": "binance-usdm", "bybit": "bybit-linear", "hyperliquid": "hyperliquid-perp"}
SYMBOL_SUFFIX = {"hyperliquid": "-USD"}
PER_PAGE = 250
MAX_PAGES = 5                    # Main 04-12-26 after CG6: at most 4 extra pages x 186 = 744 calls a month
BASE_PARAMS = {"exchange_ids": ",".join(EXCHANGE_SOURCE), "contract_type": "perpetual", "per_page": str(PER_PAGE)}


def identity_symbol(exchange_id, symbol) -> str | None:
    """The identity `market` a CoinGecko derivatives symbol names on that exchange; None when the form differs."""
    if not isinstance(symbol, str) or exchange_id not in EXCHANGE_SOURCE:
        return None
    suffix = SYMBOL_SUFFIX.get(exchange_id, "")
    if not suffix:
        return symbol
    return symbol[:-len(suffix)] if symbol.endswith(suffix) and len(symbol) > len(suffix) else None


def _universe_ids(today: date) -> set[str]:
    from api.data.pair_trading import universe
    return {c.coin_id for c in universe.load(today).coins if c.coin_id}


def perp_coin_ids(today: date | None = None) -> list[str]:
    """CoinGecko ids of universe coins with a verified current perp market on a mapped source."""
    reg = identity.load_registry()
    wanted = set(EXCHANGE_SOURCE.values())
    listed = _universe_ids(today or datetime.now(timezone.utc).date())
    return sorted(cid for cid, c in reg.coins.items() if cid in listed
                  and any(m.kind == "perp" and m.status == "verified" and m.valid_to is None and m.source_id in wanted
                          for m in c.markets))


def _run(ctx: collector.Context) -> collector.JobResult:
    now = ctx.now()
    at = coingecko_store.iso(now)
    ids = perp_coin_ids(now.date())[:250]
    if not ids:
        return collector.JobResult(ok=True, detail="no coin with a verified perp market")
    rows: list[dict] = []
    requests, page = 0, 0
    while page < MAX_PAGES:
        page += 1
        res = coingecko_client.get(SOURCE_ID, "/derivatives", {"coin_ids": ",".join(ids), **BASE_PARAMS,
                                                               "page": str(page)},
                                   ctx=ctx, transport=ctx.fetchers.get(SOURCE_ID))
        requests += res.requests
        if not res.ok:
            ctx.record_status(SOURCE_ID, ok=False, at=at, reason=f"page {page}: {res.reason}")
            return collector.JobResult(ok=False, detail=res.reason, requests=requests,
                                       notice=res.reason == coingecko_client.KEY_MISSING)
        try:
            body = json.loads(res.body)
            if not isinstance(body, list):
                raise ValueError("not a list")
        except ValueError:
            ctx.record_status(SOURCE_ID, ok=False, at=at, reason=f"page {page}: unreadable body")
            return collector.JobResult(ok=False, detail="unreadable body", requests=requests)
        rows += coingecko_client.project([r for r in body if isinstance(r, dict)], FIELDS)
        if len(body) < PER_PAGE:
            break
    capped = page == MAX_PAGES and len(body) >= PER_PAGE
    coingecko_store.write(SOURCE_ID, {"tickers": rows, "pages": page, "capped": capped}, fetched_at=now)
    coingecko_store.prune(SOURCE_ID, now=now)
    ctx.record_status(SOURCE_ID, ok=True, at=at,
                      reason=f"page cap {MAX_PAGES} reached; rows beyond it not fetched" if capped else "")
    return collector.JobResult(ok=True, detail=f"{len(rows)} derivative rows on {page} page(s)", requests=requests)


def collector_jobs() -> list[collector.Job]:
    return [collector.Job(SOURCE_ID, "api.coingecko.com", 14400, 9, _run)]
