"""CoinGecko market chart, row 5 (`coingecko-market-chart`; contracts REF 16.1-16.5; Phase 08 CG2).

Series kind `coingecko-aggregate-daily`, labelled "CoinGecko aggregate": never read by `read_bars` /
`read_usd_bars`, never a bar source for a ratio, return or condition number, never mixed with venue bars.

Two stored copies per coin, both encrypted by `coingecko_store` (newest copy per key, `replace_newest`):

- `history.<coin_id>`: dated daily history (`days=365&interval=daily`), kept as history: each refresh merges the new
  daily records into the stored ones by UTC date, each record stamped with its date and "via CoinGecko"; never a
  current value, never `stale` for age. Refreshed monthly (missing or unreadable first, then older than 30 days).
- `latest.<coin_id>`: the newest daily aggregate price of a coin whose state is `no-market-data-source`
  (`days=2&interval=daily`, owner Q2 08-12-26), a current value (`stale` past 24 h). Refreshed when older than 23 h.

The hourly collector check makes at most one request per run (latest prices first, then one history), so row 5
adds at most one call per hourly tick (REF 16.2). Every request goes through `coingecko_client.get` (gate, key,
ledger). The one-time 365-day backfill is `api/scripts/pair_trading_coingecko_backfill.py` (owner-run).
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

from api.data.pair_trading import coingecko_client, coingecko_store, collector

SOURCE_ID = "coingecko-market-chart"
SERIES_KIND = "coingecko-aggregate-daily"
LABEL = "CoinGecko aggregate"
FIELDS = ("prices", "market_caps", "total_volumes")
HISTORY_PARAMS = {"vs_currency": "usd", "days": "365", "interval": "daily"}
LATEST_PARAMS = {"vs_currency": "usd", "days": "2", "interval": "daily"}
HISTORY_REFRESH_AFTER = timedelta(days=30)
LATEST_REFRESH_AFTER = timedelta(hours=23)
HISTORY_KEY = "history."
LATEST_KEY = "latest."


def _points(v) -> list[tuple[int, float]]:
    out = []
    for p in v if isinstance(v, list) else []:
        if (isinstance(p, list) and len(p) == 2 and isinstance(p[0], (int, float)) and not isinstance(p[0], bool)
                and isinstance(p[1], (int, float)) and not isinstance(p[1], bool)):
            out.append((int(p[0]), float(p[1])))
    return out


def project(raw: bytes | str) -> dict[str, list[tuple[int, float]]]:
    """The REF 16.1 row-5 allow-list: `prices`, `market_caps`, `total_volumes` as (ms time, value); all else dropped."""
    doc = json.loads(raw)
    if not isinstance(doc, dict) or not isinstance(doc.get("prices"), list):
        raise ValueError("market_chart: body has no prices list")
    return {k: _points(doc.get(k)) for k in FIELDS}


def _day(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).date().isoformat()


def daily_records(proj: dict) -> list[dict]:
    """One record per UTC date (the newest point of that date), each stamped "via CoinGecko"."""
    by_day: dict[str, dict] = {}
    for key, out in (("prices", "price_usd"), ("market_caps", "market_cap_usd"), ("total_volumes", "volume_usd")):
        for ms, v in sorted(proj.get(key) or []):
            rec = by_day.setdefault(_day(ms), {"date": _day(ms), "price_usd": None, "market_cap_usd": None,
                                               "volume_usd": None, "label": coingecko_store.LABEL})
            rec[out] = v
    return [by_day[d] for d in sorted(by_day)]


def merge_history(old: list[dict], new: list[dict]) -> list[dict]:
    """Stored dated records are kept; a date fetched again takes the newer record."""
    by_day = {r["date"]: r for r in old if isinstance(r, dict) and isinstance(r.get("date"), str)}
    by_day.update({r["date"]: r for r in new})
    return [by_day[d] for d in sorted(by_day)]


def store_history(coin_id: str, proj: dict, *, now: datetime) -> int:
    got = coingecko_store.newest_key(SOURCE_ID, HISTORY_KEY + coin_id)
    old = (got[1].value or {}).get("records") or [] if got is not None and got[1].state == "ok" else []
    records = merge_history(old, daily_records(proj))
    coingecko_store.replace_newest(SOURCE_ID, HISTORY_KEY + coin_id,
                                   {"coin_id": coin_id, "kind": "dated-history", "series_kind": SERIES_KIND,
                                    "records": records}, fetched_at=now)
    return len(records)


def store_latest(coin_id: str, proj: dict, *, now: datetime) -> bool:
    prices = sorted(proj.get("prices") or [])
    if not prices:
        return False
    ms, v = prices[-1]
    coingecko_store.replace_newest(SOURCE_ID, LATEST_KEY + coin_id,
                                   {"coin_id": coin_id, "series_kind": SERIES_KIND, "price_usd": v,
                                    "observed_at": coingecko_store.iso(datetime.fromtimestamp(ms / 1000,
                                                                                              tz=timezone.utc))},
                                   fetched_at=now)
    return True


def _due(ids: list[str], prefix: str, after: timedelta, now: datetime) -> list[str]:
    """Missing or unreadable first (universe order), then the oldest beyond `after`."""
    missing, old = [], []
    for cid in ids:
        got = coingecko_store.newest_key(SOURCE_ID, prefix + cid)
        if got is None or got[1].state != "ok":
            missing.append(cid)
        elif now - got[0] > after:
            old.append((got[0], cid))
    return missing + [cid for _, cid in sorted(old)]


def history_due(ids: list[str], now: datetime) -> list[str]:
    return _due(ids, HISTORY_KEY, HISTORY_REFRESH_AFTER, now)


def latest_due(ids: list[str], now: datetime) -> list[str]:
    return _due(ids, LATEST_KEY, LATEST_REFRESH_AFTER, now)


def no_market(coin_id: str) -> bool:
    """The coin reads `no-market-data-source` (REF 5 rule 1): no verified market on an approved display source and
    no unverified one either (that coin reads `identity-unverified` instead)."""
    from api.data.pair_trading import bar_store, identity, sources
    if bar_store.primary_series(coin_id, "1d") is not None:
        return False
    coin = identity.entry(coin_id)
    if coin is None:
        return True
    rows = sources.load()
    candidates = {s for s in rows if sources.permits(s, "display", rows)}
    return not any(m.source_id in candidates and m.status in ("unverified", "legacy") for m in coin.markets)


def eligible_ids(today: date) -> list[str]:
    from api.data.pair_trading import universe
    return list(dict.fromkeys(c.coin_id for c in universe.load(today).coins if c.coin_id))


def fetch(coin_id: str, kind: str, *, ctx, now: datetime) -> coingecko_client.CgResult:
    """One request (history or latest) through the client, stored on success."""
    params = HISTORY_PARAMS if kind == "history" else LATEST_PARAMS
    res = coingecko_client.get(SOURCE_ID, f"/coins/{coin_id}/market_chart", dict(params), ctx=ctx,
                               transport=ctx.fetchers.get(SOURCE_ID))
    if res.ok:
        proj = project(res.body)
        if kind == "history":
            store_history(coin_id, proj, now=now)
        else:
            store_latest(coin_id, proj, now=now)
    return res


def _run(ctx: collector.Context) -> collector.JobResult:
    now = ctx.now()
    at = coingecko_store.iso(now)
    ids = eligible_ids(now.date())
    if not ids:
        return collector.JobResult(ok=False, detail="no eligible coin ids", notice=True)
    latest = latest_due([cid for cid in ids if no_market(cid)], now)
    todo = ("latest", latest[0]) if latest else (("history", h[0]) if (h := history_due(ids, now)) else None)
    if todo is None:
        return collector.JobResult(ok=True, detail="no market chart due")
    kind, cid = todo
    try:
        res = fetch(cid, kind, ctx=ctx, now=now)
    except ValueError:
        ctx.record_status(SOURCE_ID, ok=False, at=at, reason=f"{cid}: unreadable body")
        return collector.JobResult(ok=False, detail=f"{cid}: unreadable body", requests=1)
    if not res.ok:
        ctx.record_status(SOURCE_ID, ok=False, at=at, reason=res.reason)
        return collector.JobResult(ok=False, detail=res.reason, requests=res.requests,
                                   notice=res.reason == coingecko_client.KEY_MISSING)
    ctx.record_status(SOURCE_ID, ok=True, at=at)
    return collector.JobResult(ok=True, detail=f"{cid} {kind} stored", requests=res.requests)


def collector_jobs() -> list[collector.Job]:
    return [collector.Job(SOURCE_ID, "api.coingecko.com", 3600, 9, _run)]
