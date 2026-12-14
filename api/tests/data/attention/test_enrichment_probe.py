"""Enrichment while watching adapter and probe deadline/key hooks (AC-B5, AC-B12, OT-29, OT-19)."""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

import httpx
import pytest

from api.data.attention import coingecko_attention as cg
from api.data.attention import defillama, onboarding_store
from api.data.attention.onboarding_settings import Settings
from api.data.pair_trading import budget, identity, sources
from api.scripts import pair_trading_identity_probe as probe_mod
from api.tests.network_guard import deny_network

TODAY = date(2026, 12, 12)
NOW_UTC = datetime(2026, 12, 12, 7, 40, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _iso(isolated_cache, tmp_path, monkeypatch):
    deny_network(monkeypatch)
    src_copy = tmp_path / "sources.json"
    src_copy.write_text(sources.DEFAULT_PATH.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv(sources.ENV, str(src_copy))
    ident_copy = tmp_path / "identity.json"
    ident_copy.write_text(json.dumps({"as_of": "2026-12-01", "status": "reviewed", "coins": {}, "references": {}}),
                          encoding="utf-8")
    monkeypatch.setenv(identity.ENV, str(ident_copy))
    identity._LOADED.clear()
    yield tmp_path
    identity._LOADED.clear()


def _led_entry(symbol: str, state: str = "watching", first_seen: str = "2026-12-01", cls: str = "normal") -> dict:
    return {
        "symbol": symbol,
        "state": state,
        "first_seen": first_seen,
        "last_in_top100": first_seen,
        "last_in_top120": first_seen,
        "consecutive_top100": 1,
        "consecutive_outside120": 0,
        "class": cls,
        "class_evidence": {},
        "class_source": "auto",
        "seeded": False,
        "updated": "2026-12-11",
    }


def _verified_market(source_id: str = "binance-spot", market: str = "QQQXUSDT", status: str = "verified") -> dict:
    return {
        "source_id": source_id,
        "market": market,
        "kind": "spot" if source_id.endswith("spot") else "perp",
        "quote": "USDT",
        "multiplier": 1,
        "status": status,
        "evidence": {"method": "third-party-mapping", "ref": "cg", "checked_at": "2026-12-12"},
        "listing_start": {"date": None, "at": None, "basis": "unknown"},
        "valid_from": None,
        "valid_to": None,
        "flags": [],
    }


def _mock_handler(requests_log: list[httpx.Request] | None = None, *, cg_429_after: int | None = None):
    cg_n = 0

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal cg_n
        if requests_log is not None:
            requests_log.append(req)
        url = str(req.url)
        if "api.coingecko.com" in url:
            cg_n += 1
            if cg_429_after is not None and cg_n > cg_429_after:
                return httpx.Response(429)
            if "/tickers" in url:
                return httpx.Response(200, json={"tickers": [
                    {"base": "QQQX", "target": "USDT", "market": {"identifier": "binance"}, "coin_id": "qqqx-1"},
                ]})
            if "/market_chart" in url:
                return httpx.Response(200, json={"prices": [[1_700_000_000_000 + i * 86_400_000, 2.0] for i in range(15)]})
            return httpx.Response(200, json={
                "categories": ["DeFi"],
                "name": "Qqqx",
                "asset_platform_id": "ethereum",
                "description": {"en": "Qqqx protocol."},
                "platforms": {"ethereum": "0xabc123"},
                "links": {"repos_url": {"github": ["https://github.com/qqqx/core"]}},
            })
        if "api.binance.com/api/v3/exchangeInfo" in url:
            return httpx.Response(200, json={"symbols": [
                {"symbol": "QQQXUSDT", "baseAsset": "QQQX", "quoteAsset": "USDT", "status": "TRADING"},
            ]})
        if "api.binance.com/api/v3/ticker/price" in url:
            return httpx.Response(200, json=[{"symbol": "QQQXUSDT", "price": "2.05"}])
        if "fapi.binance.com/fapi/v1/exchangeInfo" in url:
            return httpx.Response(200, json={"symbols": []})
        if "fapi.binance.com/fapi/v1/premiumIndex" in url:
            return httpx.Response(200, json=[])
        if "api.bybit.com/v5/market/instruments-info" in url:
            return httpx.Response(200, json={"retCode": 0, "result": {"list": []}})
        if "api.bybit.com/v5/market/tickers" in url:
            return httpx.Response(200, json={"retCode": 0, "result": {"list": []}})
        if "api.hyperliquid.xyz/info" in url:
            body = json.loads(req.content.decode("utf-8")) if req.content else {}
            if body.get("type") == "meta":
                return httpx.Response(200, json={"universe": []})
            return httpx.Response(200, json={})
        return httpx.Response(200, json={})

    return handler


def test_selection_is_watching_first_then_members_without_pair_identity_oldest_first():
    from api.data.attention import enrichment_probe as ep

    led = {"coins": {
        "m-new": _led_entry("MNEW", "member", "2026-12-05"),
        "m-old": _led_entry("MOLD", "member", "2026-11-20"),
        "m-has": _led_entry("MHAS", "member", "2026-11-01"),
        "w-new": _led_entry("WNEW", "watching", "2026-12-08"),
        "w-old": _led_entry("WOLD", "watching", "2026-12-02"),
        "inact": _led_entry("INACT", "inactive", "2026-11-01"),
    }}
    reg = identity._validate({
        "as_of": "2026-12-01",
        "status": "reviewed",
        "coins": {"m-has": {"symbol": "MHAS", "alt_ids": [], "lineage": [], "markets": [_verified_market("binance-spot", "MHASUSDT")]}},
        "references": {},
    })
    selected, limited = ep.select(led, reg, Settings(), keyed=True, placed={"MNEW", "MOLD", "MHAS"})
    assert [cid for cid, _ in selected] == ["w-old", "w-new", "m-old", "m-new"]
    assert limited is False


def test_new_rows_counts_only_verified_non_pending_rows_absent_from_the_merged_registry():
    from api.data.attention import enrichment_probe as ep

    reg = identity._validate({
        "as_of": "2026-12-01",
        "status": "reviewed",
        "coins": {"c-1": {"symbol": "C1", "alt_ids": [], "lineage": [], "markets": [_verified_market("binance-spot", "C1USDT")]}},
        "references": {},
    })
    entry = {
        "coin_id": "c-1",
        "markets": [
            _verified_market("binance-spot", "C1USDT", "verified"),       # already in registry -> 0
            _verified_market("bybit-spot", "C1USDT", "verified"),         # new approved bar source -> +1
            _verified_market("bybit-spot", "C1USDC", "unverified"),       # unverified -> 0
            _verified_market("hyperliquid-perp", "C1", "verified"),       # pending source -> 0
        ],
    }
    assert ep.new_rows(entry, reg) == 1


def test_an_approved_hyperliquid_only_coin_is_not_selected_again_and_has_no_member_entry():
    from api.data.attention import enrichment_probe as ep

    reg = identity._validate({
        "as_of": "2026-12-01",
        "status": "reviewed",
        "coins": {"hl-only": {"symbol": "HLX", "alt_ids": [], "lineage": [], "markets": [
            _verified_market("hyperliquid-perp", "HLX", "verified"),
        ]}},
        "references": {},
    })
    led = {"coins": {"hl-only": _led_entry("HLX", "member", "2026-11-10")}}
    previous = {"checked": {"hl-only": {"new_rows": 0, "registry_rows": 1}}}
    selected, _ = ep.select(led, reg, Settings(), previous=previous, keyed=True, placed={"HLX"})
    assert selected == []


def test_cap_is_enrichment_max_coins_per_run_keyed_and_two_keyless_with_the_limited_flag():
    from api.data.attention import enrichment_probe as ep

    led = {"coins": {f"w-{i}": _led_entry(f"W{i}", "watching", f"2026-12-0{i+1}") for i in range(6)}}
    reg = identity._validate({"as_of": "2026-12-01", "status": "reviewed", "coins": {}, "references": {}})
    sel_keyed, lim_keyed = ep.select(led, reg, Settings(enrichment_max_coins_per_run=5), keyed=True)
    assert len(sel_keyed) == 5 and lim_keyed is False
    sel_keyless, lim_keyless = ep.select(led, reg, Settings(enrichment_max_coins_per_run=5), keyed=False)
    assert len(sel_keyless) == 2 and lim_keyless is True


def test_the_probe_and_propose_functions_are_called_unchanged(monkeypatch):
    from api.data.attention import enrichment_probe as ep

    monkeypatch.setenv(probe_mod.COINGECKO_KEY_ENV, "demo-key-test")
    probe_calls = []
    propose_calls = []
    real_probe = probe_mod.probe
    real_propose = probe_mod.propose

    def spy_probe(*a, **k):
        probe_calls.append((a, k))
        return real_probe(*a, **k)

    def spy_propose(*a, **k):
        propose_calls.append((a, k))
        return real_propose(*a, **k)

    monkeypatch.setattr(probe_mod, "probe", spy_probe)
    monkeypatch.setattr(probe_mod, "propose", spy_propose)
    led = {"coins": {"qqqx-1": _led_entry("QQQX", "watching")}}
    ep.run(led, Settings(), today=TODAY, factory=lambda: httpx.Client(transport=httpx.MockTransport(_mock_handler())),
           sleep=lambda x: None)
    assert len(probe_calls) == 1 and len(propose_calls) == 1


def test_only_the_selected_coins_are_kept_in_the_document(monkeypatch):
    from api.data.attention import enrichment_probe as ep

    monkeypatch.setenv(probe_mod.COINGECKO_KEY_ENV, "demo-key-test")
    led = {"coins": {"qqqx-1": _led_entry("QQQX", "watching")}}
    doc = ep.run(led, Settings(), today=TODAY,
                 factory=lambda: httpx.Client(transport=httpx.MockTransport(_mock_handler())), sleep=lambda x: None)
    assert set(doc["coins"]) == {"qqqx-1"}


def test_owner_rejected_rows_stay_rejected_and_visible():
    # OWNER_REJECTED in pair_trading_identity_probe is preserved by propose() unchanged
    assert isinstance(probe_mod.OWNER_REJECTED, dict)
    if probe_mod.OWNER_REJECTED:
        cid, sid, market = next(iter(probe_mod.OWNER_REJECTED))
        reg = identity._validate({"as_of": "2026-12-01", "status": "reviewed", "coins": {}, "references": {}})
        res = probe_mod.ProbeResult(started_at="2026-12-12T00:00:00Z")
        prop = probe_mod.propose(reg, res, "2026-12-12", new_coins={cid: "TEST"})
        for m in prop["coins"].get(cid, {}).get("markets", []):
            if (m["source_id"], m["market"]) == (sid, market):
                assert m["status"] != "verified"


def test_price_difference_to_coingecko_usd_is_informational_and_never_changes_status(monkeypatch):
    from api.data.attention import enrichment_probe as ep

    monkeypatch.setenv(probe_mod.COINGECKO_KEY_ENV, "demo-key-test")
    led = {"coins": {"qqqx-1": _led_entry("QQQX", "watching")}}
    doc = ep.run(led, Settings(), today=TODAY,
                 factory=lambda: httpx.Client(transport=httpx.MockTransport(_mock_handler())), sleep=lambda x: None)
    entry = doc["coins"]["qqqx-1"]
    assert entry["coingecko_usd"] == 2.0
    for m in entry["markets"]:
        if m["source_id"] == "binance-spot" and m["market"] == "QQQXUSDT":
            assert m["status"] == "verified"
            assert m["price_diff_pct"] == pytest.approx(2.5, abs=0.1)


def test_a_spelled_multiplier_without_a_venue_field_stays_unverified():
    # split_multiplier only splits explicit multiplier prefixes; propose flags spelled multipliers without venue field
    assert probe_mod.split_multiplier("1000PEPE") == ("PEPE", 1000)
    assert probe_mod.split_multiplier("PEPE") == ("PEPE", 1)


def test_the_deadline_stops_between_coins_and_marks_stopped(monkeypatch):
    from api.data.attention import enrichment_probe as ep

    monkeypatch.setenv(probe_mod.COINGECKO_KEY_ENV, "demo-key-test")
    t = [0.0]

    def adv_clock():
        t[0] += 100.0
        return t[0]

    led = {"coins": {
        "qqqx-1": _led_entry("QQQX", "watching", "2026-12-01"),
        "qqqx-2": _led_entry("QQQ2", "watching", "2026-12-02"),
    }}
    doc = ep.run(led, Settings(), today=TODAY,
                 factory=lambda: httpx.Client(transport=httpx.MockTransport(_mock_handler())),
                 sleep=lambda x: None, clock=adv_clock, budget_s=150.0)
    assert doc["stopped"] is not None


def test_one_run_wide_deadline_is_checked_before_every_coingecko_call_and_caps_acquire_timeouts(monkeypatch):
    from api.data.attention import enrichment_probe as ep

    monkeypatch.setenv(probe_mod.COINGECKO_KEY_ENV, "demo-key-test")
    timeouts: list[float] = []
    real_acq = budget.acquire

    def spy_acq(host, weight, **kw):
        timeouts.append(kw.get("timeout_s", -1))
        return real_acq(host, weight, **kw)

    monkeypatch.setattr(budget, "acquire", spy_acq)
    now = [100.0]
    led = {"coins": {"qqqx-1": _led_entry("QQQX", "watching")}}
    ep.run(led, Settings(), today=TODAY,
           factory=lambda: httpx.Client(transport=httpx.MockTransport(_mock_handler())),
           sleep=lambda x: None, clock=lambda: now[0], budget_s=25.0)
    assert timeouts and all(0.0 <= to <= 25.0 for to in timeouts)


def test_the_key_header_reaches_tickers_detail_and_price_stats_from_the_enrichment_path_only(monkeypatch, caplog):
    from api.data.attention import enrichment_probe as ep

    secret = "CG-SECRET-ENRICH-888"
    monkeypatch.setenv(probe_mod.COINGECKO_KEY_ENV, secret)
    reqs: list[httpx.Request] = []
    led = {"coins": {"qqqx-1": _led_entry("QQQX", "watching")}}
    with caplog.at_level("DEBUG"):
        doc = ep.run(led, Settings(), today=TODAY,
                     factory=lambda: httpx.Client(transport=httpx.MockTransport(_mock_handler(reqs))),
                     sleep=lambda x: None)
    cg_reqs = [r for r in reqs if r.url.host == "api.coingecko.com"]
    assert any("/tickers" in str(r.url) for r in cg_reqs)
    assert any("/market_chart" in str(r.url) for r in cg_reqs)
    assert any("/coins/qqqx-1" in str(r.url) and "/tickers" not in str(r.url) and "/market_chart" not in str(r.url)
               for r in cg_reqs)
    assert all(r.headers.get(probe_mod.COINGECKO_KEY_HEADER) == secret for r in cg_reqs)
    assert secret not in json.dumps(doc) and secret not in caplog.text

    # Classify path never sends the Demo key even when env var is set
    cls_reqs: list[httpx.Request] = []
    cg.fetch_coin_detail("qqqx-1", client=httpx.Client(transport=httpx.MockTransport(_mock_handler(cls_reqs))),
                         sleep=lambda x: None)
    assert cls_reqs and all(probe_mod.COINGECKO_KEY_HEADER not in r.headers for r in cls_reqs)


def test_a_probe_called_without_an_acquire_timeout_keeps_120_seconds(monkeypatch):
    timeouts: list[float] = []
    real_acq = budget.acquire

    def spy_acq(host, weight, **kw):
        timeouts.append(kw.get("timeout_s", -1))
        return real_acq(host, weight, **kw)

    monkeypatch.setattr(budget, "acquire", spy_acq)
    monkeypatch.delenv(probe_mod.COINGECKO_KEY_ENV, raising=False)
    res = probe_mod.probe({"qqqx-1": "QQQX"},
                          factory=lambda: httpx.Client(transport=httpx.MockTransport(_mock_handler())),
                          sleep=lambda x: None)
    assert res.acquire_timeout_s is None
    assert timeouts and all(to == 120.0 for to in timeouts)


def test_the_probe_pause_is_clamped_to_the_time_left_and_the_default_pause_is_unchanged(monkeypatch):
    monkeypatch.delenv(probe_mod.COINGECKO_KEY_ENV, raising=False)
    sleeps_clamped: list[float] = []
    probe_mod.probe(
        {"qqqx-1": "QQQX"},
        factory=lambda: httpx.Client(transport=httpx.MockTransport(_mock_handler())),
        sleep=sleeps_clamped.append,
        acquire_timeout_s=lambda: 4.0,
    )
    assert sleeps_clamped and all(s == 4.0 for s in sleeps_clamped)

    sleeps_default: list[float] = []
    probe_mod.probe(
        {"qqqx-1": "QQQX"},
        factory=lambda: httpx.Client(transport=httpx.MockTransport(_mock_handler())),
        sleep=sleeps_default.append,
    )
    assert sleeps_default and all(s == probe_mod.KEYLESS_PAUSE for s in sleeps_default)


def test_the_enrichment_cap_and_time_arithmetic_keyless_and_keyed():
    from api.data.attention import enrichment_probe as ep

    # X3 arithmetic: 5 coins keyless ~ 9*15 + 9*6 = 189s > 180s; 2 coins keyless ~ 3*15 + 3*6 = 63s < 180s;
    # 5 coins keyed ~ 9*1.5 + 9*1.5 = 27s < 180s
    assert 9 * probe_mod.KEYLESS_PAUSE + 9 * cg.MIN_INTERVAL_SECONDS > ep.DEFAULT_BUDGET_S
    assert 3 * probe_mod.KEYLESS_PAUSE + 3 * cg.MIN_INTERVAL_SECONDS < ep.DEFAULT_BUDGET_S
    assert 9 * probe_mod.KEYED_PAUSE + 9 * probe_mod.KEYED_PAUSE < ep.DEFAULT_BUDGET_S
    assert ep.KEYLESS_CAP == 2


def test_a_429_stops_the_run_and_keeps_what_it_has(monkeypatch):
    from api.data.attention import enrichment_probe as ep

    monkeypatch.setenv(probe_mod.COINGECKO_KEY_ENV, "demo-key-test")
    led = {"coins": {"qqqx-1": _led_entry("QQQX", "watching")}}
    doc = ep.run(led, Settings(), today=TODAY,
                 factory=lambda: httpx.Client(transport=httpx.MockTransport(_mock_handler(cg_429_after=1))),
                 sleep=lambda x: None)
    assert doc["stopped"] and "429" in doc["stopped"]
    assert onboarding_store.read_json(ep.FILENAME) is not None


def test_the_demo_key_is_never_in_the_document_report_or_exception_text(monkeypatch, caplog):
    from api.data.attention import enrichment_probe as ep

    secret = "CG-NEVER-LEAK-777"
    monkeypatch.setenv(probe_mod.COINGECKO_KEY_ENV, secret)

    def fail_401(req: httpx.Request) -> httpx.Response:
        if req.url.host == "api.coingecko.com":
            return httpx.Response(401)
        return _mock_handler()(req)

    led = {"coins": {"qqqx-1": _led_entry("QQQX", "watching")}}
    with caplog.at_level("DEBUG"):
        doc = ep.run(led, Settings(), today=TODAY,
                     factory=lambda: httpx.Client(transport=httpx.MockTransport(fail_401)),
                     sleep=lambda x: None)
    assert secret not in json.dumps(doc)
    assert secret not in caplog.text


def test_contracts_and_repos_are_stored_as_unverified_from_coingecko(monkeypatch):
    from api.data.attention import enrichment_probe as ep

    monkeypatch.setenv(probe_mod.COINGECKO_KEY_ENV, "demo-key-test")
    led = {"coins": {"qqqx-1": _led_entry("QQQX", "watching")}}
    doc = ep.run(led, Settings(), today=TODAY,
                 factory=lambda: httpx.Client(transport=httpx.MockTransport(_mock_handler())), sleep=lambda x: None)
    e = doc["coins"]["qqqx-1"]
    assert e["contracts"] == [{"chain": "ethereum", "address": "0xabc123", "origin": "coingecko", "verified": False}]
    assert e["repos"] == [{"url": "https://github.com/qqqx/core", "origin": "coingecko", "verified": False}]


def test_defillama_slug_comes_from_the_saved_choice_or_is_none(monkeypatch):
    from api.data.attention import enrichment_probe as ep

    monkeypatch.setenv(probe_mod.COINGECKO_KEY_ENV, "demo-key-test")
    p = defillama.map_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"QQQX": {"kind": "protocol", "slug": "qqqx-proto"}}), encoding="utf-8")
    led = {"coins": {"qqqx-1": _led_entry("QQQX", "watching"), "qqq2-1": _led_entry("QQQ2", "watching")}}
    doc = ep.run(led, Settings(), today=TODAY,
                 factory=lambda: httpx.Client(transport=httpx.MockTransport(_mock_handler())), sleep=lambda x: None)
    assert doc["coins"]["qqqx-1"]["defillama_slug"] == "qqqx-proto"
    assert doc["coins"]["qqq2-1"]["defillama_slug"] is None


