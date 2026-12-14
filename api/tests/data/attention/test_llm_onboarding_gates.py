"""Onboarding gate report, /status gate block, weekly Monday digest line, and exit digest line (AC-B14, AC-B3, OT-26, OT-27)."""
from __future__ import annotations

import json
from datetime import date, datetime, timezone

import pytest

from api.data.attention import llm_onboarding_overlay as ov
from api.data.attention import llm_onboarding_status as status_mod
from api.data.attention import onboarding_settings, onboarding_store, tradeable_markets as tm
from api.tests.data.attention import llm_onboarding_fakes as f
from api.tests.network_guard import deny_network

TODAY = date(2026, 12, 14)   # Monday
MONDAY_UTC = datetime(2026, 12, 14, 8, 0, tzinfo=timezone.utc)
TUESDAY_UTC = datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _iso(monkeypatch, isolated_cache, tmp_path):
    deny_network(monkeypatch)
    monkeypatch.setattr(ov, "ROOT_OVERRIDE", tmp_path / "llm_onboarding")
    ov.reset_caches()
    yield tmp_path
    ov.reset_caches()


def _fresh_venues() -> dict[str, tm.VenueList]:
    return {v: tm.VenueList(v, "ok", TODAY.isoformat(), {"BTC": 1e9}) for v in tm.TRACKED_VENUES}


def test_gate_1_rolling_rule_live_reads_the_ledger_rule_version():
    from api.data.attention import llm_onboarding_gates as gates

    g_v2 = gates.evaluate(ledger={"rule_version": 2, "coins": {}}, today=TODAY, venues=_fresh_venues())[0]
    assert g_v2.passed is True and "rule_version=2" in g_v2.evidence
    g_v1 = gates.evaluate(ledger={"rule_version": 1, "coins": {}}, today=TODAY, venues=_fresh_venues())[0]
    assert g_v1.passed is False


def test_gate_2_overlay_and_class_resolution_live_and_no_member_unclassified_for_more_than_n_days():
    from api.data.attention import llm_onboarding_gates as gates

    # Member unknown for 1 day (<= UNCLASSIFIED_DAYS=3) -> passes
    led_ok = {"rule_version": 2, "coins": {
        "c1": {**f.ledger_entry("C1", state="member", cls="unknown", first_seen="2026-12-13")},
    }}
    assert gates.evaluate(ledger=led_ok, today=TODAY, venues=_fresh_venues())[1].passed is True

    # Member unknown for 5 days (> 3) -> fails
    led_bad = {"rule_version": 2, "coins": {
        "c1": {**f.ledger_entry("C1", state="member", cls="unknown", first_seen="2026-12-01")},
    }}
    assert gates.evaluate(ledger=led_bad, today=TODAY, venues=_fresh_venues())[1].passed is False


def test_gate_3_an_approved_overlay_row_has_bars_in_the_store():
    from api.data.attention import llm_onboarding_gates as gates

    ov_pair = {"entries": {"qqqx-1": {"symbol": "QQQX", "markets": [{"source_id": "binance-spot", "market": "QQQXUSDT"}]}}}
    g_ok = gates.evaluate(
        ledger={"rule_version": 2, "coins": {}}, today=TODAY, overlay_pair=ov_pair,
        venues=_fresh_venues(), last_bar_fn=lambda cid, sid, mkt: datetime(2026, 12, 14, 7, 0, tzinfo=timezone.utc),
    )[2]
    assert g_ok.passed is True

    g_no = gates.evaluate(
        ledger={"rule_version": 2, "coins": {}}, today=TODAY, overlay_pair=ov_pair,
        venues=_fresh_venues(), last_bar_fn=lambda cid, sid, mkt: None,
    )[2]
    assert g_no.passed is False


def test_gate_4_three_venue_lists_fresh_and_the_recorded_owner_answer_od_b14():
    from api.data.attention import llm_onboarding_gates as gates

    assert "OD-B14" in gates.OWNER_ANSWERS["hyperliquid-perp"]
    g_ok = gates.evaluate(ledger={"rule_version": 2, "coins": {}}, today=TODAY, venues=_fresh_venues())[3]
    assert g_ok.passed is True and "OD-B14" in g_ok.evidence

    missing = {**_fresh_venues(), "bybit": tm.VenueList("bybit", "missing")}
    g_bad = gates.evaluate(ledger={"rule_version": 2, "coins": {}}, today=TODAY, venues=missing)[3]
    assert g_bad.passed is False


