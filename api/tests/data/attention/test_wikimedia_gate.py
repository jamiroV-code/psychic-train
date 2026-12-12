"""Tests for the shared WikimediaGate, pacing, Retry-After, 503, hourly cap, and cool-off (WP4 step 38, AC-A9, OT-09)."""
from __future__ import annotations

import threading

import httpx
import pytest

from api.data.attention import http_retry, onboarding_sources as osrc, wikipedia
from api.tests.data.attention.conftest import TODAY, client_for, wiki_payload
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _env(monkeypatch, isolated_cache):
    deny_network(monkeypatch)


class FakeMono:
    def __init__(self, start: float = 1000.0):
        self.t = start
        self.sleeps: list[float] = []

    def now(self) -> float:
        return self.t

    def sleep(self, sec: float) -> None:
        self.sleeps.append(sec)
        self.t += sec


def test_calls_are_at_least_0_5s_apart():
    clk = FakeMono()
    gate = http_retry.WikimediaGate(min_interval=0.5, hourly_cap=300, clock=clk.now)
    gate.wait(clk.sleep)
    clk.t += 0.1
    gate.wait(clk.sleep)
    assert clk.sleeps == [pytest.approx(0.4)]


def test_one_call_at_a_time_across_both_endpoints(monkeypatch):
    clk = FakeMono()
    gate = http_retry.WikimediaGate(min_interval=0.5, hourly_cap=300, clock=clk.now)
    monkeypatch.setattr(wikipedia, "PACER", gate)
    c = client_for(lambda r: (
        httpx.Response(200, json=wiki_payload(40)) if "wikimedia" in str(r.url)
        else httpx.Response(200, json={"type": "standard", "titles": {"normalized": "Foo"}, "extract": "Foo"})
    ))
    osrc.fetch_wiki_page("Foo", client=c, sleep=clk.sleep)
    osrc.fetch_pageview_days("FOO", "Foo", client=c, today=TODAY, sleep=clk.sleep)
    assert clk.sleeps == [pytest.approx(0.5)]
    assert hasattr(gate, "_lock") and isinstance(gate._lock, type(threading.Lock()))


def test_user_agent_is_sent(monkeypatch):
    clk = FakeMono()
    gate = http_retry.WikimediaGate(min_interval=0.0, hourly_cap=300, clock=clk.now)
    monkeypatch.setattr(wikipedia, "PACER", gate)
    seen_ua = []

    def h(r):
        seen_ua.append(r.headers.get("User-Agent"))
        return httpx.Response(200, json={"type": "standard", "titles": {"normalized": "Foo"}, "extract": "Foo"})

    osrc.fetch_wiki_page("Foo", client=client_for(h), sleep=clk.sleep)
    assert seen_ua == [wikipedia.USER_AGENT]


def test_429_waits_retry_after_seconds_then_retries_limited(monkeypatch):
    clk = FakeMono()
    gate = http_retry.WikimediaGate(min_interval=0.0, hourly_cap=300, retries=2, clock=clk.now)
    monkeypatch.setattr(wikipedia, "PACER", gate)
    calls = []

    def h(r):
        calls.append(1)
        if len(calls) < 3:
            return httpx.Response(429, headers={"Retry-After": "4"})
        return httpx.Response(200, json={"type": "standard", "titles": {"normalized": "Foo"}, "extract": "Foo"})

    page, state = osrc.fetch_wiki_page("Foo", client=client_for(h), sleep=clk.sleep)
    assert state == "ok" and page["canonical"] == "Foo"
    assert len(calls) == 3
    assert all(4.0 <= s <= 5.0 for s in clk.sleeps)


def test_503_waits_retry_after(monkeypatch):
    clk = FakeMono()
    gate = http_retry.WikimediaGate(min_interval=0.0, hourly_cap=300, retries=2, clock=clk.now)
    monkeypatch.setattr(wikipedia, "PACER", gate)
    calls = []

    def h(r):
        calls.append(1)
        if len(calls) == 1:
            return httpx.Response(503, headers={"Retry-After": "3"})
        return httpx.Response(200, json={"type": "standard", "titles": {"normalized": "Foo"}, "extract": "Foo"})

    page, state = osrc.fetch_wiki_page("Foo", client=client_for(h), sleep=clk.sleep)
    assert state == "ok" and len(calls) == 2
    assert any(3.0 <= s <= 4.0 for s in clk.sleeps)


