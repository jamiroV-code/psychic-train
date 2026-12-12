"""Pure pass clock and bot_day.json state tests (WP2 step 17, AC-A14, OT-14, OI-7)."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from api.data.attention import llm_onboarding_clock as clk
from api.tests.network_guard import deny_network

BRUSSELS = ZoneInfo("Europe/Brussels")


@pytest.fixture(autouse=True)
def _env(monkeypatch, isolated_cache):
    deny_network(monkeypatch)


def _bxl(y: int, m: int, d: int, hh: int, mm: int) -> datetime:
    return datetime(y, m, d, hh, mm, tzinfo=BRUSSELS).astimezone(timezone.utc)


def test_not_due_before_0750():
    now = _bxl(2026, 12, 8, 7, 49)
    dec = clk.due(now, None, ledger_day="2026-12-08", fallback="09:00")
    assert not dec.should_run and dec.reason == "wait_earliest"


def test_due_when_ledger_is_today_after_0750():
    now = _bxl(2026, 12, 8, 7, 50)
    dec = clk.due(now, None, ledger_day="2026-12-08", fallback="09:00")
    assert dec.should_run and dec.attempt == 1 and not dec.ledger_stale and not dec.ledger_not_ready


def test_waits_for_ledger_until_fallback():
    now = _bxl(2026, 12, 8, 8, 30)
    dec = clk.due(now, None, ledger_day="2026-12-07", fallback="09:00")
    assert not dec.should_run and dec.reason == "wait_ledger"
    dec_none = clk.due(now, None, ledger_day=None, fallback="09:00")
    assert not dec_none.should_run and dec_none.reason == "wait_ledger"


def test_fallback_runs_on_newest_ledger_and_marks_stale():
    now = _bxl(2026, 12, 8, 9, 0)
    dec = clk.due(now, None, ledger_day="2026-12-07", fallback="09:00")
    assert dec.should_run and dec.attempt == 1 and dec.ledger_stale and not dec.ledger_not_ready

    dec_missing = clk.due(now, None, ledger_day=None, fallback="09:00")
    assert dec_missing.should_run and dec_missing.attempt == 1 and not dec_missing.ledger_stale and dec_missing.ledger_not_ready


def test_runs_once_per_brussels_day():
    t1 = _bxl(2026, 12, 8, 7, 55)
    state = clk.mark_done(clk.mark_started("2026-12-08", t1, attempt=1, ledger_day="2026-12-08", ledger_stale=False))
    dec = clk.due(_bxl(2026, 12, 8, 12, 0), state, ledger_day="2026-12-08", fallback="09:00")
    assert not dec.should_run and dec.reason == "done"


def test_one_retry_after_error_after_60_minutes_then_closed():
    t1 = _bxl(2026, 12, 8, 7, 55)
    s1 = clk.mark_error(clk.mark_started("2026-12-08", t1, attempt=1, ledger_day="2026-12-08", ledger_stale=False))
    assert not clk.due(t1 + timedelta(minutes=59), s1, ledger_day="2026-12-08", fallback="09:00").should_run
    dec2 = clk.due(t1 + timedelta(minutes=60), s1, ledger_day="2026-12-08", fallback="09:00")
    assert dec2.should_run and dec2.attempt == 2

    s2 = clk.mark_error(clk.mark_started("2026-12-08", t1 + timedelta(minutes=60), attempt=2,
                                         ledger_day="2026-12-08", ledger_stale=False))
    assert s2["state"] == "closed"
    dec3 = clk.due(t1 + timedelta(hours=3), s2, ledger_day="2026-12-08", fallback="09:00")
    assert not dec3.should_run and dec3.reason == "closed"


def test_retry_is_due_at_started_at_plus_60_minutes():
    t_start = _bxl(2026, 12, 8, 8, 10)
    err = clk.mark_error(clk.mark_started("2026-12-08", t_start, attempt=1, ledger_day="2026-12-08", ledger_stale=False))
    assert clk.retry_due_at(err) == t_start + timedelta(minutes=60)
    assert not clk.due(t_start + timedelta(minutes=59, seconds=59), err, "2026-12-08", "09:00").should_run
    assert clk.due(t_start + timedelta(minutes=60), err, "2026-12-08", "09:00").should_run


def test_started_state_after_restart_is_treated_as_error():
    t_start = _bxl(2026, 12, 8, 7, 55)
    st_started = clk.mark_started("2026-12-08", t_start, attempt=1, ledger_day="2026-12-08", ledger_stale=False)
    # Before 60m: waits for retry
    dec_wait = clk.due(t_start + timedelta(minutes=30), st_started, "2026-12-08", "09:00")
    assert not dec_wait.should_run and dec_wait.reason == "wait_retry"
    # After 60m: due immediately as attempt 2
    dec_now = clk.due(t_start + timedelta(minutes=65), st_started, "2026-12-08", "09:00")
    assert dec_now.should_run and dec_now.attempt == 2


def test_started_during_the_retry_closes_the_day():
    t_start = _bxl(2026, 12, 8, 8, 55)
    st_retry = clk.mark_started("2026-12-08", t_start, attempt=2, ledger_day="2026-12-08", ledger_stale=False)
    dec = clk.due(t_start + timedelta(hours=2), st_retry, "2026-12-08", "09:00")
    assert not dec.should_run and dec.reason == "closed"


def test_legacy_bot_day_file_reads_as_done_for_that_day(tmp_path):
    p = tmp_path / "bot_day.json"
    p.write_text(json.dumps({"day": "2026-12-08"}), encoding="utf-8")
    st = clk.read_day(p)
    assert st["day"] == "2026-12-08" and st["state"] == "done" and st["attempt"] == 1


def test_legacy_day_today_does_not_run_a_second_pass(tmp_path):
    p = tmp_path / "bot_day.json"
    p.write_text(json.dumps({"day": "2026-12-08"}), encoding="utf-8")
    st = clk.read_day(p)
    dec = clk.due(_bxl(2026, 12, 8, 10, 0), st, "2026-12-08", "09:00")
    assert not dec.should_run and dec.reason == "done"


def test_bot_day_schema_roundtrip(tmp_path):
    p = tmp_path / "bot_day.json"
    t = _bxl(2026, 12, 8, 7, 52)
    doc = clk.mark_done(clk.mark_started("2026-12-08", t, attempt=1, ledger_day="2026-12-08", ledger_stale=False))
    clk.write_day(p, doc)
    loaded = clk.read_day(p)
    assert loaded == doc
    assert loaded["schema"] == 2
    assert set(loaded) == {"schema", "day", "state", "attempt", "started_at", "ledger_day", "ledger_stale"}


def test_bot_day_writer_creates_a_missing_state_folder(tmp_path):
    p = tmp_path / "nested" / "state" / "bot_day.json"
    assert not p.parent.exists()
    doc = clk.mark_started("2026-12-08", _bxl(2026, 12, 8, 7, 50), attempt=1, ledger_day="2026-12-08", ledger_stale=False)
    clk.write_day(p, doc)
    assert p.is_file()


def test_midnight_does_not_double_run():
    t_late = _bxl(2026, 12, 8, 23, 59)
    s_done = clk.mark_done(clk.mark_started("2026-12-08", _bxl(2026, 12, 8, 8, 0), attempt=1,
                                            ledger_day="2026-12-08", ledger_stale=False))
    assert not clk.due(t_late, s_done, "2026-12-08", "09:00").should_run
    # 00:01 next Brussels day is before 07:50 -> waits
    t_after = _bxl(2026, 12, 9, 0, 1)
    dec = clk.due(t_after, s_done, "2026-12-09", "09:00")
    assert not dec.should_run and dec.reason == "wait_earliest"


def test_dst_spring_forward_day():
    # 2026-03-29: Europe/Brussels springs forward 02:00 -> 03:00 (UTC+2)
    assert not clk.due(_bxl(2026, 3, 29, 7, 49), None, "2026-03-29", "09:00").should_run
    dec = clk.due(_bxl(2026, 3, 29, 7, 50), None, "2026-03-29", "09:00")
    assert dec.should_run and not dec.ledger_stale


def test_dst_fall_back_day():
    # 2026-10-25: Europe/Brussels falls back 03:00 -> 02:00 (UTC+1)
    assert not clk.due(_bxl(2026, 10, 25, 7, 49), None, "2026-10-25", "09:00").should_run
    dec = clk.due(_bxl(2026, 10, 25, 7, 50), None, "2026-10-25", "09:00")
    assert dec.should_run and not dec.ledger_stale


def test_ledger_stat_precheck_avoids_reading_unchanged_file(tmp_path, monkeypatch):
    p = tmp_path / "coin_ledger.json"
    p.write_text(json.dumps({"last_advanced_date": "2026-12-08", "coins": {}}), encoding="utf-8")
    reads = []
    orig_read_text = type(p).read_text

    def spy_read(self, *a, **kw):
        if self == p:
            reads.append(1)
        return orig_read_text(self, *a, **kw)

    monkeypatch.setattr(type(p), "read_text", spy_read)
    cache_obj = clk.LedgerDayReader()
    assert cache_obj.read(p) == "2026-12-08"
    assert cache_obj.read(p) == "2026-12-08"
    assert len(reads) == 1
    p.write_text(json.dumps({"last_advanced_date": "2026-12-09", "coins": {"a": 1}}), encoding="utf-8")
    assert cache_obj.read(p) == "2026-12-09"
    assert len(reads) == 2
