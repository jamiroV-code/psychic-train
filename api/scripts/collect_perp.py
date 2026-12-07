"""Perp collector (RFC-001 Stage 3).

    uv run --project api python api/scripts/collect_perp.py --job hl-snapshot
    uv run --project api python api/scripts/collect_perp.py --job hl-snapshot --dry-run
    uv run --project api python api/scripts/collect_perp.py --coverage [--days N]

Exit codes (no CLI flag or exit-code meaning changes in later updates):
    0  every coin written, no problems
    1  nothing written (fetch failed, lock held, write failed)
    2  written but flagged (a coin missing, an expected key absent, a refused
       coin, a release problem after the write, or a left-behind take-over guard)
Argument errors exit 2 from argparse before any run starts. A collection run always writes
the sidecar with the exit code it produced; --dry-run and --coverage write no sidecar.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import argparse
import datetime as dt
import json

import httpx

from api.data import logging_config
from api.data.perp import hl_snapshot as hs, securefs, textlog
from api.data.perp.paths import EVENT_SERIES, hl_snapshot_path, perp_root
from api.analytics.perp import reduce
from api.data.perp import daily_store
from api.data.perp.sources import binance_bulk, binance_funding, bybit, hyperliquid_funding, transport


JOBS = ("hl-snapshot", "daily", "backfill")
EXIT_OK, EXIT_NOTHING, EXIT_FLAGGED = 0, 1, 2
_UTC = dt.timezone.utc
RUN_LOCK_STALE_SECONDS = 600
HISTORY_LOCK_STALE_SECONDS = 1800
PROBLEM_GUARD_LEFT = "takeover-guard-left"
MAX_DIAGNOSTIC_PROBLEMS = 16
_SAFE_PROBLEM_CODES = frozenset({
    "body-too-large", "bad-json", "shape-drift", "no-response", "transport-error",
    "http-client-error", "http-error", "source-problem", "more-problems",
    "invalid-receipt-clock", "request-deadline-exceeded", "store-integrity-error",
    "run-lock-token-lost", "run-lock-failed", "run-deadline-exceeded",
    "takeover-guard-left", "lock-release-denied",
    "data-read-denied", "data-write-denied", "torn-line", "lock-present",
    "lock-read-denied", "lock-create-denied", "lock-empty-or-unparseable",
    "lock-token-mismatch", "guard-present", "guard-held", "token-lost-after-create",
})
_HISTORY_SERIES = (
    ("Binance", "funding"), ("Bybit", "funding"), ("Hyperliquid", "funding"),
    ("Binance", "premium"), ("Binance", "open_interest"),
    ("Binance", "long_short_accounts"), ("Bybit", "open_interest"),
)
_EVENT_STARTS = {
    ("Binance", "BTC"): dt.date(2020, 1, 1),
    ("Binance", "ETH"): dt.date(2020, 1, 1),
    ("Bybit", "BTC"): dt.date(2020, 3, 25),
    ("Bybit", "ETH"): dt.date(2020, 10, 21),
    ("Hyperliquid", "BTC"): dt.date(2023, 5, 12),
    ("Hyperliquid", "ETH"): dt.date(2023, 5, 12),
}
_DAILY_STARTS = {
    ("Binance", "premium", "BTC"): dt.date(2019, 12, 24),
    ("Binance", "premium", "ETH"): dt.date(2019, 12, 24),
    ("Binance", "open_interest", "BTC"): dt.date(2020, 9, 1),
    ("Binance", "open_interest", "ETH"): dt.date(2021, 12, 1),
    ("Binance", "long_short_accounts", "BTC"): dt.date(2020, 9, 1),
    ("Binance", "long_short_accounts", "ETH"): dt.date(2021, 12, 1),
    ("Bybit", "open_interest", "BTC"): dt.date(2020, 8, 4),
    ("Bybit", "open_interest", "ETH"): dt.date(2020, 10, 21),
}


def _utc(now: dt.datetime | None) -> dt.datetime:
    if now is None:
        return dt.datetime.now(_UTC)
    if now.tzinfo is None:
        return now.replace(tzinfo=_UTC)
    return now.astimezone(_UTC)


def _stamp(when: dt.datetime) -> str:
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


def _sidecar_path(job: str) -> Path:
    return perp_root() / f"_last_run_{job}.json"


def _guard_state(coin: str, month: str) -> dict[str, bool]:
    path = hl_snapshot_path(coin, month)
    try:
        for target in (path, textlog.lock_path(path), textlog.guard_path(path)):
            securefs.ensure_path(target, perp_root())
    except securefs.PathIntegrityError as exc:
        # A regular file where this coin's folder belongs: Linux reports NotADirectoryError for the path under it,
        # Windows FileNotFoundError (skipped by ensure_path). Either way nothing can exist below it, so the coin has
        # no lock and no guard; its write already failed as `not-written:<coin>`. Escapes and reparse points still
        # refuse the run.
        if not isinstance(exc.__cause__, NotADirectoryError):
            raise
        return {"lock": False, "guard": False}
    return {"lock": textlog.lock_path(path).exists(), "guard": textlog.guard_path(path).exists()}


def _run_data_path() -> Path:
    """The whole-run lock is the textlog lock of `_locks/hl-snapshot`, so its
    lock file is `hl-snapshot.lock` and its guard is `hl-snapshot.lock.takeover`."""
    return perp_root() / "_locks" / "hl-snapshot"


def run_target() -> Path:
    return textlog.lock_path(_run_data_path())


def _parse(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Perp collector")
    parser.add_argument("--job", choices=JOBS)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--coverage", action="store_true")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--only", choices=tuple(f"{venue}:{series_id}" for venue, series_id in _HISTORY_SERIES))
    parser.add_argument("--days", type=int, default=2)
    args = parser.parse_args(argv)
    if not args.coverage and args.job is None:
        parser.error("--job is required unless --coverage is given")
    if args.all and not args.coverage:
        parser.error("--all is only valid with --coverage")
    if args.all and any(arg == "--days" or arg.startswith("--days=") for arg in argv):
        parser.error("--all cannot be combined with --days")
    if args.only is not None and args.job not in ("daily", "backfill"):
        parser.error("--only is only valid for daily or backfill jobs")
    return args


def coverage_report(days: int, now: dt.datetime | None = None) -> int:
    end = _utc(now).date()
    start = end - dt.timedelta(days=days - 1)
    months = hs._months(start, end)
    for coin in hs.COINS:
        daily = hs.coverage(coin, start, end)
        present = sum(1 for _, has_snapshot in daily if has_snapshot)
        print(f"{coin} ok={present} gap={len(daily) - present}")
        states = [_guard_state(coin, month) for month in months]
        print(
            f"{coin} lock={_word(any(state['lock'] for state in states))} "
            f"guard={_word(any(state['guard'] for state in states))}"
        )
    run_guard = textlog.guard_path(_run_data_path())
    print(f"run-lock lock={_word(run_target().exists())} guard={_word(run_guard.exists())}")
    return EXIT_OK


def _word(flag: bool) -> str:
    return "present" if flag else "absent"


def _safe_problem_code(problem: str) -> str:
    if problem in _SAFE_PROBLEM_CODES:
        return problem
    if problem.startswith("http-"):
        status = problem[5:]
        if len(status) == 3 and status.isascii() and status.isdigit():
            return problem
    parts = problem.split(":", 2)
    if len(parts) == 2 and parts[0] in ("coin-missing", "not-written", "row-too-large"):
        return f"{parts[0]}:{parts[1]}" if parts[1] in hs.COINS else "source-problem"
    if len(parts) == 3 and parts[1] in hs.COINS and parts[0] in ("key-absent", "null-value"):
        if parts[2] in hs.EXPECTED_KEYS:
            return f"{parts[0]}:{parts[1]}:{parts[2]}"
    return "source-problem"


def _safe_problem_codes(problems: list[str]) -> list[str]:
    codes: list[str] = []
    seen: set[str] = set()
    for problem in problems:
        code = _safe_problem_code(problem)
        if code in seen:
            continue
        if len(codes) == MAX_DIAGNOSTIC_PROBLEMS - 1:
            codes.append("more-problems")
            break
        codes.append(code)
        seen.add(code)
    return codes

def _add_problem(problems: list[str], problem: str) -> None:
    if problem not in problems:
        problems.append(problem)

def _fetch_and_write(
    snapshot_client: httpx.AsyncClient | None, snapshot_transport: httpx.AsyncBaseTransport | None,
    now: dt.datetime | None, handle: textlog.Handle,
) -> tuple[int, list[str], int, str | None]:
    result = hs.fetch_snapshot(client=snapshot_client, now=now, transport=snapshot_transport)
    problems = list(result.problems)
    if result.status != "ok":
        return EXIT_NOTHING, problems, 0, None
    response_month = result.collected_at_utc[:7]
    written, _ = hs.write_snapshot(result, handle, problems)
    if written == 0:
        return EXIT_NOTHING, problems, 0, response_month
    if problems or written < len(hs.COINS):
        return EXIT_FLAGGED, problems, written, response_month
    return EXIT_OK, problems, written, response_month


def _history_data_path() -> Path:
    return perp_root() / "_locks" / "history"


def history_target() -> Path:
    return textlog.lock_path(_history_data_path())


def _safe_file_state(path: Path) -> str:
    try:
        securefs.ensure_path(path, perp_root())
        return _word(path.exists())
    except (OSError, securefs.PathIntegrityError):
        return "unavailable"


def history_coverage_report(days: int, now: dt.datetime | None = None) -> int:
    """Report local source dates without exposing store paths or event timestamps."""
    end = _utc(now).date() - dt.timedelta(days=1)
    unavailable = False
    for symbol in hs.COINS:
        for venue, series_id in _HISTORY_SERIES:
            try:
                if (venue, series_id) in EVENT_SERIES:
                    read = daily_store.read_events(venue, symbol)
                    all_events = read.events
                    records = [event for event in all_events if reduce.event_day(event.time) <= end]
                    observed = {reduce.event_day(event.time) for event in records}
                    reduced = reduce.funding_daily(records, reduce.EXPECTED_PER_DAY[venue])
                    present = {
                        day for day, value in reduced.days.items()
                        if value.reason is None and value.value is not None
                    }
                    raw_stamps = [event.time for event in all_events]
                    raw_first = min(raw_stamps).date().isoformat() if raw_stamps else "none"
                    raw_last = max(raw_stamps).date().isoformat() if raw_stamps else "none"
                    raw_as_of_first = raw_as_of_last = "none"
                    row_count = read.source_rows
                    duplicates = read.duplicates
                    differing = len(read.conflict_times)
                    partial_days = sum(
                        value.reason == reduce.REASON_PARTIAL for value in reduced.days.values()
                    )
                    conflicting_days = sum(
                        value.reason == reduce.REASON_CONFLICT for value in reduced.days.values()
                    )
                    problem_counts = (
                        f"malformed={read.bad_lines - read.torn_lines},torn={read.torn_lines},"
                        f"conflicting_timestamps={len(read.conflict_times)},"
                        f"partial_days={partial_days},conflicting_days={conflicting_days},"
                        f"reducer={len(reduced.problems)}"
                    )
                else:
                    read = daily_store.read_daily(
                        venue, symbol, series_id, _utc(now), include_raw_metadata=True,
                    )
                    present = {day for day in read.rows if day <= end}
                    observed = present
                    raw_days = sorted(read.raw_dates)
                    raw_as_of = sorted(read.raw_as_of)
                    raw_first = raw_days[0].isoformat() if raw_days else "none"
                    raw_last = raw_days[-1].isoformat() if raw_days else "none"
                    raw_as_of_first = raw_as_of[0].date().isoformat() if raw_as_of else "none"
                    raw_as_of_last = raw_as_of[-1].date().isoformat() if raw_as_of else "none"
                    row_count = read.source_rows
                    duplicates = read.duplicates
                    differing = read.differing
                    problem_counts = (
                        f"malformed={read.bad_lines - read.torn_lines},torn={read.torn_lines},"
                        f"invalid_rows={read.invalid_rows},conflicting_dates={len(read.conflicts)}"
                    )
            except daily_store.StoreIntegrityError:
                unavailable = True
                print(
                    f"{venue}:{series_id} {symbol} "
                    "raw_first=none raw_last=none raw_as_of_first=none raw_as_of_last=none "
                    "first=none last=none rows=0 gaps=0 ignored_duplicates=0 "
                    "differing_repeats=0 problems=store_unavailable:1"
                )
                continue
            first = min(observed, default=None)
            last = max(observed, default=None)
            gaps = 0 if first is None else (last - first).days + 1 - len(present)
            print(
                f"{venue}:{series_id} {symbol} "
                f"raw_first={raw_first} raw_last={raw_last} "
                f"raw_as_of_first={raw_as_of_first} raw_as_of_last={raw_as_of_last} "
                f"first={first.isoformat() if first else 'none'} "
                f"last={last.isoformat() if last else 'none'} rows={row_count} "
                f"gaps={gaps} ignored_duplicates={duplicates} "
                f"differing_repeats={differing} problems={problem_counts}"
            )
    history_lock = history_target()
    history_guard = textlog.guard_path(_history_data_path())
    print(
        f"history-lock lock={_safe_file_state(history_lock)} "
        f"guard={_safe_file_state(history_guard)}"
    )
    sidecars = " ".join(
        f"{job}={_safe_file_state(_sidecar_path(job))}"
        for job in ("hl-snapshot", "daily", "backfill")
    )
    print(f"sidecars {sidecars}")
    return EXIT_FLAGGED if unavailable else EXIT_OK


def _event_start(job: str, venue: str, symbol: str, now: dt.datetime) -> dt.datetime:
    earliest = _EVENT_STARTS[(venue, symbol)]
    if job == "backfill":
        day = earliest
    else:
        events = daily_store.read_events(venue, symbol).events
        if events:
            return max(event.time for event in events) + dt.timedelta(milliseconds=1)
        day = earliest
    return dt.datetime.combine(day, dt.time(0), tzinfo=_UTC)


def _daily_start(job: str, venue: str, series_id: str, symbol: str, now: dt.datetime) -> dt.date:
    earliest = _DAILY_STARTS[(venue, series_id, symbol)]
    if job == "backfill":
        return earliest
    latest = daily_store.last_date(venue, symbol, series_id, now)
    return earliest if latest is None else max(earliest, latest + dt.timedelta(days=1))


def _mark_store_integrity_failure(
    venue: str, series_id: str, symbol: str, problems: list[str], progress: dict[str, dict],
) -> None:
    _add_problem(problems, "store-integrity-error")
    entry = progress.setdefault(
        f"{venue}:{series_id}:{symbol}", {"status": "failed", "written": 0},
    )
    entry["status"] = "failed"


def _commit_history(
    venue: str,
    series_id: str,
    symbol: str,
    result: transport.SourceResult,
    rows: list,
    collected_at: dt.datetime | None,
    handle: textlog.Handle,
    problems: list[str],
    progress: dict[str, dict],
) -> int:
    key = f"{venue}:{series_id}:{symbol}"
    entry = {"status": result.status, "pages": result.pages, "received": len(result.rows), "written": 0}
    progress[key] = entry
    for problem in result.problems:
        _add_problem(problems, problem)
    if result.status != transport.STATUS_OK:
        if not result.problems:
            _add_problem(problems, f"{venue}:{series_id}:source-unavailable")
        return 0
    if (venue, series_id) in EVENT_SERIES:
        stored = daily_store.read_events(venue, symbol)
        for problem in stored.problems:
            _add_problem(problems, problem)
        groups: dict[dt.datetime, list] = {}
        for row in rows:
            if (
                len(row) != 4 or not isinstance(row[3], dt.datetime)
                or row[3].tzinfo is None or row[3].utcoffset() is None
            ):
                _add_problem(problems, "invalid-receipt-clock")
                entry["status"] = "failed"
                return 0
            receipt = row[3].astimezone(_UTC)
            groups.setdefault(receipt, []).append(row[:3])
        written = duplicates = refused = 0
        failed = False
        for receipt, page_rows in groups.items():
            outcome = daily_store.append_events(
                venue, symbol, page_rows, receipt, guard=handle.owns,
            )
            written += outcome.written
            duplicates += outcome.duplicates
            refused += outcome.refused
            for problem in outcome.problems:
                _add_problem(problems, problem)
            if outcome.failed:
                failed = True
                break
        entry["written"] = written
        entry["duplicates"] = duplicates
        entry["refused"] = refused
        if failed:
            entry["status"] = "failed"
        return written

    if collected_at is None:
        if rows:
            _add_problem(problems, "invalid-receipt-clock")
            entry["status"] = "failed"
        return 0
    stored = daily_store.read_daily(venue, symbol, series_id, collected_at)
    for problem in stored.problems:
        _add_problem(problems, problem)
    outcome = daily_store.append_daily(
        venue, symbol, series_id, rows, collected_at, guard=handle.owns,
    )
    entry["written"] = outcome.written
    entry["duplicates"] = outcome.duplicates
    entry["refused"] = outcome.refused
    for problem in outcome.problems:
        _add_problem(problems, problem)
    if outcome.failed:
        entry["status"] = "failed"
    return outcome.written


async def _fetch_event_source(
    venue: str,
    symbol: str,
    start: dt.datetime,
    end: dt.datetime,
    client: httpx.AsyncClient,
    handle: textlog.Handle,
    receipt_clock: transport.ReceiptClock | None,
) -> transport.SourceResult:
    kwargs = {"client": client, "on_page": handle.touch, "utc_clock": receipt_clock}
    if venue == "Binance":
        return await binance_funding.fetch_funding(symbol, start, end, **kwargs)
    if venue == "Bybit":
        return await bybit.fetch_funding(symbol, start, end, **kwargs)
    return await hyperliquid_funding.fetch_funding(symbol, start, end, **kwargs)

def _metrics_daily_rows(records: list, value_name: str, start: dt.date, end: dt.date):
    source_rows = []
    missing_timestamps = set()
    present_timestamps = set()
    for record in records:
        when = record.timestamp
        if not isinstance(when, dt.datetime) or when.tzinfo is None:
            raise ValueError("metrics timestamp must be aware")
        when = when.astimezone(_UTC)
        value = getattr(record, value_name)
        if value is None:
            missing_timestamps.add(when)
            continue
        present_timestamps.add(when)
        source_rows.append((when, value))

    conflicting_days = set()
    tolerance = dt.timedelta(minutes=reduce.METRICS_TOLERANCE_MINUTES)
    for when in missing_timestamps & present_timestamps:
        midnight = when.replace(hour=0, minute=0, second=0, microsecond=0)
        boundary = midnight if when == midnight else midnight + dt.timedelta(days=1)
        if boundary - when <= tolerance:
            conflicting_days.add(boundary.date() - dt.timedelta(days=1))

    reduced = reduce.metrics_daily(source_rows)
    rows = []
    conflict_days = set()
    for day, value in reduced.items():
        if not start <= day <= end:
            continue
        if (
            day in conflicting_days
            or value.reason is not None
            or value.value is None
            or value.as_of is None
        ):
            conflict_days.add(day)
            continue
        rows.append((day, value.text or repr(value.value), value.as_of, 1))
    conflicts = sum(start <= day <= end for day in conflicting_days | conflict_days)
    return rows, conflicts


async def _collect_history_rows(
    job: str,
    selected: tuple[tuple[str, str], ...],
    client: httpx.AsyncClient,
    now: dt.datetime,
    handle: textlog.Handle,
    problems: list[str],
    receipt_clock: transport.ReceiptClock | None = None,
) -> tuple[int, dict[str, dict]]:
    written = 0
    progress: dict[str, dict] = {}
    closed_through = now.date() - dt.timedelta(days=1)
    for symbol in hs.COINS:
        for venue, series_id in selected:
            if (venue, series_id) not in EVENT_SERIES:
                continue
            try:
                start = _event_start(job, venue, symbol, now)
                result = await _fetch_event_source(venue, symbol, start, now, client, handle, receipt_clock)
                event_rows = []
                if result.status == transport.STATUS_OK:
                    if len(result.row_receipts) != len(result.rows) or any(
                        receipt is None for receipt in result.row_receipts
                    ):
                        result.status = transport.STATUS_UNAVAILABLE
                        result.problems = ["invalid-receipt-clock"]
                    else:
                        event_rows = [
                            (*row, receipt) for row, receipt in zip(result.rows, result.row_receipts)
                        ]
                written += _commit_history(
                    venue, series_id, symbol, result, event_rows,
                    result.page_receipts[-1] if result.page_receipts else None,
                    handle, problems, progress,
                )
            except daily_store.StoreIntegrityError:
                _mark_store_integrity_failure(venue, series_id, symbol, problems, progress)

        if ("Binance", "premium") in selected:
            try:
                start_day = _daily_start(job, "Binance", "premium", symbol, now)
                if start_day <= closed_through:
                    result = await binance_bulk.fetch_premium(
                        symbol, start_day, closed_through, client=client, on_page=handle.touch,
                        utc_clock=receipt_clock,
                    )
                    rows = [
                        (row.timestamp.date(), row.close, row.close_time, 1)
                        for row in result.rows
                        if start_day <= row.timestamp.date() <= closed_through
                    ]
                    written += _commit_history(
                        "Binance", "premium", symbol, result, rows,
                        result.page_receipts[-1] if result.page_receipts else None,
                        handle, problems, progress,
                    )
                else:
                    progress[f"Binance:premium:{symbol}"] = {
                        "status": "up-to-date", "written": 0,
                    }
            except daily_store.StoreIntegrityError:
                _mark_store_integrity_failure("Binance", "premium", symbol, problems, progress)

        if ("Bybit", "open_interest") in selected:
            try:
                start_day = _daily_start(job, "Bybit", "open_interest", symbol, now)
                if start_day <= closed_through:
                    result = await bybit.fetch_open_interest(
                        symbol, start_day, closed_through, client=client, on_page=handle.touch,
                        utc_clock=receipt_clock,
                    )
                    rows = [row for row in result.rows if start_day <= row[0] <= closed_through]
                    written += _commit_history(
                        "Bybit", "open_interest", symbol, result, rows,
                        result.page_receipts[-1] if result.page_receipts else None,
                        handle, problems, progress,
                    )
                else:
                    progress[f"Bybit:open_interest:{symbol}"] = {
                        "status": "up-to-date", "written": 0,
                    }
            except daily_store.StoreIntegrityError:
                _mark_store_integrity_failure("Bybit", "open_interest", symbol, problems, progress)

        metric_series = [
            series_id for venue, series_id in selected
            if venue == "Binance" and series_id in {"open_interest", "long_short_accounts"}
        ]
        if metric_series:
            starts = {}
            for series_id in metric_series:
                try:
                    starts[series_id] = _daily_start(job, "Binance", series_id, symbol, now)
                except daily_store.StoreIntegrityError:
                    _mark_store_integrity_failure(
                        "Binance", series_id, symbol, problems, progress,
                    )
            if starts:
                first_day = min(starts.values())
                if first_day <= closed_through:
                    metrics_through = closed_through + dt.timedelta(days=1)
                    result = await binance_bulk.fetch_metrics(
                        symbol, first_day, metrics_through, client=client, on_page=handle.touch,
                        utc_clock=receipt_clock,
                    )
                    for series_id, start_day in starts.items():
                        rows, conflicts = _metrics_daily_rows(
                            result.rows,
                            "open_interest" if series_id == "open_interest" else "long_short_accounts",
                            start_day, closed_through,
                        ) if result.status == transport.STATUS_OK else ([], 0)
                        if conflicts:
                            _add_problem(problems, f"Binance:{series_id}:conflicting-source-rows")
                        try:
                            written += _commit_history(
                                "Binance", series_id, symbol, result, rows,
                                result.page_receipts[-1] if result.page_receipts else None,
                                handle, problems, progress,
                            )
                        except daily_store.StoreIntegrityError:
                            _mark_store_integrity_failure(
                                "Binance", series_id, symbol, problems, progress,
                            )
                        key = f"Binance:{series_id}:{symbol}"
                        if conflicts and progress.get(key, {}).get("status") != "failed":
                            progress[key]["status"] = "partial"
                else:
                    for series_id in starts:
                        progress[f"Binance:{series_id}:{symbol}"] = {
                            "status": "up-to-date", "written": 0,
                        }
    return written, progress


def _collect_history(
    job: str,
    client: httpx.AsyncClient | None,
    now: dt.datetime | None,
    only: str | None,
    receipt_clock: transport.ReceiptClock | None = None,
) -> int:
    return asyncio.run(_collect_history_async(job, client, now, only, receipt_clock))


async def _collect_history_async(
    job: str,
    client: httpx.AsyncClient | None,
    now: dt.datetime | None,
    only: str | None,
    receipt_clock: transport.ReceiptClock | None = None,
) -> int:
    started = _utc(now)
    selected = _HISTORY_SERIES if only is None else (tuple(only.split(":", 1)),)
    problems: list[str] = []
    progress: dict[str, dict] = {}
    written = 0
    owned_client = client is None
    handle = None
    try:
        securefs.mkdirs(_history_data_path().parent, root=perp_root())
        with textlog.locked(
            _history_data_path(), wait_seconds=0.0, takeover=True,
            stale_seconds=HISTORY_LOCK_STALE_SECONDS, safe_root=perp_root(),
        ) as handle:
            if owned_client:
                async with httpx.AsyncClient() as client:
                    written, progress = await _collect_history_rows(
                        job, selected, client, started, handle, problems, receipt_clock,
                    )
            else:
                written, progress = await _collect_history_rows(
                    job, selected, client, started, handle, problems, receipt_clock,
                )
            if not handle.owns():
                _add_problem(problems, "history-run-lock-token-lost")
    except textlog.LockHeld as held:
        _add_problem(problems, held.reason)
        for problem in held.problems:
            _add_problem(problems, problem)
    except (OSError, securefs.PathIntegrityError):
        _add_problem(problems, "history-run-lock-failed")
    finally:
        if handle is not None:
            for problem in handle.problems:
                _add_problem(problems, problem)
    code = EXIT_OK if not problems else EXIT_FLAGGED if written else EXIT_NOTHING
    if problems and written:
        code = EXIT_FLAGGED
    guard = textlog.guard_path(_history_data_path())
    securefs.ensure_path(guard, perp_root())
    if guard.exists():
        _add_problem(problems, PROBLEM_GUARD_LEFT)
        code = EXIT_FLAGGED if written else EXIT_NOTHING
    finished = _utc(now) if now is not None else dt.datetime.now(_UTC)
    payload = {
        "job": job, "started_utc": _stamp(started), "finished_utc": _stamp(finished),
        "exit_code": code, "written": written, "problems": _safe_problem_codes(problems),
        "progress": progress,
        "lock_guard": {"history": {"guard": guard.exists(), "lock": history_target().exists()}},
    }
    try:
        securefs.ensure_path(history_target(), perp_root())
        path = _sidecar_path(job)
        securefs.mkdirs(path.parent, root=perp_root())
        securefs.ensure_path(path, perp_root())
        securefs.atomic_write_bytes(
            path, (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8"),
            root=perp_root(),
        )
    except (OSError, securefs.PathIntegrityError):
        print("sidecar could not be written", file=sys.stderr)
        code = max(code, EXIT_FLAGGED)
    return code


def _dry_run_history(job: str, only: str | None, now: dt.datetime | None) -> int:
    selected = _HISTORY_SERIES if only is None else (tuple(only.split(":", 1)),)
    print(json.dumps({
        "job": job, "status": "dry-run",
        "series": [f"{venue}:{series_id}" for venue, series_id in selected],
    }, indent=2, sort_keys=True))
    return EXIT_OK

def _collect(
    job: str, client: httpx.AsyncClient | None, now: dt.datetime | None, only: str | None = None,
    snapshot_client: httpx.AsyncClient | None = None,
    snapshot_transport: httpx.AsyncBaseTransport | None = None,
    receipt_clock: transport.ReceiptClock | None = None,
) -> int:
    if job in ("daily", "backfill"):
        return _collect_history(job, client, now, only, receipt_clock)
    started = _utc(now)
    run_problems: list[str] = []
    code, problems = EXIT_NOTHING, []
    response_month = None
    try:
        securefs.mkdirs(_run_data_path().parent, root=perp_root())
        with textlog.locked(_run_data_path(), wait_seconds=0.0, takeover=True,
                            stale_seconds=RUN_LOCK_STALE_SECONDS, safe_root=perp_root()) as handle:
            run_problems = handle.problems
            code, problems, _, response_month = _fetch_and_write(
                snapshot_client, snapshot_transport, now, handle,
            )
    except textlog.LockHeld as held:
        code, problems = EXIT_NOTHING, [held.reason, *held.problems]
    except (OSError, securefs.PathIntegrityError):
        code, problems = EXIT_NOTHING, ["run-lock-failed"]
    problems.extend(run_problems)
    run_guard = textlog.guard_path(_run_data_path())
    securefs.ensure_path(run_guard, perp_root())
    if PROBLEM_GUARD_LEFT not in problems and run_guard.exists():
        problems.append(PROBLEM_GUARD_LEFT)
    if code == EXIT_OK and problems:
        code = EXIT_FLAGGED
    finished = _utc(now) if now is not None else dt.datetime.now(_UTC)
    month = response_month or _stamp(started)[:7]
    securefs.ensure_path(run_target(), perp_root())
    lock_guard = {coin: _guard_state(coin, month) for coin in hs.COINS}
    lock_guard["run-lock"] = {"guard": run_guard.exists(), "lock": run_target().exists()}
    payload = {"job": job, "started_utc": _stamp(started), "finished_utc": _stamp(finished),
               "exit_code": code, "problems": _safe_problem_codes(problems), "lock_guard": lock_guard}
    try:
        path = _sidecar_path(job)
        securefs.mkdirs(path.parent, root=perp_root())
        securefs.ensure_path(path, perp_root())
        securefs.atomic_write_bytes(
            path, (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8"),
            root=perp_root(),
        )
    except (OSError, securefs.PathIntegrityError):
        print("sidecar could not be written", file=sys.stderr)
        code = max(code, EXIT_FLAGGED)
    return code


def _dry_run(
    snapshot_client: httpx.AsyncClient | None, snapshot_transport: httpx.AsyncBaseTransport | None,
    now: dt.datetime | None,
) -> int:
    result = hs.fetch_snapshot(client=snapshot_client, now=now, transport=snapshot_transport)
    print(json.dumps({
        "status": result.status,
        "coins": {coin: int(coin in result.coins) for coin in hs.COINS},
        "problems": _safe_problem_codes(result.problems),
    }, sort_keys=True, separators=(",", ":")))
    return EXIT_OK if result.status == "ok" else EXIT_NOTHING


def run(
    argv: list[str], client: httpx.AsyncClient | None = None, now: dt.datetime | None = None,
    snapshot_client: httpx.AsyncClient | None = None,
    snapshot_transport: httpx.AsyncBaseTransport | None = None,
    receipt_clock: transport.ReceiptClock | None = None,
) -> int:
    args = _parse(argv)
    if args.coverage:
        return history_coverage_report(args.days, now) if args.all else coverage_report(args.days, now)
    if args.job not in ("daily", "backfill") and client is not None:
        raise TypeError("snapshot jobs accept snapshot_client or snapshot_transport, not a history client")
    if args.dry_run:
        if args.job in ("daily", "backfill"):
            return _dry_run_history(args.job, args.only, now)
        return _dry_run(snapshot_client, snapshot_transport, now)
    return _collect(
        args.job, client, now, args.only,
        snapshot_client=snapshot_client, snapshot_transport=snapshot_transport,
        receipt_clock=receipt_clock,
    )


def main(argv: list[str] | None = None) -> int:
    logging_config.configure_service_logging("perp-collector")
    return run(sys.argv[1:] if argv is None else argv)


if __name__ == "__main__":
    sys.exit(main())
