"""MF-1a: archive Hyperliquid perp candles (1d, 4h, 1h) for every perp, delisted included.

`candleSnapshot` serves only the newest 5,000 candles per interval (about 208 days at
1h, 833 at 4h), so the first run backfills the whole window and later runs fetch from
the per-(interval, coin) cursor to now. An outage therefore heals itself as long as it
is shorter than the window. Runs every 4 hours at :01 (after the 4h close); the 1d bar
is picked up by the 00:01 run. Delisted names are fetched once. Raw responses only:
the lake (MF-1b) parses them later. Momentum spec 4.1, 4.3, 4.6.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from api.data import hl_archive
from api.data.hl_archive import HeavyRun, InfoError, InfoRejected, RunSummary

DATASET = "lake_hl_perp_bars"
WINDOW = 5000
_HOUR_MS = 3_600_000
INTERVALS: tuple[tuple[str, int], ...] = (("4h", 4 * _HOUR_MS), ("1h", _HOUR_MS), ("1d", 24 * _HOUR_MS))
SLOT = (timedelta(hours=4), timedelta(minutes=1))


def _fetch_series(run: HeavyRun, perp: hl_archive.Perp, interval: str, step: int) -> None:
    key = f"{interval}|{perp.name}"
    cur = run.cursors.get(key)
    if perp.delisted and cur is not None:
        return  # fetched once; a delisted perp prints no new bars
    now_ms = run.now_ms
    if cur is None:
        start = 0 if interval == "1d" else max(0, now_ms - WINDOW * step)
    else:
        start = cur + step
        if start + step > now_ms:
            return  # the next bar has not closed yet
    while True:
        run.check_budget()
        request = {"type": "candleSnapshot", "req": {"coin": perp.name, "interval": interval,
                                                     "startTime": start, "endTime": now_ms}}
        try:
            resp = run.client.post(request, items_per_weight=60)
        except InfoRejected as exc:
            run.summary.rejected.append(f"{key}:{exc}")
            return
        except InfoError as exc:
            run.summary.failures.append(f"{key}:{exc}")
            return
        run.summary.ok_calls += 1
        items = resp.body if isinstance(resp.body, list) else []
        closed = [c["t"] for c in items
                  if isinstance(c, dict) and isinstance(c.get("t"), int) and c["t"] + step <= now_ms]
        newest = max(closed) if closed else None
        update: dict[str, int] = {}
        if newest is not None and (cur is None or newest > cur):
            update[key] = newest
        elif cur is None and perp.delisted:
            update[key] = -1  # asked once, nothing served: do not ask again
        run.writer.add(resp, update)
        if newest is None or (cur is not None and newest <= cur) or newest + 2 * step > now_ms:
            return
        cur, start = newest, newest + step  # the response stopped short of now: page on


def _work(run: HeavyRun) -> None:
    for interval, step in INTERVALS:
        for perp in run.perps:
            _fetch_series(run, perp, interval, step)


def run(now: datetime | None = None, **kwargs) -> RunSummary:
    summary = hl_archive.run_heavy(DATASET, now, _work, SLOT, **kwargs)
    latest = [v for k, v in hl_archive.Cursors(DATASET).values.items() if k.startswith("1h|") and v > 0]
    if latest:
        summary.last_bar_utc = hl_archive.iso_ms(max(latest) + _HOUR_MS)
    return summary
