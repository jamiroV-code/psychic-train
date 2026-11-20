"""Owner-PC bar probes (Phase 02 Steps D0 and D5). Read-only network, approved sources only, through the ledger.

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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--fx-fill", action="store_true", required=True, help="Step D0 conversion fill probe")
    ap.parse_args()
    out = run_fx_fill(factory=lambda: httpx.Client(timeout=20.0, headers={"User-Agent": "my_site bar probe"}))
    print(f"report written to {out}")
    print((out / "report.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
