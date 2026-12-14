"""WP5 Step 56: LedgerPacer and get_with_retry pacer.report(resp) hook (AC-6, FR-13, P0-2.3)."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import httpx
import pytest

from api.data.attention import http_retry
from api.data.pair_trading import budget
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _write_shares(tmp_path, monkeypatch, hosts: dict):
    p = tmp_path / "shares.json"
    p.write_text(json.dumps({"hosts": hosts}), encoding="utf-8")
    monkeypatch.setattr(budget, "SHARES_PATH", p)


def _row(**overrides) -> dict:
    r = {
        "unit": "weight",
        "share": 100,
        "documented_limit": 100,
        "window_seconds": 3600,
        "limit_ref": "test",
        "added_by": "p0",
        "approval_ref": "test",
        "approved_on": "2026-12-14",
    }
    r.update(overrides)
    return r


def test_every_attempt_is_counted_including_retries_and_empty_answers(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention.ledger_pacer import LedgerPacer, LedgerRefused

    _write_shares(tmp_path, monkeypatch, {
        "monid": _row(unit="requests", share=45, documented_limit=45, halt="utc-day",
                      windows=[{"window": "utc-day", "share": 200, "documented_limit": 200}]),
        "other": _row(share=10),
    })
    t0 = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc).timestamp()
    seen = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(str(req.url))
        if len(seen) == 1:
            return httpx.Response(200, text="")
        return httpx.Response(429)

    pacer = LedgerPacer("monid", weight=1, caller="att", clock=lambda: t0)
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        r1 = http_retry.get_with_retry(client, "https://example.test/a", sleep=lambda _: None, retries=1, base=0.1,
                                       timeout=1.0, pacer=pacer)
        assert r1.status_code == 200 and r1.text == ""
        with pytest.raises(LedgerRefused) as exc:
            http_retry.get_with_retry(client, "https://example.test/b", sleep=lambda _: None, retries=1, base=0.1,
                                      timeout=1.0, pacer=pacer)
        assert exc.value.reason == "halted"

    assert len(seen) == 2
    assert len(budget._read("monid")["events"]) == 2
    assert isinstance(budget.acquire("other", 1, caller="t", timeout_s=0.1, clock=lambda: t0), budget.Grant)


def test_refusal_raises_ledger_refused_and_other_sources_are_unaffected(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention.ledger_pacer import LedgerPacer, LedgerRefused

    _write_shares(tmp_path, monkeypatch, {"k1": _row(share=1), "k2": _row(share=5)})
    t0 = 1_700_000_000.0
    p1 = LedgerPacer("k1", weight=1, caller="c1", timeout_s=0.0, clock=lambda: t0)
    p1.wait(lambda _: None)
    with pytest.raises(LedgerRefused):
        p1.wait(lambda _: None)
    p2 = LedgerPacer("k2", weight=1, caller="c2", timeout_s=0.1, clock=lambda: t0)
    p2.wait(lambda _: None)


def test_418_or_429_halts_the_key_until_the_next_utc_day(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention.ledger_pacer import LedgerPacer, LedgerRefused

    _write_shares(tmp_path, monkeypatch, {"monid": _row(halt="utc-day")})
    now = [datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc).timestamp()]
    midnight = datetime(2026, 12, 15, 0, 0, tzinfo=timezone.utc).timestamp()
    pacer = LedgerPacer("monid", weight=1, caller="c", timeout_s=0.0, clock=lambda: now[0])
    pacer.wait(lambda _: None)
    pacer.report(httpx.Response(429))

    with pytest.raises(LedgerRefused) as exc:
        pacer.wait(lambda _: None)
    assert exc.value.retry_at == midnight

    now[0] = midnight - 1
    with pytest.raises(LedgerRefused):
        pacer.wait(lambda _: None)

    now[0] = midnight
    pacer.wait(lambda _: None)


def test_used_weight_header_is_passed_to_the_ledger(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention.ledger_pacer import LedgerPacer

    _write_shares(tmp_path, monkeypatch, {"binance_futures_data": _row(share=1000, documented_limit=1000, window_seconds=300)})
    t0 = 1_700_000_000.0
    pacer = LedgerPacer("binance_futures_data", weight=1, caller="c", clock=lambda: t0)
    pacer.report(httpx.Response(200, headers={"X-MBX-USED-WEIGHT-1M": "77"}))
    assert budget.snapshot(clock=lambda: t0)["binance_futures_data"].last_header == 77


def test_report_remote_for_github_rate_limit(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention.ledger_pacer import LedgerPacer, LedgerRefused

    _write_shares(tmp_path, monkeypatch, {"github_graphql": _row(share=5000, documented_limit=5000)})
    t0 = 1_700_000_000.0
    pacer = LedgerPacer("github_graphql", weight=5, caller="c", timeout_s=0.0, clock=lambda: t0)
    pacer.report_remote(remaining=2, reset_at=t0 + 60.0)
    with pytest.raises(LedgerRefused) as exc:
        pacer.wait(lambda _: None)
    assert exc.value.reason == "remote-exhausted"


def test_get_with_retry_without_a_report_hook_is_unchanged(monkeypatch):
    class _OldPacer:
        def __init__(self):
            self.waits = 0
            self.oks = 0

        def wait(self, sleep):
            self.waits += 1

        def record_ok(self):
            self.oks += 1

    old = _OldPacer()
    with httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, text="ok"))) as client:
        resp = http_retry.get_with_retry(client, "https://example.test/x", sleep=lambda _: None, retries=0,
                                         base=0.1, timeout=1.0, pacer=old)
    assert resp.status_code == 200 and old.waits == 1 and old.oks == 1


def test_pacer_waits_through_the_injected_sleep_not_time_sleep(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention.ledger_pacer import LedgerPacer

    _write_shares(tmp_path, monkeypatch, {"k": _row(share=1, window_seconds=5)})
    now = [1_700_000_000.0]

    def fake_sleep(s: float):
        now[0] += s

    pacer = LedgerPacer("k", weight=1, caller="c", timeout_s=10.0, clock=lambda: now[0])
    pacer.wait(fake_sleep)
    pacer.wait(fake_sleep)
    assert now[0] > 1_700_000_000.0


def test_collector_outside_get_with_retry_can_call_acquire_and_report_directly(isolated_cache, tmp_path, monkeypatch):
    _write_shares(tmp_path, monkeypatch, {"k": _row(share=10)})
    t0 = 1_700_000_000.0
    g = budget.acquire("k", 2, caller="direct", timeout_s=0.1, clock=lambda: t0)
    assert isinstance(g, budget.Grant)
    budget.report("k", used_weight_header=2, status=200, clock=lambda: t0)


def test_no_request_is_made_when_the_ledger_refuses(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention.ledger_pacer import LedgerPacer, LedgerRefused

    _write_shares(tmp_path, monkeypatch, {"k": _row(share=1)})
    t0 = 1_700_000_000.0
    pacer = LedgerPacer("k", weight=5, caller="c", timeout_s=0.0, clock=lambda: t0)
    calls = 0

    def handler(req):
        nonlocal calls
        calls += 1
        return httpx.Response(200)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(LedgerRefused):
            http_retry.get_with_retry(client, "https://example.test/x", sleep=lambda _: None, retries=0,
                                      base=0.1, timeout=1.0, pacer=pacer)
    assert calls == 0


def test_report_remote_does_not_reset_418_halt_status(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention.ledger_pacer import LedgerPacer

    _write_shares(tmp_path, monkeypatch, {"k": _row(share=100, documented_limit=100)})
    t0 = 1_700_000_000.0
    pacer = LedgerPacer("k", weight=1, caller="c", clock=lambda: t0)
    pacer.report(httpx.Response(418))
    assert budget._read("k")["last_halt_status"] == 418
    pacer.report_remote(remaining=50, reset_at=t0 + 60.0)
    assert budget._read("k")["last_halt_status"] == 418
