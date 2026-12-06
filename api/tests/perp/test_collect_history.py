"""Offline tests for RFC-002 daily/backfill collection and run semantics."""
from __future__ import annotations

import asyncio
import datetime as dt
import io
import json
import zipfile

import httpx
import pytest

from api.data.perp import daily_store, textlog
from api.data.perp.paths import perp_root
from api.data.perp.sources import transport
from api.scripts import collect_perp

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 1, 10, 13, tzinfo=UTC)


def _history_lock():
    return perp_root() / "_locks" / "history"


def _sidecar(job="daily"):
    return json.loads((perp_root() / f"_last_run_{job}.json").read_text(encoding="utf-8"))


async def _return(value):
    return value


def test_daily_catches_up_five_days_and_idempotent_rerun_is_clean(isolated_cache, monkeypatch):
    calls = []
    last = dt.datetime(2026, 1, 4, 16, tzinfo=UTC)
    for symbol in ("BTC", "ETH"):
        daily_store.append_events("Binance", symbol, [(last, "0.001")], NOW)

    receipt_1 = NOW + dt.timedelta(hours=1)
    receipt_2 = NOW + dt.timedelta(hours=2)
    receipt_3 = NOW + dt.timedelta(hours=3)  # final successful page is empty

    async def fetch(symbol, start, end, *, client, sleep=None, on_page=None, utc_clock=None):
        calls.append((symbol, start, end))
        rows = []
        for offset in range(1, 6):
            stamp = dt.datetime(2026, 1, 4 + offset, 8, tzinfo=UTC)
            rows.append((stamp, "0.002", None))
        return transport.SourceResult(
            "ok", rows, [], 3, [receipt_1, receipt_2, receipt_3],
            [receipt_1, receipt_1, receipt_2, receipt_2, receipt_2],
        )

    monkeypatch.setattr(collect_perp.binance_funding, "fetch_funding", fetch)
    code = collect_perp.run(["--job", "daily", "--only", "Binance:funding"], client=object(), now=NOW)
    assert code == 0
    assert {symbol for symbol, _, _ in calls} == {"BTC", "ETH"}
    assert all(start > last for _, start, _ in calls)
    assert all(end == NOW for _, _, end in calls)
    for symbol in ("BTC", "ETH"):
        read = daily_store.read_events("Binance", symbol)
        assert len(read.events) == 6
        receipt_by_day = {
            event.time.date(): event.collected_at for event in read.events if event.rate == "0.002"
        }
        assert receipt_by_day == {
            dt.date(2026, 1, 5): receipt_1,
            dt.date(2026, 1, 6): receipt_1,
            dt.date(2026, 1, 7): receipt_2,
            dt.date(2026, 1, 8): receipt_2,
            dt.date(2026, 1, 9): receipt_2,
        }
    assert _sidecar()["exit_code"] == 0

    calls.clear()
    assert collect_perp.run(["--job", "daily", "--only", "Binance:funding"], client=object(), now=NOW) == 0
    assert _sidecar()["exit_code"] == 0
    assert _sidecar()["written"] == 0


