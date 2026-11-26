"""Stage 2: Hyperliquid snapshot adapter. No network: injected async transports only."""
from __future__ import annotations

import asyncio
import datetime as dt
import gzip
import json
from pathlib import Path

import httpx
import pytest

from api.data.perp import hl_snapshot as hs
from api.data.perp import textlog
from api.data.perp.paths import hl_snapshot_path, perp_root

FIXTURE = Path(__file__).parent / "fixtures" / "hl_snapshot.json"


def _utc(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def _response_body(name: str = "response") -> list:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))[name]


def _async_transport(handler) -> httpx.AsyncBaseTransport:
    class Transport(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            return handler(request)

        async def aclose(self) -> None:
            pass

    return Transport()


def _transport(body=None, status=200, raw: bytes | None = None, headers=None) -> httpx.AsyncBaseTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        if raw is not None:
            return httpx.Response(status, content=raw, headers=headers or {})
        return httpx.Response(status, json=body, headers=headers or {})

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

NOW = dt.datetime(2026, 11, 14, 10, 0, 0, tzinfo=dt.timezone.utc)


# --- ok path and verbatim context -------------------------------------------

def test_ok_path_keeps_context_verbatim_and_matches_by_name():
    body = _response_body()
    result = hs.fetch_snapshot(transport=_transport(body), now=NOW)
    assert result.status == "ok"
    assert result.problems == []
    # BTC is at universe index 1 and ETH at 2; contexts are matched by position.
    assert result.coins["BTC"] == body[1][1]
    assert result.coins["ETH"] == body[1][2]
    # strings stay strings
    assert result.coins["BTC"]["markPx"] == "200.0"


def test_coins_constant_is_btc_eth():
    assert hs.COINS == ("BTC", "ETH")


def test_null_eth_context_is_preserved_not_invented():
    body = _response_body("response_eth_null")
    result = hs.fetch_snapshot(transport=_transport(body), now=NOW)
    assert result.status == "ok"
    eth = result.coins["ETH"]
    assert eth["premium"] is None
    assert eth["midPx"] is None
    assert eth["impactPxs"] is None
    assert "null-value:ETH:premium" in result.problems
    assert "null-value:ETH:midPx" in result.problems


# --- failures: nothing invented, no exception -------------------------------

def test_http_failure_is_unavailable_not_raised():
    result = hs.fetch_snapshot(transport=_transport(status=500, body={}), now=NOW)
    assert result.status == "unavailable"
    assert result.coins == {}
    assert result.problems


def test_bad_json_is_unavailable():
    result = hs.fetch_snapshot(transport=_transport(raw=b"not json"), now=NOW)
    assert result.status == "unavailable"
    assert result.coins == {}


def test_missing_coin_is_a_problem_and_the_other_coin_is_still_kept():
    body = _response_body()
    body[0]["universe"] = [u for u in body[0]["universe"] if u["name"] != "ETH"]
    body[1] = body[1][:2]
    result = hs.fetch_snapshot(transport=_transport(body), now=NOW)
    assert "ETH" not in result.coins
    assert "BTC" in result.coins
    assert "coin-missing:ETH" in result.problems


def test_shape_drift_is_refused():
    # top-level object instead of list-of-2
    result = hs.fetch_snapshot(transport=_transport({"universe": []}), now=NOW)
    assert result.status == "unavailable"
    assert "shape-drift" in result.problems


def test_unequal_universe_and_contexts_is_refused():
    body = _response_body()
    body[1] = body[1][:2]
    result = hs.fetch_snapshot(transport=_transport(body), now=NOW)
    assert result.status == "unavailable"
    assert "shape-drift" in result.problems


def test_expected_key_absent_is_flagged():
    body = _response_body()
    del body[1][1]["funding"]
    result = hs.fetch_snapshot(transport=_transport(body), now=NOW)
    assert "BTC" in result.coins
    assert "key-absent:BTC:funding" in result.problems


def test_naive_now_does_not_raise():
    naive = dt.datetime(2026, 11, 14, 10, 0, 0)
    result = hs.fetch_snapshot(transport=_transport(_response_body()), now=naive)
    assert result.status == "ok"
    assert result.collected_at_utc == "2026-11-14T10:00:00.000000Z"


def test_optional_server_date_is_recorded_when_present():
    headers = {"Date": "Sat, 14 Nov 2026 10:00:01 GMT"}
    result = hs.fetch_snapshot(transport=_transport(_response_body(), headers=headers), now=NOW)
    assert result.server_date == "Sat, 14 Nov 2026 10:00:01 GMT"


def test_collected_time_is_response_receipt_time(monkeypatch):
    received = dt.datetime(2026, 11, 15, 0, 0, 1, tzinfo=dt.timezone.utc)
    monkeypatch.setattr(hs.dt, "datetime", type("DateTimeProxy", (), {
        "timezone": dt.timezone,
        "datetime": dt.datetime,
        "now": staticmethod(lambda tz: received),
    }))
    result = hs.fetch_snapshot(transport=_transport(_response_body()), now=None)
    assert result.collected_at_utc == "2026-11-15T00:00:01.000000Z"


def test_http_5xx_retries_then_succeeds(monkeypatch):
    calls = []
    responses: list[httpx.Response] = []
    body = json.dumps(_response_body(), separators=(",", ":")).encode("utf-8")

    class BodyStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield body

        async def aclose(self) -> None:
            pass

    class Transport(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            calls.append(1)
            response = httpx.Response(
                503 if len(calls) == 1 else 200,
                stream=BodyStream(),
                request=request,
            )
            responses.append(response)
            return response

        async def aclose(self) -> None:
            pass

    async def no_sleep(seconds: float) -> None:
        pass

    monkeypatch.setattr(hs.asyncio, "sleep", no_sleep)
    result = hs.fetch_snapshot(transport=Transport(), now=NOW)
    assert result.status == "ok"
    assert calls == [1, 1]
    assert responses and all(response.is_closed for response in responses)


def test_server_date_is_persisted_in_each_line(isolated_cache):
    result = _snap("2026-11-14T10:00:00Z", "x")
    result.server_date = "Sat, 14 Nov 2026 10:00:01 GMT"
    _write(result)
    for coin in hs.COINS:
        row = json.loads(hl_snapshot_path(coin, "2026-11").read_text().splitlines()[0])
        assert row["v"] == 1
        assert row["source"] == "hyperliquid:metaAndAssetCtxs"
        assert row["ctx"] == result.coins[coin]
        assert "context" not in row
        assert row["server_date"] == result.server_date


def test_reader_removes_exact_duplicate_lines_preserving_order(isolated_cache):
    path = hl_snapshot_path("BTC", "2026-11")
    path.parent.mkdir(parents=True, exist_ok=True)
    first = json.dumps({"v": 1, "collected_at_utc": "2026-11-14T10:00:00Z",
                        "coin": "BTC", "source": "hyperliquid:metaAndAssetCtxs",
                        "ctx": {"markPx": "a"}})
    second = json.dumps({"v": 1, "collected_at_utc": "2026-11-14T11:00:00Z",
                         "coin": "BTC", "source": "hyperliquid:metaAndAssetCtxs",
                         "ctx": {"markPx": "b"}})
    path.write_text(first + "\n" + second + "\n" + first + "\n", encoding="utf-8")
    rows = hs.read_snapshots("BTC", dt.date(2026, 11, 14), dt.date(2026, 11, 15))
    assert [r["ctx"]["markPx"] for r in rows] == ["a", "b"]


def test_reader_skips_and_reports_valid_unterminated_tail(isolated_cache, caplog):
    path = hl_snapshot_path("BTC", "2026-11")
    path.parent.mkdir(parents=True, exist_ok=True)
    complete = json.dumps({
        "v": 1, "collected_at_utc": "2026-11-14T10:00:00Z", "coin": "BTC",
        "source": "hyperliquid:metaAndAssetCtxs", "ctx": {"markPx": "complete"},
    })
    unterminated = json.dumps({
        "v": 1, "collected_at_utc": "2026-11-14T11:00:00Z", "coin": "BTC",
        "source": "hyperliquid:metaAndAssetCtxs", "ctx": {"markPx": "tail"},
    })
    path.write_text(complete + "\n" + unterminated, encoding="utf-8")

    rows = hs.read_snapshots("BTC", dt.date(2026, 11, 14), dt.date(2026, 11, 15))

    assert [row["ctx"]["markPx"] for row in rows] == ["complete"]
    assert "unterminated final snapshot line" in caplog.text
    assert str(path) not in caplog.text
    assert unterminated not in caplog.text


def test_server_date_absent_is_none():
    result = hs.fetch_snapshot(transport=_transport(_response_body()), now=NOW)
    assert result.server_date is None


def _snap(stamp: str, marker: str) -> hs.SnapshotResult:
    ctx = {"markPx": marker, "prevDayPx": "1", "dayNtlVlm": "2", "dayBaseVlm": "3",
           "midPx": None, "premium": None, "impactPxs": None, "funding": "0",
           "openInterest": "0", "oraclePx": "0"}
    return hs.SnapshotResult(status="ok", collected_at_utc=stamp,
                             coins={"BTC": dict(ctx), "ETH": dict(ctx)},
                             problems=[], server_date=None)


def _write(result: hs.SnapshotResult):
    """Write through the production writer under the run lock, as the collector does."""
    (perp_root() / "_locks").mkdir(parents=True, exist_ok=True)
    with textlog.locked(perp_root() / "_locks" / "hl-snapshot", takeover=True) as handle:
        return hs.write_snapshot(result, handle, [])


def test_write_and_read_back_in_time_order(isolated_cache):
    _write(_snap("2026-11-14T23:55:04Z", "b"))
    _write(_snap("2026-11-14T23:10:00Z", "a"))
    rows = hs.read_snapshots("BTC", dt.date(2026, 11, 14), dt.date(2026, 11, 15))
    assert [r["collected_at_utc"] for r in rows] == [
        "2026-11-14T23:10:00.000000Z", "2026-11-14T23:55:04.000000Z"]


def test_write_returns_per_coin_append_results(isolated_cache):
    written, out = _write(_snap("2026-11-14T10:00:00Z", "x"))
    assert set(out) == {"BTC", "ETH"}
    assert all(r.written for r in out.values())
    assert hl_snapshot_path("BTC", "2026-11").exists()


UTC_BOUNDARY_CASES = [
    # (snapshot time, marker) rows for day D = 2026-11-14
    ("2026-11-14T23:10:00Z", "early"),
    ("2026-11-14T23:55:04Z", "close"),
    ("2026-11-15T00:05:00Z", "next-day"),
]


def test_close_value_picks_latest_snapshot_in_utc_window(isolated_cache):
    for stamp, marker in UTC_BOUNDARY_CASES:
        _write(_snap(stamp, marker))
    day = dt.date(2026, 11, 14)
    assert hs.close_value("BTC", day, "markPx") == "close"

def test_same_instant_legacy_and_fixed_six_tie_uses_later_physical_line(isolated_cache):
    day = dt.date(2026, 11, 14)
    path = hl_snapshot_path("BTC", "2026-11")
    path.parent.mkdir(parents=True, exist_ok=True)
    base = {
        "v": 1,
        "coin": "BTC",
        "source": "hyperliquid:metaAndAssetCtxs",
    }
    first = {
        **base,
        "collected_at_utc": "2026-11-14T23:55:00Z",
        "server_date": "Sat, 14 Nov 2026 23:55:00 GMT",
        "ctx": {"markPx": "legacy"},
    }
    later = {
        **base,
        "collected_at_utc": "2026-11-14T23:55:00.000000Z",
        "server_date": "Sun, 15 Nov 2026 00:00:00 GMT",
        "ctx": {"markPx": "fixed-six"},
    }
    path.write_text(
        json.dumps(first, separators=(",", ":")) + "\n"
        + json.dumps(later, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )

    assert hs.close_value("BTC", day, "markPx") == "fixed-six"
    assert hs.close_rows("BTC", day, day)[day]["server_date"] == later["server_date"]


@pytest.mark.parametrize("stamp", [
    "2026-11-14T23:55:00.1Z",
    "2026-11-14T23:55:00.123Z",
    "2026-11-14T23:55:00+00:00",
    "2026-11-14t23:55:00Z",
    "٢٠٢٦-11-14T23:55:00Z",
])
def test_s1_reader_skips_noncanonical_snapshot_timestamps(isolated_cache, stamp):
    path = hl_snapshot_path("BTC", "2026-11")
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {"v": 1, "collected_at_utc": stamp, "coin": "BTC",
           "source": "hyperliquid:metaAndAssetCtxs", "ctx": {"markPx": "bad"}}
    path.write_text(json.dumps(row) + "\n", encoding="utf-8")
    assert hs.read_snapshots("BTC", dt.date(2026, 11, 14), dt.date(2026, 11, 15)) == []

def test_only_a_snapshot_at_22_40_leaves_day_a_gap(isolated_cache):
    _write(_snap("2026-11-14T22:40:00Z", "too-early"))
    day = dt.date(2026, 11, 14)
    assert hs.close_value("BTC", day, "markPx") is None
    assert hs.coverage("BTC", day, day) == [(day, False)]


def test_exactly_next_midnight_belongs_to_day_d(isolated_cache):
    _write(_snap("2026-11-15T00:00:00Z", "midnight"))
    day = dt.date(2026, 11, 14)
    assert hs.close_value("BTC", day, "markPx") == "midnight"


def test_exactly_23_00_is_outside_the_window(isolated_cache):
    _write(_snap("2026-11-14T23:00:00Z", "edge"))
    day = dt.date(2026, 11, 14)
    assert hs.close_value("BTC", day, "markPx") is None


def test_null_context_field_gives_no_value(isolated_cache):
    snap = _snap("2026-11-14T23:30:00Z", "x")
    snap.coins["ETH"]["premium"] = None
    _write(snap)
    day = dt.date(2026, 11, 14)
    assert hs.close_value("ETH", day, "premium") is None


def test_month_roll_lands_in_correct_files(isolated_cache):
    _write(_snap("2026-11-30T23:55:00Z", "nov"))
    _write(_snap("2026-12-01T00:55:00Z", "dec"))
    assert hl_snapshot_path("BTC", "2026-11").exists()
    assert hl_snapshot_path("BTC", "2026-12").exists()
    rows = hs.read_snapshots("BTC", dt.date(2026, 11, 30), dt.date(2026, 12, 2))
    assert [r["collected_at_utc"] for r in rows] == [
        "2026-11-30T23:55:00.000000Z", "2026-12-01T00:55:00.000000Z"]


@pytest.mark.parametrize("tz", ["Europe/Brussels", "America/New_York"])
def test_result_does_not_depend_on_machine_timezone(isolated_cache, monkeypatch, tz):
    monkeypatch.setenv("TZ", tz)
    _write(_snap("2026-11-14T23:55:04Z", "close"))
    day = dt.date(2026, 11, 14)
    assert hs.close_value("BTC", day, "markPx") == "close"


def test_rolling_fields_are_not_relabelled_as_daily(isolated_cache):
    # VA-55: prevDayPx / dayNtlVlm / dayBaseVlm are stored verbatim as rolling values.
    _write(_snap("2026-11-14T23:55:04Z", "close"))
    rows = hs.read_snapshots("BTC", dt.date(2026, 11, 14), dt.date(2026, 11, 15))
    assert "prevDayPx" in rows[0]["ctx"]
    assert "closed_day" not in json.dumps(rows[0])


def test_decoding_error_is_recorded_not_raised(monkeypatch):
    # httpx.DecodingError is a RequestError, not a TransportError: it must not escape.
    async def no_sleep(seconds: float) -> None:
        pass

    monkeypatch.setattr(hs.asyncio, "sleep", no_sleep)

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.DecodingError("bad content-encoding")

    result = hs.fetch_snapshot(transport=_async_transport(handler), now=NOW)
    assert result.status == "unavailable"
    assert result.coins == {}
    assert "http-client-error" in result.problems


@pytest.mark.parametrize("compressed", [False, True])
def test_decoded_response_exact_limit_is_accepted_and_closed(compressed):
    limit = 1024 * 1024
    body = json.dumps(_response_body(), separators=(",", ":")).encode("utf-8")
    body += b" " * (limit - len(body))
    transport, responses = _wire_transport(body, compressed=compressed)
    result = hs.fetch_snapshot(transport=transport, now=NOW)
    assert result.status == "ok"
    assert set(result.coins) == {"BTC", "ETH"}
    assert responses and all(response.is_closed for response in responses)


@pytest.mark.parametrize("compressed", [False, True])
def test_decoded_response_over_limit_is_rejected_before_parse(compressed, monkeypatch):
    limit = 1024 * 1024
    body = json.dumps(_response_body(), separators=(",", ":")).encode("utf-8")
    body += b" " * (limit + 1 - len(body))
    transport, responses = _wire_transport(body, compressed=compressed)
    monkeypatch.setattr(hs, "_parse_body", lambda _: pytest.fail("oversized body was parsed"))
    result = hs.fetch_snapshot(transport=transport, now=NOW)
    assert result.status == "unavailable"
    assert result.coins == {}
    assert "body-too-large" in result.problems
    assert responses and all(response.is_closed for response in responses)


def _result_with_physical_row_size(size: int) -> hs.SnapshotResult:
    stamp = "2026-11-14T10:00:00.000000Z"
    base = json.dumps({
        "v": 1, "collected_at_utc": stamp, "coin": "BTC",
        "source": "hyperliquid:metaAndAssetCtxs", "ctx": {"markPx": ""},
    }, separators=(",", ":")).encode("utf-8")
    marker_size = size - 1 - len(base)
    assert marker_size >= 0
    return hs.SnapshotResult(
        "ok", stamp, coins={"BTC": {"markPx": "x" * marker_size}, "ETH": {"markPx": "ok"}},
        problems=[], server_date=None,
    )


def test_snapshot_writer_accepts_exact_physical_row_limit(isolated_cache):
    max_row_bytes = 131_072
    result = _result_with_physical_row_size(max_row_bytes)
    written, _ = _write(result)
    row = hl_snapshot_path("BTC", "2026-11").read_bytes()
    assert written == 2
    assert len(row.splitlines(keepends=True)[0]) == max_row_bytes


def test_snapshot_writer_rejects_over_limit_row_and_preserves_other_coin(isolated_cache):
    max_row_bytes = 131_072
    btc_path = hl_snapshot_path("BTC", "2026-11")
    btc_path.parent.mkdir(parents=True, exist_ok=True)
    btc_path.write_bytes(b"keep-existing-bytes\n")
    result = _result_with_physical_row_size(max_row_bytes + 1)
    problems: list[str] = []
    run_lock = perp_root() / "_locks" / "row-cap-test"
    run_lock.parent.mkdir(parents=True, exist_ok=True)
    with textlog.locked(run_lock, wait_seconds=0.0) as handle:
        written, _ = hs.write_snapshot(result, handle, problems)
    assert written == 1
    assert btc_path.read_bytes() == b"keep-existing-bytes\n"
    assert hl_snapshot_path("ETH", "2026-11").exists()
    assert problems == ["row-too-large:BTC"]


def test_snapshot_stream_respects_run_deadline(monkeypatch):
    class FakeClock:
        now = 0.0

        def monotonic(self) -> float:
            return self.now

    clock = FakeClock()
    monkeypatch.setattr(hs, "time", clock)

    class SlowStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            clock.now = hs.RUN_DEADLINE_SECONDS
            yield json.dumps(_response_body(), separators=(",", ":")).encode("utf-8")

        async def aclose(self) -> None:
            pass

    responses: list[httpx.Response] = []

    class Transport(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            response = httpx.Response(200, stream=SlowStream(), request=request)
            responses.append(response)
            return response

        async def aclose(self) -> None:
            pass

    monkeypatch.setattr(hs, "_parse_body", lambda _: pytest.fail("expired response was parsed"))
    result = hs.fetch_snapshot(transport=Transport(), now=NOW)
    assert result.status == "unavailable"
    assert result.coins == {}
    assert result.problems == ["run-deadline-exceeded"]
    assert responses and all(response.is_closed for response in responses)


def test_blocked_snapshot_read_cannot_cross_run_deadline(monkeypatch, isolated_cache):
    deadline = 0.4
    monkeypatch.setattr(hs, "RUN_DEADLINE_SECONDS", deadline)

    class BlockingRead(httpx.AsyncByteStream):
        def __init__(self) -> None:
            self.blocked_read_started = False
            self.cancelled = False
            self.closed = False

        async def __aiter__(self):
            yield b" "
            await asyncio.sleep(deadline - 0.1)
            yield b" "
            self.blocked_read_started = True
            try:
                await asyncio.sleep(1)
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

    monkeypatch.setattr(hs, "_parse_body", lambda _: pytest.fail("expired response was parsed"))
    result = hs.fetch_snapshot(transport=Transport(), now=NOW)

    assert result.status == "unavailable"
    assert result.coins == {}
    assert result.problems == ["run-deadline-exceeded"]
    assert stream.blocked_read_started and stream.cancelled
    assert responses and all(response.is_closed for response in responses)
    assert stream.closed
    assert not any(hl_snapshot_path(coin, "2026-11").exists() for coin in hs.COINS)
