"""WP0b tests: `_run_close_archive` uses `_universe_counts()` so missing/duplicate snapshots never fetch tier 3."""

from __future__ import annotations

import json
from datetime import date

import httpx
import pytest

from api.data import cache
from api.data.attention import close_archive, tradeable_markets as tm
from api.scripts import refresh_attention
from api.tests.network_guard import deny_network
from api.tests.p1b_support import approve_rows, counted_client, p1b_env, write_universe  # noqa: F401

pytestmark = pytest.mark.usefixtures("p1b_env")


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _write_venue_file(venue: str, today: date, markets: list[dict]) -> None:
    vdir = cache.cache_root().joinpath(*tm.MARKETS_DIR, venue)
    vdir.mkdir(parents=True, exist_ok=True)
    doc = {"venue": venue, "as_of": today.isoformat(), "status": "ok", "markets": markets}
    (vdir / f"{today.isoformat()}.json").write_text(json.dumps(doc), encoding="utf-8")


def _kline_handler(req: httpx.Request) -> httpx.Response:
    if req.url.host == "api.binance.com":
        return httpx.Response(
            200,
            json=[[1797206400000, "1", "2", "1", "1.5", "100"]],
            headers={"content-type": "application/json"},
        )
    return httpx.Response(200, json=[], headers={"content-type": "application/json"})


def test_missing_snapshot_makes_no_tier3_request_through_main(tmp_path, monkeypatch, capsys):
    today = date(2026, 12, 15)
    approve_rows(tmp_path, monkeypatch, ["binance-spot"], status="approved", collect=True)
    _write_venue_file("binance", today, [{"symbol": "AAA", "kind": "spot", "volume_24h": 1e6}])

    client, calls = counted_client(_kline_handler)
    orig_client_cls = httpx.Client
    monkeypatch.setattr("api.data.attention.close_fetch.httpx.Client", lambda *a, **kw: client)
    monkeypatch.setattr(close_archive, "scored_symbols", lambda *a, **kw: ["AAA"])

    rc = refresh_attention.main(["--sources", "close_archive", "--symbols", "AAA"], client=client, today=today, sleep=lambda _: None)
    assert rc == 0
    out = capsys.readouterr().out
    assert "close_archive: written" in out
    assert calls == []
    orig_client_cls  # silence unused


def test_duplicate_ticker_is_never_fetched_through_main(tmp_path, monkeypatch, capsys):
    today = date(2026, 12, 15)
    approve_rows(tmp_path, monkeypatch, ["binance-spot"], status="approved", collect=True)
    _write_venue_file("binance", today, [{"symbol": "AAA", "kind": "spot", "volume_24h": 1e6}])
    write_universe([{"id": "aaa-1", "symbol": "AAA"}, {"id": "aaa-2", "symbol": "AAA"}], day=today)

    client, calls = counted_client(_kline_handler)
    monkeypatch.setattr("api.data.attention.close_fetch.httpx.Client", lambda *a, **kw: client)
    monkeypatch.setattr(close_archive, "scored_symbols", lambda *a, **kw: ["AAA"])

    rc = refresh_attention.main(["--sources", "close_archive", "--symbols", "AAA"], client=client, today=today, sleep=lambda _: None)
    assert rc == 0
    capsys.readouterr()
    assert calls == []


def test_unique_ticker_still_reaches_tier3(tmp_path, monkeypatch, capsys):
    today = date(2026, 12, 15)
    approve_rows(tmp_path, monkeypatch, ["binance-spot"], status="approved", collect=True)
    _write_venue_file("binance", today, [{"symbol": "AAA", "kind": "spot", "volume_24h": 1e6}])
    write_universe([{"id": "aaa-1", "symbol": "AAA"}], day=today)

    real_client = httpx.Client
    calls: list[httpx.Request] = []

    def _mk(*a, **kw):
        def h(req: httpx.Request) -> httpx.Response:
            calls.append(req)
            return _kline_handler(req)
        return real_client(transport=httpx.MockTransport(h))

    monkeypatch.setattr("api.data.attention.close_fetch.httpx.Client", _mk)
    monkeypatch.setattr(close_archive, "scored_symbols", lambda *a, **kw: ["AAA"])

    client = real_client(transport=httpx.MockTransport(_kline_handler))
    with client:
        rc = refresh_attention.main(["--sources", "close_archive", "--symbols", "AAA"], client=client, today=today, sleep=lambda _: None)
    assert rc == 0
    capsys.readouterr()
    assert len(calls) == 1
