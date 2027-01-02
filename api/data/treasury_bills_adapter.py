"""US Treasury Fiscal Data adapter: daily Marketable Treasury Bills net issuance (Step F, F-1 PR 3).

Single reusable Fiscal Data HTTP client (`FiscalDataClient`) for `api.fiscaldata.treasury.gov` (public domain,
no API key required). Computes daily net issuance in USD millions:

    Issues(Regular Series) + Issues(Cash Management Series) - Redemptions

Publication clock: 16:00 `America/New_York` on the next US business day (DST-aware). No day is ever emitted before
its publication instant. Stored in `catalog_store` under a single vintage class (`immutable_snapshot`): historical
backfill rows carry `quality_flag="backfill"` with `knowledge_ts_utc = arrival time` (so `as_of` before first
download returns zero rows while `latest` shows full history), and live daily captures carry `quality_flag="ok"`.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime, time as dt_time, timedelta, timezone
import hashlib
import math
import time
from typing import Any
from zoneinfo import ZoneInfo

import httpx
import pandas as pd

from api.data import catalog_store as cs
from api.data.freshness_supervisor import DatasetRunResult, JobContext

BASE_URL = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service"
DTS_ENDPOINT = "/v1/accounting/dts/public_debt_transactions"
FIRST_DAY = "2005-10-03"
DATASET_ID = "lake_treasury_bills"
PROVIDER = "us_treasury_fiscaldata"
SERIES_ID = "macro:ust:bills_net_issuance:1d:usd_m"
DISPLAY_NAME = "US Treasury Bills Net Issuance (Daily, Fiscal Data)"
UNIT = "USD millions"
SOURCE_VERSION = "fiscaldata-dts-v1"
PAGE_SIZE = 1000
MAX_PAGES = 200
INCREMENTAL_LOOKBACK_DAYS = 14
NY_TZ = ZoneInfo("America/New_York")
_ISSUE_DESCS = frozenset({"Regular Series", "Cash Management Series"})


class PullError(RuntimeError):
    """Fiscal Data returned a malformed, incomplete, or unexpected response."""


class RateLimited(PullError):
    """Fiscal Data returned HTTP 429."""


def publication_ts_utc(record_date: date | str) -> datetime:
    """16:00 America/New_York on the next weekday (Mon-Fri, DST-aware; does not model US federal holidays)."""
    day = date.fromisoformat(record_date) if isinstance(record_date, str) else record_date
    next_day = day + timedelta(days=1)
    while next_day.weekday() >= 5:  # Saturday (5) or Sunday (6) -> Monday
        next_day += timedelta(days=1)
    return datetime.combine(next_day, dt_time(16, 0), tzinfo=NY_TZ).astimezone(timezone.utc)


def _parse_amount(raw: Any, *, field: str, day: str) -> float:
    if raw is None or isinstance(raw, bool):
        raise PullError(f"missing {field} on {day}")
    text = str(raw).strip()
    if not text or text.lower() == "null":
        raise PullError(f"null {field} on {day}")
    try:
        val = float(text)
    except ValueError as exc:
        raise PullError(f"non-numeric {field} on {day}: {raw!r}") from exc
    if not math.isfinite(val):
        raise PullError(f"non-finite {field} on {day}: {raw!r}")
    return val


def parse_net_issuance(records: Sequence[Mapping[str, Any]]) -> pd.DataFrame:
    """Compute daily net bills issuance (USD millions) from DTS public_debt_transactions rows.

    Accepts small negative `Issues` accounting corrections (e.g. -13 on 2026-12-28).
    Rejects missing/corrupt amounts or days missing either `Issues` or `Redemptions` (never substitutes 0).
    Missing calendar days (weekends, US holidays) remain absent.
    """
    by_day: dict[str, dict[str, Any]] = {}
    for row in records:
        if not isinstance(row, Mapping):
            raise PullError("DTS record is not a mapping")
        if row.get("security_market") != "Marketable" or row.get("security_type") != "Bills":
            continue
        day_raw = row.get("record_date")
        if not isinstance(day_raw, str) or len(day_raw) != 10:
            raise PullError(f"invalid record_date: {day_raw!r}")
        try:
            date.fromisoformat(day_raw)
        except ValueError as exc:
            raise PullError(f"invalid ISO record_date: {day_raw!r}") from exc

        tx_type = row.get("transaction_type")
        amt = _parse_amount(row.get("transaction_today_amt"), field="transaction_today_amt", day=day_raw)
        bucket = by_day.setdefault(day_raw, {"issues": 0.0, "redemptions": 0.0, "has_issues": False, "has_redemptions": False})
        if tx_type == "Issues":
            desc = str(row.get("security_type_desc") or "").strip()
            if desc not in _ISSUE_DESCS:
                raise PullError(f"unexpected Bills Issues security_type_desc on {day_raw}: {desc!r}")
            bucket["issues"] += amt
            bucket["has_issues"] = True
        elif tx_type == "Redemptions":
            bucket["redemptions"] += amt
            bucket["has_redemptions"] = True
        else:
            raise PullError(f"unexpected transaction_type on {day_raw}: {tx_type!r}")

    out_rows: list[dict[str, Any]] = []
    for day in sorted(by_day):
        b = by_day[day]
        if not b["has_issues"] or not b["has_redemptions"]:
            raise PullError(f"incomplete Bills DTS day {day}: has_issues={b['has_issues']}, has_redemptions={b['has_redemptions']}")
        out_rows.append({"record_date": day, "net_issuance_usd_m": b["issues"] - b["redemptions"]})
    return pd.DataFrame(out_rows, columns=["record_date", "net_issuance_usd_m"])


class FiscalDataClient:
    """Reusable HTTP client for US Treasury Fiscal Data (`api.fiscaldata.treasury.gov`)."""

    def __init__(self, *, transport: httpx.BaseTransport | None = None, sleep: Callable[[float], None] = time.sleep) -> None:
        self._client = httpx.Client(base_url=BASE_URL, timeout=30.0, follow_redirects=False, transport=transport)
        self._sleep = sleep

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> FiscalDataClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def fetch_pages(
        self,
        endpoint: str,
        *,
        filter_expr: str,
        sort: str = "record_date",
        page_size: int = PAGE_SIZE,
    ) -> tuple[list[dict[str, Any]], str]:
        """Fetch all paginated records and return `(records, sha256_of_payloads)`."""
        all_rows: list[dict[str, Any]] = []
        hasher = hashlib.sha256()
        page = 1
        total_pages = 1
        expected_count: int | None = None
        while page <= total_pages:
            if page > MAX_PAGES:
                raise PullError(f"Fiscal Data pagination exceeded {MAX_PAGES} pages")
            if page > 1:
                self._sleep(0.2)
            resp = self._client.get(
                endpoint,
                params={
                    "filter": filter_expr,
                    "sort": sort,
                    "page[size]": page_size,
                    "page[number]": page,
                },
            )
            if resp.status_code == 429:
                raise RateLimited("Fiscal Data HTTP 429")
            if resp.status_code != 200:
                raise PullError(f"Fiscal Data HTTP {resp.status_code}")
            hasher.update(resp.content)
            try:
                body = resp.json()
            except ValueError as exc:
                raise PullError("Fiscal Data returned invalid JSON") from exc
            if not isinstance(body, dict) or not isinstance(body.get("data"), list):
                raise PullError("Fiscal Data JSON missing 'data' list")
            meta = body.get("meta")
            if not isinstance(meta, dict):
                raise PullError("Fiscal Data JSON missing 'meta' object")
            tp = meta.get("total-pages")
            tc = meta.get("total-count")
            if type(tp) is not int or tp < 0 or type(tc) is not int or tc < 0:
                raise PullError(f"Fiscal Data invalid meta totals: total-pages={tp!r}, total-count={tc!r}")
            if expected_count is None:
                expected_count = tc
                total_pages = tp
            elif tc != expected_count or tp != total_pages:
                raise PullError(f"Fiscal Data totals changed mid-pagination: expected ({total_pages}, {expected_count}), got ({tp}, {tc})")
            all_rows.extend(body["data"])
            page += 1
        if expected_count is not None and len(all_rows) != expected_count:
            raise PullError(f"Fiscal Data record count mismatch: got {len(all_rows)}, expected {expected_count}")
        return all_rows, hasher.hexdigest()


def to_rows(daily: pd.DataFrame, *, now_utc: datetime, is_backfill: bool) -> pd.DataFrame:
    """Convert daily net issuance into `catalog_store` rows, dropping any day not yet published at `now_utc`."""
    if daily.empty:
        return pd.DataFrame(columns=list(cs.COLUMNS))
    utc_now = now_utc.astimezone(timezone.utc) if now_utc.tzinfo else now_utc.replace(tzinfo=timezone.utc)
    published_mask = [publication_ts_utc(d) <= utc_now for d in daily["record_date"]]
    ready = daily.loc[published_mask].reset_index(drop=True)
    if ready.empty:
        return pd.DataFrame(columns=list(cs.COLUMNS))
    return pd.DataFrame({
        "series_id": SERIES_ID,
        "event_ts_utc": pd.to_datetime(ready["record_date"], utc=True),
        "value": ready["net_issuance_usd_m"].astype("float64"),
        "quality_flag": "backfill" if is_backfill else "ok",
    })


def _latest_stored_day() -> date | None:
    """Return newest stored event date, or None only when no lake store or no series rows exist yet.

    Any other read error (busy lock, corrupt catalog, I/O error) propagates so the run fails cleanly as
    `unavailable` instead of re-fetching full history as `backfill`.
    """
    newest = cs.series_state(DATASET_ID)["last_event"].get(SERIES_ID)
    return None if pd.isna(newest) else pd.Timestamp(newest).tz_convert("UTC").date()


def pull(
    client: FiscalDataClient,
    *,
    now_utc: datetime,
    start: str | None = None,
    _last_day: date | None | object = ...,
) -> tuple[pd.DataFrame, dict[str, Any]] | None:
    """Fetch new or backfill US Treasury Bills net issuance rows. Returns `(rows, meta)` or `None` if nothing new."""
    last_day = _latest_stored_day() if _last_day is ... else _last_day
    is_backfill = last_day is None
    if is_backfill:
        since = start or FIRST_DAY
    else:
        since = max(FIRST_DAY, (last_day - timedelta(days=INCREMENTAL_LOOKBACK_DAYS)).isoformat())
    filter_expr = f"security_market:eq:Marketable,security_type:eq:Bills,record_date:gte:{since}"
    records, payload_sha = client.fetch_pages(DTS_ENDPOINT, filter_expr=filter_expr)
    daily = parse_net_issuance(records)
    rows = to_rows(daily, now_utc=now_utc, is_backfill=is_backfill)
    if rows.empty:
        return None
    meta = {
        "dataset_id": DATASET_ID,
        "provider": PROVIDER,
        "payload_sha256": payload_sha,
        "mode": "backfill" if is_backfill else "incremental",
        "since": since,
        "rows_parsed": len(daily),
    }
    return rows, meta


def run(
    ctx: JobContext,
    *,
    transport: httpx.BaseTransport | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> DatasetRunResult:
    """Supervisor entry point (called via `lake_ingest.guarded`)."""
    try:
        last_day = _latest_stored_day()
    except Exception as exc:  # noqa: BLE001 - never silently fall back to full backfill on a store read error
        return DatasetRunResult(status="unavailable", reason=f"lake_read_error: {type(exc).__name__}: {exc}", error_code="lake_read_error", updated=False)

    with FiscalDataClient(transport=transport, sleep=sleep) as client:
        try:
            got = pull(client, now_utc=ctx.now_utc, _last_day=last_day)
        except RateLimited as exc:
            return DatasetRunResult(status="unavailable", reason=str(exc), error_code="fiscaldata_rate_limited", updated=False)
        except (PullError, httpx.HTTPError) as exc:
            return DatasetRunResult(status="unavailable", reason=str(exc), error_code="fiscaldata_error", updated=False)

    if got is None:
        return DatasetRunResult(status="ok", reason="no_new_published_days", updated=False)

    rows, meta = got
    result = cs.append_batch(
        "immutable_snapshot",
        rows,
        knowledge_ts_utc=None,
        source_version_base=SOURCE_VERSION,
        run_meta=meta,
        series_classes={"usd_m": "flow_volume"},
        series_meta={SERIES_ID: {"unit": UNIT, "display_name": DISPLAY_NAME, "copyrighted": False}},
    )
    return DatasetRunResult(
        status="ok" if result.status == "ok" else "degraded",
        reason=f"mode={meta['mode']} inserted={result.rows_inserted} seen={result.rows_seen}",
        updated=result.rows_inserted > 0,
    )
