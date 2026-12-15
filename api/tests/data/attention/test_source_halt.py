"""WP1 Step 13: Per-source UTC-day halt marker tests (FR-13, AC-6)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from api.data import cache
from api.data.attention import registry
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_halt_stops_the_source_until_the_next_00_00_utc(isolated_cache):
    from api.data.attention import source_halt

    t0 = datetime(2026, 12, 15, 7, 40, tzinfo=timezone.utc)
    midnight = datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc)
    before = datetime(2026, 12, 15, 23, 59, 59, tzinfo=timezone.utc)

    assert source_halt.is_halted("perp_oi", t0) == (False, "")
    source_halt.halt("perp_oi", t0, reason="http-429")
    assert source_halt.is_halted("perp_oi", t0)[0] is True
    assert source_halt.is_halted("perp_oi", before)[0] is True
    assert source_halt.is_halted("perp_oi", midnight) == (False, "")


def test_halt_is_per_source(isolated_cache):
    from api.data.attention import source_halt

    t0 = datetime(2026, 12, 15, 7, 40, tzinfo=timezone.utc)
    source_halt.halt("perp_oi", t0, reason="http-429")
    assert source_halt.is_halted("perp_oi", t0)[0] is True
    assert source_halt.is_halted("dex_activity", t0) == (False, "")


def test_halt_file_is_written_atomically_through_cache():
    from api.data.attention import source_halt

    text = Path(source_halt.__file__).read_text(encoding="utf-8")
    assert "_atomic_write_json" in text
    assert "cache.cache_root()" in text
    assert ("os." + "replace(") not in text
    assert ("cache." + "CACHE_ROOT") not in text


def test_a_corrupt_marker_reads_as_not_halted_and_is_rewritten(isolated_cache):
    from api.data.attention import source_halt

    t0 = datetime(2026, 12, 15, 7, 40, tzinfo=timezone.utc)
    p = source_halt.marker_path("perp_oi")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("{not json", encoding="utf-8")

    assert source_halt.is_halted("perp_oi", t0) == (False, "")
    source_halt.halt("perp_oi", t0, reason="http-418")
    assert source_halt.is_halted("perp_oi", t0) == (True, "http-418")


def test_halt_markers_are_not_under_the_attention_stores_folder(isolated_cache):
    from api.data.attention import source_halt

    t0 = datetime(2026, 12, 15, 7, 40, tzinfo=timezone.utc)
    source_halt.halt("perp_oi", t0, reason="http-429")
    p = source_halt.marker_path("perp_oi")
    assert p.exists()
    assert "attention" not in p.relative_to(cache.cache_root()).parts
    assert "_state" in p.relative_to(cache.cache_root()).parts
    assert all(s.name != "halt" for s in registry.STORE_SPECS)
