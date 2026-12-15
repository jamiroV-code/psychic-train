"""Tests for api.data.attention.dex_activity.run (WP4 steps 32-33, AC-3, AC-4, FR-14)."""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from api.data.attention import llm_onboarding_overlay as ov, registry, source_halt, store, web_evidence
from api.data.pair_trading import sources
from api.tests.network_guard import deny_network

SUMMARY_RE = re.compile(
    r"^(ok|partial|skipped|unavailable) coins=\d+/\d+ pools=\d+ na=\d+ stopped=(none|http-429|budget) proposal=(none|open|sent)$"
)


@pytest.fixture(autouse=True)
def _no_net(monkeypatch):
    deny_network(monkeypatch)


def _approved_dex(tmp_path, monkeypatch):
    rows = json.loads(Path(sources.__file__).with_name("sources.json").read_text(encoding="utf-8"))
    for row in rows.get("sources", []):
        if row.get("id") == "dexscreener-pairs":
            scope = dict((row.get("approval") or {}).get("scope") or {})
            scope["collect"] = True
            row["approval"] = {
                "status": "approved",
                "date": "2026-12-14",
                "scope": scope,
                "record_ref": "test-approval",
            }
    p = tmp_path / "sources.json"
    p.write_text(json.dumps(rows), encoding="utf-8")
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(p))


def _write_approved_contracts(entries: dict[str, list[tuple[str, str]]]):
    doc = {
        "schema": ov.SCHEMAS[ov.COIN_METADATA],
        "entries": {
            sym: {
                "coin_id": sym.lower(),
                "proposal_id": "dex-batch-1",
                "decided_at": "2026-12-14T10:00:00+00:00",
                "contracts": [
                    {"chain": chain, "address": addr, "origin": "coingecko", "verified": False}
                    for chain, addr in contracts
                ],
            }
            for sym, contracts in entries.items()
        },
    }
    ov.apply_all({ov.COIN_METADATA: doc})


def _pair(chain: str, pair_addr: str, base_addr: str, buys: int, sells: int, liq: float = 100_000.0) -> dict:
    return {
        "chainId": chain,
        "pairAddress": pair_addr,
        "baseToken": {"address": base_addr},
        "quoteToken": {"address": "0xUSDC"},
        "priceUsd": "1.0",
        "liquidity": {"usd": liq},
        "txns": {"h24": {"buys": buys, "sells": sells}},
    }


