"""Finite retries and complete-window source results; synthetic HTTP only."""
import asyncio
import datetime as dt
import httpx
import pytest

from api.data.perp.sources import transport as tr


def _run(coro, client=None):
    async def execute():
        try:
            return await coro
        finally:
            if client is not None:
                await client.aclose()
    return asyncio.run(execute())


def _walk(*args, **kwargs):
    return asyncio.run(tr.walk_windows(*args, **kwargs))


def test_429_recovery_retry_after_capped_without_real_waits():
    waits = []
    responses = iter([httpx.Response(429, headers={"Retry-After": "999"}), httpx.Response(200, content=b"ok")])
    client = httpx.AsyncClient(transport=httpx.MockTransport(lambda request: next(responses)))
    result = _run(tr.request(client, "GET", "https://example.test/data", sleep=waits.append), client)
    assert result.status == "ok" and result.body == b"ok"
    assert waits == [10]


def test_success_receipt_is_captured_after_body_and_failed_retry_has_no_receipt():
    consumed = []
    receipt_calls = []
    receipt = dt.datetime(2026, 1, 2, 8, tzinfo=dt.timezone(dt.timedelta(hours=2)))

    class CompleteBody(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b"complete "
            yield b"body"
            consumed.append(True)

        async def aclose(self):
            pass

    responses = iter([
        httpx.Response(503, headers={"Retry-After": "0"}),
        httpx.Response(200, stream=CompleteBody()),
    ])

    def utc_clock():
        assert consumed == [True]
        receipt_calls.append(True)
        return receipt

    client = httpx.AsyncClient(transport=httpx.MockTransport(lambda request: next(responses)))
    result = _run(
        tr.request(
            client, "GET", "https://example.test/data", sleep=lambda _: None,
            utc_clock=utc_clock,
        ),
        client,
    )
    assert result.status == "ok" and result.body == b"complete body"
    assert result.received_at_utc == receipt.astimezone(dt.timezone.utc)
    assert receipt_calls == [True]


def test_429_exhaustion_has_five_attempts():
    calls, waits = [], []
    def respond(request):
        calls.append(request)
        return httpx.Response(429)
    client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    result = _run(tr.request(client, "GET", "https://example.test/data", sleep=waits.append), client)
    assert result.status == "failed" and result.body == b""
    assert len(calls) == 5 and waits == [1, 2, 4, 8]

@pytest.mark.parametrize("status", [400, 401, 403, 404])
def test_other_client_errors_never_retry(status):
    calls = []
    def respond(request):
        calls.append(request)
        return httpx.Response(status)
    client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    _run(
        tr.request(client, "GET", "https://example.test/data",
                   sleep=lambda seconds: pytest.fail("unexpected sleep")),
        client,
    )
    assert len(calls) == 1


def test_later_window_failure_returns_no_partial_rows():
    calls = []
    def window(lo, hi):
        calls.append((lo, hi))
        return ([(lo, ".001")], []) if lo == 0 else (None, ["http-429"])
    result = _walk(0, 20, window_ms=10, row_cap=3, fetch_window=window)
    assert result.status == "unavailable" and result.rows == []
    assert calls == [(0, 9), (10, 19)]


def test_window_cap_is_split_and_minimum_cap_fails_closed():
    calls = []
    def window(lo, hi):
        calls.append((lo, hi))
        return [(lo, ".001"), (hi, ".002")], []
    result = _walk(0, 9, window_ms=10, row_cap=2, min_window_ms=2, fetch_window=window)
    assert result.status == "unavailable" and result.rows == []
    assert calls == [(0, 9), (0, 4), (0, 1)]

def test_default_one_ms_cap_fails_without_progress():
    calls = []
    def window(lo, hi):
        calls.append((lo, hi))
        return [(lo, ".001")], []
    result = _walk(0, 4, window_ms=5, row_cap=1, fetch_window=window)
    assert result.status == "unavailable" and result.rows == []
    assert result.problems == ["row-cap-at-minimum-window"]
    assert calls == [(0, 4), (0, 1), (0, 0)]


def test_streamed_http_body_above_cap_is_rejected():
    body = b"x" * (tr.MAX_BODY_BYTES + 1)
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, content=body))
    )
    result = _run(
        tr.request(client, "GET", "https://example.test/archive", sleep=lambda _: None),
        client,
    )
    assert result.status == "failed" and result.body == b""
    assert result.problems == ["body-too-large"]


