"""Tests for api.data.attention.dex_fetch (WP4 steps 29-31, AC-6, FR-13)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest

from api.data.attention import perp_fetch, source_halt
from api.data.pair_trading import budget, sources
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_net(monkeypatch):
    deny_network(monkeypatch)


def _approved_dex(tmp_path, monkeypatch, *, approve: bool = True):
    rows = json.loads(Path(sources.__file__).with_name("sources.json").read_text(encoding="utf-8"))
    for row in rows.get("sources", []):
        if row.get("id") == "dexscreener-pairs":
            scope = dict((row.get("approval") or {}).get("scope") or {})
            scope["collect"] = bool(approve)
            if approve:
                row["approval"] = {
                    "status": "approved",
                    "date": "2026-12-14",
                    "scope": scope,
                    "record_ref": "test-approval",
                }
            else:
                row["approval"] = {"status": "pending", "date": None, "scope": scope, "record_ref": None}
    p = tmp_path / "sources.json"
    p.write_text(json.dumps(rows), encoding="utf-8")
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(p))


def _fixture_pair(addr: str, idx: int) -> dict:
    return {
        "chainId": "ethereum",
        "pairAddress": f"0xpair{idx}",
        "baseToken": {"address": addr},
        "quoteToken": {"address": "0xUSDC"},
        "priceUsd": "1.0",
        "liquidity": {"usd": 100_000.0},
        "txns": {"h24": {"buys": 10, "sells": 5}},
    }


@pytest.mark.parametrize("mode", ["token-pairs", "tokens"])
def test_both_endpoint_modes_return_the_same_pools_for_the_same_fixture(isolated_cache, tmp_path, monkeypatch, mode):
    from api.data.attention import dex_fetch

    _approved_dex(tmp_path, monkeypatch, approve=True)
    addrs = [f"0xAddr{i:02d}" for i in range(35)]
    by_addr = {a: [_fixture_pair(a, i)] for i, a in enumerate(addrs)}
    seen_paths: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen_paths.append(req.url.path)
        tail = req.url.path.split("/")[-1]
        out = []
        for a in tail.split(","):
            out.extend(by_addr.get(a, []))
        return httpx.Response(200, json=out, headers={"content-type": "application/json"})

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        pairs = dex_fetch.fetch_pools("ethereum", addrs, client=client, sleep=lambda _: None, mode=mode)

    assert pairs is not None
    assert len(pairs) == 35
    if mode == "tokens":
        assert len(seen_paths) == 2  # 30 + 5
        assert all("/tokens/v1/ethereum/" in p for p in seen_paths)
    else:
        assert len(seen_paths) == 35
        assert all("/token-pairs/v1/ethereum/" in p for p in seen_paths)


def test_the_shipped_mode_is_one_of_the_two_values():
    from api.data.attention import dex_fetch

    assert dex_fetch.DEX_ENDPOINT_MODE in ("token-pairs", "tokens")


def test_every_request_goes_through_the_pacer_key_dexscreener(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import dex_fetch

    _approved_dex(tmp_path, monkeypatch, approve=True)
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json=[], headers={"content-type": "application/json"}))
    with httpx.Client(transport=transport) as client:
        dex_fetch.fetch_pools("ethereum", ["0xA", "0xB"], client=client, sleep=lambda _: None, mode="token-pairs")
    assert budget.usage("dexscreener")["used"] == 2


def test_a_429_stops_and_halts_until_00_00_utc(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import dex_fetch

    _approved_dex(tmp_path, monkeypatch, approve=True)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    calls = []
    transport = httpx.MockTransport(lambda req: (calls.append(req.url), httpx.Response(429, text="limit"))[1])
    with httpx.Client(transport=transport) as client:
        with pytest.raises(perp_fetch.SourceStopped) as ei:
            dex_fetch.fetch_pools("ethereum", ["0xA", "0xB"], client=client, sleep=lambda _: None, now=now)
    assert ei.value.reason == "http-429"
    assert len(calls) == 1
    halted, reason = source_halt.is_halted("dex_activity", now=now)
    assert halted is True
    assert reason == "http-429"


def test_ledger_refused_is_a_stop_not_a_crash(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import dex_fetch

    _approved_dex(tmp_path, monkeypatch, approve=True)
    budget.report("dexscreener", used_weight_header=None, status=429)
    calls = []
    transport = httpx.MockTransport(lambda req: (calls.append(req.url), httpx.Response(200, json=[]))[1])
    with httpx.Client(transport=transport) as client:
        with pytest.raises(perp_fetch.SourceStopped) as ei:
            dex_fetch.fetch_pools("ethereum", ["0xA"], client=client, sleep=lambda _: None)
    assert ei.value.reason == "budget"
    assert calls == []


def test_wrong_shape_or_content_type_is_failure(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import dex_fetch

    _approved_dex(tmp_path, monkeypatch, approve=True)
    t_html = httpx.MockTransport(lambda req: httpx.Response(200, text="<html>oops</html>", headers={"content-type": "text/html"}))
    with httpx.Client(transport=t_html) as client:
        assert dex_fetch.fetch_pools("ethereum", ["0xA"], client=client, sleep=lambda _: None) is None

    t_shape = httpx.MockTransport(lambda req: httpx.Response(200, json={"error": "bad"}, headers={"content-type": "application/json"}))
    with httpx.Client(transport=t_shape) as client:
        assert dex_fetch.fetch_pools("ethereum", ["0xA"], client=client, sleep=lambda _: None) is None


def test_host_gate_refuses_while_the_dexscreener_row_is_pending(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import dex_fetch

    _approved_dex(tmp_path, monkeypatch, approve=False)
    calls = []
    transport = httpx.MockTransport(lambda req: (calls.append(req.url), httpx.Response(200, json=[]))[1])
    with httpx.Client(transport=transport) as client:
        assert dex_fetch.fetch_pools("ethereum", ["0xA"], client=client, sleep=lambda _: None) is None
    assert calls == []


def test_honest_user_agent(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import dex_fetch

    _approved_dex(tmp_path, monkeypatch, approve=True)
    seen = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req.headers.get("user-agent"))
        return httpx.Response(200, json=[], headers={"content-type": "application/json"})

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        dex_fetch.fetch_pools("ethereum", ["0xA"], client=client, sleep=lambda _: None)
    assert seen == [dex_fetch.USER_AGENT]
    assert "Mozilla" not in dex_fetch.USER_AGENT


def test_dexscreener_share_is_at_most_the_documented_limit():
    rows = budget.load_shares()
    row = rows["dexscreener"]
    assert row.windows[0].share <= row.windows[0].documented_limit
