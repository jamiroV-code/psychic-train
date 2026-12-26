"""Monid /v1/run client: sync answer, 202 polling, error kinds, tolerant item extraction (no network)."""

from __future__ import annotations

import httpx
import pytest

from api.data.attention import monid_client
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_sync_answer_returns_output_and_sends_bearer_post():
    seen = []

    def handler(req):
        seen.append((req.method, str(req.url), req.headers["authorization"]))
        return httpx.Response(200, json={"status": "SUCCEEDED", "output": [1, 2]})

    with _client(handler) as c:
        res = monid_client.run(c, "k1", "/free/reddit/search", {"query": "x"}, sleep=lambda _s: None)
    assert res.kind == "ok" and res.output == [1, 2]
    assert seen == [("POST", "https://api.monid.ai/v1/run", "Bearer k1")]


def test_accepted_run_is_polled_until_done():
    calls = []

    def handler(req):
        calls.append(req.method)
        if req.method == "POST":
            return httpx.Response(202, json={"runId": "r9", "status": "RUNNING"})
        if len(calls) < 3:
            return httpx.Response(200, json={"runId": "r9", "status": "RUNNING"})
        return httpx.Response(200, json={"runId": "r9", "status": "COMPLETED", "output": {"posts": [{"a": 1}]}})

    with _client(handler) as c:
        res = monid_client.run(c, "k", "/free/reddit/subreddit-posts", {}, sleep=lambda _s: None)
    assert res.kind == "ok" and monid_client.items(res.output) == [{"a": 1}]
    assert calls == ["POST", "GET", "GET"]


@pytest.mark.parametrize("code,kind", [(401, "key"), (429, "halt"), (402, "halt"), (500, "error")])
def test_status_codes_map_to_kinds(code, kind):
    with _client(lambda _r: httpx.Response(code)) as c:
        assert monid_client.run(c, "k", "/e", {}, sleep=lambda _s: None).kind == kind


def test_failed_or_unfinished_runs_are_errors():
    with _client(lambda _r: httpx.Response(200, json={"status": "FAILED"})) as c:
        assert monid_client.run(c, "k", "/e", {}, sleep=lambda _s: None).reason == "run-failed"
    with _client(lambda _r: httpx.Response(202, json={"runId": "r", "status": "RUNNING"})) as c:
        assert monid_client.run(c, "k", "/e", {}, sleep=lambda _s: None).reason == "run-not-finished"


def test_items_finds_lists_and_rejects_other_shapes():
    assert monid_client.items([1]) == [1]
    assert monid_client.items({"data": {"children": [2]}}) == [2]
    with pytest.raises(ValueError, match="shape"):
        monid_client.items({"x": 1})


def test_completed_404_nothing_found_is_an_empty_result_and_max_cost_is_zero():
    """PC probe 22-12-26: a run with no results answers 404 "Nothing was found for this input", COMPLETED, cost 0."""
    import json as _json
    bodies = []

    def handler(req):
        bodies.append(_json.loads(req.content))
        return httpx.Response(404, json={"status": "COMPLETED", "resultCount": 0,
                                         "error": {"code": "not_found", "message": "Nothing was found for this input"}})

    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        res = monid_client.run(c, "k", "/free/reddit/subreddit-posts", {"subreddit": "SUI"}, sleep=lambda _s: None)
    assert (res.kind, res.output, res.reason) == ("ok", [], "not-found")
    assert monid_client.items(res.output) == []
    assert bodies[0]["maxCost"] == 0


def test_plain_404_is_still_an_error():
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(404, text="no"))) as c:
        res = monid_client.run(c, "k", "/x", {}, sleep=lambda _s: None)
    assert res.kind == "error" and res.reason == "http-404"


def test_a_429_keeps_monids_limit_headers_and_words_in_the_reason():
    """PC night 24-12-26: Monid refused under our own count; the run line must show why."""
    resp = httpx.Response(429, headers={"Retry-After": "1800", "X-RateLimit-Limit": "50"},
                          json={"error": {"message": "Too many requests: hourly limit"}})
    with httpx.Client(transport=httpx.MockTransport(lambda r: resp)) as c:
        res = monid_client.run(c, "k", "/x", {}, sleep=lambda _s: None)
    assert res.kind == "halt" and res.status == 429
    assert res.reason.startswith("http-429:retry-after=1800,x-ratelimit-limit=50")
    assert res.reason.endswith(":Too many requests: hourly limit")


def test_a_short_429_wait_is_waited_out_and_asked_once_more():
    """PC 26-12-26: "Rate limited. Retry after 65s" after 33 calls in the hour stopped TikTok for the day."""
    answers = [httpx.Response(429, json={"error": "Rate limited. Retry after 65s"}),
               httpx.Response(200, json={"status": "COMPLETED", "output": [{"a": 1}]})]
    sleeps: list[float] = []
    with _client(lambda _r: answers.pop(0)) as c:
        res = monid_client.run(c, "k", "/x", {}, sleep=sleeps.append)
    assert res.kind == "ok" and sleeps == [66.0] and answers == []


def test_a_second_refusal_or_a_long_wait_still_halts():
    calls: list[int] = []

    def twice(_r):
        calls.append(1)
        return httpx.Response(429, headers={"Retry-After": "30"})

    with _client(twice) as c:
        assert monid_client.run(c, "k", "/x", {}, sleep=lambda _s: None).kind == "halt"
    assert len(calls) == 2  # one retry only
    calls.clear()
    with _client(lambda _r: (calls.append(1), httpx.Response(429, headers={"Retry-After": "1800"}))[1]) as c:
        assert monid_client.run(c, "k", "/x", {}, sleep=lambda _s: None).kind == "halt"
    assert len(calls) == 1  # 30 minutes is not waited out
