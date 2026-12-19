"""Research export (Timetable v2 Slice 6, frozen 5.6, 4.6; TT-60, TT-61): deterministic data-file bytes and
`content_sha256` in JSON, CSV and Parquet; one changed bar changes the hash; the three formats carry equal values;
`asof` writes no event first seen after it and no bar closing after it; the manifest is complete."""
from __future__ import annotations

import csv
import io
import json
import zipfile
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pytest

from api.analytics.pair_trading import timeline_context as tcx
from api.analytics.pair_trading import timeline_export as tx
from api.analytics.pair_trading import timeline_footprint as tf
from api.data.pair_trading import bar_store
from api.tests.pair_trading import timeline_v2_world as w
from api.tests.pair_trading.test_timeline_footprint import LNOW, two_legs  # noqa: F401  (fixture)

LEGS = ("usd-coin-fixture", "usd-two-fixture")


@pytest.fixture
def world(two_legs, tmp_path, monkeypatch):  # noqa: F811
    """The two priced legs plus headline events on them, through the real read model (detail segments included)."""
    w.setup(monkeypatch)
    w.spaces(tmp_path, monkeypatch, {})
    items = [w.item(f"x{k}", published=f"2026-11-{2 + 3 * k:02d}T{(5 * k) % 24:02d}:15:00Z",
                    first_seen=f"2026-11-{2 + 3 * k:02d}T{(5 * k) % 24:02d}:40:00Z",
                    coins=((LEGS[k % 2], ("DLX", "TWX")[k % 2]),)) for k in range(8)]
    w.write_items(items, month="2026-11")
    m = w.manager(LNOW)
    yield m
    m.close()


