"""Screen states (Phase 03 Step B8; REF 8.4 late start versus anchor not covered, breaks, AC-5, AC-20)."""
from __future__ import annotations

import shutil
from datetime import timedelta

import pandas as pd
import pytest

from api.analytics.pair_trading import screen
from api.data.pair_trading import bar_store, sources
from api.tests.pair_trading.fixtures.bars.helpers import _m, install
from api.tests.pair_trading.test_screen_golden import (DAY, NOW, START, WEEK, H, N, registry, rows, universe, write,
                                                       write_fixture)

EXTRA = {  # coin -> (listing date, at, basis, first bar)
    "ddd-fixture": ("2026-11-17", None, "venue-onboard-field", "2026-11-17T08:00"),     # late listing (week)
    "eee-fixture": ("2026-11-18", None, "venue-onboard-field", "2026-11-18T08:00"),     # same date, day anchor
    "fff-fixture": ("2026-11-17", "2026-11-17T11:30:00Z", "venue-onboard-field", "2026-11-17T12:00"),
    "ggg-fixture": (None, None, "unknown", "2026-11-17T08:00"),                           # listing unknown
    "hhh-fixture": ("2026-10-01", None, "venue-onboard-field", "2026-11-17T08:00"),     # store began later
    "iii-fixture": ("2026-11-17", None, "venue-onboard-field", "2026-11-17T12:00"),     # mid-day, date only
    "jjj-fixture": ("2026-11-17", "2026-11-17T09:00:00Z", "venue-onboard-field", "2026-11-17T12:00"),  # at before
}
SYM = {c: c[:3].upper() for c in EXTRA} | {"unverified-fixture": "UNV", "nomarket-fixture": "NMX",
                                           "quiet-fixture": "QTX"}
ALL = ("bitcoin", "aaa-fixture", "bbb-fixture", "ccc-fixture", *EXTRA, "unverified-fixture", "nomarket-fixture",
       "quiet-fixture")
CUSTOM = "2026-11-17T10:00:00Z"


def _extra_registry() -> dict:
    out = {}
    for cid, (d, at, basis, _) in EXTRA.items():
        m = _m("binance-spot", f"{SYM[cid]}USD", "USD")
        m["listing_start"] = {"date": d, "at": at, "basis": basis}
        out[cid] = {"symbol": SYM[cid], "alt_ids": [], "lineage": [], "markets": [m]}
    out["unverified-fixture"] = {"symbol": "UNV", "alt_ids": [], "lineage": [], "markets": [
        _m("binance-spot", "UNVUSDT", "USDT", status="unverified")]}
    out["nomarket-fixture"] = {"symbol": "NMX", "alt_ids": [], "lineage": [], "markets": []}
    out["quiet-fixture"] = {"symbol": "QTX", "alt_ids": [], "lineage": [], "markets": [
        _m("binance-spot", "QTXUSDT", "USDT")]}
    return out


def _setup(tmp_path, monkeypatch, skip=None):
    install(tmp_path, monkeypatch, registry=registry(_extra_registry()))
    write_fixture(skip=skip)
    for cid, (*_, first) in EXTRA.items():
        f = pd.Timestamp(first, tz="UTC")
        n = int((START + N * H - f) / H)
        data = rows(cid, {f: 2.0}, 2.5, 2.2, n=n, start=f)
        for r in data:
            r["market"] = f"{SYM[cid]}USD"
        write(cid, data, ("binance-spot", f"{SYM[cid]}USD", "USD"))


@pytest.fixture(autouse=True)
def _clean(isolated_cache):
    screen.clear_cache()
    yield
    screen.clear_cache()


def _u():
    return universe(ALL, SYM)


def _line(r, cid):
    return next(x for x in r.lines if x.coin_id == cid)


