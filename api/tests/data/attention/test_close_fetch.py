"""WP8 Step 79: Tier 3 close_fetch spot-only fallback and validation tests (AC-6, AC-13, Pin 4)."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

import httpx
import pandas as pd
import pytest

from api.data import cache
from api.data.attention import close_archive, store, tradeable_markets as tm, web_evidence
from api.data.attention.ledger_pacer import LedgerPacer, LedgerRefused
from api.data.pair_trading import budget
from api.tests.network_guard import deny_network

TODAY = date(2026, 12, 14)
YESTERDAY = TODAY - timedelta(days=1)
NOW = datetime(2026, 12, 14, 7, 40, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _write_venue_file(venue: str, day: date, markets: list[dict], *, status: str = "ok") -> None:
    p = cache.cache_root().joinpath(*tm.MARKETS_DIR, venue, f"{day.isoformat()}.json")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        json.dumps({"venue": venue, "as_of": day.isoformat(), "status": status, "markets": markets}),
        encoding="utf-8",
    )


def _binance_kline(day: date, close: float) -> list:
    ts_ms = int(datetime(day.year, day.month, day.day, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
    return [ts_ms, str(close), str(close), str(close), str(close), "100", ts_ms + 86399999, "1000", 10, "50", "500", "0"]


def _bybit_kline(day: date, close: float) -> list:
    ts_ms = int(datetime(day.year, day.month, day.day, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
    return [str(ts_ms), str(close), str(close), str(close), str(close), "100", "1000"]


def test_fetch_only_for_symbols_listed_as_spot_on_the_venue_by_slice_b_lists(isolated_cache, monkeypatch):
    from api.data.attention import close_fetch

    _write_venue_file("binance", TODAY, [{"symbol": "AAA", "kind": "spot", "volume_24h": 1e6}])
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(str(req.url))
        return httpx.Response(200, json=[_binance_kline(YESTERDAY, 10.0)])

    monkeypatch.setattr(close_fetch, "_make_pacer", lambda key, weight: None)
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        out_a = close_fetch.fetch_missing_closes("AAA", TODAY, [YESTERDAY], {}, client=client, universe_counts={"AAA": 1})
        out_b = close_fetch.fetch_missing_closes("BBB", TODAY, [YESTERDAY], {}, client=client, universe_counts={"BBB": 1})
    assert out_a == {YESTERDAY: (10.0, "binance-spot:USDT")}
    assert out_b == {}
    assert len(seen) == 1


def test_spot_reader_filters_kind_spot_in_the_raw_venue_files(isolated_cache):
    from api.data.attention import close_fetch

    _write_venue_file(
        "binance",
        TODAY,
        [
            {"symbol": "AAA", "kind": "spot", "volume_24h": 1e5},
            {"symbol": "BBB", "kind": "perp", "volume_24h": 1e5},
            {"symbol": "CCC", "kind": "perp", "volume_24h": 1e5},
        ],
    )
    _write_venue_file("hyperliquid", TODAY, [{"symbol": "AAA", "kind": "perp", "volume_24h": 1e5}])
    _write_venue_file("bybit", TODAY - timedelta(days=tm.STALE_AFTER_DAYS + 2), [{"symbol": "DDD", "kind": "spot", "volume_24h": 1e5}])

    assert close_fetch.venue_spot_symbols("binance", TODAY) == frozenset({"AAA"})
    assert close_fetch.venue_spot_symbols("hyperliquid", TODAY) == frozenset()
    assert close_fetch.venue_spot_symbols("bybit", TODAY) == frozenset()

    _write_venue_file("binance", TODAY, [{"symbol": "AAA", "kind": "spot", "volume_24h": 1e5}], status="failed")
    assert close_fetch.venue_spot_symbols("binance", TODAY) == frozenset()


def test_perp_only_coin_gets_no_fetch(isolated_cache, monkeypatch):
    from api.data.attention import close_fetch

    _write_venue_file("binance", TODAY, [{"symbol": "PERP", "kind": "perp", "volume_24h": 1e6}])
    _write_venue_file("bybit", TODAY, [{"symbol": "PERP", "kind": "perp", "volume_24h": 1e6}])
    calls = 0

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json=[])

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        out = close_fetch.fetch_missing_closes("PERP", TODAY, [YESTERDAY], {}, client=client, universe_counts={"PERP": 1})
    assert out == {}
    assert calls == 0


def test_non_unique_symbol_in_the_universe_gets_no_tier_3_close(isolated_cache, monkeypatch):
    from api.data.attention import close_fetch

    _write_venue_file("binance", TODAY, [{"symbol": "DUP", "kind": "spot", "volume_24h": 1e6}])
    calls = 0

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json=[_binance_kline(YESTERDAY, 10.0)])

    notes: list[str] = []
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        out = close_fetch.fetch_missing_closes(
            "DUP", TODAY, [YESTERDAY], {}, client=client, universe_counts={"DUP": 2}, notes=notes
        )
    assert out == {}
    assert calls == 0
    assert any("unique" in n.lower() for n in notes)


def test_fetch_agrees_within_2_percent_on_overlapping_days_is_accepted(isolated_cache, monkeypatch):
    from api.data.attention import close_fetch

    _write_venue_file("binance", TODAY, [{"symbol": "AAA", "kind": "spot", "volume_24h": 1e6}])
    d_ov = YESTERDAY - timedelta(days=1)
    monkeypatch.setattr(close_fetch, "_make_pacer", lambda key, weight: None)

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[_binance_kline(d_ov, 101.5), _binance_kline(YESTERDAY, 102.0)])

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        out = close_fetch.fetch_missing_closes("AAA", TODAY, [YESTERDAY], {d_ov: 100.0}, client=client, universe_counts={"AAA": 1})
    assert out == {YESTERDAY: (102.0, "binance-spot:USDT")}


def test_fetch_disagreeing_over_2_percent_on_any_overlapping_day_gives_no_tier_3_close_and_a_note(isolated_cache, monkeypatch):
    from api.data.attention import close_fetch

    _write_venue_file("binance", TODAY, [{"symbol": "AAA", "kind": "spot", "volume_24h": 1e6}])
    d_ov = YESTERDAY - timedelta(days=1)
    monkeypatch.setattr(close_fetch, "_make_pacer", lambda key, weight: None)

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[_binance_kline(d_ov, 103.0), _binance_kline(YESTERDAY, 104.0)])

    notes: list[str] = []
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        out = close_fetch.fetch_missing_closes("AAA", TODAY, [YESTERDAY], {d_ov: 100.0}, client=client, universe_counts={"AAA": 1}, notes=notes)
    assert out == {}
    assert any("2%" in n or "overlap" in n.lower() for n in notes)


def test_unique_symbol_with_no_overlap_is_fetched(isolated_cache, monkeypatch):
    from api.data.attention import close_fetch

    _write_venue_file("binance", TODAY, [{"symbol": "UNI", "kind": "spot", "volume_24h": 1e6}])
    monkeypatch.setattr(close_fetch, "_make_pacer", lambda key, weight: None)

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[_binance_kline(YESTERDAY, 5.5)])

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        out = close_fetch.fetch_missing_closes("UNI", TODAY, [YESTERDAY], {}, universe_counts={"UNI": 1}, client=client)
    assert out == {YESTERDAY: (5.5, "binance-spot:USDT")}


def test_one_bad_symbol_does_not_stop_the_run(isolated_cache, monkeypatch):
    from api.data.attention import close_fetch

    _write_venue_file("binance", TODAY, [{"symbol": "BAD", "kind": "spot", "volume_24h": 1e6}, {"symbol": "GOOD", "kind": "spot", "volume_24h": 1e6}])
    monkeypatch.setattr(close_fetch, "_make_pacer", lambda key, weight: None)

    def handler(req: httpx.Request) -> httpx.Response:
        if "BADUSDT" in str(req.url):
            return httpx.Response(400, json={"code": -1121, "msg": "Invalid symbol."})
        return httpx.Response(200, json=[_binance_kline(YESTERDAY, 22.0)])

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        summary = close_archive.archive_day(TODAY, ["BAD", "GOOD"], NOW, client=client, sleep=lambda _: None, universe_counts={"BAD": 1, "GOOD": 1, "BTC": 1})
    assert store.read_points("close_1d", "BAD") == []
    assert store.read_points("close_1d", "GOOD") == [(YESTERDAY, 22.0)]
    assert summary["tiers"]["fetch"] == 1


def test_provider_at_symbol_series_is_never_read_as_the_plain_symbol(isolated_cache):
    df = pd.DataFrame([
        {
            "timestamp": datetime(YESTERDAY.year, YESTERDAY.month, YESTERDAY.day, 0, 0, tzinfo=timezone.utc),
            "open": 10.0,
            "high": 10.0,
            "low": 10.0,
            "close": 10.0,
            "volume": 100.0,
            "source": "bigone",
        }
    ])
    p = cache.ohlcv_path("PEARL@BIGONE", "1d")
    p.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_to_parquet(df, p)

    assert close_archive.from_ohlcv("PEARL", TODAY) == {}


def test_fetch_goes_through_the_host_gate_and_the_ledger(isolated_cache, monkeypatch):
    from api.data.attention import close_fetch

    _write_venue_file("binance", TODAY, [{"symbol": "AAA", "kind": "spot", "volume_24h": 1e6}])

    class _RefusingPacer:
        def wait(self, sleep):
            raise LedgerRefused("api.binance.com", "halted", 9999999999.0)

        def report(self, resp):
            pass

    monkeypatch.setattr(close_fetch, "_make_pacer", lambda key, weight: _RefusingPacer())
    calls = 0

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json=[_binance_kline(YESTERDAY, 10.0)])

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        out = close_fetch.fetch_missing_closes("AAA", TODAY, [YESTERDAY], {}, client=client, universe_counts={"AAA": 1})
    assert out == {}
    assert calls == 0


def test_binance_then_bybit_order_and_one_provider_per_row(isolated_cache, monkeypatch):
    from api.data.attention import close_fetch

    _write_venue_file("binance", TODAY, [])
    _write_venue_file("bybit", TODAY, [{"symbol": "BBB", "kind": "spot", "volume_24h": 1e6}])
    monkeypatch.setattr(close_fetch, "_make_pacer", lambda key, weight: None)

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"retCode": 0, "result": {"list": [_bybit_kline(YESTERDAY, 7.25)]}})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        out = close_fetch.fetch_missing_closes("BBB", TODAY, [YESTERDAY], {}, client=client, universe_counts={"BBB": 1})
    assert out == {YESTERDAY: (7.25, "bybit-spot:USDT")}


def test_fetch_fills_missing_days_only_and_never_overwrites(isolated_cache, monkeypatch):
    from api.data.attention import close_fetch

    _write_venue_file("binance", TODAY, [{"symbol": "AAA", "kind": "spot", "volume_24h": 1e6}])
    d_prev = YESTERDAY - timedelta(days=1)
    web_evidence.commit_point("close_1d", "AAA", d_prev, 50.0, now=NOW, method="m", backfilled=True, provider="binance-spot:USDT", positive=True)
    monkeypatch.setattr(close_fetch, "_make_pacer", lambda key, weight: None)

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[_binance_kline(d_prev, 50.5), _binance_kline(YESTERDAY, 51.0)])

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        close_archive.archive_day(TODAY, ["AAA"], NOW, client=client, sleep=lambda _: None, universe_counts={"AAA": 1, "BTC": 1})
    assert dict(store.read_points("close_1d", "AAA")) == {d_prev: 50.0, YESTERDAY: 51.0}


def test_seed_request_is_one_per_coin_with_limit_120_and_is_flagged_backfilled(isolated_cache, monkeypatch):
    from api.data.attention import close_fetch

    _write_venue_file("binance", TODAY, [{"symbol": "AAA", "kind": "spot", "volume_24h": 1e6}])
    monkeypatch.setattr(close_fetch, "_make_pacer", lambda key, weight: None)
    urls: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        urls.append(str(req.url))
        klines = [_binance_kline(YESTERDAY - timedelta(days=i), 10.0 + i) for i in range(120)]
        return httpx.Response(200, json=klines)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        close_archive.archive_day(TODAY, ["AAA"], NOW, client=client, sleep=lambda _: None, universe_counts={"AAA": 1, "BTC": 1})
    assert len(urls) == 1
    assert f"limit={close_archive.SEED_DAYS}" in urls[0]
    rows = web_evidence.read_rows("close_1d", "AAA")
    assert len(rows) == 120
    assert rows[YESTERDAY].backfilled is False
    assert all(rows[YESTERDAY - timedelta(days=i)].backfilled is True for i in range(1, 120))


def test_429_stops_the_fetch_and_leaves_rows_missing_not_zero(isolated_cache, monkeypatch):
    from api.data.attention import close_fetch

    _write_venue_file("binance", TODAY, [{"symbol": "AAA", "kind": "spot", "volume_24h": 1e6}])
    monkeypatch.setattr(close_fetch, "_make_pacer", lambda key, weight: None)

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(429)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        out = close_fetch.fetch_missing_closes("AAA", TODAY, [YESTERDAY], {}, client=client, universe_counts={"AAA": 1})
    assert out == {}


def test_open_bar_is_dropped(isolated_cache, monkeypatch):
    from api.data.attention import close_fetch

    _write_venue_file("binance", TODAY, [{"symbol": "AAA", "kind": "spot", "volume_24h": 1e6}])
    monkeypatch.setattr(close_fetch, "_make_pacer", lambda key, weight: None)

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[_binance_kline(YESTERDAY, 10.0), _binance_kline(TODAY, 11.0)])

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        out = close_fetch.fetch_missing_closes("AAA", TODAY, [YESTERDAY, TODAY], {}, client=client, universe_counts={"AAA": 1})
    assert TODAY not in out
    assert out == {YESTERDAY: (10.0, "binance-spot:USDT")}


def test_fetch_disabled_constant_makes_no_request(isolated_cache, monkeypatch):
    _write_venue_file("binance", TODAY, [{"symbol": "AAA", "kind": "spot", "volume_24h": 1e6}])
    monkeypatch.setattr(close_archive, "FETCH_ENABLED", False)
    calls = 0

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json=[_binance_kline(YESTERDAY, 10.0)])

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        close_archive.archive_day(TODAY, ["AAA"], NOW, client=client, sleep=lambda _: None, universe_counts={"AAA": 1, "BTC": 1})
    assert calls == 0


def test_no_key_header_or_secret_is_sent(isolated_cache, monkeypatch):
    from api.data.attention import close_fetch

    _write_venue_file("binance", TODAY, [{"symbol": "AAA", "kind": "spot", "volume_24h": 1e6}])
    monkeypatch.setattr(close_fetch, "_make_pacer", lambda key, weight: None)
    seen_headers: list[dict] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen_headers.append(dict(req.headers))
        return httpx.Response(200, json=[_binance_kline(YESTERDAY, 10.0)])

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        close_fetch.fetch_missing_closes("AAA", TODAY, [YESTERDAY], {}, client=client, universe_counts={"AAA": 1})
    assert len(seen_headers) == 1
    low_keys = {k.lower() for k in seen_headers[0]}
    assert not (low_keys & {"authorization", "x-mbx-api-key", "x-bapi-api-key", "api-key"})


def test_missing_universe_counts_refuses_tier_3_fetch(isolated_cache, monkeypatch):
    from api.data.attention import close_fetch

    _write_venue_file("binance", TODAY, [{"symbol": "AAA", "kind": "spot", "volume_24h": 1e6}])
    calls = 0

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json=[_binance_kline(YESTERDAY, 10.0)])

    notes: list[str] = []
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        out = close_fetch.fetch_missing_closes("AAA", TODAY, [YESTERDAY], {}, client=client, notes=notes)
    assert out == {}
    assert calls == 0
    assert any("universe_counts" in n for n in notes)


def test_network_error_skips_one_coin_and_continues_run(isolated_cache, monkeypatch):
    from api.data.attention import close_fetch

    _write_venue_file("binance", TODAY, [{"symbol": "ERR", "kind": "spot", "volume_24h": 1e6}, {"symbol": "OKC", "kind": "spot", "volume_24h": 1e6}])
    monkeypatch.setattr(close_fetch, "_make_pacer", lambda key, weight: None)

    def handler(req: httpx.Request) -> httpx.Response:
        if "ERRUSDT" in str(req.url):
            raise httpx.ConnectTimeout("timed out")
        return httpx.Response(200, json=[_binance_kline(YESTERDAY, 15.0)])

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        summary = close_archive.archive_day(TODAY, ["ERR", "OKC"], NOW, client=client, sleep=lambda _: None, universe_counts={"ERR": 1, "OKC": 1, "BTC": 1})
    assert store.read_points("close_1d", "ERR") == []
    assert store.read_points("close_1d", "OKC") == [(YESTERDAY, 15.0)]
    assert summary["tiers"]["fetch"] == 1


def test_host_gate_refusal_blocks_fetch(isolated_cache, monkeypatch):
    from api.data.attention import close_fetch
    from api.data.pair_trading import sources

    _write_venue_file("binance", TODAY, [{"symbol": "AAA", "kind": "spot", "volume_24h": 1e6}])
    monkeypatch.setattr(sources, "gated_client", lambda source_id, action, factory: None)
    calls = 0

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json=[_binance_kline(YESTERDAY, 10.0)])

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        out = close_fetch.fetch_missing_closes("AAA", TODAY, [YESTERDAY], {}, client=client, universe_counts={"AAA": 1})
    assert out == {}
    assert calls == 0


def test_single_day_fetch_uses_limit_2(isolated_cache, monkeypatch):
    from api.data.attention import close_fetch

    _write_venue_file("binance", TODAY, [{"symbol": "AAA", "kind": "spot", "volume_24h": 1e6}])
    monkeypatch.setattr(close_fetch, "_make_pacer", lambda key, weight: None)
    urls: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        urls.append(str(req.url))
        return httpx.Response(200, json=[_binance_kline(YESTERDAY, 10.0)])

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        out = close_fetch.fetch_missing_closes("AAA", TODAY, [YESTERDAY], {}, client=client, universe_counts={"AAA": 1})
    assert out == {YESTERDAY: (10.0, "binance-spot:USDT")}
    assert len(urls) == 1 and "limit=2" in urls[0]
