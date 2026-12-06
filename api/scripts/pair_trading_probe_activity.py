"""Owner-PC CoinGecko activity probes (Phase 04 Steps C7, CG0, CG6). Owner HARD STOP: run only with the owner's go.

Read-only network, approved CoinGecko rows only (`coingecko-tickers`, `coingecko-derivatives`), every call through
`coingecko_client.get` (source gate, Demo key from `PAIR_TRADING_COINGECKO_DEMO_KEY` in the `x-cg-demo-api-key`
header only, the shared ledger) with a `collector.Context`, at least 2.5 s between calls (at most 24 per 60 s, so 24
plus a collector's worst coinciding tick of 23 stays inside the ledger's 50 per 60 s), stopping at the first
refusal or failure. Nothing goes to the CoinGecko store.

`--cg0` (CG0): one page-1 row-2 call per universe coin (76 today); per coin the ticker count on page 1 (100 = more
pages exist), whether each verified Binance and Bybit spot market of the coin is on page 1, and the response bytes.
Stop rule (a): it does not start when this month's ledger count plus the planned calls would pass 9,500 minus the
calls the section still plans this month (REF 16.2 monthly total pro rata to the rest of the month).
`--cg6` (CG6): one row-2 call for `--coin` and one filtered row-3 call (page 1): field names against the allow-lists,
the `market.identifier` and `exchange_id` values seen, the symbol forms per mapped derivatives exchange, matches with
verified perp rows, and row 3's page-1 row count (250 = more pages). `--show-unit-sample` prints one matched
derivative's `funding_rate` and `basis` to the console only, for the owner to pin their units against the venue.
`--dry-run` prints the planned request count and the stop-rule numbers and sends nothing.

The dated report under `<cache root>/pair_trading/probe_activity/<UTC date>/<HHMMSS>/` holds counts, field names,
venue and symbol pairs and matches only, never a CoinGecko value.

    uv run --project api python -m api.scripts.pair_trading_probe_activity --cg0 --dry-run
    uv run --project api python -m api.scripts.pair_trading_probe_activity --cg0
    uv run --project api python -m api.scripts.pair_trading_probe_activity --cg6 --coin solana
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from api.data import cache  # noqa: E402
from api.data.pair_trading import activity_coingecko_derivatives as row3  # noqa: E402
from api.data.pair_trading import activity_coingecko_tickers as row2  # noqa: E402
from api.data.pair_trading import budget, coingecko_client, collector, identity  # noqa: E402

PACE_S = 2.5
MONTH_CAP = 9500
MONTH_PLANNED = 8150                         # REF 16.2, all CoinGecko rows, 31-day month
PAGE_SIZE_ROW2 = 100
SPOT_SOURCES = ("binance-spot", "bybit-spot")


class Refused(Exception):
    """The stop rule refused the start; nothing was sent."""


def _now_dt(ctx: collector.Context) -> datetime:
    return datetime.fromtimestamp(ctx.clock(), tz=timezone.utc)


def planned_left(now: datetime) -> int:
    """REF 16.2 monthly total pro rata to the rest of this UTC month (rounded up)."""
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    nxt = start.replace(year=start.year + 1, month=1) if start.month == 12 else start.replace(month=start.month + 1)
    frac = (nxt - now).total_seconds() / (nxt - start).total_seconds()
    return -(-int(MONTH_PLANNED * frac * 1000) // 1000)


def stop_rule(month_used: int, calls: int, now: datetime) -> dict:
    left = planned_left(now)
    return {"month_used": month_used, "probe_calls": calls, "still_planned_this_month": left, "cap": MONTH_CAP,
            "fits": month_used + calls <= MONTH_CAP - left}


def _month_used(ctx) -> int:
    snap = budget.snapshot(clock=ctx.clock).get(coingecko_client.HOST) if ctx.ledger is budget else None
    return int(snap.month_used or 0) if snap is not None else 0


def _verified_spot(coin) -> list[tuple[str, str]]:
    """(source_id, quote) of each verified current Binance and Bybit spot market."""
    return [(m.source_id, m.quote) for m in coin.markets
            if m.source_id in SPOT_SOURCES and m.kind == "spot" and m.status == "verified" and m.valid_to is None]


def _get(ctx, source_id: str, path: str, params: dict, first: bool):
    if not first:
        ctx.sleep(PACE_S)
    return coingecko_client.get(source_id, path, params, ctx=ctx, transport=ctx.fetchers.get(source_id))


def cg0(ctx: collector.Context, ids: list[str], *, month_used: int | None = None) -> dict:
    """Raises `Refused` (stop rule a) before any request."""
    now = _now_dt(ctx)
    rule = stop_rule(_month_used(ctx) if month_used is None else month_used, len(ids), now)
    if not rule["fits"]:
        raise Refused(f"stop rule (a): {rule}")
    reg = identity.load_registry()
    coins, requests, stopped = [], 0, None
    for i, cid in enumerate(ids):
        res = _get(ctx, row2.SOURCE_ID, f"/coins/{cid}/tickers", dict(row2.PARAMS), i == 0)
        requests += res.requests
        if not res.ok:
            stopped = {"coin_id": cid, "reason": res.reason}
            break
        try:
            tickers = [t for t in json.loads(res.body).get("tickers", []) if isinstance(t, dict)]
        except (ValueError, AttributeError):
            stopped = {"coin_id": cid, "reason": "unreadable body"}
            break
        seen = {(row2.MARKET_SOURCE.get((t.get("market") or {}).get("identifier")), t.get("target")) for t in tickers}
        coin = identity.entry(cid, reg)
        venues = [{"source_id": s, "quote": q, "on_page_1": (s, q) in seen}
                  for s, q in (_verified_spot(coin) if coin is not None else [])]
        coins.append({"coin_id": cid, "tickers_on_page_1": len(tickers),
                      "more_pages": len(tickers) >= PAGE_SIZE_ROW2, "bytes": len(res.body or b""),
                      "verified_venues": venues})
    missing = [{"coin_id": c["coin_id"], **v} for c in coins for v in c["verified_venues"] if not v["on_page_1"]]
    return {"mode": "cg0", "at": _iso(now), "stop_rule": rule, "requests": requests,
            "planned": len(ids), "stopped": stopped, "coins": coins,
            "coins_with_more_pages": sum(c["more_pages"] for c in coins),
            "verified_venues_not_on_page_1": missing}


def _iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _field_names(rows: list[dict]) -> list[str]:
    names: set[str] = set()
    for r in rows:
        for k, v in r.items():
            names.add(k)
            if isinstance(v, dict):
                names |= {f"{k}.{kk}" for kk in v}
    return sorted(names)


def cg6(ctx: collector.Context, coin_id: str, *, show_unit_sample: bool = False) -> dict:
    out: dict = {"mode": "cg6", "at": _iso(_now_dt(ctx)), "requests": 0, "stopped": None}
    res = _get(ctx, row2.SOURCE_ID, f"/coins/{coin_id}/tickers", dict(row2.PARAMS), True)
    out["requests"] += res.requests
    if not res.ok:
        out["stopped"] = {"row": 2, "reason": res.reason}
        return out
    tickers = [t for t in json.loads(res.body).get("tickers", []) if isinstance(t, dict)]
    names = _field_names(tickers)
    out["row2"] = {"coin_id": coin_id, "tickers_on_page_1": len(tickers), "field_names": names,
                   "allow_list_missing": [f for f in row2.FIELDS if f not in names],
                   "market_identifiers": sorted({str((t.get("market") or {}).get("identifier")) for t in tickers}),
                   "mapped_identifiers": row2.MARKET_SOURCE}
    ids = row3.perp_coin_ids()[:250]
    res = _get(ctx, row3.SOURCE_ID, "/derivatives", {"coin_ids": ",".join(ids), **row3.BASE_PARAMS, "page": "1"},
               False)
    out["requests"] += res.requests
    if not res.ok:
        out["stopped"] = {"row": 3, "reason": res.reason}
        return out
    rows = [r for r in json.loads(res.body) if isinstance(r, dict)]
    reg = identity.load_registry()
    perps = {(m.source_id, m.market) for c in reg.coins.values() for m in c.markets
             if m.kind == "perp" and m.status == "verified" and m.valid_to is None}
    forms: dict[str, list[str]] = {}
    matched = []
    for r in rows:
        sid = row3.EXCHANGE_SOURCE.get(r.get("exchange_id"))
        if sid is not None:
            forms.setdefault(str(r.get("exchange_id")), [])
            if len(forms[str(r.get("exchange_id"))]) < 5:
                forms[str(r.get("exchange_id"))].append(str(r.get("symbol")))
            if (sid, row3.identity_symbol(r.get("exchange_id"), r.get("symbol"))) in perps:
                matched.append(r)
    names = _field_names(rows)
    out["row3"] = {"coin_ids_requested": len(ids), "rows_on_page_1": len(rows), "more_pages": len(rows) >= row3.PER_PAGE,
                   "field_names": names, "allow_list_missing": [f for f in row3.FIELDS if f not in names],
                   "exchange_ids": sorted({str(r.get("exchange_id")) for r in rows}),
                   "symbol_forms": forms, "matched_verified_perp_rows": len(matched),
                   "verified_perp_rows": len(perps), "mapped_exchanges": row3.EXCHANGE_SOURCE}
    if show_unit_sample and matched:                    # console only, never the report
        r = matched[0]
        print(f"unit sample (console only): {r.get('exchange_id')} {r.get('symbol')} funding_rate="
              f"{r.get('funding_rate')} basis={r.get('basis')} price={r.get('price')} index={r.get('index')}")
    return out


def write_report(doc: dict) -> Path:
    now = datetime.now(timezone.utc)
    out = cache.CACHE_ROOT / "pair_trading" / "probe_activity" / now.strftime("%Y-%m-%d") / now.strftime("%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    cache._atomic_write_json(doc, out / "report.json")
    return out / "report.json"


def _universe_ids() -> list[str]:
    from api.data.pair_trading import universe
    return list(dict.fromkeys(c.coin_id for c in universe.load(datetime.now(timezone.utc).date()).coins if c.coin_id))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--cg0", action="store_true")
    mode.add_argument("--cg6", action="store_true")
    ap.add_argument("--coin", default="solana")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--show-unit-sample", action="store_true")
    a = ap.parse_args(argv)
    ctx = collector.Context(clock=time.time, sleep=time.sleep, ledger=budget)
    if a.cg0:
        ids = _universe_ids()
        if a.dry_run:
            print(json.dumps({"planned_requests": len(ids), "pace_s": PACE_S,
                              "stop_rule": stop_rule(_month_used(ctx), len(ids), _now_dt(ctx))}, indent=2))
            return 0
        try:
            doc = cg0(ctx, ids)
        except Refused as exc:
            print(str(exc))
            return 2
    else:
        if a.dry_run:
            print(json.dumps({"planned_requests": 2, "pace_s": PACE_S}, indent=2))
            return 0
        doc = cg6(ctx, a.coin, show_unit_sample=a.show_unit_sample)
    path = write_report(doc)
    print(f"{doc['mode']}: {doc['requests']} requests; stopped: {doc['stopped']}; report {path}")
    return 0 if doc["stopped"] is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