def test_history_lease_survives_full_request_deadline_without_committing_rows(
    isolated_cache, monkeypatch,
):
    class FakeClock:
        def __init__(self):
            self.elapsed = 0.0
            self.epoch = dt.datetime.now(UTC).timestamp()

        def monotonic(self):
            return self.elapsed

        def time(self):
            return self.epoch + self.elapsed

        def sleep(self, seconds):
            self.elapsed += seconds

    clock = FakeClock()
    monkeypatch.setattr(textlog, "time", clock)
    monkeypatch.setattr(transport, "time", clock)
    takeover = []
    attempt_timeouts = []
    touches = []
    real_touch = textlog.Handle.touch

    def record_touch(handle):
        touches.append(clock.elapsed)
        return real_touch(handle)

    monkeypatch.setattr(textlog.Handle, "touch", record_touch)

    class DeadlineStream(httpx.AsyncByteStream):
        def __init__(self, seconds):
            self.seconds = seconds

        async def __aiter__(self):
            clock.elapsed += self.seconds
            if clock.elapsed >= transport.REQUEST_DEADLINE_SECONDS and not takeover:
                try:
                    with textlog.locked(
                        _history_lock(), wait_seconds=0.0, takeover=True,
                        stale_seconds=collect_perp.HISTORY_LOCK_STALE_SECONDS,
                        safe_root=perp_root(),
                    ):
                        takeover.append("acquired")
                except textlog.LockHeld:
                    takeover.append("refused")
            yield b"[]"

        async def aclose(self):
            pass

    def handler(request):
        if request.url.params["symbol"] == "BTCUSDT":
            seconds = request.extensions["timeout"]["read"]
            attempt_timeouts.append(seconds)
            return httpx.Response(200, stream=DeadlineStream(seconds))
        return httpx.Response(200, json=[])

    monkeypatch.setattr(transport, "_default_sleep", clock.sleep)
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    code = collect_perp.run(
        ["--job", "daily", "--only", "Binance:funding"], client=client, now=NOW,
    )
    asyncio.run(client.aclose())
    assert code == collect_perp.EXIT_NOTHING
    assert attempt_timeouts == [15.0, 15.0, 15.0, 8.0]
    assert clock.elapsed == transport.REQUEST_DEADLINE_SECONDS
    assert takeover == ["refused"]
    assert touches and touches[-1] == transport.REQUEST_DEADLINE_SECONDS
    assert daily_store.read_events("Binance", "BTC").events == []
    sidecar = _sidecar()
    assert sidecar["written"] == 0
    assert "request-deadline-exceeded" in sidecar["problems"]


def test_backfill_uses_registered_series_start(isolated_cache, monkeypatch):
    starts = []

    async def fetch(symbol, start, end, *, client, sleep=None, on_page=None, utc_clock=None):
        starts.append(start)
        return transport.SourceResult("ok", [], [], 1)

    monkeypatch.setattr(collect_perp.binance_funding, "fetch_funding", fetch)
    assert collect_perp.run(["--job", "backfill", "--only", "Binance:funding"], client=object(), now=NOW) == 0
    assert starts == [dt.datetime(2020, 1, 1, tzinfo=UTC)] * 2
    assert _sidecar("backfill")["job"] == "backfill"


def test_source_failure_without_writes_exits_one_and_is_in_sidecar(isolated_cache, monkeypatch):
    async def failed(*args, **kwargs):
        return transport.SourceResult("unavailable", [], ["http-429"], 4)

    monkeypatch.setattr(collect_perp.binance_funding, "fetch_funding", failed)
    assert collect_perp.run(["--job", "daily", "--only", "Binance:funding"], client=object(), now=NOW) == 1
    sidecar = _sidecar()
    assert sidecar["exit_code"] == 1 and "http-429" in sidecar["problems"]
    assert sidecar["written"] == 0


def test_successful_source_is_kept_when_another_source_fails_and_exit_is_two(isolated_cache, monkeypatch):
    stamp = dt.datetime(2026, 1, 9, 8, tzinfo=UTC)
    receipt = NOW + dt.timedelta(hours=1)

    async def funding(symbol, start, end, **kwargs):
        rows = [(stamp, "0.001", None)] if symbol == "BTC" else []
        row_receipts = [receipt] if rows else []
        return transport.SourceResult("ok", rows, [], 1, [receipt], row_receipts)

    async def ok(*args, **kwargs):
        return transport.SourceResult("ok", [], [], 1)

    async def failed(*args, **kwargs):
        return transport.SourceResult("unavailable", [], ["bulk-unavailable"], 1)

    monkeypatch.setattr(collect_perp.binance_funding, "fetch_funding", funding)
    monkeypatch.setattr(collect_perp.bybit, "fetch_funding", ok)
    monkeypatch.setattr(collect_perp.bybit, "fetch_open_interest", ok)
    monkeypatch.setattr(collect_perp.hyperliquid_funding, "fetch_funding", ok)
    monkeypatch.setattr(collect_perp.binance_bulk, "fetch_premium", failed)
    monkeypatch.setattr(collect_perp.binance_bulk, "fetch_metrics", ok)
    assert collect_perp.run(["--job", "daily"], client=object(), now=NOW) == 2
    assert len(daily_store.read_events("Binance", "BTC").events) == 1
    sidecar = _sidecar()
    assert sidecar["exit_code"] == 2 and sidecar["written"] == 1
    assert "source-problem" in sidecar["problems"]


