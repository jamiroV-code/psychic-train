"""Batched store read (Phase 03 Step P, R-P03-5): `read_usd_bars_many` returns, per id, exactly what `read_usd_bars`
returns, for every designed state, on one registry load and at most one connection per conversion series plus one."""
from __future__ import annotations

import copy
import json
import os
from dataclasses import fields
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

from api.data import cache
from api.data.pair_trading import bar_store, sources
from api.tests.pair_trading.fixtures.bars.helpers import NOW, REGISTRY, _m, bars, install

DAY = datetime(2026, 11, 18, tzinfo=timezone.utc)
IDS = ["bitcoin", "usdc-coin-fixture", "usd-coin-fixture", "unverified-fixture", "nomarket-fixture",
       "not-in-the-registry", "quiet-fixture", "unapproved-only-fixture", "btc-reference", "usdt-usd", "usdc-usd"]


def _registry() -> dict:
    reg = copy.deepcopy(REGISTRY)
    reg["coins"]["unapproved-only-fixture"] = {"symbol": "UAX", "alt_ids": [], "lineage": [], "markets": [
        _m("bybit-linear", "UAXUSDT", "USDT", kind="perp")]}
    return reg


@pytest.fixture(autouse=True)
def _store(tmp_path, monkeypatch, isolated_cache):
    install(tmp_path, monkeypatch, registry=_registry())
    w = bar_store.write_bars
    for interval, start, n in (("1m", DAY, 60), ("1h", DAY - timedelta(days=2), 60)):
        w("bitcoin", "binance-spot", "BTCUSDT", interval, bars(DAY if interval == "1m" else start, n, interval,
                                                               skip={7, 8}, price=50000.0), now=NOW)
        w("usdc-coin-fixture", "bybit-spot", "UCXUSDC", interval,
          bars(start, n, interval, source_id="bybit-spot", market="UCXUSDC", quote="USDC", price=3.0), now=NOW)
        w("usd-coin-fixture", "binance-spot", "DLXUSD", interval,
          bars(start + timedelta(seconds=bar_store.STEP_S[interval] * 5), n - 5, interval, market="DLXUSD",
               quote="USD", price=20.0), now=NOW)
        w("usdt-usd", "bitstamp-spot", "usdtusd", interval,
          bars(start, n, interval, source_id="bitstamp-spot", market="usdtusd", quote="USD", price=1.0,
               skip={12}), now=NOW)
        w("usdc-usd", "bitstamp-spot", "usdcusd", interval,
          bars(start, n, interval, source_id="bitstamp-spot", market="usdcusd", quote="USD", price=1.0), now=NOW)


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _same(a: bar_store.UsdBarSeries, b: bar_store.UsdBarSeries, cid: str) -> None:
    assert type(a) is type(b), cid
    for f in fields(a):
        x, y = getattr(a, f.name), getattr(b, f.name)
        if f.name == "frame":
            pd.testing.assert_frame_equal(x, y, obj=f"{cid}.frame")
        elif x is pd.NaT or y is pd.NaT:
            assert x is y, f"{cid}.{f.name}: {x!r} != {y!r}"
        else:
            assert x == y, f"{cid}.{f.name}: {x!r} != {y!r}"


CASES = [("1m", DAY, DAY + timedelta(minutes=50)), ("1h", DAY - timedelta(days=2), NOW),
         ("5m", DAY + timedelta(minutes=3), DAY + timedelta(hours=1)), ("4h", DAY - timedelta(days=2), NOW)]


@pytest.mark.parametrize("status", ["none", "ok", "stale", "unavailable"])
@pytest.mark.parametrize("interval,start,end", CASES)
def test_many_equals_single_reader_for_every_state(status, interval, start, end):
    if status != "none":
        sources.record_status("binance-spot", ok=True, at=_iso(NOW - timedelta(
            minutes=5 if status != "stale" else 600)))
    if status == "unavailable":
        sources.record_status("binance-spot", ok=False, at=_iso(NOW - timedelta(minutes=2)), reason="HTTP 500")
    many = bar_store.read_usd_bars_many(IDS, interval, start, end, now=NOW)
    assert list(many) == IDS
    for cid in IDS:
        _same(many[cid], bar_store.read_usd_bars(cid, interval, start, end, now=NOW), cid)
    got = {cid: many[cid].state for cid in IDS}
    assert got["unverified-fixture"] == "identity-unverified"
    assert got["nomarket-fixture"] == got["not-in-the-registry"] == got["unapproved-only-fixture"] \
        == "no-market-data-source"
    assert got["quiet-fixture"] == "not-collected-yet"
    expected = {"none": "ok", "ok": "ok", "stale": "stale", "unavailable": "source-unavailable"}[status]
    assert got["bitcoin"] == got["btc-reference"] == expected