def test_streamed_attempt_total_deadline_catches_slow_chunks_and_retries():
    now = [0.0]
    calls = []
    waits = []

    class SlowStream(httpx.AsyncByteStream):
        def __init__(self):
            self.yielded = 0

        async def __aiter__(self):
            for _ in range(4):
                self.yielded += 1
                now[0] += 6.0
                yield b"x" * tr._CHUNK_BYTES

        async def aclose(self):
            pass

    slow_stream = SlowStream()

    def respond(request):
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(200, stream=slow_stream)
        return httpx.Response(200, content=b"ok")

    client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    result = _run(
        tr.request(
            client, "GET", "https://example.test/slow", sleep=waits.append,
            clock=lambda: now[0],
        ),
        client,
    )
    assert result.status == "ok" and result.body == b"ok"
    assert len(calls) == 2 and waits == [1]
    assert slow_stream.yielded == 3


def test_window_outside_row_and_naive_timestamp_fail_closed():
    result = _walk(
        0, 9, window_ms=10, row_cap=3,
        fetch_window=lambda lo, hi: ([(hi + 1, ".001")], []),
    )
    assert result.status == "unavailable" and result.rows == []
    assert result.problems == ["row-outside-window"]
    with pytest.raises(ValueError, match="timezone-aware"):
        tr.to_ms(dt.datetime(2026, 1, 1))


def test_absolute_request_deadline_includes_retries_backoff_and_body():
    now = [0.0]
    calls, waits = [], []

    class SlowStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            now[0] += 20.0
            yield b"partial"

        async def aclose(self):
            pass

    def respond(request):
        calls.append(request)
        return httpx.Response(200, stream=SlowStream())

    client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    result = _run(
        tr.request(
            client, "GET", "https://example.test/stalled",
            sleep=lambda delay: (waits.append(delay), now.__setitem__(0, now[0] + delay)),
            clock=lambda: now[0],
        ),
        client,
    )
    assert result.status == "failed" and result.body == b""
    assert result.problems == ["request-deadline-exceeded"]
    assert len(calls) == 3 and waits == [1, 2]


def test_absolute_deadline_cancels_trickled_body_and_returns_no_partial_result(monkeypatch):
    monkeypatch.setattr(tr, "REQUEST_DEADLINE_SECONDS", 0.08)
    monkeypatch.setattr(tr, "TIMEOUT_SECONDS", 0.5)
    receipt_calls = []

    class TrickleStream(httpx.AsyncByteStream):
        def __init__(self):
            self.yielded = 0
            self.cancelled = False
            self.closed = False

        async def __aiter__(self):
            try:
                while True:
                    await asyncio.sleep(0.01)
                    self.yielded += 1
                    yield b"partial"
            finally:
                self.cancelled = True

        async def aclose(self):
            self.closed = True

    stream = TrickleStream()
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, stream=stream))
    )

    async def collect():
        async with client:
            fetched = []

            def receipt_clock():
                receipt_calls.append(True)
                return dt.datetime(2026, 1, 2, tzinfo=dt.timezone.utc)

            async def fetch_window(lo, hi):
                result = await tr.request(
                    client, "GET", "https://example.test/trickle", utc_clock=receipt_clock,
                )
                fetched.append(result)
                if result.status != "ok":
                    return None, result.problems, None
                return [(lo, "0.001")], [], result.received_at_utc

            started = asyncio.get_running_loop().time()
            source = await tr.walk_windows(
                0, 0, window_ms=1, row_cap=2, fetch_window=fetch_window,
            )
            return fetched[0], source, asyncio.get_running_loop().time() - started

    fetched, source, elapsed = asyncio.run(collect())
    assert elapsed < 0.5
    assert stream.yielded >= 2 and stream.cancelled and stream.closed
    assert fetched.status == "failed" and fetched.body == b""
    assert fetched.received_at_utc is None
    assert fetched.problems == ["request-deadline-exceeded"]
    assert source.status == "unavailable" and source.rows == []
    assert source.page_receipts == [] and source.row_receipts == []
    assert receipt_calls == []