def test_bulk_daily_uses_final_receipt_even_when_last_page_is_empty(
    isolated_cache, monkeypatch,
):
    day = dt.date(2026, 1, 9)
    receipt_1 = NOW + dt.timedelta(hours=1)
    final_receipt = NOW + dt.timedelta(hours=2)
    close_time = dt.datetime.combine(day, dt.time(23, 59, 59, 999000), tzinfo=UTC)
    record = collect_perp.binance_bulk.PremiumRecord(
        dt.datetime.combine(day, dt.time(0), tzinfo=UTC), "1.2345", close_time,
    )
    result = transport.SourceResult(
        "ok", [record], [], 2, [receipt_1, final_receipt],
    )
    monkeypatch.setattr(
        collect_perp.binance_bulk, "fetch_premium",
        lambda *args, **kwargs: _return(result),
    )
    real_append = daily_store.append_daily
    append_calls = []

    def capture_append(venue, symbol, series_id, rows, collected_at, guard=None):
        rows = list(rows)
        append_calls.append((venue, symbol, series_id, rows, collected_at))
        return real_append(venue, symbol, series_id, rows, collected_at, guard=guard)

    monkeypatch.setattr(daily_store, "append_daily", capture_append)
    assert collect_perp.run(
        ["--job", "daily", "--only", "Binance:premium"], client=object(), now=NOW,
    ) == 0
    assert len(append_calls) == 2
    for venue, symbol, series_id, rows, collected_at in append_calls:
        assert (venue, series_id) == ("Binance", "premium")
        assert collected_at == final_receipt
        assert rows == [(day, "1.2345", close_time, 1)]
        stored = daily_store.read_daily(venue, symbol, series_id, NOW).rows[day]
        assert stored.as_of == close_time


def test_binance_metrics_daily_keeps_selected_source_time_and_one_observation(
    isolated_cache, monkeypatch,
):
    day = dt.date(2026, 1, 9)
    source_time = dt.datetime(2026, 1, 9, 23, 59, 30, tzinfo=UTC)
    receipt_1 = NOW + dt.timedelta(hours=1)
    final_receipt = NOW + dt.timedelta(hours=2)
    record = collect_perp.binance_bulk.MetricRecord(
        source_time, "123.4500", "1.2345", ("",) * 8,
    )
    result = transport.SourceResult(
        "ok", [record], [], 2, [receipt_1, final_receipt],
    )
    monkeypatch.setattr(
        collect_perp.binance_bulk, "fetch_metrics",
        lambda *args, **kwargs: _return(result),
    )
    assert collect_perp.run(
        ["--job", "daily", "--only", "Binance:open_interest"],
        client=object(), now=NOW,
    ) == 0
    for symbol in ("BTC", "ETH"):
        stored = daily_store.read_daily(
            "Binance", symbol, "open_interest", NOW,
        ).rows[day]
        assert stored.as_of == source_time
        assert stored.n_obs == 1
        assert stored.value == "123.4500"


