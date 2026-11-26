"""Stage 3: collector program. Network is replaced by injected async transports; the clock is pinned.

Paths are resolved inside each helper, never at import time: the autouse isolation
fixture in conftest.py sets the cache roots per test. Lock and retry waits run on a
fake clock so no test sleeps for real.
"""
from __future__ import annotations

import datetime as dt
import asyncio
import gzip
import json
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

from api.data.perp import daily_store
from api.data.perp import hl_snapshot as hs
from api.data.perp import textlog
from api.data.perp.paths import hl_snapshot_path, perp_root
from api.data.perp.sources import transport
from api.scripts import collect_perp

FIXTURE = Path(__file__).parent / "fixtures" / "hl_snapshot.json"
NOW = dt.datetime(2026, 11, 14, 23, 30, 0, tzinfo=dt.timezone.utc)
MONTH = "2026-11"


class FakeClock:
    """Stands in for the `time` module: monotonic and sleep advance together."""

    def __init__(self) -> None:
        self.now = 0.0
        self.wall = time.time()

    def monotonic(self) -> float:
        return self.now

    def time(self) -> float:
        return self.wall + self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


def _month_file(coin: str) -> Path:
    return hl_snapshot_path(coin, MONTH)


def _sidecar_file() -> Path:
    return perp_root() / "_last_run_hl-snapshot.json"


def _body(name: str = "response") -> list:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))[name]


def _async_transport(handler) -> httpx.AsyncBaseTransport:
    class Transport(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            return handler(request)

        async def aclose(self) -> None:
            pass

    return Transport()


def _snapshot_transport(body=None, status=200, fail: bool = False) -> httpx.AsyncBaseTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        if fail:
            raise httpx.ConnectError("network off")
        return httpx.Response(status, json=body)

    return _async_transport(handler)


def _wire_transport(body: bytes, *, compressed: bool) -> tuple[httpx.AsyncBaseTransport, list[httpx.Response]]:
    wire = gzip.compress(body) if compressed else body
    headers = {"Content-Length": "1"}
    if compressed:
        headers["Content-Encoding"] = "gzip"
    responses: list[httpx.Response] = []

    def handler(request: httpx.Request) -> httpx.Response:
        response = httpx.Response(200, content=wire, headers=headers)
        responses.append(response)
        return response

    return _async_transport(handler), responses


def _counting_transport(body) -> tuple[httpx.AsyncBaseTransport, list[int]]:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(200, json=body)

    return _async_transport(handler), calls


def _sequence_transport(responses: list[tuple[int, object]]) -> httpx.AsyncBaseTransport:
    seq = list(responses)

    def handler(request: httpx.Request) -> httpx.Response:
        status, body = seq.pop(0)
        return httpx.Response(status, json=body)

    return _async_transport(handler)


def _run(args: list[str], snapshot_transport: httpx.AsyncBaseTransport | None = None) -> int:
    return collect_perp.run(args, snapshot_transport=snapshot_transport, now=NOW)


def _sidecar() -> dict:
    return json.loads(_sidecar_file().read_text(encoding="utf-8"))


def _run_lock_path() -> Path:
    return perp_root() / "_locks" / "hl-snapshot.lock"


def _run_guard_path() -> Path:
    return _run_lock_path().with_name(_run_lock_path().name + ".takeover")


def _plant_fresh_lock(coin: str) -> None:
    path = _month_file(coin)
    path.parent.mkdir(parents=True, exist_ok=True)
    textlog.lock_path(path).write_text(
        json.dumps({"pid": 1, "started_utc": textlog._now_iso(), "token": "other"}),
        encoding="utf-8",
    )


def _plant_stale_lock(coin: str) -> None:
    path = _month_file(coin)
    path.parent.mkdir(parents=True, exist_ok=True)
    old = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=1)).isoformat()
    textlog.lock_path(path).write_text(
        json.dumps({"pid": 1, "started_utc": old, "token": "stale"}), encoding="utf-8")


def _plant_stale_run_lock() -> None:
    lock = _run_lock_path()
    lock.parent.mkdir(parents=True, exist_ok=True)
    old = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=1)).isoformat()
    lock.write_text(json.dumps({"pid": 1, "started_utc": old, "token": "stale-run"}), encoding="utf-8")