def _idx(r, t: str) -> int:
    return r.times.index(pd.Timestamp(t, tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ"))


def test_breaks_states_and_btc_zero_line(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, skip={"aaa-fixture": {N - 10, N - 9}})
    r = screen.build_screen("week", "1h", "usd", [], NOW, universe=_u())
    d = _line(r, "ddd-fixture")
    k = _idx(r, "2026-11-17T08:00")
    assert d.state == "ok" and d.own_start.date == "2026-11-17"
    assert all(v is None for v in d.values[:k]) and d.values[k] == 0
    assert d.values[-1] == pytest.approx(2.5 / 2.0 - 1)                       # +25.000%
    # every coin listed after 16 Nov with bars within a day of listing is a late start at the week anchor
    assert [x.coin_id for x in r.own_start_list] == ["ddd-fixture", "eee-fixture", "fff-fixture", "iii-fixture",
                                                     "jjj-fixture"]
    ddd = r.own_start_list[0]
    assert ddd.own_start_date == "2026-11-17" and ddd.note == "started-after-anchor"
    assert "ddd-fixture" not in [x.coin_id for x in r.list_]
    for cid in ("ggg-fixture", "hhh-fixture"):
        line = _line(r, cid)
        assert line.state == "anchor-not-covered" and line.own_start is None
        assert all(v is None for v in line.values) and line.first_bar == "2026-11-17T08:00:00Z"
    assert _line(r, "unverified-fixture").state == "identity-unverified"
    assert _line(r, "nomarket-fixture").state == "no-market-data-source"
    assert _line(r, "quiet-fixture").state == "not-collected-yet"
    a = _line(r, "aaa-fixture")
    nulls = [i for i, v in enumerate(a.values) if v is None]
    assert len(nulls) == 2 and a.values[nulls[0] - 1] is not None and a.values[nulls[-1] + 1] is not None
    for line in r.lines:                                                        # no 0 except the anchor point
        for i, v in enumerate(line.values):
            if v == 0:
                assert i == 0 or (line.own_start and r.times[i] == line.own_start.first_bar), (line.coin_id, i)
    drawn = {x.coin_id for x in r.lines if x.state in ("ok", "stale", "source-unavailable")}
    assert r.coverage.shown == len(drawn) and r.coverage.hidden == 0
    assert r.coverage.shown + r.coverage.hidden + r.coverage.unavailable == r.coverage.total == len(ALL)
    assert r.unavailable_by_state["anchor-not-covered"] >= 2

    e = _line(screen.build_screen("day", "1h", "usd", [], NOW, universe=_u()), "eee-fixture")
    assert e.own_start and e.own_start.date == "2026-11-18" and e.values[-1] == pytest.approx(0.25)
    c = screen.build_screen(CUSTOM, "1h", "usd", [], NOW, universe=_u())
    assert _line(c, "fff-fixture").own_start is not None and _line(c, "fff-fixture").state == "ok"
    for cid in ("iii-fixture", "jjj-fixture"):
        assert _line(c, cid).state == "anchor-not-covered" and _line(c, cid).own_start is None


def test_missing_conversion_bars(tmp_path, monkeypatch):
    mid = N - 5                                              # 18 Nov 07:00, after the day anchor
    _setup(tmp_path, monkeypatch, skip={"usdt-usd": {mid}})
    r = screen.build_screen("day", "1h", "usd", [], NOW, universe=_u())
    assert sum(v is None for v in _line(r, "bbb-fixture").values) == 1        # one break, nothing carried
    b = screen.build_screen("day", "1h", "btc", [], NOW, universe=_u())
    assert sum(v is None for v in _line(b, "bbb-fixture").values) == 0        # same quote: native ratio
    assert sum(v is None for v in _line(b, "ccc-fixture").values) == 1        # USDC vs USDT: BTC converted


def test_conversion_missing_at_the_anchor(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, skip={"usdt-usd": {int((DAY - START) / H)}})
    u = screen.build_screen("day", "1h", "usd", [], NOW, universe=_u())
    assert _line(u, "bbb-fixture").state == "conversion-unavailable"
    assert all(v is None for v in _line(u, "bbb-fixture").values)
    b = screen.build_screen("day", "1h", "btc", [], NOW, universe=_u())
    assert _line(b, "bbb-fixture").state == "ok"


def test_btc_series_missing_gives_unavailable_input(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    shutil.rmtree(bar_store._root() / "bitcoin")
    b = screen.build_screen("day", "1h", "btc", [], NOW, universe=_u())
    for line in b.lines:
        if line.coin_id in ("aaa-fixture", "bbb-fixture", "ccc-fixture"):
            assert line.state == "unavailable-input" and "btc-reference" in line.reason
            assert all(v is None for v in line.values)
    assert b.coverage.shown == 0


def test_stale_and_source_unavailable_lines_are_drawn_and_dated(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    iso = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    sources.record_status("binance-spot", ok=True, at=iso(NOW - timedelta(hours=5)))
    r = screen.build_screen("day", "1h", "usd", [], NOW, universe=_u())
    a = _line(r, "aaa-fixture")
    assert a.state == "stale" and a.values[-1] is not None
    row = next(x for x in r.list_ if x.coin_id == "aaa-fixture")
    assert row.change.state == "stale" and row.change.prov.observed_at == "2026-11-18T12:00:00Z"
    screen.clear_cache()
    sources.record_status("binance-spot", ok=False, at=iso(NOW - timedelta(minutes=30)), reason="HTTP 500")
    r = screen.build_screen("day", "1h", "usd", [], NOW, universe=_u())
    a = _line(r, "aaa-fixture")
    assert a.state == "source-unavailable" and a.unavailable_since == iso(NOW - timedelta(minutes=30))
    assert a.values[-1] is not None and _line(r, "ccc-fixture").state == "ok"     # bybit-spot unaffected
    assert r.coverage.shown == sum(x.state in ("ok", "stale", "source-unavailable") for x in r.lines)


def test_a_missing_btc_bar_is_a_break_in_btc_mode(tmp_path, monkeypatch):
    """L4 (review): one native bitcoin 1h bar removed -> BBB (same quote, native ratio) is null at that bar."""
    k = N - 4
    _setup(tmp_path, monkeypatch, skip={"bitcoin": {k}})
    b = screen.build_screen("day", "1h", "btc", [], NOW, universe=_u())
    i = _idx(b, (START + (k + 1) * H).strftime("%Y-%m-%dT%H:%M"))        # close of bar k
    bbb = _line(b, "bbb-fixture")
    assert bbb.values[i] is None and bbb.values[i - 1] is not None and bbb.values[i + 1] is not None
    u = screen.build_screen("day", "1h", "usd", [], NOW, universe=_u())
    assert _line(u, "bbb-fixture").values[i] is not None                  # US dollars: no BTC needed