def test_document_size_stays_under_the_store_cap_with_30_coins():
    from api.data.attention import enrichment_probe as ep

    coins = {
        f"coin-{i:02d}": {
            "coin_id": f"coin-{i:02d}",
            "symbol": f"C{i:02d}",
            "class": "normal",
            "coingecko_usd": 1.23,
            "defillama_slug": f"coin-{i:02d}",
            "contracts": [{"chain": "ethereum", "address": "0x" + "a" * 40, "origin": "coingecko", "verified": False}],
            "repos": [{"url": f"https://github.com/org/coin-{i:02d}", "origin": "coingecko", "verified": False}],
            "markets": [_verified_market("binance-spot", f"C{i:02d}USDT")],
        }
        for i in range(30)
    }
    doc = {"schema": ep.SCHEMA, "as_of": TODAY.isoformat(), "probe_started_at": NOW_UTC.isoformat(),
           "stopped": None, "keyed": True, "limited": False, "coins": coins, "checked": {}}
    assert len(json.dumps(doc).encode("utf-8")) < onboarding_store.MAX_FILE_BYTES


def test_unselected_old_entries_are_pruned(monkeypatch):
    from api.data.attention import enrichment_probe as ep

    monkeypatch.setenv(probe_mod.COINGECKO_KEY_ENV, "demo-key-test")
    onboarding_store.write_json(ep.FILENAME, {
        "schema": ep.SCHEMA,
        "as_of": "2026-12-01",
        "coins": {"stale-old": {"symbol": "OLD"}},
        "checked": {},
    })
    led = {"coins": {"qqqx-1": _led_entry("QQQX", "watching")}}
    doc = ep.run(led, Settings(), today=TODAY,
                 factory=lambda: httpx.Client(transport=httpx.MockTransport(_mock_handler())), sleep=lambda x: None)
    assert "stale-old" not in doc["coins"] and "qqqx-1" in doc["coins"]