def test_gaps_and_missing_conversion_bars_are_kept():
    s = bar_store.read_usd_bars_many(["bitcoin"], "1m", DAY, DAY + timedelta(minutes=50), now=NOW)["bitcoin"]
    assert s.gaps == [(pd.Timestamp(DAY + timedelta(minutes=7)), pd.Timestamp(DAY + timedelta(minutes=9)))]
    assert s.conversion_gaps == [(pd.Timestamp(DAY + timedelta(minutes=12)), pd.Timestamp(DAY + timedelta(minutes=13)))]


def test_connections_are_bounded(monkeypatch):
    calls = []
    real = bar_store._connect

    def counting():
        calls.append(1)
        return real()

    monkeypatch.setattr(bar_store, "_connect", counting)
    bar_store.read_usd_bars_many(IDS, "1h", DAY - timedelta(days=2), NOW, now=NOW)
    assert 1 <= len(calls) <= 3          # coin files plus at most one per conversion series (an upper bound)


def test_a_failing_batch_retries_and_falls_back_per_coin(monkeypatch):
    real = bar_store._batch_frames
    seen = {"n": 0}

    def flaky(files, *a, **k):
        seen["n"] += 1
        if len(files) > 2:
            raise OSError("file replaced mid-read")
        return real(files, *a, **k)

    monkeypatch.setattr(bar_store, "_batch_frames", flaky)
    many = bar_store.read_usd_bars_many(IDS, "1h", DAY - timedelta(days=2), NOW, now=NOW)
    for cid in IDS:
        _same(many[cid], bar_store.read_usd_bars(cid, "1h", DAY - timedelta(days=2), NOW, now=NOW), cid)
    assert seen["n"] >= 3


def test_reads_no_summary_and_writes_nothing():
    root = bar_store._root()
    before = {p: p.stat().st_mtime_ns for p in root.rglob("*") if p.is_file()}
    for p in root.rglob(bar_store.SUMMARY):
        p.unlink()
    before = {p: t for p, t in before.items() if p.exists()}
    bar_store.read_usd_bars_many(IDS, "1h", DAY - timedelta(days=2), NOW, now=NOW)
    after = {p: p.stat().st_mtime_ns for p in root.rglob("*") if p.is_file()}
    assert after == before


def test_a_series_whose_only_partition_is_empty_reads_as_the_single_reader():
    """L1 (review): prune can leave an empty partition file; no 500, same result as `read_usd_bars`."""
    d = bar_store.series_dir("quiet-fixture", "binance-spot", "QTXUSDT", "1h")
    d.mkdir(parents=True, exist_ok=True)
    empty = pd.DataFrame({c: pd.Series(dtype="float64") for c in bar_store.COLUMNS})
    for c in ("ts_open", "fetched_at"):
        empty[c] = pd.Series(dtype="datetime64[ns, UTC]")
    for c in ("source_id", "market", "quote"):
        empty[c] = pd.Series(dtype="object")
    empty["trade_count"] = pd.Series(dtype="Int64")
    cache._atomic_to_parquet(empty, d / "2026.parquet")
    many = bar_store.read_usd_bars_many(["quiet-fixture", "bitcoin"], "1h", DAY - timedelta(days=2), NOW, now=NOW)
    for cid in ("quiet-fixture", "bitcoin"):
        _same(many[cid], bar_store.read_usd_bars(cid, "1h", DAY - timedelta(days=2), NOW, now=NOW), cid)
    assert many["quiet-fixture"].frame.empty


# --- golden: the converted bars of every case, byte for byte as before the speed work (PR #317 item 3) -------------

GOLDEN = Path(__file__).parent / "fixtures" / "golden" / "usd_bars_many.json"


def _cell(v) -> str:
    """A value as exact text: repr of floats (every bit), ISO of times with their unit, type of the rest."""
    if isinstance(v, pd.Timestamp):
        return f"Timestamp:{v.isoformat()}:{v.unit}"
    if v is None or v is pd.NA or v is pd.NaT:
        return repr(v)
    return f"{type(v).__name__}:{v!r}"


def _dump(s: bar_store.UsdBarSeries) -> dict:
    f = s.frame
    return {"dtypes": {c: str(t) for c, t in f.dtypes.items()}, "index": [str(i) for i in f.index],
            "columns": {c: [_cell(v) for v in f[c].tolist()] for c in f.columns},
            "rest": {fl.name: repr(getattr(s, fl.name)) for fl in fields(s) if fl.name != "frame"}}


def test_converted_bars_match_the_golden_record():
    got = {f"{iv}|{cid}": _dump(s) for iv, start, end in CASES
           for cid, s in bar_store.read_usd_bars_many(IDS, iv, start, end, now=NOW).items()}
    if os.environ.get("WRITE_GOLDEN") == "1":
        GOLDEN.write_text(json.dumps(got, indent=0, sort_keys=True))
    assert got == json.loads(GOLDEN.read_text())
