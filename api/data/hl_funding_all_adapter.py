"""MF-1a: archive hourly funding for every listed Hyperliquid perp.

Forward capture from the per-coin cursor (first run: the last 7 days), paginated at
Hyperliquid's 500 rows per response. Funding history stays fetchable later, so the
full backfill since 2023 belongs to MF-1b; this job keeps the forward record whole.
Runs every 4 hours at :35, after the bars job. Momentum spec 4.1, 4.2, 4.6.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from api.data import hl_archive
from api.data.hl_archive import HeavyRun, InfoError, InfoRejected, RunSummary

DATASET = "lake_hl_funding_all"
PAGE = 500
FIRST_LOOKBACK = timedelta(days=7)
_HOUR_MS = 3_600_000
SLOT = (timedelta(hours=4), timedelta(minutes=35))


def _fetch_coin(run: HeavyRun, perp: hl_archive.Perp) -> None:
    key = perp.name
    cur = run.cursors.get(key)
    now_ms = run.now_ms
    if cur is not None and cur >= now_ms - now_ms % _HOUR_MS:
        return  # already holds the latest hourly payment
    start = cur + 1 if cur is not None else now_ms - int(FIRST_LOOKBACK.total_seconds() * 1000)
    while True:
        run.check_budget()
        request = {"type": "fundingHistory", "coin": perp.name, "startTime": start, "endTime": now_ms}
        try:
            resp = run.client.post(request, items_per_weight=20)
        except InfoRejected as exc:
            run.summary.rejected.append(f"{key}:{exc}")
            return
        except InfoError as exc:
            run.summary.failures.append(f"{key}:{exc}")
            return
        run.summary.ok_calls += 1
        items = resp.body if isinstance(resp.body, list) else []
        times = [r["time"] for r in items if isinstance(r, dict) and isinstance(r.get("time"), int)]
        newest = max(times) if times else None
        advanced = newest is not None and (cur is None or newest > cur)
        run.writer.add(resp, {key: newest} if advanced else None)
        if not advanced or len(items) < PAGE:
            return
        cur, start = newest, newest + 1


def _work(run: HeavyRun) -> None:
    for perp in run.perps:
        if not perp.delisted:
            _fetch_coin(run, perp)


def run(now: datetime | None = None, **kwargs) -> RunSummary:
    summary = hl_archive.run_heavy(DATASET, now, _work, SLOT, **kwargs)
    latest = [v for v in hl_archive.Cursors(DATASET).values.values() if v > 0]
    if latest:
        summary.last_bar_utc = hl_archive.iso_ms(max(latest))
    return summary