# --- program shape ----------------------------------------------------------

def test_collector_help_runs_from_another_cwd(tmp_path):
    """Launcher-style invocation: absolute script path, cwd outside the repo. No network."""
    script = collect_perp._REPO_ROOT / "api" / "scripts" / "collect_perp.py"
    result = subprocess.run([sys.executable, str(script), "--help"], cwd=tmp_path,
                            capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stderr
    assert "--job" in result.stdout


# --- run lock (VA-2, VA-3) ----------------------------------------------------

def test_run_lock_uses_plan_path_and_blocks_second_run_before_fetch(isolated_cache):
    lock = _run_lock_path()
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(json.dumps({"token": "held", "started_utc": textlog._now_iso()}), encoding="utf-8")
    transport, calls = _counting_transport(_body())
    assert _run(["--job", "hl-snapshot"], transport) == 1
    assert calls == []


def test_stale_run_lock_is_taken_over_and_its_guard_removed(isolated_cache):
    _plant_stale_run_lock()
    transport, _ = _counting_transport(_body())
    assert _run(["--job", "hl-snapshot"], transport) == 0
    assert _month_file("BTC").exists() and _month_file("ETH").exists()
    assert not _run_lock_path().exists()
    assert not _run_guard_path().exists()


def test_replaced_run_token_prevents_coin_writes(isolated_cache, monkeypatch):
    transport, _ = _counting_transport(_body())

    def replace_after_create(lock):
        if lock == _run_lock_path():
            lock.write_text(json.dumps({"token": "foreign", "started_utc": textlog._now_iso()}), encoding="utf-8")

    monkeypatch.setattr(textlog, "_after_create_hook", replace_after_create)
    assert _run(["--job", "hl-snapshot"], transport) == 1
    assert not _month_file("BTC").exists() and not _month_file("ETH").exists()


def test_guard_refusal_uses_logical_diagnostics(isolated_cache):
    guard = _run_guard_path()
    guard.parent.mkdir(parents=True, exist_ok=True)
    guard.write_text("", encoding="utf-8")
    transport, calls = _counting_transport(_body())
    assert _run(["--job", "hl-snapshot"], transport) == 1
    side = _sidecar()
    assert calls == []
    assert "guard-present" in side["problems"]
    assert "takeover-guard-left" in side["problems"]
    assert side["lock_guard"]["run-lock"] == {"lock": False, "guard": True}


def test_run_guard_refusal_exit_and_coverage_use_logical_ids(isolated_cache, capsys):
    guard = _run_guard_path()
    guard.parent.mkdir(parents=True, exist_ok=True)
    guard.write_text("", encoding="utf-8")
    transport, calls = _counting_transport(_body())
    assert _run(["--job", "hl-snapshot"], transport) == 1
    assert calls == []  # no request was made
    assert not _month_file("BTC").exists() and not _month_file("ETH").exists()
    assert guard.exists()  # the run never removes a guard it did not create
    side = _sidecar()
    assert "guard-present" in side["problems"]
    assert "takeover-guard-left" in side["problems"]
    assert side["lock_guard"]["run-lock"] == {"lock": False, "guard": True}
    collect_perp.coverage_report(1, NOW)
    out = capsys.readouterr().out
    assert "run-lock lock=absent guard=present" in out
    assert str(guard) not in out


def test_lock_create_denied_retries_then_refuses(isolated_cache, monkeypatch):
    clock = FakeClock()
    monkeypatch.setattr(textlog, "time", clock)
    attempts: list[int] = []

    def deny(p, data):
        attempts.append(1)
        raise PermissionError("denied")

    monkeypatch.setattr(textlog, "_create_excl", deny)
    assert _run(["--job", "hl-snapshot"], _snapshot_transport(_body())) == 1
    assert "lock-create-denied" in _sidecar()["problems"]
    assert len(attempts) > 1  # the 2-second denial-only retry ran
    assert clock.now >= textlog.ACQUIRE_DENIAL_RETRY_SECONDS


def test_lock_create_denial_that_clears_within_deadline_still_writes(isolated_cache, monkeypatch):
    monkeypatch.setattr(textlog, "time", FakeClock())
    real_create = textlog._create_excl
    denied = {"n": 0}

    def flaky(p, data):
        if denied["n"] < 2:
            denied["n"] += 1
            raise PermissionError("denied")
        real_create(p, data)

    monkeypatch.setattr(textlog, "_create_excl", flaky)
    assert _run(["--job", "hl-snapshot"], _snapshot_transport(_body())) == 0
    assert _month_file("BTC").exists() and _month_file("ETH").exists()


# --- fetch retry, receipt stamp (VA-3) ---------------------------------------

def test_recovered_503_then_200_is_clean_exit_0(isolated_cache, monkeypatch):
    monkeypatch.setattr(hs, "time", FakeClock())
    transport = _sequence_transport([(503, None), (200, _body())])
    assert _run(["--job", "hl-snapshot"], transport) == 0
    assert _sidecar()["problems"] == []


def test_persistent_503_is_exit_1_with_safe_status_code(isolated_cache, monkeypatch):
    monkeypatch.setattr(hs, "time", FakeClock())
    transport = _sequence_transport([(503, None)] * hs.MAX_RETRIES)
    assert _run(["--job", "hl-snapshot"], transport) == 1
    side = _sidecar()
    assert side["problems"] == ["http-503"]
    assert set(side["lock_guard"]) == {"BTC", "ETH", "run-lock"}


def test_slow_stream_hits_deadline_before_parse_or_coin_write(isolated_cache, monkeypatch):
    clock = FakeClock()
    monkeypatch.setattr(hs, "time", clock)
    monkeypatch.setattr(hs, "_parse_body", lambda _: pytest.fail("expired response was parsed"))

    body = json.dumps(_body() + ["x" * 200_000], separators=(",", ":")).encode("utf-8")
    chunks = [body[offset:offset + 8 * 1024] for offset in range(0, len(body), 8 * 1024)]
    assert len(body) < hs.MAX_RESPONSE_BYTES and len(chunks) > 20
    yielded = 0

    class SlowStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            nonlocal yielded
            for chunk in chunks:
                clock.now += 9
                yielded += 1
                yield chunk

        async def aclose(self) -> None:
            pass

    responses: list[httpx.Response] = []

    def handler(request: httpx.Request) -> httpx.Response:
        response = httpx.Response(200, stream=SlowStream(), request=request)
        responses.append(response)
        return response

    transport = _async_transport(handler)
    assert _run(["--job", "hl-snapshot"], transport) == 1
    assert yielded == 20
    assert clock.now == hs.RUN_DEADLINE_SECONDS
    assert not _month_file("BTC").exists() and not _month_file("ETH").exists()
    assert _sidecar()["problems"] == ["run-deadline-exceeded"]
    assert responses and all(response.is_closed for response in responses)


def test_blocked_injected_snapshot_read_is_cancelled_before_cache_write(isolated_cache, monkeypatch):
    deadline = 0.1
    monkeypatch.setattr(hs, "RUN_DEADLINE_SECONDS", deadline)
    monkeypatch.setattr(hs, "_parse_body", lambda _: pytest.fail("expired response was parsed"))

    class BlockingRead(httpx.AsyncByteStream):
        def __init__(self) -> None:
            self.blocked = False
            self.cancelled = False
            self.closed = False

        async def __aiter__(self):
            self.blocked = True
            try:
                await asyncio.sleep(deadline * 4)
            except asyncio.CancelledError:
                self.cancelled = True
                raise
            yield b" "

        async def aclose(self) -> None:
            self.closed = True

    stream = BlockingRead()
    responses: list[httpx.Response] = []

    class Transport(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            response = httpx.Response(200, stream=stream, request=request)
            responses.append(response)
            return response

        async def aclose(self) -> None:
            pass

    client = httpx.AsyncClient(transport=Transport())
    try:
        assert collect_perp.run(
            ["--job", "hl-snapshot"], snapshot_client=client, now=NOW,
        ) == 1
    finally:
        asyncio.run(client.aclose())
    assert stream.blocked and stream.cancelled
    assert stream.closed and responses and all(response.is_closed for response in responses)
    assert not _month_file("BTC").exists() and not _month_file("ETH").exists()
    assert _sidecar()["problems"] == ["run-deadline-exceeded"]

def test_collected_at_is_stamped_at_response_receipt_not_job_start(isolated_cache, monkeypatch):
    # The job starts at T0; the response is received at T1. The row must carry T1.
    # Clock reads happen in order: job start, then response receipt, then sidecar finish.
    stamps = [dt.datetime(2026, 11, 14, 23, 30, 0, tzinfo=dt.timezone.utc),
              dt.datetime(2026, 11, 14, 23, 30, 5, tzinfo=dt.timezone.utc)]
    def fake_now(tz):
        return stamps.pop(0) if len(stamps) > 1 else stamps[0]
    monkeypatch.setattr(collect_perp.dt, "datetime", type("DateTimeProxy", (), {
        "timezone": dt.timezone,
        "datetime": dt.datetime,
        "now": staticmethod(fake_now),
        "strptime": staticmethod(dt.datetime.strptime),
    }))
    assert collect_perp.run(["--job", "hl-snapshot"], snapshot_transport=_snapshot_transport(_body())) == 0
    assert _sidecar()["started_utc"] == "2026-11-14T23:30:00Z"
    row = json.loads(_month_file("BTC").read_text(encoding="utf-8").splitlines()[0])
    assert row["collected_at_utc"] == "2026-11-14T23:30:05.000000Z"


def test_response_month_is_used_for_coin_files_not_diagnostics(isolated_cache, monkeypatch):
    stamps = [dt.datetime(2026, 11, 30, 23, 59, 0, tzinfo=dt.timezone.utc),
              dt.datetime(2026, 12, 1, 0, 0, 5, tzinfo=dt.timezone.utc)]

    def fake_now(tz):
        return stamps.pop(0) if len(stamps) > 1 else stamps[0]

    monkeypatch.setattr(collect_perp.dt, "datetime", type("DateTimeProxy", (), {
        "timezone": dt.timezone,
        "datetime": dt.datetime,
        "now": staticmethod(fake_now),
        "strptime": staticmethod(dt.datetime.strptime),
    }))
    assert collect_perp.run(["--job", "hl-snapshot"], snapshot_transport=_snapshot_transport(_body())) == 0

    side = _sidecar()
    for coin in hs.COINS:
        november = hl_snapshot_path(coin, "2026-11")
        december = hl_snapshot_path(coin, "2026-12")
        assert december.exists() and not november.exists()
        assert side["lock_guard"][coin] == {"lock": False, "guard": False}
    assert set(side["lock_guard"]) == {"BTC", "ETH", "run-lock"}


# --- exit codes ---------------------------------------------------------------

def test_exit_0_when_every_coin_is_written(isolated_cache):
    assert _run(["--job", "hl-snapshot"], _snapshot_transport(_body())) == 0
    assert _month_file("BTC").exists() and _month_file("ETH").exists()
    side = _sidecar()
    assert side["exit_code"] == 0 and side["problems"] == []


def test_exit_1_when_fetch_fails_and_nothing_is_written(isolated_cache):
    assert _run(["--job", "hl-snapshot"], _snapshot_transport(status=500)) == 1
    assert not _month_file("BTC").exists() and not _month_file("ETH").exists()
    assert _sidecar()["exit_code"] == 1


def test_network_off_is_exit_1_with_sidecar_saying_so(isolated_cache, monkeypatch):
    monkeypatch.setattr(hs, "time", FakeClock())
    assert _run(["--job", "hl-snapshot"], _snapshot_transport(fail=True)) == 1
    assert not _month_file("BTC").exists()
    side = _sidecar()
    assert side["exit_code"] == 1
    assert "transport-error" in side["problems"]


def test_exit_2_when_one_coin_is_missing(isolated_cache):
    body = _body()
    body[0]["universe"] = [u for u in body[0]["universe"] if u["name"] != "ETH"]
    body[1] = body[1][:2]
    assert _run(["--job", "hl-snapshot"], _snapshot_transport(body)) == 2
    assert _month_file("BTC").exists() and not _month_file("ETH").exists()
    assert "coin-missing:ETH" in _sidecar()["problems"]


def test_exit_2_when_an_expected_key_is_absent(isolated_cache):
    body = _body()
    del body[1][1]["funding"]  # contexts[1] is BTC (universe index 1)
    assert _run(["--job", "hl-snapshot"], _snapshot_transport(body)) == 2
    assert "key-absent:BTC:funding" in _sidecar()["problems"]


def test_exit_1_when_lock_is_held_and_nothing_is_written(isolated_cache):
    _plant_fresh_lock("BTC")
    _plant_fresh_lock("ETH")
    assert _run(["--job", "hl-snapshot"], _snapshot_transport(_body())) == 1
    assert not _month_file("BTC").exists() and not _month_file("ETH").exists()
    assert _sidecar()["exit_code"] == 1


# --- successful write, but flagged ------------------------------------------

def test_successful_write_then_release_denied_is_exit_2(isolated_cache, monkeypatch):
    real_unlink = textlog._unlink

    def deny_lock_delete(p):
        if p.name.endswith(".jsonl.lock"):
            raise PermissionError("lock delete denied")
        real_unlink(p)

    monkeypatch.setattr(textlog, "_unlink", deny_lock_delete)
    monkeypatch.setattr(textlog, "time", FakeClock())
    assert _run(["--job", "hl-snapshot"], _snapshot_transport(_body())) == 2
    assert _month_file("BTC").exists()  # the line was written before the release failed
    assert "lock-release-denied" in _sidecar()["problems"]


def test_left_behind_takeover_guard_is_flagged(isolated_cache, monkeypatch):
    _plant_stale_lock("BTC")
    real_delete_own = textlog._delete_own

    def keep_guard(path):
        if path.name.endswith(".takeover"):
            return False  # the guard stays on disk; the write itself succeeds
        return real_delete_own(path)

    monkeypatch.setattr(textlog, "_delete_own", keep_guard)
    assert _run(["--job", "hl-snapshot"], _snapshot_transport(_body())) == 2
    assert not _month_file("BTC").exists()  # guard seen at confirm: refused, not written
    assert "takeover-guard-left" in _sidecar()["problems"]
    assert "not-written:BTC" in _sidecar()["problems"]
    assert textlog.guard_path(_month_file("BTC")).exists()


def test_left_behind_guard_blocks_the_next_writer(isolated_cache):
    guard = textlog.guard_path(_month_file("BTC"))
    guard.parent.mkdir(parents=True, exist_ok=True)
    guard.write_text("", encoding="utf-8")
    assert _run(["--job", "hl-snapshot"], _snapshot_transport(_body())) == 2  # ETH written, BTC refused
    assert not _month_file("BTC").exists()
    assert _month_file("ETH").exists()


def test_guards_on_both_coin_files_exit_1_with_no_data_line(isolated_cache):
    for coin in ("BTC", "ETH"):
        guard = textlog.guard_path(_month_file(coin))
        guard.parent.mkdir(parents=True, exist_ok=True)
        guard.write_text("", encoding="utf-8")
    assert _run(["--job", "hl-snapshot"], _snapshot_transport(_body())) == 1
    assert not _month_file("BTC").exists() and not _month_file("ETH").exists()
    assert _sidecar()["exit_code"] == 1


def test_guard_on_one_coin_file_other_coin_still_writes(isolated_cache):
    guard = textlog.guard_path(_month_file("BTC"))
    guard.parent.mkdir(parents=True, exist_ok=True)
    guard.write_text("", encoding="utf-8")
    assert _run(["--job", "hl-snapshot"], _snapshot_transport(_body())) == 2
    assert _month_file("ETH").exists() and not _month_file("BTC").exists()
    side = _sidecar()
    assert "not-written:BTC" in side["problems"]
    assert "guard-present" in side["problems"]
    assert "takeover-guard-left" in side["problems"]


def test_dry_run_writes_nothing(isolated_cache, capsys):
    assert _run(["--job", "hl-snapshot", "--dry-run"], _snapshot_transport(_body())) == 0
    assert not _month_file("BTC").exists() and not _sidecar_file().exists()
    assert "BTC" in capsys.readouterr().out


def test_dry_run_summary_redacts_values_and_bounds_unknown_codes(isolated_cache, capsys):
    body = _body()
    btc_index = next(i for i, item in enumerate(body[0]["universe"]) if item["name"] == "BTC")
    body[1][btc_index]["markPx"] = "RAW_PROVIDER_VALUE_SENTINEL"
    body[1][btc_index].update({f"provider-key-sentinel-{i}": None for i in range(500)})
    assert _run(["--job", "hl-snapshot", "--dry-run"], _snapshot_transport(body)) == 0
    output = capsys.readouterr().out
    summary = json.loads(output)
    assert summary["status"] == "ok"
    assert summary["coins"] == {"BTC": 1, "ETH": 1}
    assert summary["problems"] == ["source-problem"]
    assert "RAW_PROVIDER_VALUE_SENTINEL" not in output
    assert "provider-key-sentinel" not in output
    assert "collected_at_utc" not in output and "2026-11-14" not in output
    assert len(output) < 1024


def test_coverage_summarizes_counts_without_dates_or_paths(isolated_cache, capsys):
    _run(["--job", "hl-snapshot"], _snapshot_transport(_body()))
    capsys.readouterr()
    assert _run(["--coverage", "--days", "2"]) == 0
    output = capsys.readouterr().out
    assert "BTC ok=1 gap=1" in output
    assert "ETH ok=1 gap=1" in output
    assert "BTC lock=absent guard=absent" in output
    assert "ETH lock=absent guard=absent" in output
    assert "run-lock lock=absent guard=absent" in output
    assert "2026-11-14" not in output and "2026-11" not in output
    assert str(perp_root()) not in output


def test_coverage_shows_lock_and_guard_state_without_paths(isolated_cache, capsys):
    _plant_fresh_lock("BTC")
    capsys.readouterr()
    _run(["--coverage", "--days", "1"])
    out = capsys.readouterr().out
    assert "BTC lock=present guard=absent" in out
    assert "ETH lock=absent guard=absent" in out
    assert str(perp_root()) not in out


def test_sidecar_has_pinned_keys_and_logical_lock_ids(isolated_cache):
    _run(["--job", "hl-snapshot"], _snapshot_transport(_body()))
    side = _sidecar()
    assert set(side) == {"job", "started_utc", "finished_utc", "exit_code", "problems", "lock_guard"}
    assert side["job"] == "hl-snapshot"
    assert set(side["lock_guard"]) == {"BTC", "ETH", "run-lock"}

def test_coin_refusal_by_one_writer_is_flagged_not_raised(isolated_cache):
    _plant_fresh_lock("ETH")
    assert _run(["--job", "hl-snapshot"], _snapshot_transport(_body())) == 2
    assert _month_file("BTC").exists()
    assert "lock-present" in _sidecar()["problems"]


def test_mkdir_failure_on_one_coin_keeps_the_other_coin_and_exits_2(isolated_cache):
    # A regular file where ETH's directory must go makes ETH's mkdir raise OSError.
    blocker = perp_root() / "hl_snapshot" / "ETH"
    blocker.parent.mkdir(parents=True, exist_ok=True)
    blocker.write_text("x", encoding="utf-8")
    assert _run(["--job", "hl-snapshot"], _snapshot_transport(_body())) == 2
    assert _month_file("BTC").exists()
    assert "not-written:ETH" in _sidecar()["problems"]


def test_decoding_error_is_exit_1_with_sidecar_not_a_traceback(isolated_cache, monkeypatch):
    monkeypatch.setattr(hs, "time", FakeClock())

    async def no_sleep(seconds: float) -> None:
        pass

    monkeypatch.setattr(hs.asyncio, "sleep", no_sleep)

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.DecodingError("bad content-encoding")

    transport = _async_transport(handler)
    assert _run(["--job", "hl-snapshot"], transport) == 1
    assert _sidecar()["exit_code"] == 1
    assert "http-client-error" in _sidecar()["problems"]


def test_snapshot_append_uses_zero_wait_per_va30(isolated_cache, monkeypatch):
    seen: list[float] = []
    real_append = textlog.append_line

    def spy(path, line, **kwargs):
        seen.append(kwargs.get("wait_seconds"))
        return real_append(path, line, **kwargs)

    monkeypatch.setattr(textlog, "append_line", spy)
    assert _run(["--job", "hl-snapshot"], _snapshot_transport(_body())) == 0
    assert seen == [0.0, 0.0]


@pytest.mark.parametrize("compressed", [False, True])
def test_oversized_decoded_response_writes_nothing(compressed, isolated_cache, monkeypatch):
    limit = 1024 * 1024
    body = json.dumps(_body(), separators=(",", ":")).encode("utf-8")
    body += b" " * (limit + 1 - len(body))
    transport, responses = _wire_transport(body, compressed=compressed)
    monkeypatch.setattr(hs, "time", FakeClock())
    assert _run(["--job", "hl-snapshot"], transport) == 1
    assert not _month_file("BTC").exists() and not _month_file("ETH").exists()
    assert _sidecar()["problems"] == ["body-too-large"]
    assert responses and all(response.is_closed for response in responses)


def test_oversized_row_keeps_other_coin_and_sidecar_code(isolated_cache):
    body = _body()
    btc_index = next(i for i, item in enumerate(body[0]["universe"]) if item["name"] == "BTC")
    body[1][btc_index]["markPx"] = "x" * 131_100
    btc_path = _month_file("BTC")
    btc_path.parent.mkdir(parents=True, exist_ok=True)
    btc_path.write_bytes(b"keep-existing-bytes\n")
    assert _run(["--job", "hl-snapshot"], _snapshot_transport(body)) == 2
    assert btc_path.read_bytes() == b"keep-existing-bytes\n"
    assert _month_file("ETH").exists()
    assert "row-too-large:BTC" in _sidecar()["problems"]


def test_sidecar_diagnostics_redact_untrusted_context_details(isolated_cache, capsys):
    body = _body()
    btc_index = next(i for i, item in enumerate(body[0]["universe"]) if item["name"] == "BTC")
    body[1][btc_index]["markPx"] = "RAW_PROVIDER_VALUE_SENTINEL"
    body[1][btc_index]["provider-key-SENTINEL"] = None
    assert _run(["--job", "hl-snapshot"], _snapshot_transport(body)) == 2
    side = _sidecar()
    serialized = json.dumps(side)
    assert side["problems"] == ["source-problem"]
    assert set(side["lock_guard"]) == {"BTC", "ETH", "run-lock"}
    assert "RAW_PROVIDER_VALUE_SENTINEL" not in serialized
    assert "provider-key-SENTINEL" not in serialized
    assert str(perp_root()) not in serialized
    assert {key for key in side if key.endswith("_utc")} == {"started_utc", "finished_utc"}
    output = capsys.readouterr().out
    assert "2026-11-14T23:30:00Z" not in output
def test_diagnostic_codes_are_bounded_and_redact_path_value_exception_and_timestamp(tmp_path):
    sentinels = [
        str(tmp_path / "PRIVATE_PATH_SENTINEL"),
        "RAW_NUMERIC_SENTINEL",
        "RuntimeError: EXCEPTION_SENTINEL",
        "2026-11-14T10:11:12.123456+05:00",
    ]
    assert collect_perp._safe_problem_codes(sentinels) == ["source-problem"]
    codes = collect_perp._safe_problem_codes(list(collect_perp._SAFE_PROBLEM_CODES) + sentinels)
    assert len(codes) <= collect_perp.MAX_DIAGNOSTIC_PROBLEMS
    serialized = json.dumps(codes)
    assert all(value not in serialized for value in sentinels)


@pytest.mark.parametrize("failure_read", ["resume", "precommit"])
def test_store_integrity_failure_isolated_from_other_sources(
    failure_read, isolated_cache, monkeypatch,
):
    failing_read = 1 if failure_read == "resume" else 2
    observed_reads = 0
    real_read_events = daily_store.read_events

    def read_events(venue, symbol, *args, **kwargs):
        nonlocal observed_reads
        if (venue, symbol) == ("Binance", "BTC"):
            observed_reads += 1
            if observed_reads == failing_read:
                raise daily_store.StoreIntegrityError("private store detail")
        return real_read_events(venue, symbol, *args, **kwargs)

    monkeypatch.setattr(daily_store, "read_events", read_events)
    receipt = NOW + dt.timedelta(minutes=5)
    stamp = dt.datetime(2026, 11, 13, 12, tzinfo=dt.timezone.utc)

    async def fetch_event(venue, symbol, start, end, client, handle, receipt_clock):
        rows = [(stamp, "0.002", None)] if venue == "Bybit" and symbol == "BTC" else []
        row_receipts = [receipt] if rows else []
        return transport.SourceResult("ok", rows, [], 1, [receipt], row_receipts)

    async def empty_source(*args, **kwargs):
        return transport.SourceResult("ok", [], [], 1, [receipt])

    monkeypatch.setattr(collect_perp, "_fetch_event_source", fetch_event)
    monkeypatch.setattr(collect_perp.binance_bulk, "fetch_premium", empty_source)
    monkeypatch.setattr(collect_perp.binance_bulk, "fetch_metrics", empty_source)
    monkeypatch.setattr(collect_perp.bybit, "fetch_open_interest", empty_source)

    code = collect_perp.run(["--job", "daily"], client=object(), now=NOW)
    sidecar = json.loads((perp_root() / "_last_run_daily.json").read_text(encoding="utf-8"))
    assert code == collect_perp.EXIT_FLAGGED
    assert sidecar["exit_code"] == collect_perp.EXIT_FLAGGED
    assert sidecar["written"] == 1
    assert sidecar["problems"] == ["store-integrity-error"]
    assert sidecar["progress"]["Binance:funding:BTC"]["status"] == "failed"
    assert sidecar["progress"]["Bybit:funding:BTC"]["status"] == "ok"
    assert sidecar["progress"]["Bybit:funding:BTC"]["written"] == 1
    assert len(daily_store.read_events("Bybit", "BTC").events) == 1


def test_binance_premium_daily_preserves_candle_close_time(
    isolated_cache, monkeypatch,
):
    day = dt.date(2026, 11, 13)
    source_close = dt.datetime(2026, 11, 13, 23, 59, 59, 999000, tzinfo=dt.timezone.utc)
    receipt = NOW + dt.timedelta(minutes=5)
    record = collect_perp.binance_bulk.PremiumRecord(
        dt.datetime.combine(day, dt.time(0), tzinfo=dt.timezone.utc),
        "1.234500",
        source_close,
    )
    result = transport.SourceResult("ok", [record], [], 1, [receipt])

    async def fetch_premium(*args, **kwargs):
        return result

    monkeypatch.setattr(collect_perp.binance_bulk, "fetch_premium", fetch_premium)
    receipts = []
    real_append = daily_store.append_daily

    def capture_append(venue, symbol, series_id, rows, collected_at, guard=None):
        receipts.append(collected_at)
        return real_append(venue, symbol, series_id, rows, collected_at, guard=guard)

    monkeypatch.setattr(daily_store, "append_daily", capture_append)
    assert collect_perp.run(
        ["--job", "daily", "--only", "Binance:premium"],
        client=object(),
        now=NOW,
    ) == collect_perp.EXIT_OK

    assert receipts == [receipt, receipt]
    assert all(value >= daily_store.day_close(day) for value in receipts)

    for symbol in ("BTC", "ETH"):
        stored = daily_store.read_daily("Binance", symbol, "premium", NOW).rows[day]
        path = daily_store.daily_path("Binance", symbol, "premium")
        raw_as_of = path.read_text(encoding="utf-8").splitlines()[0].split(",")[2]
        assert stored.as_of == source_close
        assert stored.value == "1.234500"
        assert stored.n_obs == 1
        assert raw_as_of == daily_store.format_utc(source_close)
    sidecar = json.loads((perp_root() / "_last_run_daily.json").read_text(encoding="utf-8"))
    assert sidecar["exit_code"] == collect_perp.EXIT_OK
    assert sidecar["written"] == 2
