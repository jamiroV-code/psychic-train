"""Owner-PC bar probes (Phase 02 Steps D0 and D5). Read-only network, approved sources only, through the ledger.

`--bars` (Step D5, owner runs it as H2): per approved bar and conversion source and per fetched interval, a
sample of the newest bars through the adapters, the null-field shape against the documented fields, the first
available bar (Binance from `startTime=0`; Bybit "not determinable"; Kraken the oldest of its 720 bars) and the ledger
use per host. Nothing goes to the bar store.

`--fx-fill` (Step D0, P-PT-FX, owner-approved 2026-11-17; no data kept): for Bitstamp `usdtusd` and `usdcusd` it
records the first available bar per interval (1m, 15m, 1h, 1d) and the share of the last 10,080 completed minutes
(7 days) that have a 1m bar with volume above zero. A quote at 90% or more keeps Bitstamp (`bitstamp-spot`); a quote
under 90% goes to Kraken (`kraken-spot`), which needs an owner-approved `api.kraken.com` share before any call
(HARD STOP; this script never calls Kraken).

Order per request: `sources.gated_client("bitstamp-spot", "collect")` (a refused source constructs no client),
`budget.acquire("www.bitstamp.net", 1)`, the request, `budget.report(...)`. The run stops at the first 429 (or
Bitstamp's rate-limit code 400.002). Nothing goes to the bar store. The dated report under
`<cache root>/pair_trading/probe_bars/<UTC date>/<HHMMSS>/` holds counts, first-bar timestamps and request counts
only, never a price or volume value.

First-bar check (instruction E10): each interval is asked from a fixed early `start` with `limit=2`; when the answer
is the newest bars instead (the start was ignored), the first bar is "not determinable" and no further paging back is
done. OHLC documentation (read 2026-11-20): https://www.bitstamp.net/api/#tag/Market-info/operation/GetOHLCData
("If both start and end timestamps are posted, end timestamp will be used"; `limit` 1 to 1000;
`exclude_current_candle`).

    uv run --project api python api/scripts/pair_trading_probe_bars.py --fx-fill
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import httpx

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from api.data import cache  # noqa: E402
from api.data.pair_trading import budget, sources  # noqa: E402

SOURCE = "bitstamp-spot"
FALLBACK = "kraken-spot"
HOST = "www.bitstamp.net"
OHLC_URL = "https://www.bitstamp.net/api/v2/ohlc/{market}/"
MARKETS = {"USDT": "usdtusd", "USDC": "usdcusd"}
STEPS = {"1m": 60, "15m": 900, "1h": 3600, "1d": 86400}
FILL_MINUTES = 10_080
THRESHOLD_PERCENT = 90
PAGE = 1000
EARLY_START = 0
CALLER = "probe-bars-fx-fill"
NOT_DETERMINABLE = "not determinable"


class Stop(Exception):
    """Rate limited or refused by the ledger: the run ends here."""


def fill_share(traded: int, total: int = FILL_MINUTES) -> float:
    return traded / total


def percent(traded: int, total: int = FILL_MINUTES) -> float:
    return int(traded * 10_000 / total) / 100                   # truncated: 9,071 of 10,080 reads 89.99, never 90.0


def choose(traded: int, total: int = FILL_MINUTES) -> str:
    return SOURCE if traded * 100 >= THRESHOLD_PERCENT * total else FALLBACK      # exact integer test


def window(now: datetime) -> tuple[int, int]:
    """[start, end) of the last 10,080 completed minutes, Unix seconds."""
    end = int(now.timestamp()) // 60 * 60
    return end - FILL_MINUTES * 60, end


def _iso(t: int) -> str:
    return datetime.fromtimestamp(t, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class _Run:
    def __init__(self, client: httpx.Client):
        self.client, self.requests, self.errors = client, 0, []

    def ohlc(self, market: str, **params) -> list[dict]:
        g = budget.acquire(HOST, 1, caller=CALLER, timeout_s=120.0)
        if isinstance(g, budget.Refused):
            raise Stop(f"ledger refused {HOST}: {g.reason}")
        self.requests += 1
        status = 0
        try:
            r = self.client.get(OHLC_URL.format(market=market),
                                params={**params, "exclude_current_candle": "true"})
            status = r.status_code
            body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
            if status == 429 or (isinstance(body, dict) and body.get("code") == "400.002"):
                status = 429
                raise Stop(f"{HOST} answered 429")
            r.raise_for_status()
        finally:
            budget.report(HOST, used_weight_header=None, status=status)
        return (body.get("data") or {}).get("ohlc") or []


def _first_bar(run: _Run, market: str, step: int, newest: int) -> str:
    rows = run.ohlc(market, step=step, limit=2, start=EARLY_START)
    if not rows:
        return NOT_DETERMINABLE
    t0 = int(rows[0]["timestamp"])
    return _iso(t0) if t0 + 2 * step < newest else NOT_DETERMINABLE


def _traded_minutes(run: _Run, market: str, lo: int, hi: int) -> int:
    traded: set[int] = set()
    end = hi - 60
    while end >= lo:
        rows = run.ohlc(market, step=60, limit=PAGE, end=end)
        ts = [int(r["timestamp"]) for r in rows]
        for r, t in zip(rows, ts):
            if lo <= t < hi and float(r.get("volume") or 0) > 0:
                traded.add(t)
        if not ts or min(ts) > end:
            break
        end = min(ts) - 60
    return len(traded)


def run_fx_fill(*, factory: Callable[[], httpx.Client], now: datetime | None = None) -> Path:
    now = now or datetime.now(timezone.utc)
    out = cache.CACHE_ROOT / "pair_trading" / "probe_bars" / now.date().isoformat() / now.strftime("%H%M%S")
    out.mkdir(parents=True, exist_ok=False)
    lo, hi = window(now)
    doc = {"probe": "fx-fill", "run_at": _iso(int(now.timestamp())), "source_id": SOURCE,
           "window": {"start": _iso(lo), "end": _iso(hi), "minutes": FILL_MINUTES},
           "threshold_percent": THRESHOLD_PERCENT, "quotes": {}, "requests": {HOST: 0}, "stopped": None,
           "refused": None, "errors": []}
    row = sources.load().get(SOURCE)
    client = sources.gated_client(SOURCE, "collect", factory) if row and HOST in row.hosts else None
    if client is None:
        doc["refused"] = f"{SOURCE} not approved for collect"
    else:
        run = _Run(client)
        try:
            with client:
                for quote, market in MARKETS.items():
                    q = {"market": market, "minutes": FILL_MINUTES, "first_bar": {}}
                    doc["quotes"][quote] = q
                    for name, step in STEPS.items():
                        newest = int(now.timestamp()) // step * step - step
                        try:
                            q["first_bar"][name] = _first_bar(run, market, step, newest)
                        except httpx.HTTPError as exc:
                            run.errors.append(f"{market} first bar {name}: {type(exc).__name__}")
                            q["first_bar"][name] = NOT_DETERMINABLE
                    try:
                        traded = _traded_minutes(run, market, lo, hi)
                    except httpx.HTTPError as exc:
                        run.errors.append(f"{market} 1m fill: {type(exc).__name__}")
                        continue
                    q.update(traded_minutes=traded, share_percent=percent(traded), source=choose(traded))
        except Stop as exc:
            doc["stopped"] = str(exc)
        doc["requests"][HOST], doc["errors"] = run.requests, run.errors
    cache._atomic_write_json(doc, out / "report.json")
    (out / "report.md").write_text(_markdown(doc), encoding="utf-8")
    return out


def _markdown(doc: dict) -> str:
    lines = [f"# Conversion fill probe {doc['run_at']}", "",
             f"- source: {doc['source_id']} (no data kept; nothing written to the bar store)",
             f"- window: {doc['window']['start']} to {doc['window']['end']} ({doc['window']['minutes']} minutes)",
             f"- threshold: {doc['threshold_percent']:.0f}% of minutes with a traded 1m bar",
             f"- requests: {', '.join(f'{h} {n}' for h, n in doc['requests'].items())}",
             f"- stopped early: {doc['stopped'] or 'no'}; refused: {doc['refused'] or 'no'}; "
             f"errors: {len(doc['errors'])}", "",
             "| quote | market | traded minutes | share | conversion source | first 1m | first 15m | first 1h | first 1d |",
             "|---|---|---|---|---|---|---|---|---|"]
    for quote, q in doc["quotes"].items():
        fb = q["first_bar"]
        lines.append(f"| {quote} | {q['market']} | {q.get('traded_minutes', '-')} of {q['minutes']} | "
                     f"{q.get('share_percent', '-')}% | {q.get('source', '-')} | {fb.get('1m', '-')} | "
                     f"{fb.get('15m', '-')} | {fb.get('1h', '-')} | {fb.get('1d', '-')} |")
    lines += ["", "A quote under the threshold uses Kraken (`kraken-spot`) only after the owner approves an "
                  "`api.kraken.com` share; this probe made no Kraken call. No peg is assumed in either case."]
    if doc["errors"]:
        lines += ["", "## Errors", *[f"- {e}" for e in doc["errors"]]]
    return "\n".join(lines) + "\n"


# --- Step D5: bar-source sample, shape and history depth ------------------------------------------------------------

BAR_INTERVALS = ("1m", "15m", "1h", "1d")
SAMPLE_BARS = 5
EXPECTED_NULLS = {"binance-spot": set(), "bybit-spot": {"trade_count", "taker_buy_base"},
                  "kraken-spot": {"taker_buy_base"}}


def _binance_first_bar(factory, interval: str) -> str:
    """Binance documents `startTime` paging from listing: one `limit=1` call from `startTime=0` gives the first bar."""
    from api.data.pair_trading import bars_binance_spot as bn
    client = sources.gated_client(bn.SOURCE, "collect", factory)
    if client is None:
        return NOT_DETERMINABLE
    g = budget.acquire(bn.HOST, bn.WEIGHT, caller="probe-bars", timeout_s=120.0)
    if isinstance(g, budget.Refused):
        raise Stop(f"ledger refused {bn.HOST}: {g.reason}")
    status, header = 0, None
    try:
        with client:
            r = client.get(bn.URL, params={"symbol": "BTCUSDT", "interval": interval, "startTime": 0, "limit": 1})
            status = r.status_code
            header = int(r.headers.get(bn.HEADER)) if (r.headers.get(bn.HEADER) or "").isdigit() else None
            if status in bn.HALT_STATUSES:
                raise Stop(f"{bn.HOST} answered {status}")
            rows = r.json() if status == 200 else []
    finally:
        budget.report(bn.HOST, used_weight_header=header, status=status)
    return _iso(int(rows[0][0]) // 1000) if rows else NOT_DETERMINABLE


def run_bars(*, factory: Callable[[], httpx.Client], now: datetime | None = None, coin: str = "bitcoin") -> Path:
    """Sample, shape and depth per approved bar and conversion source (Step D5). Writes nothing to the bar store;
    the report holds counts, field presence and timestamps only."""
    from datetime import timedelta

    from api.data.pair_trading import bar_store, bars_binance_spot, bars_bybit_spot, fx_kraken, identity
    now = now or datetime.now(timezone.utc)
    out = cache.CACHE_ROOT / "pair_trading" / "probe_bars" / now.date().isoformat() / f"bars-{now:%H%M%S}"
    out.mkdir(parents=True, exist_ok=False)
    entry = identity.entry(coin)
    doc = {"probe": "bars", "run_at": _iso(int(now.timestamp())), "coin": coin, "sources": {}, "stopped": None}
    adapters = {"binance-spot": bars_binance_spot, "bybit-spot": bars_bybit_spot}
    before = {h: b.used for h, b in budget.snapshot().items()}
    try:
        for sid, mod in adapters.items():
            m = next((x for x in entry.markets if x.source_id == sid and x.status == "verified" and x.quote == "USDT"),
                     None) if entry else None
            if m is None or not sources.permits(sid, "collect"):
                doc["sources"][sid] = {"skipped": "not approved or no verified USDT market"}
                continue
            s = doc["sources"][sid] = {"market": m.market, "intervals": {}}
            for iv in BAR_INTERVALS:
                step = bar_store.STEP_S[iv]
                res = mod.fetch_bars(m, iv, now - timedelta(seconds=step * (SAMPLE_BARS + 1)), now, now=now,
                                     client_factory=factory, caller="probe-bars")
                if res.reason == "rate-limited":
                    raise Stop(f"{sid} rate-limited")
                nulls = sorted({k for r in res.rows for k, v in r.items() if v is None})
                first = (_binance_first_bar(factory, iv) if sid == "binance-spot" else NOT_DETERMINABLE)
                s["intervals"][iv] = {"state": res.state, "bars": len(res.rows), "requests": res.requests,
                                      "null_fields": nulls, "shape_ok": set(nulls) <= EXPECTED_NULLS[sid] and all(
                                          set(r) == set(bar_store.COLUMNS) for r in res.rows),
                                      "first_bar": first}
        if sources.permits(fx_kraken.SOURCE, "collect"):
            k = doc["sources"][fx_kraken.SOURCE] = {"intervals": {}}
            for iv in BAR_INTERVALS:
                res = fx_kraken.fetch_bars("USDTUSD", iv, now=now, client_factory=factory, caller="probe-bars")
                if res.reason == "rate-limited":
                    raise Stop("kraken-spot rate-limited")
                nulls = sorted({x for r in res.rows for x, v in r.items() if v is None})
                k["intervals"][iv] = {"state": res.state, "bars": len(res.rows), "requests": res.requests,
                                      "null_fields": nulls,
                                      "shape_ok": set(nulls) <= EXPECTED_NULLS["kraken-spot"],
                                      "first_bar": _iso(int(res.rows[0]["ts_open"].timestamp())) if res.rows
                                      else NOT_DETERMINABLE,
                                      "depth_note": "Kraken serves the newest 720 bars only"}
    except Stop as exc:
        doc["stopped"] = str(exc)
    after = budget.snapshot()
    doc["ledger_used_in_window"] = {h: {"used": b.used, "share": b.share, "window_seconds": b.window_seconds,
                                        "before": before.get(h)} for h, b in after.items()}
    cache._atomic_write_json(doc, out / "report.json")
    lines = [f"# Bar source probe {doc['run_at']}", "", f"- coin: {coin}; stopped early: {doc['stopped'] or 'no'}",
             "", "| source | interval | state | bars | requests | null fields | shape ok | first bar |",
             "|---|---|---|---|---|---|---|---|"]
    for sid, s in doc["sources"].items():
        for iv, v in s.get("intervals", {}).items():
            lines.append(f"| {sid} | {iv} | {v['state']} | {v['bars']} | {v['requests']} | "
                         f"{', '.join(v['null_fields']) or '-'} | {v['shape_ok']} | {v['first_bar']} |")
        if "skipped" in s:
            lines.append(f"| {sid} | - | skipped: {s['skipped']} | | | | | |")
    lines += ["", "Ledger use per host at the end (rolling window): " + ", ".join(
        f"{h} {v['used']}/{v['share']} per {v['window_seconds']} s" for h, v in doc["ledger_used_in_window"].items()),
              "", "Nothing was written to the bar store; no price or volume value is in this report."]
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fx-fill", action="store_true", help="Step D0 conversion fill probe")
    mode.add_argument("--bars", action="store_true", help="Step D5 bar-source sample, shape and depth (H2)")
    args = ap.parse_args()
    factory = lambda: httpx.Client(timeout=20.0, headers={"User-Agent": "my_site bar probe"})  # noqa: E731
    out = run_fx_fill(factory=factory) if args.fx_fill else run_bars(factory=factory)
    print(f"report written to {out}")
    print((out / "report.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