def test_binance_metrics_collection_includes_exact_midnight_and_excludes_future_days(
    isolated_cache, monkeypatch,
):
    day = dt.date(2026, 1, 9)
    next_day = day + dt.timedelta(days=1)
    records = [
        collect_perp.binance_bulk.MetricRecord(
            dt.datetime(2026, 1, 10, 0, 5, tzinfo=UTC), "103", "1", ("",) * 8,
        ),
        collect_perp.binance_bulk.MetricRecord(
            dt.datetime(2026, 1, 9, 23, 55, tzinfo=UTC), "101", "1", ("",) * 8,
        ),
        collect_perp.binance_bulk.MetricRecord(
            dt.datetime(2026, 1, 9, 23, 50, tzinfo=UTC), "100", "1", ("",) * 8,
        ),
        collect_perp.binance_bulk.MetricRecord(
            dt.datetime(2026, 1, 10, 0, 0, tzinfo=UTC), "102", "1", ("",) * 8,
        ),
        collect_perp.binance_bulk.MetricRecord(
            dt.datetime(2026, 1, 9, 23, 55, tzinfo=UTC), "101", "1", ("",) * 8,
        ),
    ]
    result = transport.SourceResult(
        "ok", records, [], 1, [NOW + dt.timedelta(hours=1)],
    )
    calls = []
    append_calls = []
    real_append = daily_store.append_daily

    def capture_append(venue, symbol, series_id, rows, collected_at, guard=None):
        rows = list(rows)
        append_calls.append((symbol, series_id, rows))
        return real_append(venue, symbol, series_id, rows, collected_at, guard=guard)

    monkeypatch.setattr(daily_store, "append_daily", capture_append)

    async def fetch_metrics(symbol, start, end, **_kwargs):
        calls.append((symbol, start, end))
        return result

    monkeypatch.setattr(collect_perp.binance_bulk, "fetch_metrics", fetch_metrics)

    assert collect_perp.run(
        ["--job", "daily", "--only", "Binance:open_interest"],
        client=object(), now=NOW,
    ) == 0
    assert {symbol for symbol, _, _ in calls} == {"BTC", "ETH"}
    assert all(end == next_day for _, _, end in calls)
    assert len(append_calls) == 2
    assert all(
        rows and all(row[0] == day for row in rows)
        for _, _, rows in append_calls
    )
    for symbol in ("BTC", "ETH"):
        stored = daily_store.read_daily(
            "Binance", symbol, "open_interest", NOW,
        ).rows
        assert set(stored) == {day}
        assert stored[day].value == "102"
        assert stored[day].as_of == dt.datetime(2026, 1, 10, 0, 0, tzinfo=UTC)


def test_binance_blank_long_short_does_not_suppress_open_interest_or_create_value(
    isolated_cache, monkeypatch,
):
    day = dt.date(2026, 1, 9)
    source_time = dt.datetime(2026, 1, 9, 23, 59, 30, tzinfo=UTC)
    record = collect_perp.binance_bulk.MetricRecord(
        source_time, "123.4500", None, ("",) * 8,
    )
    result = transport.SourceResult("ok", [record], [], 1, [NOW + dt.timedelta(hours=1)])
    monkeypatch.setattr(
        collect_perp.binance_bulk, "fetch_metrics",
        lambda *args, **kwargs: _return(result),
    )

    assert collect_perp.run(
        ["--job", "daily", "--only", "Binance:open_interest"],
        client=object(), now=NOW,
    ) == 0
    assert collect_perp.run(
        ["--job", "daily", "--only", "Binance:long_short_accounts"],
        client=object(), now=NOW,
    ) == 0

    for symbol in ("BTC", "ETH"):
        open_interest = daily_store.read_daily(
            "Binance", symbol, "open_interest", NOW,
        ).rows
        long_short = daily_store.read_daily(
            "Binance", symbol, "long_short_accounts", NOW,
        ).rows
        assert open_interest[day].value == "123.4500"
        assert long_short == {}


def test_metrics_daily_rows_keep_mixed_blank_duplicate_conflicts():
    day = dt.date(2026, 1, 9)
    source_time = dt.datetime(2026, 1, 9, 23, 59, 30, tzinfo=UTC)
    records = [
        collect_perp.binance_bulk.MetricRecord(
            source_time, "123.4500", "1.2345", ("",) * 8,
        ),
        collect_perp.binance_bulk.MetricRecord(
            source_time, "123.4500", None, ("",) * 8,
        ),
    ]

    long_short_rows, long_short_conflicts = collect_perp._metrics_daily_rows(
        records, "long_short_accounts", day, day,
    )
    open_interest_rows, open_interest_conflicts = collect_perp._metrics_daily_rows(
        records, "open_interest", day, day,
    )

    assert long_short_rows == [] and long_short_conflicts == 1
    assert open_interest_rows == [(day, "123.4500", source_time, 1)]
    assert open_interest_conflicts == 0