def test_retry_after_http_date_falls_back_to_exponential():
    resp = httpx.Response(429, headers={"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"})
    delay = http_retry.retry_delay(resp, attempt=1, base=1.0, cap=30.0, rng=lambda: 0.0)
    assert delay == pytest.approx(2.0)


def test_retry_after_is_capped():
    resp = httpx.Response(429, headers={"Retry-After": "999"})
    delay = http_retry.retry_delay(resp, attempt=0, base=1.0, cap=30.0, rng=lambda: 0.0)
    assert delay == pytest.approx(30.0)


def test_hourly_cap_closes_the_gate_and_raises_gate_closed():
    clk = FakeMono()
    gate = http_retry.WikimediaGate(min_interval=0.0, hourly_cap=2, clock=clk.now)
    gate.wait(clk.sleep)
    gate.wait(clk.sleep)
    with pytest.raises(http_retry.GateClosed):
        gate.wait(clk.sleep)
    assert gate.closed is True


def test_gate_closed_reads_unavailable_for_the_day(monkeypatch):
    clk = FakeMono()
    gate = http_retry.WikimediaGate(min_interval=0.0, hourly_cap=1, clock=clk.now)
    monkeypatch.setattr(wikipedia, "PACER", gate)
    c = client_for(lambda r: httpx.Response(200, json=wiki_payload(95)))
    assert wikipedia.fetch_series("FOO", "Foo", client=c, today=TODAY, sleep=clk.sleep).state == "ok"
    s2 = wikipedia.fetch_series("BAR", "Bar", client=c, today=TODAY, sleep=clk.sleep)
    assert s2.state == "unavailable" and gate.closed is True


def test_cooloff_after_repeated_429():
    clk = FakeMono()
    gate = http_retry.WikimediaGate(min_interval=0.0, hourly_cap=300, cooloff_after_429=2, cooloff_seconds=600.0,
                                    clock=clk.now)
    gate.record_429()
    assert not gate.closed
    gate.record_429()
    assert gate.closed
    with pytest.raises(http_retry.GateClosed):
        gate.wait(clk.sleep)
    # After cool-off expires, gate re-opens
    clk.t += 601.0
    gate.wait(clk.sleep)
    assert not gate.closed


def test_wikipedia_PACER_attribute_still_exists():
    assert hasattr(wikipedia, "PACER")


def test_gate_contract_call_sites_use_only_wait_sleep(monkeypatch):
    monkeypatch.setattr(wikipedia, "PACER", http_retry.Pacer(0))
    c = client_for(lambda r: (
        httpx.Response(200, json=wiki_payload(95)) if "wikimedia" in str(r.url)
        else httpx.Response(200, json={"type": "standard", "titles": {"normalized": "Foo"}, "extract": "Foo"})
    ))
    assert wikipedia.fetch_series("FOO", "Foo", client=c, today=TODAY, sleep=lambda s: None).state == "ok"
    assert osrc.fetch_wiki_page("Foo", client=c, sleep=lambda s: None)[1] == "ok"
    assert osrc.fetch_pageview_days("FOO", "Foo", client=c, today=TODAY, sleep=lambda s: None) == (95, "ok")


def test_retry_after_and_503_are_opt_in_for_the_gate_only():
    calls = []

    def h(r):
        calls.append(1)
        return httpx.Response(503, headers={"Retry-After": "1"})

    resp = http_retry.get_with_retry(
        client_for(h), "https://example.test/x", sleep=lambda s: None, retries=2, base=1.0, timeout=5.0,
        pacer=http_retry.Pacer(0),
    )
    assert resp.status_code == 503 and len(calls) == 1


def test_fetch_wiki_page_gate_closed_reads_unavailable(monkeypatch):
    clk = FakeMono()
    gate = http_retry.WikimediaGate(min_interval=0.0, hourly_cap=0, clock=clk.now)
    monkeypatch.setattr(wikipedia, "PACER", gate)
    c = client_for(lambda r: httpx.Response(200, json={"type": "standard", "titles": {"normalized": "Foo"}}))
    assert osrc.fetch_wiki_page("Foo", client=c, sleep=clk.sleep) == (None, "unavailable")
    assert gate.closed is True


def test_set_hourly_cap_is_a_no_op_on_a_plain_pacer(monkeypatch):
    monkeypatch.setattr(wikipedia, "PACER", http_retry.Pacer(0))
    wikipedia.set_hourly_cap(123)  # must not raise


def test_module_installs_a_wikimedia_gate_at_import():
    assert isinstance(wikipedia.GATE, http_retry.WikimediaGate)
