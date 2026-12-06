"""Result cache of the Screen endpoints (Phase 03 Step P3, PVL F1-5)."""
from __future__ import annotations

import threading
from datetime import timedelta

import pytest

from api.analytics.pair_trading import screen
from api.data.pair_trading import bar_store, sources
from api.tests.pair_trading.fixtures.bars.helpers import install
from api.tests.pair_trading.test_screen_golden import NOW, registry, universe, write_fixture


@pytest.fixture(autouse=True)
def _fixture(tmp_path, monkeypatch, isolated_cache):
    screen.clear_cache()
    install(tmp_path, monkeypatch, registry=registry())
    write_fixture()
    yield
    screen.clear_cache()


@pytest.fixture
def counter(monkeypatch):
    calls = []
    real = screen._compute

    def counting(*a, **k):
        calls.append(1)
        return real(*a, **k)

    monkeypatch.setattr(screen, "_compute", counting)
    return calls


def _b(now=NOW, **kw):
    return screen.build_screen("day", "1h", "usd", [], now, universe=universe(), **kw)


def test_cache_reuse_token_and_isolation(counter, monkeypatch):
    first = _b()
    assert _b(NOW + timedelta(minutes=20)) is first and len(counter) == 1       # same bar boundary
    _b(NOW + timedelta(minutes=31))                                              # next 1h bar closed
    assert len(counter) == 2
    clock = [1000.0]
    monkeypatch.setattr(screen, "_clock", lambda: clock[0])
    screen.clear_cache()
    _b()
    clock[0] += 299
    _b()
    assert len(counter) == 3
    clock[0] += 2                                                                # older than 300 s
    _b()
    assert len(counter) == 4


def test_a_written_bar_and_a_status_change_show_inside_one_boundary(counter):
    before = _b()
    row = [r for r in bar_store._read_files(sorted(bar_store.series_dir(
        "aaa-fixture", "binance-spot", "AAAUSD", "1h").glob("*.parquet"))).to_dict("records")][-1]
    row["close"] = 30.0
    bar_store.write_bars("aaa-fixture", "binance-spot", "AAAUSD", "1h", [row], now=NOW)
    after = _b()
    assert len(counter) == 2 and after is not before
    line = next(x for x in after.lines if x.coin_id == "aaa-fixture")
    assert line.values[-1] == pytest.approx(30 / 20 - 1)
    sources.record_status("binance-spot", ok=False, at="2026-11-18T12:10:00Z", reason="HTTP 500")
    third = _b()
    assert len(counter) == 3
    assert next(x for x in third.lines if x.coin_id == "aaa-fixture").state == "source-unavailable"


def test_two_concurrent_first_calls_compute_once(counter):
    out, barrier = [], threading.Barrier(2)

    def call():
        barrier.wait()
        out.append(_b())

    ts = [threading.Thread(target=call) for _ in range(2)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert len(counter) == 1 and out[0] is out[1]


def test_at_most_sixteen_entries(counter):
    for i in range(20):
        screen.build_screen(f"bars:{i + 1}", "1h", "usd", [], NOW, universe=universe())
    assert len(screen._entries) == screen.CACHE_MAX and len(screen._locks) <= screen.CACHE_MAX + 1
