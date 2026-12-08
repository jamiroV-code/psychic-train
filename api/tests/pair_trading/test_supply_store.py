"""Forward-only daily supply samples (Phase 06 Stage 2b, S2-E1): one plain JSON file per source and sample date."""
from __future__ import annotations

import json
from datetime import date, datetime, timezone

import pytest

from api.data.pair_trading import supply_store

AT = datetime(2026, 12, 9, 12, 0, 5, tzinfo=timezone.utc)
DOC = {"rows": [{"currency": "BTC", "borrowable": True, "hourlyBorrowRate": "0.0000015"}]}


def test_empty_source_reads_as_not_collected_yet(isolated_cache):
    assert supply_store.latest("bybit-margin") is None
    assert supply_store.series("bybit-margin") == []
    cov = supply_store.coverage("bybit-margin")
    assert cov == {"state": "not-collected-yet", "first": None, "last": None, "days": 0}


def test_write_then_read_back_under_the_cache_root(isolated_cache):
    out = supply_store.append_sample("bybit-margin", date(2026, 12, 9), DOC, fetched_at=AT)
    assert out == "written"
    p = isolated_cache / "pair_trading" / "supply" / "samples" / "bybit-margin" / "2026-12-09.json"
    assert p.is_file() and b"\r" not in p.read_bytes()
    assert json.loads(p.read_text())["fetched_at"] == "2026-12-09T12:00:05Z"
    day, doc = supply_store.latest("bybit-margin")
    assert day == date(2026, 12, 9) and doc["rows"] == DOC["rows"] and doc["fetched_at"] == "2026-12-09T12:00:05Z"


def test_same_date_is_idempotent_first_write_kept(isolated_cache):
    supply_store.append_sample("bybit-margin", date(2026, 12, 9), DOC, fetched_at=AT)
    other = {"rows": [{"currency": "ETH"}]}
    assert supply_store.append_sample("bybit-margin", date(2026, 12, 9), other, fetched_at=AT) == "already-present"
    assert supply_store.latest("bybit-margin")[1]["rows"] == DOC["rows"]


def test_forward_only_an_earlier_date_is_refused(isolated_cache):
    supply_store.append_sample("bybit-margin", date(2026, 12, 9), DOC, fetched_at=AT)
    assert supply_store.append_sample("bybit-margin", date(2026, 12, 8), DOC, fetched_at=AT) == "older-than-newest"
    assert [d for d, _ in supply_store.series("bybit-margin")] == [date(2026, 12, 9)]


def test_series_and_coverage_over_days(isolated_cache):
    for d in (date(2026, 12, 9), date(2026, 12, 10), date(2026, 12, 12)):
        supply_store.append_sample("bybit-margin", d, DOC, fetched_at=AT)
    assert [d for d, _ in supply_store.series("bybit-margin")] == [date(2026, 12, 9), date(2026, 12, 10),
                                                                   date(2026, 12, 12)]
    assert supply_store.coverage("bybit-margin") == {"state": "ok", "first": "2026-12-09", "last": "2026-12-12",
                                                     "days": 3}


def test_unreadable_file_is_skipped_never_zero(isolated_cache):
    supply_store.append_sample("bybit-margin", date(2026, 12, 9), DOC, fetched_at=AT)
    folder = isolated_cache / "pair_trading" / "supply" / "samples" / "bybit-margin"
    (folder / "2026-12-10.json").write_text("{not json")
    day, _ = supply_store.latest("bybit-margin")
    assert day == date(2026, 12, 9)


@pytest.mark.parametrize("sid", ["../x", "Bybit", ""])
def test_unsafe_source_id_refused(isolated_cache, sid):
    with pytest.raises(ValueError):
        supply_store.append_sample(sid, date(2026, 12, 9), DOC, fetched_at=AT)
