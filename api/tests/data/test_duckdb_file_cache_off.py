"""DuckDB's external file cache stays off on every connection that reads the parquet store.

Store files are rewritten in place (temp file + rename). With the cache on, DuckDB 1.5 served bytes of an earlier
version of a rewritten file under load: 8 parallel runs of test_seed_narrative_fixture failed 24 of 24 with
"TProtocolException: Invalid data", and passed 16 of 16 with the cache off (21-12-26)."""

from __future__ import annotations

from api.data import cache
from api.data.pair_trading import bar_store


def _setting(conn) -> str:
    return conn.sql("SELECT value FROM duckdb_settings() WHERE name = 'enable_external_file_cache'").fetchall()[0][0]


def test_the_cache_connection_reads_files_from_disk():
    assert _setting(cache._connect()) == "false"


def test_the_bar_store_connection_reads_files_from_disk():
    with bar_store._connect() as conn:
        assert _setting(conn) == "false"
