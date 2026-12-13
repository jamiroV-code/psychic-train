"""Tests for the pure /status renderer (WP5 step 44, AC-A3, OT-04)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from api.data.attention import llm_onboarding_clock as clk
from api.data.attention import llm_onboarding_record as rec_mod
from api.data.attention import llm_onboarding_status as status_mod
from api.data.attention import llm_onboarding_store as st
from api.tests.data.attention import llm_onboarding_fakes as f
from api.tests.network_guard import deny_network

BXL = ZoneInfo("Europe/Brussels")


@pytest.fixture(autouse=True)
def _env(monkeypatch, isolated_cache):
    deny_network(monkeypatch)


def _base_kwargs(**over):
    now = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)
    kw = dict(
        mode="live",
        paused=False,
        now=now,
        fallback="09:00",
        record={
            "schema": 1,
            "last": {
                "day": "2026-12-08",
                "started_at": "2026-12-08T07:50:00Z",
                "ended_at": "2026-12-08T07:51:00Z",
                "outcome": "ran",
                "ledger_day": "2026-12-08",
                "ledger_stale": False,
                "attempt": 1,
                "counts": {"checked": 5, "created": 1, "sent": 1, "queued": 0, "held": 0, "invalid": 0},
                "skip_counts": {"coin:already_placed": 3, "coin:class_stablecoin": 1},
                "candidates": [],
                "stops": [],
                "error": None,
            },
            "history": [],
            "sweeps": {"day": "2026-12-08", "entries": []},
        },
        day_state={"schema": 2, "day": "2026-12-08", "state": "done", "attempt": 1,
                   "started_at": "2026-12-08T07:50:00Z", "ledger_day": "2026-12-08", "ledger_stale": False},
        ledger_day="2026-12-08",
        records=[],
        ledger={"coins": {
            "a": {"state": "member"}, "b": {"state": "member"},
            "c": {"state": "watching"}, "d": {"state": "inactive"},
        }},
        budget={"calls": 4, "neurons": 1200.0},
        call_budget=20,
        neuron_cap=9000,
        venue_summary={"written_at": "2026-12-08T07:30:00Z", "venues": {
            "binance": {"ok": 10, "failed": 0, "attempted": 10, "stopped": False},
            "kraken": {"ok": 8, "failed": 2, "attempted": 10, "stopped": False},
        }},
    )
    kw.update(over)
    return kw


def test_status_renders_mode_pause_last_pass_outcome():
    txt = status_mod.render_status(**_base_kwargs(mode="shadow", paused=True))
    assert "mode shadow (paused)" in txt
    assert "outcome=ran" in txt
    assert "2026-12-08" in txt


def test_status_lists_top_skip_keys_with_counts():
    txt = status_mod.render_status(**_base_kwargs())
    assert "coin:already_placed=3" in txt
    assert "coin:class_stablecoin=1" in txt


def test_status_lists_held_needs_naming_failed_with_reasons():
    recs = [
        {"id": "1", "symbol": "AAA", "state": "held", "history": [{"reason": "old trends"}]},
        {"id": "2", "symbol": "BBB", "state": "needs_naming", "history": [{"reason": "unconfirmed"}]},
        {"id": "3", "symbol": "CCC", "state": "failed", "history": [{"reason": "apply error"}]},
    ]
    txt = status_mod.render_status(**_base_kwargs(records=recs))
    assert "AAA (held: old trends)" in txt
    assert "BBB (needs_naming: unconfirmed)" in txt
    assert "CCC (failed: apply error)" in txt


def test_status_lists_requeued_as_queued():
    recs = [{"id": "4", "symbol": "QQQX", "state": "requeued", "history": [{"reason": "requeued by owner"}]}]
    txt = status_mod.render_status(**_base_kwargs(records=recs))
    assert "Queued" in txt and "QQQX" in txt


def test_status_shows_member_watching_inactive_counts():
    txt = status_mod.render_status(**_base_kwargs())
    assert "member=2" in txt and "watching=1" in txt and "inactive=1" in txt


def test_status_shows_calls_and_neurons_today():
    txt = status_mod.render_status(**_base_kwargs())
    assert "4/20" in txt and "1200/9000" in txt


def test_status_shows_venue_health_per_venue():
    txt = status_mod.render_status(**_base_kwargs())
    assert "binance" in txt and "kraken" in txt


def test_status_venue_file_missing_or_stale_reads_unknown():
    txt_missing = status_mod.render_status(**_base_kwargs(venue_summary=None))
    assert "Venues: unknown" in txt_missing

    stale_ts = (datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc) - timedelta(hours=37)).strftime("%Y-%m-%dT%H:%M:%SZ")
    txt_stale = status_mod.render_status(**_base_kwargs(venue_summary={"written_at": stale_ts, "venues": {"binance": {}}}))
    assert "Venues: unknown" in txt_stale


def test_status_is_trimmed_to_4096():
    many_recs = [
        {"id": f"id{i}", "symbol": f"COIN{i}", "state": "failed", "history": [{"reason": "x" * 120}]}
        for i in range(100)
    ]
    txt = status_mod.render_status(**_base_kwargs(records=many_recs))
    assert len(txt) <= 4096


def test_status_wording_has_no_verdicts_d2():
    txt = status_mod.render_status(**_base_kwargs()).lower()
    for banned in ("buy", "sell", "bullish", "bearish", "overheated", "undervalued", "recommend"):
        assert banned not in txt


def test_status_is_read_only_stores_unchanged():
    assert not rec_mod.record_path().exists()
    r = f.runner("live", api=f.FakeApi(), client=f.FakeClient())
    txt = status_mod.build_status_for_runner(r)
    assert "LLM onboarding:" in txt
    assert not rec_mod.record_path().exists()
    assert st.all_records() == []


def test_status_shows_one_line_from_the_days_sweeps():
    kw = _base_kwargs()
    kw["record"]["sweeps"] = {
        "day": "2026-12-08",
        "entries": [
            {"at": "2026-12-08T08:00:00Z", "key": "deliver:new", "id": "r1", "detail": ""},
            {"at": "2026-12-08T08:00:01Z", "key": "deliver:new", "id": "r2", "detail": ""},
            {"at": "2026-12-08T08:10:00Z", "key": "sweep:expired", "id": "r3", "detail": ""},
        ],
    }
    txt = status_mod.render_status(**kw)
    assert "Sweeps today: 3 (top: deliver:new=2)" in txt

    kw_empty = _base_kwargs()
    kw_empty["record"]["sweeps"] = {"day": "2026-12-07", "entries": [{"key": "deliver:new"}]}
    txt_empty = status_mod.render_status(**kw_empty)
    assert "no sweep outcomes today" in txt_empty


def test_status_waiting_for_todays_ledger_comes_from_the_clock_state():
    now_wait = datetime(2026, 12, 8, 8, 15, tzinfo=BXL).astimezone(timezone.utc)
    txt_wait = status_mod.render_status(**_base_kwargs(
        now=now_wait,
        day_state=None,
        ledger_day="2026-12-07",
        record={"schema": 1, "last": None, "history": [], "sweeps": {"day": None, "entries": []}},
    ))
    assert "waiting for today's ledger" in txt_wait
    assert "2026-12-07" in txt_wait

    # Once done for today, reads from the record instead of waiting
    done_state = clk.mark_done(clk.mark_started("2026-12-08", now_wait, attempt=1, ledger_day="2026-12-08"))
    txt_done = status_mod.render_status(**_base_kwargs(now=now_wait, day_state=done_state, ledger_day="2026-12-08"))
    assert "waiting for today's ledger" not in txt_done
    assert "outcome=ran" in txt_done
