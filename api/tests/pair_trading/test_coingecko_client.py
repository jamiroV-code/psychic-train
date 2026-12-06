"""Shared CoinGecko client (Phase 06 Stage 1, S1-CG1/CG4; REF 16.3, REF 9 order). Fake ledger, MockTransport."""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path

import httpx
import pytest

from api.data import cache
from api.data.pair_trading import budget, coingecko_client as cg
from api.tests.pair_trading.cg_fakes import FAKE_KEY, Ledger, approve, client, ctx, set_pending

T0 = 1_795_000_000.0


def clock():
    return T0


@pytest.fixture
def keyed(monkeypatch):
    monkeypatch.setenv(cg.KEY_ENV, FAKE_KEY)
    approve("coingecko-supply")


def handler_ok(seen):
    def h(req: httpx.Request):
        seen.append(req)
        return httpx.Response(200, json=[{"id": "bitcoin"}])
    return h


def test_pending_row_makes_no_request_and_builds_no_client(monkeypatch):
    set_pending("coingecko-supply")
    monkeypatch.setenv(cg.KEY_ENV, FAKE_KEY)
    built = []
    monkeypatch.setattr(cg, "_new_client", lambda: built.append(1))
    led = Ledger()
    r = cg.get("coingecko-supply", "/coins/markets", {}, ctx=ctx(clock, led))
    assert (r.ok, r.reason, r.requests) == (False, "source-not-approved", 0)
    assert built == [] and led.acquired == [] and led.reports == []


@pytest.mark.parametrize("value", [None, "", "   "])
def test_missing_key_makes_no_request_and_never_keyless(monkeypatch, value):
    approve("coingecko-supply")
    if value is None:
        monkeypatch.delenv(cg.KEY_ENV, raising=False)
    else:
        monkeypatch.setenv(cg.KEY_ENV, value)
    seen, led = [], Ledger()
    r = cg.get("coingecko-supply", "/coins/markets", {}, ctx=ctx(clock, led), transport=client(handler_ok(seen)))
    assert (r.reason, r.requests, seen, led.acquired) == ("Demo key missing", 0, [], [])


@pytest.mark.parametrize("refusal,reason", [(budget.MONTHLY_REASON, "monthly-budget-reached"),
                                            ("share-exhausted", "rate-limited"), ("halted", "halted")])
def test_ledger_refusal_makes_no_request(keyed, refusal, reason):
    seen, led = [], Ledger(refuse=refusal)
    r = cg.get("coingecko-supply", "/coins/markets", {}, ctx=ctx(clock, led), transport=client(handler_ok(seen)))
    assert (r.ok, r.reason, r.requests, seen, led.reports) == (False, reason, 0, [], [])


def test_key_only_in_header_with_fixed_user_agent(keyed):
    seen, led = [], Ledger()
    r = cg.get("coingecko-supply", "/coins/markets", {"vs_currency": "usd", "ids": "bitcoin"},
               ctx=ctx(clock, led), transport=client(handler_ok(seen)))
    assert r.ok and r.status == 200 and json.loads(r.body) == [{"id": "bitcoin"}]
    (req,) = seen
    assert req.headers[cg.KEY_HEADER] == FAKE_KEY and req.headers["user-agent"] == cg.USER_AGENT
    assert FAKE_KEY not in str(req.url) and str(req.url).startswith(cg.BASE_URL + "/coins/markets?")
    assert led.acquired == [("api.coingecko.com", 1, "coingecko-supply", 5.0)]
    assert led.reports == [("api.coingecko.com", 200)]


@pytest.mark.parametrize("status,body,reason", [
    (401, {"error": "x"}, "Demo key rejected"),
    (403, {"status": {"error_code": 10011, "error_message": "wrong root"}}, "Demo key rejected"),
    (403, {"status": {"error_code": 10002}}, "Demo key rejected"),
    (403, {"error": "forbidden"}, "HTTP 403"),
    (429, {}, "rate-limited"),
    (500, {}, "HTTP 500"),
])
def test_failure_statuses_are_reported_once(keyed, status, body, reason):
    led = Ledger()
    r = cg.get("coingecko-supply", "/x", {}, ctx=ctx(clock, led),
               transport=client(lambda req: httpx.Response(status, json=body)))
    assert (r.ok, r.reason, r.status, r.requests) == (False, reason, status, 1)
    assert led.reports == [("api.coingecko.com", status)]


def test_exception_mid_request_still_reports(keyed):
    led = Ledger()

    def boom(req):
        raise httpx.ConnectTimeout(f"timed out {req.url}")
    r = cg.get("coingecko-supply", "/x", {}, ctx=ctx(clock, led), transport=client(boom))
    assert (r.ok, r.reason) == (False, "request failed: ConnectTimeout")
    assert led.reports == [("api.coingecko.com", 0)]


def test_key_never_in_logs_exceptions_or_files(keyed, caplog):
    caplog.set_level(logging.DEBUG)
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.DEBUG)
    led = Ledger()
    outs = [cg.get("coingecko-supply", "/x", {}, ctx=ctx(clock, led),
                   transport=client(lambda req, s=s: httpx.Response(s, json={}))) for s in (200, 401, 429)]

    def boom(req):
        raise RuntimeError("bad")
    outs.append(cg.get("coingecko-supply", "/x", {}, ctx=ctx(clock, led), transport=client(boom)))
    assert FAKE_KEY not in caplog.text
    assert all(FAKE_KEY not in repr(o) for o in outs)
    for p in Path(cache.CACHE_ROOT).rglob("*"):
        if p.is_file():
            assert FAKE_KEY.encode() not in p.read_bytes()


def test_project_keeps_only_allowed_paths():
    rows = [{"id": "a", "trust_score": "green", "links": {"homepage": ["h"], "twitter": "t"},
             "sentiment_votes_up_percentage": 90, "categories": ["x"]}]
    assert cg.project(rows, ("id", "links.homepage", "categories")) == [
        {"id": "a", "links": {"homepage": ["h"]}, "categories": ["x"]}]


def test_constants_match_the_identity_probe():
    """Parity guard (reads, never edits, the Phase 02 probe): one Demo-key variable and one header name."""
    text = (Path(__file__).resolve().parents[2] / "scripts" / "pair_trading_identity_probe.py").read_text(
        encoding="utf-8")
    env = re.search(r'^COINGECKO_KEY_ENV = "([^"]+)"', text, re.M).group(1)
    header = re.search(r'^COINGECKO_KEY_HEADER = "([^"]+)"', text, re.M).group(1)
    assert (env, header) == (cg.KEY_ENV, cg.KEY_HEADER)
