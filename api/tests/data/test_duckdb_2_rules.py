"""Rules that keep the DuckDB 2.x traps out (Step 1 spec M5a; plan duckdb-201-pin, P2 and P3).

- Open results: on 2.0 `fetchone()` leaves the result open, and the next `sql()`, `register()` or `create_function()`
  on that connection raises `ResourceInUseException`. Every module that reads through DuckDB reads results whole.
- Mixed timestamp units: a multi-file `read_parquet` takes a column's type from its first file (DuckDB issue 28070).
  Every multi-file read casts its timestamps or uses `union_by_name`, and gives the same answer in any file order.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
import pytest

from api.data import cache
from api.data.pair_trading import bar_store
from api.tests.tooling_guards._common import API_DIR, walk_py

SCANNED = ("data", "analytics", "routers", "scripts")

# (module, function) -> `read_parquet` queries in it. A new query fails the guard until it is listed here.
MULTI_FILE = {
    ("data/cache.py", "read_liqtide_history"): 1,
    ("data/pair_trading/bar_store.py", "_batch_frames"): 2,
    ("data/pair_trading/bar_store.py", "_query_files"): 1,
    ("data/pair_trading/bar_store.py", "_scan_parts"): 1,
    ("data/pair_trading/bar_store.py", "read_bars"): 1,
}
ONE_FILE = {
    ("data/cache.py", "ohlcv_bar_count"): 1,
    ("data/cache.py", "ohlcv_last_refresh"): 1,
    ("data/cache.py", "read_exchange_series"): 1,
    ("data/cache.py", "read_liquidity_series"): 1,
    ("data/cache.py", "read_narrative_series"): 1,
    ("data/cache.py", "read_ohlcv"): 1,
    ("data/cache.py", "read_onchain_series"): 1,
    ("data/cache.py", "read_trending_snapshot"): 1,
    ("data/etf_flows_adapter.py", "read_cached"): 1,
    ("data/pair_trading/bar_store.py", "first_bar"): 1,
    ("data/pair_trading/bar_store.py", "last_bar"): 1,
    ("data/pair_trading/bar_store.py", "write_bars"): 1,
}
# What makes a multi-file read independent of the first file's timestamp unit.
UNIT_SAFE = ("union_by_name", "::TIMESTAMP", "epoch(")


def _is_duckdb_open(node: ast.AST) -> bool:
    """`duckdb.connect(...)` or `cache._connect(...)`."""
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and (node.func.value.id, node.func.attr) in {("duckdb", "connect"), ("cache", "_connect")}
    )


def _duckdb_modules(root: Path) -> dict[str, ast.Module]:
    out: dict[str, ast.Module] = {}
    for folder in SCANNED:
        for path in walk_py(root / folder):
            text = path.read_text(encoding="utf-8")
            if "_connect(" not in text and "duckdb.connect(" not in text:
                continue
            tree = ast.parse(text)
            if any(_is_duckdb_open(n) for n in ast.walk(tree)):
                out[path.relative_to(root).as_posix()] = tree
    return out


def open_result_calls(root: Path) -> list[str]:
    return sorted(
        f"{rel}:{node.lineno} .{node.func.attr}("
        for rel, tree in _duckdb_modules(root).items()
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in {"fetchone", "fetchmany"}
    )


def parquet_queries(root: Path) -> dict[tuple[str, str], list[str]]:
    """The SQL text of every `read_parquet` query, by module and enclosing function."""
    found: dict[tuple[str, str], list[str]] = {}

    def visit(node: ast.AST, rel: str, func: str) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            func = node.name
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            return  # a docstring
        text = None
        if isinstance(node, ast.JoinedStr):
            text = "".join(str(p.value) if isinstance(p, ast.Constant) else "{}" for p in node.values)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            text = node.value
        if text is not None:
            if "read_parquet(" in text:
                found.setdefault((rel, func), []).append(text)
            return
        for child in ast.iter_child_nodes(node):
            visit(child, rel, func)

    for rel, tree in _duckdb_modules(root).items():
        visit(tree, rel, "<module>")
    return found


# --- open results ----------------------------------------------------------------------------------------------------

def test_an_open_result_blocks_the_next_sql_call():
    """The trap is real on the pinned version; when DuckDB drops it, this test says the rule can go."""
    with bar_store._connect() as conn:
        assert conn.execute("SELECT 42").fetchone() == (42,)
        with pytest.raises(Exception) as err:
            conn.sql("SELECT 1").fetchall()
        assert type(err.value).__name__ == "ResourceInUseException"


def test_first_row_leaves_no_open_result():
    with bar_store._connect() as conn:
        assert bar_store._first_row(conn, "SELECT x FROM (VALUES (1), (2)) t(x) WHERE x > ? ORDER BY x", [0]) == (1,)
        assert conn.sql("SELECT 1").fetchall() == [(1,)]
        assert bar_store._first_row(conn, "SELECT 1 WHERE ?", [False]) is None
        assert conn.sql("SELECT 2").fetchall() == [(2,)]


def test_no_duckdb_module_leaves_a_result_open():
    assert open_result_calls(API_DIR) == []


def test_the_scan_covers_every_duckdb_reader():
    assert {"data/cache.py", "data/etf_flows_adapter.py", "data/pair_trading/bar_store.py"} <= set(_duckdb_modules(API_DIR))


# --- multi-file reads ------------------------------------------------------------------------------------------------

def test_every_parquet_query_is_listed_and_multi_file_reads_are_unit_safe():
    found = parquet_queries(API_DIR)
    assert {k: len(v) for k, v in found.items()} == {**MULTI_FILE, **ONE_FILE}
    for site in MULTI_FILE:
        for sql in found[site]:
            assert any(mark in sql for mark in UNIT_SAFE), f"{site}: timestamps depend on the first file: {sql}"


def test_planted_mistakes_are_found(tmp_path):
    for folder in SCANNED:
        (tmp_path / folder).mkdir()
    (tmp_path / "data" / "bad.py").write_text(
        "from api.data import cache\n"
        "def newest(paths):\n"
        "    return cache._connect().execute('SELECT max(t) FROM read_parquet(?)', [paths]).fetchone()\n",
        encoding="utf-8",
    )
    (tmp_path / "data" / "sqlite_only.py").write_text(
        "def one(conn):\n    return conn.execute('SELECT 1').fetchone()\n", encoding="utf-8"
    )
    assert open_result_calls(tmp_path) == ["data/bad.py:3 .fetchone("]
    assert parquet_queries(tmp_path) == {("data/bad.py", "newest"): ["SELECT max(t) FROM read_parquet(?)"]}


def _bar_file(path: Path, ts: str, unit: str) -> Path:
    stamp = pd.Series(pd.to_datetime([ts], utc=True)).dt.as_unit(unit)
    pd.DataFrame({
        "ts_open": stamp, "open": [1.0], "high": [2.0], "low": [0.5], "close": [1.5], "volume_base": [10.0],
        "volume_quote": [15.0], "trade_count": pd.array([3], dtype="Int64"), "taker_buy_base": [4.0],
        "source_id": ["binance-spot"], "market": ["BTCUSDT"], "quote": ["USDT"], "fetched_at": stamp,
    }).to_parquet(path, index=False)
    assert pq.read_schema(path).field("ts_open").type.unit == unit  # the files really differ
    return path


@pytest.mark.parametrize("units", [("ns", "us"), ("us", "ns")])
def test_bar_reads_do_not_depend_on_the_first_files_unit(tmp_path, units):
    days = ("2026-11-17", "2026-11-18")
    files = [_bar_file(tmp_path / f"{d}.parquet", f"{d}T01:00:00.123456Z", u) for d, u in zip(days, units)]
    stamps = [pd.Timestamp(f"{d}T01:00:00.123456Z") for d in days]
    for order in (files, files[::-1]):
        frame = bar_store._read_files(order)
        assert list(frame["ts_open"]) == stamps and list(frame["fetched_at"]) == stamps
        assert str(frame["ts_open"].dtype) == "datetime64[us, UTC]"
        parts = bar_store._scan_parts({p.stem: p for p in order}, 3600)
        assert {k: v[1] for k, v in parts.items()} == {d: int(t.timestamp()) for d, t in zip(days, stamps)}
        batch, firsts = bar_store._batch_frames(order, pd.Timestamp(days[0], tz="UTC"), pd.Timestamp("2026-11-19", tz="UTC"))
        assert [pd.Timestamp(t, tz="UTC") for t in batch["ts_open"]] == stamps
        assert {Path(n).stem: pd.Timestamp(t, tz="UTC") for n, t in firsts.items()} == dict(zip(days, stamps))


@pytest.mark.parametrize("units", [("ns", "us"), ("us", "ns")])
def test_liqtide_history_does_not_depend_on_the_first_files_unit(isolated_cache, units):
    days = ("2026-11-17", "2026-11-18")
    stamps = [pd.Timestamp(f"{d}T01:00:00.123456Z") for d in days]
    for day, stamp, unit in zip(days, stamps, units):
        row = pd.DataFrame({"date": [day], "value": [1.0], "at": pd.Series([stamp]).dt.as_unit(unit)})
        cache.write_liqtide_payload(day, row)
    frame = cache.read_liqtide_history()
    assert list(frame["date"]) == list(days)
    assert list(pd.to_datetime(frame["at"], utc=True)) == stamps