def test_reads_contracts_only_from_the_approved_overlay(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import dex_activity

    _approved_dex(tmp_path, monkeypatch)
    # Write a fake enrichment.json with a contract — must NEVER be read
    enr = tmp_path / "enrichment.json"
    enr.write_text(json.dumps({"FOO": {"platforms": {"ethereum": "0xEnrichOnly"}}}), encoding="utf-8")
    # Approved overlay has ONLY UNI
    _write_approved_contracts({"UNI": [("ethereum", "0xUniAddr")]})

    def handler(req: httpx.Request) -> httpx.Response:
        if "0xUniAddr" in req.url.path:
            return httpx.Response(200, json=[_pair("ethereum", "0xp1", "0xUniAddr", 40, 20)], headers={"content-type": "application/json"})
        return httpx.Response(200, json=[], headers={"content-type": "application/json"})

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        line = dex_activity.run(["UNI", "FOO"], client, date(2026, 12, 15), lambda _: None, universe_counts={"UNI": 1, "FOO": 1})

    assert SUMMARY_RE.fullmatch(line), line
    assert "coins=1/1" in line
    assert "na=1" in line
    assert dict(store.read_points("dex_activity", "UNI"))[date(2026, 12, 14)] == 60.0
    assert store.read_points("dex_activity", "FOO") == []


def test_native_coin_without_contracts_is_not_applicable_and_writes_nothing(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import dex_activity

    _approved_dex(tmp_path, monkeypatch)
    calls = []
    transport = httpx.MockTransport(lambda req: (calls.append(req.url), httpx.Response(200, json=[]))[1])
    with httpx.Client(transport=transport) as client:
        line = dex_activity.run(["BTC"], client, date(2026, 12, 15), lambda _: None, universe_counts={"BTC": 1})

    assert SUMMARY_RE.fullmatch(line), line
    assert "coins=0/0" in line
    assert "na=1" in line
    assert calls == []
    assert store.read_points("dex_activity", "BTC") == []


def test_value_is_rolling_with_window_end_utc_keyed_yesterday(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import dex_activity

    _approved_dex(tmp_path, monkeypatch)
    _write_approved_contracts({"UNI": [("ethereum", "0xUniAddr")]})
    today = date(2026, 12, 15)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    transport = httpx.MockTransport(
        lambda req: httpx.Response(200, json=[_pair("ethereum", "0xp1", "0xUniAddr", 30, 20, 80_000.0)], headers={"content-type": "application/json"})
    )
    with httpx.Client(transport=transport) as client:
        dex_activity.run(["UNI"], client, today, lambda _: None, now=now, universe_counts={"UNI": 1})

    ev = web_evidence.read_rows("dex_activity", "UNI")[date(2026, 12, 14)]
    assert ev.extra["window_end_utc"] == now.isoformat()
    assert ev.extra["buys"] == 30
    assert ev.extra["sells"] == 20
    assert ev.extra["pools"] == 1
    assert ev.extra["buy_share"] == pytest.approx(0.6)
    assert ev.extra["liquidity_usd"] == pytest.approx(80_000.0)


def test_summed_over_contracts_of_one_coin_on_different_chains(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import dex_activity

    _approved_dex(tmp_path, monkeypatch)
    _write_approved_contracts({"UNI": [("ethereum", "0xUniEth"), ("arbitrum-one", "0xUniArb")]})

    def handler(req: httpx.Request) -> httpx.Response:
        if "/ethereum/" in req.url.path:
            return httpx.Response(200, json=[_pair("ethereum", "0xp1", "0xUniEth", 30, 10)], headers={"content-type": "application/json"})
        if "/arbitrum/" in req.url.path:
            return httpx.Response(200, json=[_pair("arbitrum", "0xp2", "0xUniArb", 40, 20)], headers={"content-type": "application/json"})
        return httpx.Response(200, json=[], headers={"content-type": "application/json"})

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        dex_activity.run(["UNI"], client, date(2026, 12, 15), lambda _: None, universe_counts={"UNI": 1})

    assert dict(store.read_points("dex_activity", "UNI"))[date(2026, 12, 14)] == 100.0
    ev = web_evidence.read_rows("dex_activity", "UNI")[date(2026, 12, 14)]
    assert ev.extra["pools"] == 2


def test_symbol_not_unique_in_the_universe_is_skipped(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import dex_activity

    _approved_dex(tmp_path, monkeypatch)
    _write_approved_contracts({"DUP": [("ethereum", "0xDupAddr")]})
    calls = []
    transport = httpx.MockTransport(lambda req: (calls.append(req.url), httpx.Response(200, json=[]))[1])
    with httpx.Client(transport=transport) as client:
        dex_activity.run(["DUP"], client, date(2026, 12, 15), lambda _: None, universe_counts={"DUP": 2})

    assert calls == []
    assert store.read_points("dex_activity", "DUP") == []


def test_rolling_read_back_through_registry_rolling_points(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import dex_activity

    _approved_dex(tmp_path, monkeypatch)
    _write_approved_contracts({"UNI": [("ethereum", "0xUniAddr")]})
    start_day = date(2026, 11, 1)
    for i in range(10):
        day = start_day + timedelta(days=i)
        now = datetime(day.year, day.month, day.day, 7, 30, tzinfo=timezone.utc)
        transport = httpx.MockTransport(
            lambda req, n=i: httpx.Response(200, json=[_pair("ethereum", "0xp1", "0xUniAddr", 10 + n, 5)], headers={"content-type": "application/json"})
        )
        with httpx.Client(transport=transport) as client:
            dex_activity.run(["UNI"], client, day, lambda _: None, now=now, universe_counts={"UNI": 1})

    pts = registry.rolling_points("dex_activity", "UNI", start_day + timedelta(days=10))
    assert len(pts) == 10


def test_summary_line_is_fixed_tokens_only(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import dex_activity

    _approved_dex(tmp_path, monkeypatch)
    _write_approved_contracts({"UNI": [("ethereum", "0xUniAddr")]})
    transport = httpx.MockTransport(
        lambda req: httpx.Response(200, json=[_pair("ethereum", "0xp1", "0xUniAddr", 10, 5)], headers={"content-type": "application/json"})
    )
    with httpx.Client(transport=transport) as client:
        line = dex_activity.run(["UNI"], client, date(2026, 12, 15), lambda _: None, universe_counts={"UNI": 1})

    assert SUMMARY_RE.fullmatch(line), line
    assert line.endswith("proposal=none")


def test_partial_on_budget(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import dex_activity

    _approved_dex(tmp_path, monkeypatch)
    _write_approved_contracts({"UNI": [("ethereum", "0xUniAddr")]})
    ticks = iter([0.0, 200.0])  # exceeds 180s budget
    calls = []
    transport = httpx.MockTransport(lambda req: (calls.append(req.url), httpx.Response(200, json=[]))[1])
    with httpx.Client(transport=transport) as client:
        line = dex_activity.run(["UNI"], client, date(2026, 12, 15), lambda _: None, monotonic=lambda: next(ticks, 200.0), universe_counts={"UNI": 1})

    assert SUMMARY_RE.fullmatch(line), line
    assert line.startswith("partial ")
    assert "stopped=budget" in line
    assert calls == []


def test_halted_source_skips_without_a_request(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import dex_activity

    _approved_dex(tmp_path, monkeypatch)
    _write_approved_contracts({"UNI": [("ethereum", "0xUniAddr")]})
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    source_halt.halt("dex_activity", now=now, reason="http-429")
    calls = []
    transport = httpx.MockTransport(lambda req: (calls.append(req.url), httpx.Response(200, json=[]))[1])
    with httpx.Client(transport=transport) as client:
        line = dex_activity.run(["UNI"], client, date(2026, 12, 15), lambda _: None, now=now, universe_counts={"UNI": 1})

    assert SUMMARY_RE.fullmatch(line), line
    assert line.startswith("skipped ")
    assert calls == []


def test_run_refuses_when_universe_counts_is_none(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import dex_activity

    _approved_dex(tmp_path, monkeypatch)
    _write_approved_contracts({"UNI": [("ethereum", "0xUniAddr")]})
    calls = []
    transport = httpx.MockTransport(lambda req: (calls.append(req.url), httpx.Response(200, json=[]))[1])
    with httpx.Client(transport=transport) as client:
        line = dex_activity.run(["UNI"], client, date(2026, 12, 15), lambda _: None)
    assert line.startswith("skipped ")
    assert calls == []


def test_partial_fetch_failure_on_multi_chain_coin_writes_nothing(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import dex_activity

    _approved_dex(tmp_path, monkeypatch)
    _write_approved_contracts({"UNI": [("ethereum", "0xUniEth"), ("arbitrum-one", "0xUniArb")]})

    def handler(req: httpx.Request) -> httpx.Response:
        if "/ethereum/" in req.url.path:
            return httpx.Response(200, json=[_pair("ethereum", "0xp1", "0xUniEth", 30, 10)], headers={"content-type": "application/json"})
        return httpx.Response(500, text="server error")

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        line = dex_activity.run(["UNI"], client, date(2026, 12, 15), lambda _: None, universe_counts={"UNI": 1})
    assert "coins=0/1" in line
    assert store.read_points("dex_activity", "UNI") == []


def test_pools_capped_is_checked_per_response_not_merged(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import dex_activity

    _approved_dex(tmp_path, monkeypatch)
    _write_approved_contracts({"UNI": [("ethereum", "0xUniEth1"), ("ethereum", "0xUniEth2")]})

    def handler(req: httpx.Request) -> httpx.Response:
        if "0xUniEth1" in req.url.path:
            return httpx.Response(200, json=[_pair("ethereum", f"0xp1_{i}", "0xUniEth1", 2, 1) for i in range(18)], headers={"content-type": "application/json"})
        if "0xUniEth2" in req.url.path:
            return httpx.Response(200, json=[_pair("ethereum", f"0xp2_{i}", "0xUniEth2", 2, 1) for i in range(18)], headers={"content-type": "application/json"})
        return httpx.Response(200, json=[], headers={"content-type": "application/json"})

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        dex_activity.run(["UNI"], client, date(2026, 12, 15), lambda _: None, universe_counts={"UNI": 1})
    ev = web_evidence.read_rows("dex_activity", "UNI")[date(2026, 12, 14)]
    assert ev.extra["pools"] == 36
    assert ev.extra["pools_capped"] is False
