"""MF-1a: archive `metaAndAssetCtxs` every hour (open interest, premium, impact prices, oracle, mark).

Hyperliquid keeps no history of these contexts, so an hour not captured is lost.
One call per DEX (default and HIP-3 `xyz`), hourly at :03. Single small requests, so
this job skips the heavy-job lock and the memory gate (it must not wait behind a
backfill), but still spends weight from the shared bucket. Momentum spec 4.1, 4.3.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx

from api.data import hl_archive
from api.data.hl_archive import ArchiveWriter, InfoClient, InfoError, InfoRejected, RateLimited, RunSummary, StopRequested

DATASET = "lake_hl_ctx_hourly"
SLOT = (timedelta(hours=1), timedelta(minutes=3))


def run(
    now: datetime | None = None,
    *,
    transport: httpx.BaseTransport | None = None,
    bucket: hl_archive.WeightBucket = hl_archive.BUCKET,
    should_stop=hl_archive.supervisor_stopping,
    sleep=None,
) -> RunSummary:
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    summary = RunSummary()
    writer = ArchiveWriter(DATASET, now)
    kwargs = {"sleep": sleep} if sleep is not None else {}
    with InfoClient(transport=transport, bucket=bucket, should_stop=should_stop, **kwargs) as client:
        for dex in ("", hl_archive.HIP3_DEX):
            request: dict = {"type": "metaAndAssetCtxs"}
            if dex:
                request["dex"] = dex
            try:
                resp = client.post(request)
            except RateLimited:
                summary.status, summary.reason = "warning", "rate_limited"
                break
            except StopRequested:
                break
            except (InfoError, InfoRejected, httpx.HTTPError) as exc:
                summary.failures.append(f"{dex or 'default'}:{exc}")
                continue
            body = resp.body
            if not (isinstance(body, list) and len(body) == 2 and isinstance(body[0], dict)):
                summary.failures.append(f"{dex or 'default'}:shape-drift")
            writer.add(resp)  # archived verbatim even on drift: the raw record is the point
            summary.ok_calls += 1
        hl_archive.finish(summary, client, writer)
    if summary.status == "current" and summary.failures:
        default_failed = any(f.startswith("default:") for f in summary.failures)
        summary.status = "unavailable" if default_failed and summary.ok_calls == 0 else "warning"
        summary.reason = "network_error" if summary.status == "unavailable" else "partial_fetch_failure"
    if summary.records:
        summary.last_bar_utc = hl_archive.iso_now(now)
    # One capture per clock hour: the next run is the :03 of the next hour, even after a late run.
    next_slot = now.replace(minute=0, second=0, microsecond=0) + SLOT[0] + SLOT[1]
    summary.expiry_utc = next_slot
    if summary.status != "current":
        summary.next_attempt_utc = min(next_slot, now + timedelta(minutes=5))
    return summary