def test_daily_and_backfill_share_history_lock_and_refuse_before_fetch(isolated_cache, monkeypatch):
    class PinnedClock:
        time = staticmethod(lambda: NOW.timestamp())
        monotonic = staticmethod(lambda: 0.0)
        sleep = staticmethod(lambda _seconds: None)

    monkeypatch.setattr(textlog, "time", PinnedClock)
    lock = textlog.lock_path(_history_lock())
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(json.dumps({"pid": 1, "started_utc": NOW.isoformat(), "token": "held"}), encoding="utf-8")
    calls = []
    async def fetch(*args, **kwargs):
        calls.append(1)
    monkeypatch.setattr(collect_perp.binance_funding, "fetch_funding", fetch)
    assert collect_perp.run(["--job", "daily", "--only", "Binance:funding"], client=object(), now=NOW) == 1
    assert calls == []
    assert _sidecar()["exit_code"] == 1


def test_history_lock_uses_planned_stale_interval(isolated_cache, monkeypatch):
    stale_intervals = []
    real_locked = textlog.locked

    def capture_stale_interval(*args, **kwargs):
        stale_intervals.append(kwargs["stale_seconds"])
        return real_locked(*args, **kwargs)

    monkeypatch.setattr(textlog, "locked", capture_stale_interval)
    monkeypatch.setattr(
        collect_perp.binance_funding,
        "fetch_funding",
        lambda *args, **kwargs: _return(transport.SourceResult("ok", [], [], 1)),
    )

    assert collect_perp.run(
        ["--job", "daily", "--only", "Binance:funding"], client=object(), now=NOW
    ) == 0
    assert stale_intervals == [1800]


def test_history_lock_release_problem_is_in_sidecar_and_exit(isolated_cache, monkeypatch):
    real_unlink = textlog._unlink
    history_lock = textlog.lock_path(_history_lock())

    def deny_history_lock_release(path):
        if path == history_lock:
            raise PermissionError("history lock delete denied")
        real_unlink(path)

    monkeypatch.setattr(textlog, "_unlink", deny_history_lock_release)
    monkeypatch.setattr(
        collect_perp.binance_funding,
        "fetch_funding",
        lambda *args, **kwargs: _return(transport.SourceResult("ok", [], [], 1)),
    )

    code = collect_perp.run(
        ["--job", "daily", "--only", "Binance:funding"], client=object(), now=NOW
    )
    sidecar = _sidecar()
    assert code == sidecar["exit_code"] == 1
    assert "lock-release-denied" in sidecar["problems"]
    assert sidecar["lock_guard"] == {"history": {"guard": False, "lock": True}}
    assert str(perp_root()) not in json.dumps(sidecar)

def test_later_page_source_failure_does_not_commit_earlier_page_rows(isolated_cache, monkeypatch):
    for symbol in ("BTC", "ETH"):
        daily_store.append_daily(
            "Binance", symbol, "premium",
            [(dt.date(2026, 1, 7), "0.000", 1)], NOW,
        )

    requests = []

    def archive_response(request):
        path = request.url.path
        requests.append(path)
        if "/monthly/" in path:
            return httpx.Response(404)
        if path.endswith("2026-01-08.zip"):
            filename = path.rsplit("/", 1)[-1][:-4] + ".csv"
            body = (
                "2026-01-08T00:00:00Z,1,1,1,0.001,1,"
                "2026-01-08T23:59:59Z,1,1,1,1,0\n"
            )
            payload = io.BytesIO()
            with zipfile.ZipFile(payload, "w") as archive:
                archive.writestr(filename, body)
            return httpx.Response(200, content=payload.getvalue())
        if path.endswith("2026-01-09.zip"):
            return httpx.Response(429)
        raise AssertionError(f"unexpected archive request: {path}")

    monkeypatch.setattr(transport, "_default_sleep", lambda _seconds: None)
    client = httpx.AsyncClient(transport=httpx.MockTransport(archive_response))
    code = collect_perp.run(
        ["--job", "daily", "--only", "Binance:premium"], client=client, now=NOW
    )
    asyncio.run(client.aclose())
    sidecar = _sidecar()
    assert code == sidecar["exit_code"] == 1
    assert sidecar["written"] == 0
    assert "http-429" in sidecar["problems"]
    assert any(path.endswith("2026-01-08.zip") for path in requests)
    assert any(path.endswith("2026-01-09.zip") for path in requests)
    for symbol in ("BTC", "ETH"):
        rows = daily_store.read_daily("Binance", symbol, "premium", NOW).rows
        assert set(rows) == {dt.date(2026, 1, 7)}
    progress = sidecar["progress"]["Binance:premium:BTC"]
    assert progress["status"] == "unavailable"
    assert progress["pages"] == 3
    assert progress["received"] == 0