def test_each_gate_reports_passed_or_not_with_its_evidence():
    from api.data.attention import llm_onboarding_gates as gates

    res = gates.evaluate(ledger={"rule_version": 2, "coins": {}}, today=TODAY, venues=_fresh_venues())
    assert len(res) == 4
    for g in res:
        assert isinstance(g.passed, bool) and isinstance(g.evidence, str) and g.evidence


def test_would_leave_discovery_under_enforce_lists_exact_symbols_and_reasons():
    from api.data.attention import llm_onboarding_gates as gates

    rows = [
        {"id": "c-ok", "symbol": "OKC", "volume_24h": 5e7, "rank": 1},
        {"id": "c-watch", "symbol": "WTC", "volume_24h": 5e7, "rank": 2},
    ]
    led = {"rule_version": 2, "coins": {
        "c-ok": f.ledger_entry("OKC", state="member", cls="normal"),
        "c-watch": f.ledger_entry("WTC", state="watching", cls="normal"),
    }}
    leaving = gates.would_leave(
        config={"universe_rules": {"classes": {}, "not_tradeable": {}, "force_include": []}},
        rows=rows,
        venues=_fresh_venues(),
        today=TODAY,
        ledger=led,
    )
    assert len(leaving) == 1
    assert leaving[0][0] == "WTC" and "probation" in leaving[0][1]


def test_the_report_never_writes_or_changes_the_mode():
    from api.data.attention import llm_onboarding_gates as gates

    before = onboarding_settings.SETTINGS_PATH.read_bytes()
    gates.evaluate(ledger={"rule_version": 2, "coins": {}}, today=TODAY, venues=_fresh_venues())
    assert onboarding_settings.SETTINGS_PATH.read_bytes() == before
    assert onboarding_settings.load().mode == "shadow"


def test_status_shows_the_gate_lines_before_the_trim():
    from api.data.attention import llm_onboarding_gates as gates

    g = gates.evaluate(ledger={"rule_version": 2, "coins": {}}, today=TODAY, venues=_fresh_venues())
    txt = status_mod.render_status(
        mode="live", paused=False, now=MONDAY_UTC, fallback="08:30",
        record={"last": None, "history": [], "sweeps": {"day": None, "entries": []}},
        day_state={}, ledger_day="2026-12-14", records=[], ledger={"rule_version": 2, "coins": {}},
        budget={}, call_budget=20, neuron_cap=8000, venue_summary=None,
        gates=g, would_leave=[("WTC", "in probation")],
    )
    assert "Gates:" in txt
    assert "Would leave under enforce: WTC" in txt
    assert len(txt) <= status_mod.MAX_CHARS


def test_weekly_digest_line_on_monday_only_and_not_in_enforce(tmp_path, monkeypatch):
    from api.data.attention import llm_onboarding_gates as gates

    line_mon = gates.weekly_gate_line(MONDAY_UTC)
    assert line_mon is not None and "Onboarding gates:" in line_mon
    assert gates.weekly_gate_line(TUESDAY_UTC) is None

    # In enforce mode, weekly gate line is suppressed even on Monday
    s_doc = json.loads(onboarding_settings.SETTINGS_PATH.read_text(encoding="utf-8"))
    s_doc["mode"] = "enforce"
    p = tmp_path / "onb_enforce.json"
    p.write_text(json.dumps(s_doc), encoding="utf-8")
    monkeypatch.setattr(onboarding_settings, "SETTINGS_PATH", p)
    assert gates.weekly_gate_line(MONDAY_UTC) is None


def test_line_text_is_left_the_universe_inactive_stored_bars_kept():
    from api.data.attention import llm_onboarding_gates as gates

    onboarding_store.append_log("2026-12-14", [{"source": "ledger", "action": "inactive", "coin_id": "x1", "symbol": "GONE1"}])
    line, max_day = gates.exit_line(MONDAY_UTC)
    assert line == "Left the universe (inactive, stored bars kept): GONE1"
    assert max_day == "2026-12-14"
    gates.mark_exit_announced(max_day)
    assert gates.exit_line(MONDAY_UTC) == (None, None)
