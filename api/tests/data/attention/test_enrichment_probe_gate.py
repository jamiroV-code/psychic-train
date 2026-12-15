"""WP0a tests: enrichment_probe CoinGecko source gate (`coingecko-coin-detail`, AC-18)."""

from __future__ import annotations

import ast
import inspect
from datetime import date

import httpx
import pytest

from api.data.attention import enrichment_probe, onboarding_settings, onboarding_store, venue_client
from api.data.pair_trading import sources
from api.scripts import pair_trading_identity_probe as probe_mod, refresh_attention
from api.tests.network_guard import deny_network
from api.tests.p1b_support import approve_rows, counted_client, p1b_env  # noqa: F401

pytestmark = pytest.mark.usefixtures("p1b_env")


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _watching_ledger(cid: str = "uniswap", sym: str = "UNI") -> dict:
    from api.data.attention import coin_ledger

    led = coin_ledger.empty()
    led["last_advanced_date"] = "2026-12-14"
    led["coins"][cid] = {
        "symbol": sym,
        "state": "watching",
        "first_seen": "2026-12-01",
        "last_in_top100": "2026-12-14",
        "last_in_top120": "2026-12-14",
        "consecutive_top100": 1,
        "consecutive_outside120": 0,
        "class": "normal",
        "class_evidence": {},
        "class_source": "auto",
        "seeded": False,
        "updated": "2026-12-14",
    }
    return led


def test_the_gate_id_exists_in_the_committed_sources_json(monkeypatch):
    monkeypatch.delenv("PAIR_TRADING_SOURCES_PATH", raising=False)
    rows = sources.load()
    assert "coingecko-coin-detail" in rows
    assert sources.permits("coingecko-coin-detail", "collect", rows) is True
    assert "coingecko" not in rows


def test_refused_gate_makes_zero_requests_through_real_main(tmp_path, monkeypatch, capsys):
    approve_rows(tmp_path, monkeypatch, ["coingecko-coin-detail"], status="pending", collect=False)
    onboarding_store.write_ledger(_watching_ledger())
    monkeypatch.setattr(onboarding_settings, "safe_load", lambda: (onboarding_settings.Settings(), ""))

    shared_client, shared_calls = counted_client(lambda req: httpx.Response(200, json={}))
    venue_calls: list[httpx.Request] = []

    def _mk_venue():
        c, cs = counted_client(lambda req: httpx.Response(200, json={}))
        venue_calls.extend(cs)
        return c

    def _mk_tracking():
        def h(req: httpx.Request) -> httpx.Response:
            venue_calls.append(req)
            return httpx.Response(200, json={})
        return httpx.Client(transport=httpx.MockTransport(h))

    monkeypatch.setattr(venue_client, "make_client", _mk_tracking)
    with shared_client:
        rc = refresh_attention.main(["--sources", "enrichment"], client=shared_client, today=date(2026, 12, 15), sleep=lambda _: None)

    assert rc == 0
    out = capsys.readouterr().out
    assert "enrichment: skipped no terms record dexp=0" in out
    assert shared_calls == []
    assert venue_calls == []


def test_refused_gate_also_skips_the_venue_probe_requests(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["coingecko-coin-detail"], status="pending", collect=False)
    calls: list[httpx.Request] = []

    def factory():
        return httpx.Client(transport=httpx.MockTransport(lambda req: (calls.append(req), httpx.Response(200, json={}))[1]))

    doc = enrichment_probe.run(
        _watching_ledger(),
        onboarding_settings.Settings(),
        today=date(2026, 12, 15),
        factory=factory,
        sleep=lambda _: None,
    )
    assert doc["stopped"] == enrichment_probe.GATE_REFUSED
    assert calls == []


def test_approved_gate_sends_the_demo_key_on_every_coingecko_request(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["coingecko-coin-detail"], status="approved", collect=True)
    monkeypatch.setenv(probe_mod.COINGECKO_KEY_ENV, "dummy-demo-key-p1b")
    cg_reqs: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "api.coingecko.com":
            cg_reqs.append(req)
            if "/market_chart" in req.url.path:
                return httpx.Response(200, json={"prices": [[1797206400000, 10.0], [1797292800000, 10.5]]}, headers={"content-type": "application/json"})
            return httpx.Response(
                200,
                json={"id": "uniswap", "name": "Uniswap", "categories": ["DeFi"], "asset_platform_id": "ethereum", "platforms": {"ethereum": "0xUni"}},
                headers={"content-type": "application/json"},
            )
        return httpx.Response(200, json={}, headers={"content-type": "application/json"})

    enrichment_probe.run(
        _watching_ledger(),
        onboarding_settings.Settings(),
        today=date(2026, 12, 15),
        factory=lambda: httpx.Client(transport=httpx.MockTransport(handler)),
        sleep=lambda _: None,
    )
    assert len(cg_reqs) >= 1
    for req in cg_reqs:
        assert req.headers.get(probe_mod.COINGECKO_KEY_HEADER.lower()) == "dummy-demo-key-p1b"


def test_run_returns_the_fixed_gate_token_and_leaves_the_previous_file_alone_when_refused(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["coingecko-coin-detail"], status="pending", collect=False)
    prev = {"schema": enrichment_probe.SCHEMA, "as_of": "2026-12-10", "coins": {"bitcoin": {"coingecko_usd": 90000.0}}, "checked": {}}
    onboarding_store.write_json(enrichment_probe.FILENAME, prev)

    doc = enrichment_probe.run(
        _watching_ledger(),
        onboarding_settings.Settings(),
        today=date(2026, 12, 15),
        factory=lambda: httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, json={}))),
        sleep=lambda _: None,
    )
    assert doc["stopped"] == enrichment_probe.GATE_REFUSED
    assert doc["coins"] == {}
    assert onboarding_store.read_json(enrichment_probe.FILENAME) == prev


def test_build_cg_client_has_no_ungated_fallback():
    src = inspect.getsource(enrichment_probe._build_cg_client)
    tree = ast.parse(src)
    fn = tree.body[0]
    assert isinstance(fn, ast.FunctionDef)
    returns = [n for n in ast.walk(fn) if isinstance(n, ast.Return)]
    # Top-level return inside _build_cg_client (excluding inner _mk) must return gated_client directly with no IfExp fallback
    outer_returns = [n for n in fn.body if isinstance(n, ast.Return)]
    assert len(outer_returns) == 1
    assert not isinstance(outer_returns[0].value, ast.IfExp)
    assert "coingecko-coin-detail" in src
    assert "else _mk()" not in src
