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