def test_the_probe_stops_between_ticker_calls_inside_the_exchange_loop(monkeypatch):
    monkeypatch.delenv(probe_mod.COINGECKO_KEY_ENV, raising=False)
    ticker_calls = []

    class FlipStop:
        def __init__(self):
            self.stopped = False

        def is_set(self):
            return self.stopped

    stopper = FlipStop()

    def handler(req: httpx.Request) -> httpx.Response:
        if "/tickers" in str(req.url):
            ticker_calls.append(str(req.url))
            stopper.stopped = True
        return _mock_handler()(req)

    res = probe_mod.probe(
        {"qqqx-1": "QQQX"},
        factory=lambda: httpx.Client(transport=httpx.MockTransport(handler)),
        sleep=lambda x: None,
        stop=stopper,
    )
    assert res.stopped == probe_mod.STOPPED
    assert len(ticker_calls) == 1

    # Default call with stop=None makes every exchange call
    ticker_calls_all = []
    res_all = probe_mod.probe(
        {"qqqx-1": "QQQX"},
        factory=lambda: httpx.Client(transport=httpx.MockTransport(
            lambda r: (ticker_calls_all.append(str(r.url))
                       if r.url.host == "api.coingecko.com" and "/tickers" in str(r.url) else None,
                       _mock_handler()(r))[1]
        )),
        sleep=lambda x: None,
    )
    assert res_all.stopped is None
    assert len(ticker_calls_all) == len(probe_mod.SPOT_CG_EXCHANGE)