def _tables(m, asof=None, fmt_tf="4h"):
    snap = m.current
    pos = np.arange(snap.n)
    if asof is not None:
        pos = pos[snap.known_ms[pos] <= int(asof.value // 1_000_000)]
    return tx.build(snap, pos, legs=LEGS, symbols=("DLX", "TWX"), tf_=fmt_tf, start=pd.Timestamp("2026-11-01", tz="UTC"),
                    end=pd.Timestamp("2026-11-30", tz="UTC"), asof=asof, align_by="effective_at",
                    orient="long_minus_short", hedge="unit", z_fit="same", anchor=None, now=LNOW,
                    universe=snap.universe)


def _clear():
    tcx.BARS.clear()
    tcx.TILES.clear()
    tf.clear_cache()


@pytest.mark.parametrize("fmt", tx.FORMATS)
def test_two_exports_give_identical_data_bytes_and_hash(world, fmt):
    a = tx.data_files(_tables(world), fmt)
    _clear()
    b = tx.data_files(_tables(world), fmt)
    assert a == b and tx.content_sha256(a) == tx.content_sha256(b)
    z1 = tx.package(_tables(world), fmt=fmt, query={}, generated_at="2026-12-01T12:00:00Z")
    z2 = tx.package(_tables(world), fmt=fmt, query={}, generated_at="2026-12-01T12:05:00Z")
    with zipfile.ZipFile(io.BytesIO(z1)) as x, zipfile.ZipFile(io.BytesIO(z2)) as y:
        assert x.namelist() == y.namelist() == [f"{n}.{fmt}" for n in tx.FILES] + ["manifest.json"]
        for n in x.namelist()[:-1]:
            assert x.read(n) == y.read(n)
        m1, m2 = json.loads(x.read("manifest.json")), json.loads(y.read("manifest.json"))
        assert m1["content_sha256"] == m2["content_sha256"] and m1["generated_at"] != m2["generated_at"]
        assert all(i.date_time == (1980, 1, 1, 0, 0, 0) for i in x.infolist())


@pytest.mark.parametrize("fmt", tx.FORMATS)
def test_changing_one_bar_changes_the_hash(world, fmt):
    before = tx.content_sha256(tx.data_files(_tables(world), fmt))
    t = pd.Timestamp("2026-11-10T08:00Z")
    bar_store.write_bars("usd-coin-fixture", "binance-spot", "DLXUSD", "1h", [
        {"ts_open": t, "open": 9.0, "high": 9.0, "low": 9.0, "close": 9.0, "volume_base": 1.0, "volume_quote": 1000.0,
         "trade_count": 1, "taker_buy_base": None, "source_id": "binance-spot", "market": "DLXUSD", "quote": "USD",
         "fetched_at": pd.Timestamp(LNOW)}], now=LNOW)
    _clear()
    after = tx.content_sha256(tx.data_files(_tables(world), fmt))
    assert before != after


def _from_csv(data: bytes, name: str) -> list[dict]:
    types = {c: t for c, t, _u, _d in tx.COLUMNS[name]}
    out = []
    for r in csv.DictReader(io.StringIO(data.decode())):
        row = {}
        for k, v in r.items():
            if v == "":
                row[k] = None
            elif types[k] == "float64":
                row[k] = float(v)
            elif types[k] == "int64":
                row[k] = int(v)
            elif types[k] == "bool":
                row[k] = v == "true"
            else:
                row[k] = v
        out.append(row)
    return out


def test_parquet_and_json_values_equal_csv_values_exactly(world):
    tables = _tables(world)
    files = {fmt: dict(tx.data_files(tables, fmt)) for fmt in tx.FORMATS}
    for name in tx.FILES:
        c = _from_csv(files["csv"][f"{name}.csv"], name)
        j = json.loads(files["json"][f"{name}.json"])
        p = pq.read_table(io.BytesIO(files["parquet"][f"{name}.parquet"])).to_pylist()
        assert c == j == p, name
        assert len(c) == len(tables.rows[name])
    assert tables.rows["bars"] and tables.rows["context"] and tables.rows["events"] and tables.rows["footprints"]


def test_asof_writes_nothing_known_or_closed_after_it(world):
    asof = pd.Timestamp("2026-11-12T00:00Z")
    t = _tables(world, asof=asof)
    assert t.rows["events"] and all(pd.Timestamp(e["known_at"]) <= asof for e in t.rows["events"])
    assert t.rows["bars"] and all(pd.Timestamp(b["ts_close_utc"]) <= asof for b in t.rows["bars"])
    assert all(pd.Timestamp(r["ts_close_utc"]) <= asof for r in t.rows["context"])
    for r in t.rows["footprints"]:
        for k, v in r.items():
            if k.endswith("__reason") and r[k.replace("__reason", "__value")] is None:
                assert v                                                   # every missing value names its code


def test_manifest_is_complete(world):
    z = tx.package(_tables(world), fmt="csv", query={"align_by": "effective_at", "orient": "long_minus_short",
                                                "z_fit": "same", "preset": "7d_14d"}, generated_at="x")
    with zipfile.ZipFile(io.BytesIO(z)) as f:
        m = json.loads(f.read("manifest.json"))
    assert set(m) >= {"schema_version", "query", "code_version", "input_fingerprints", "generated_at", "row_counts",
                      "files", "content_sha256", "columns", "attribution", "align_by", "orient", "z_fit",
                      "study_preset", "lakehouse_mapping"}
    assert m["lakehouse_mapping"]["events"]["event_ts_utc"] == "known_at"
    assert m["lakehouse_mapping"]["bars"]["event_ts_utc"] == "ts_open_utc"
    assert set(m["files"]) == {f"{n}.csv" for n in tx.FILES}
    assert m["attribution"] and m["code_version"]
    assert all(col["unit"] for col in m["columns"]["footprints"] if col["name"].endswith("__value"))


def test_over_the_limit_is_refused(world, monkeypatch):
    monkeypatch.setattr(tx, "MAX_BYTES", 1000)
    with pytest.raises(tx.ExportTooLarge, match="50 MB"):
        tx.package(_tables(world), fmt="json", query={}, generated_at="x")


def test_parquet_bytes_are_stable():
    import pyarrow as pa
    from api.data import cache
    t = pa.table({"a": pa.array([1.5, None], type=pa.float64()), "b": pa.array(["x", None])})
    assert cache.parquet_bytes(t) == cache.parquet_bytes(t)


# --- the route ------------------------------------------------------------------------------------------------------------

from fastapi.testclient import TestClient  # noqa: E402

from api.main import app  # noqa: E402
from api.routers.pair_trading import timeline as router_mod  # noqa: E402

client = TestClient(app)
URL = "/api/pair-trading/timeline/export"


@pytest.fixture
def route(seeded, monkeypatch):
    monkeypatch.setattr(router_mod, "_now", lambda: datetime(2026, 11, 16, 23, 0, tzinfo=timezone.utc))


@pytest.mark.parametrize("fmt", tx.FORMATS)
def test_route_returns_a_zip_with_the_manifest(route, fmt):
    r = client.get(URL, params={"format": fmt, "start": "2026-11-01", "end": "2026-11-15", "tf": "1d"})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/zip" and "attachment" in r.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        assert z.namelist() == [f"{n}.{fmt}" for n in tx.FILES] + ["manifest.json"]
        m = json.loads(z.read("manifest.json"))
    assert m["query"]["format"] == fmt and m["query"]["start"] == "2026-11-01"


def test_route_refuses_above_the_limit(route, monkeypatch):
    monkeypatch.setattr(tx, "MAX_BYTES", 10)
    r = client.get(URL, params={"start": "2026-11-01", "end": "2026-11-15"})
    assert r.status_code == 422 and r.json()["detail"]["code"] == "export_too_large"


# --- mutation-run guards (Bundle D step 16, second pass) -------------------------------------------------------------

from types import SimpleNamespace  # noqa: E402

UTC = "UTC"


@pytest.mark.parametrize("tf_,lo,hi,want", [
    ("1h", "2026-12-30", "2027-01-11", ["2026-W53", "2027-W01", "2027-W02"]),      # mid-week start, ISO year turn
    ("1h", "2027-01-04", "2027-01-10T23:00", ["2027-W01"]),
    ("4h", "2026-11-15", "2027-01-01", ["2026-11", "2026-12", "2027-01"]),
    ("4h", "2026-11-15", "2026-12-31T20:00", ["2026-11", "2026-12"]),
    ("1d", "2026-05-20", "2027-01-01", ["2026-Q2", "2026-Q3", "2026-Q4", "2027-Q1"]),
    ("1d", "2026-01-01", "2026-12-31", ["2026-Q1", "2026-Q2", "2026-Q3", "2026-Q4"]),
])
def test_tiles_cover_the_range_once_each(tf_, lo, hi, want):
    assert tx._tiles(tf_, pd.Timestamp(lo, tz=UTC), pd.Timestamp(hi, tz=UTC)) == want


def _series(opens, closes, *, market="M"):
    f = pd.DataFrame({"ts_open": pd.to_datetime(opens, utc=True), "close_usd": closes,
                      "volume_usd": [10.0] * len(opens), "usd_state": ["ok"] * len(opens)})
    return SimpleNamespace(frame=f, market=market, source_id="src")


def test_bar_rows_keep_bars_opening_at_lo_and_closing_at_hi():
    s = _series(["2026-11-01T16:00", "2026-11-01T20:00", "2026-11-02T00:00", "2026-11-02T04:00"],
                [1.0, 2.0, float("nan"), 4.0])
    rows = tx.bar_rows({"short": ("b", s), "long": ("a", s)}, "4h", pd.Timestamp("2026-11-01T20:00", tz=UTC),
                       pd.Timestamp("2026-11-02T04:00", tz=UTC))
    assert [(r["leg"], r["ts_open_utc"], r["ts_close_utc"], r["close_usd"]) for r in rows] == [
        ("long", "2026-11-01T20:00:00Z", "2026-11-02T00:00:00Z", 2.0),
        ("long", "2026-11-02T00:00:00Z", "2026-11-02T04:00:00Z", None),
        ("short", "2026-11-01T20:00:00Z", "2026-11-02T00:00:00Z", 2.0),
        ("short", "2026-11-02T00:00:00Z", "2026-11-02T04:00:00Z", None)]
    one_day = tx.bar_rows({"long": ("a", _series(["2026-11-01"], [1.0]))}, "1d", pd.Timestamp("2026-11-01", tz=UTC),
                          pd.Timestamp("2026-11-02", tz=UTC))
    assert one_day[0]["ts_close_utc"] == "2026-11-02T00:00:00Z"
    hourly = tx.bar_rows({"long": ("a", _series(["2026-11-01T05:00"], [1.0]))}, "1h",
                         pd.Timestamp("2026-11-01", tz=UTC), pd.Timestamp("2026-11-02", tz=UTC))
    assert hourly[0]["ts_close_utc"] == "2026-11-01T06:00:00Z"
    for gone in (None, _series(["2026-11-01"], [1.0], market=None), _series([], [])):
        assert tx.bar_rows({"long": ("a", gone)}, "1h", pd.Timestamp("2026-10-01", tz=UTC),
                           pd.Timestamp("2026-12-01", tz=UTC)) == []


def _line(times, values, gaps):
    return SimpleNamespace(key="l", times=times, values=values,
                           gaps=[SimpleNamespace(start=a, end=b, reason_code=c) for a, b, c in gaps])


def test_gap_codes_follow_the_gap_holding_the_close():
    ln = _line([], [], [("t1", "t3", "first"), ("t5", "t7", "second")])
    assert [tx._gap_code(ln, t) for t in ("t1", "t2", "t3", "t5", "t6", "t7", "t9")] == \
        ["first", "first", "first", "second", "second", "second", "first"]
    assert tx._gap_code(_line([], [], []), "t1") is None


def test_context_rows_sort_and_carry_gap_codes():
    def resp(key, line):
        return SimpleNamespace(channels=[SimpleNamespace(key=key, unit="u", lines=[line])])
    tiles = [(30, resp("spread", _line(["t2", "t1"], [None, 2], [("t2", "t2", "gap")]))),
             (None, resp("spread", _line(["t1"], [1], []))),
             (None, resp("pair", _line(["t1"], [3], [])))]
    rows = tx.context_rows(tiles, hedge="unit", z_fit="same")
    assert [(r["channel"], r["z_window_days"], r["ts_close_utc"], r["value"], r["reason_code"]) for r in rows] == [
        ("pair", None, "t1", 3.0, None), ("spread", None, "t1", 1.0, None), ("spread", 30, "t1", 2.0, None),
        ("spread", 30, "t2", None, "gap")]
    assert isinstance(rows[0]["value"], float)


def test_event_rows_default_and_sort():
    rows = tx.event_rows([{"record": {"id": "b", "prov": {"source_id": "s"}}, "effective_at": "2026-11-02"},
                          {"record": None, "effective_at": None},
                          {"record": {"id": "a"}, "effective_at": "2026-11-02", "revisions": [{"r": 1, "a": 2}]}])
    assert [(r["id"], r["effective_at"]) for r in rows] == [(None, None), ("a", "2026-11-02"), ("b", "2026-11-02")]
    assert [r["revisions"] for r in rows] == ["[]", '[{"a":2,"r":1}]', "[]"]
    assert [r["source_id"] for r in rows] == [None, None, "s"]


def test_column_types_and_casts():
    rows = [{"b": True, "i": 1, "f": 1, "s": 5, "m": True, "n": None},
            {"b": False, "i": 2, "f": 2.5, "s": "x", "m": 2}]
    cols = tx.infer_columns(rows)
    assert [(c[0], c[1]) for c in cols] == [("b", tx.B), ("f", tx.F), ("i", tx.I), ("m", tx.S), ("n", tx.S),
                                           ("s", tx.S)]
    typed = tx.typed_rows(rows, cols)
    assert typed[0] == {"b": True, "f": 1.0, "i": 1, "m": "True", "n": None, "s": "5"}
    assert isinstance(typed[0]["f"], float) and typed[1]["s"] == "x"
    assert tx.flatten({"a": {"x": float("nan"), "y": float("inf"), "z": 0.5}, "l": [2, 1]}) == \
        {"a.x": None, "a.y": None, "a.z": 0.5, "l": "[2,1]"}


def test_the_size_cap_is_inclusive_on_the_data_and_on_the_zip(world, monkeypatch):
    t = _tables(world)
    data = sum(len(d) for _, d in tx.data_files(t, "json"))
    size = len(tx.package(t, fmt="json", query={}, generated_at="x"))
    assert size < data                                                    # the zip compresses this data
    monkeypatch.setattr(tx, "MAX_BYTES", data)
    tx.package(t, fmt="json", query={}, generated_at="x")
    monkeypatch.setattr(tx, "MAX_BYTES", data - 1)
    with pytest.raises(tx.ExportTooLarge):
        tx.package(t, fmt="json", query={}, generated_at="x")
    empty = tx.Tables(rows={k: [] for k in t.rows}, attribution=[], fingerprints=t.fingerprints)
    small = len(tx.package(empty, fmt="json", query={}, generated_at="x"))
    monkeypatch.setattr(tx, "MAX_BYTES", small)
    tx.package(empty, fmt="json", query={}, generated_at="x")
    monkeypatch.setattr(tx, "MAX_BYTES", small - 1)
    with pytest.raises(tx.ExportTooLarge):
        tx.package(empty, fmt="json", query={}, generated_at="x")


def test_asof_keeps_the_close_at_the_cap(world):
    asof = pd.Timestamp("2026-11-12T00:00Z")
    t = _tables(world, asof=asof)
    assert max(b["ts_close_utc"] for b in t.rows["bars"]) == "2026-11-12T00:00:00Z"
    assert {(b["leg"], b["coin_id"]) for b in t.rows["bars"]} == {("long", LEGS[0]), ("short", LEGS[1])}
    assert max(r["ts_close_utc"] for r in t.rows["context"]) == "2026-11-12T00:00:00Z"