def test_coverage_all_reports_full_closed_date_span_and_ignored_duplicates(
    isolated_cache, capsys
):
    daily_store.append_events(
        "Binance",
        "BTC",
        [
            (dt.datetime(2026, 1, 1, 8, tzinfo=UTC), "0.001"),
            (dt.datetime(2026, 1, 2, 8, tzinfo=UTC), "0.002"),
            (dt.datetime(2026, 1, 2, 8, tzinfo=UTC), "0.002"),
            (dt.datetime(2026, 1, 2, 16, tzinfo=UTC), "0.002"),
            (dt.datetime(2026, 1, 2, 20, tzinfo=UTC), "0.002"),
            (dt.datetime(2026, 1, 3, 8, tzinfo=UTC), "0.003"),
            (dt.datetime(2026, 1, 3, 16, tzinfo=UTC), "0.003"),
            (dt.datetime(2026, 1, 3, 20, tzinfo=UTC), "0.003"),
            (dt.datetime(2026, 1, 4, 8, tzinfo=UTC), "0.004"),
            (dt.datetime(2026, 1, 4, 8, tzinfo=UTC), "0.005"),
            (dt.datetime(2026, 1, 10, 8, tzinfo=UTC), "0.006"),
        ],
        NOW,
    )
    daily_store.append_daily(
        "Bybit", "BTC", "open_interest",
        [(dt.date(2026, 1, 5), "123.456", 1)],
        NOW,
    )

    assert collect_perp.run(["--coverage", "--all"], now=NOW) == 0
    report = capsys.readouterr().out
    funding_btc = next(line for line in report.splitlines() if line.startswith("Binance:funding BTC "))
    assert "raw_first=2026-01-01" in funding_btc
    assert "raw_last=2026-01-10" in funding_btc
    assert "first=2026-01-01" in funding_btc
    assert "last=2026-01-04" in funding_btc
    assert "rows=10" in funding_btc
    assert "gaps=2" in funding_btc
    assert f"ignored_duplicates={daily_store.read_events('Binance', 'BTC').duplicates}" in funding_btc
    assert "differing_repeats=1" in funding_btc and "conflicting_timestamps=1" in funding_btc
    oi_btc = next(line for line in report.splitlines() if line.startswith("Bybit:open_interest BTC "))
    assert "raw_first=2026-01-05" in oi_btc
    assert "raw_as_of_first=2026-01-06" in oi_btc
    assert "rows=1" in oi_btc
    assert "2026-01-06T" not in oi_btc



def test_coverage_all_rejects_days_override():
    with pytest.raises(SystemExit) as exc:
        collect_perp.run(["--coverage", "--all", "--days=7"], now=NOW)
    assert exc.value.code == 2
def test_history_dry_run_has_no_run_clock_timestamp(capsys):
    assert collect_perp._dry_run_history("daily", None, None) == 0
    payload = json.loads(capsys.readouterr().out)
    assert "as_of_utc" not in payload and "started_utc" not in payload
    assert payload["job"] == "daily" and payload["status"] == "dry-run"


def test_coverage_all_redacts_root_values_and_operational_timestamps(tmp_path, monkeypatch, capsys):
    root = tmp_path / "PATH_SENTINEL" / "perp"
    root.mkdir(parents=True)
    monkeypatch.setenv("SCREENER_PERP_ROOT", str(root))
    daily_store.append_events(
        "Binance", "BTC", [(dt.datetime(2026, 1, 2, 8, tzinfo=UTC), "0.987654321")], NOW,
    )

    assert collect_perp.run(["--coverage", "--all"], now=NOW) == 0
    output = capsys.readouterr().out
    assert str(root) not in output and "PATH_SENTINEL" not in output
    assert "0.987654321" not in output
    assert "2026-01-02T" not in output
    assert "guard-path" not in output
    assert "started_utc" not in output and "finished_utc" not in output
    sidecars = next(line for line in output.splitlines() if line.startswith("sidecars "))
    assert "hl-snapshot=absent" in sidecars
    assert "daily=absent" in sidecars and "backfill=absent" in sidecars