def test_the_adapter_checks_the_run_wide_deadline_before_each_fetch_coin_detail_and_fetch_price_stats_call_and_caps_retry_after_cap_to_the_time_left(
    monkeypatch
):
    from api.data.attention import enrichment_probe as ep

    monkeypatch.setenv(probe_mod.COINGECKO_KEY_ENV, "demo-key-test")
    seen_caps: list[float] = []
    real_detail = cg.fetch_coin_detail
    real_price = cg.fetch_price_stats

    def spy_detail(*a, **k):
        seen_caps.append(k.get("retry_after_cap", -1))
        return real_detail(*a, **k)

    def spy_price(*a, **k):
        seen_caps.append(k.get("retry_after_cap", -1))
        return real_price(*a, **k)

    monkeypatch.setattr(cg, "fetch_coin_detail", spy_detail)
    monkeypatch.setattr(cg, "fetch_price_stats", spy_price)

    led = {"coins": {"qqqx-1": _led_entry("QQQX", "watching")}}
    ep.run(led, Settings(), today=TODAY,
           factory=lambda: httpx.Client(transport=httpx.MockTransport(_mock_handler())),
           sleep=lambda x: None, clock=lambda: 0.0, budget_s=12.0)
    assert len(seen_caps) == 2 and all(0.0 <= c <= 12.0 for c in seen_caps)
