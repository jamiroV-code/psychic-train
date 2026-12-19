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
    clock[0] += screen.VALUE_TTL_S - 1
    _b()
    assert len(counter) == 3
    clock[0] += 2                                                                # older than the entry's limit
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


def test_a_status_write_that_changes_no_state_renews_the_source_rows_only(counter):
    """Every feed writes its status several times a minute; before 19-12-26 each write threw the figures away."""
    at = (NOW - timedelta(seconds=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    sources.record_status("binance-spot", ok=True, at=at)
    first = _b()
    later = NOW.strftime("%Y-%m-%dT%H:%M:%SZ")
    sources.record_status("binance-spot", ok=True, at=later)
    second = _b()
    assert len(counter) == 1 and second.lines == first.lines
    row = next(s for s in second.sources if s.source_id == "binance-spot")
    assert row.last_success_at == later
    fresh = sources.status_rows(total=first.sources[0].total, covered={s.source_id: s.covered for s in first.sources}, now=NOW)
    assert second.sources == fresh


def test_a_result_without_now_still_follows_every_status_write():
    calls = []
    screen.cached(("k",), ("1h",), lambda: calls.append(1))
    sources.record_status("binance-spot", ok=True, at="2026-11-18T12:00:01Z")
    screen.cached(("k",), ("1h",), lambda: calls.append(1))
    assert len(calls) == 2


def test_warm_up_fills_the_defaults_the_page_asks_for_and_one_failure_stops_nothing(monkeypatch):
    from api.analytics.pair_trading import co_movement, conditions, warm
    asked = []
    monkeypatch.setattr(conditions, "build_conditions", lambda *a, **k: asked.append("conditions"))
    monkeypatch.setattr(co_movement, "build_co_movement", lambda *a, **k: 1 / 0)
    monkeypatch.setattr(screen, "build_screen", lambda *a, **k: asked.append("screen"))
    assert warm.warm_once(NOW) == 2 and asked == ["conditions", "screen"]
