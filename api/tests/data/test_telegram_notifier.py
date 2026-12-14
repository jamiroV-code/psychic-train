"""Phase 2 (RFC-002) tests for TelegramNotifier: unconfigured no-op,
redirect refusal, secret/URL/exception redaction, hysteresis, dedup,
Brussels quiet hours, single recovery notice, and daily Brussels morning digest.
"""
from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timezone

import httpx

from api.data.supervisor_store import SupervisorStore
from api.data.telegram_notifier import TelegramNotifier, is_quiet_hours_brussels

TOKEN = "123456789:ABCdefSecretBotTokenXYZ"
CHAT_ID = "-1009988776655"


def test_unconfigured_telegram_is_clean_noop(isolated_cache):
    store = SupervisorStore()
    notifier = TelegramNotifier(store)
    assert notifier.configured is False
    assert notifier.send_text("hello")["error_code"] == "not_configured"
    res = notifier.record_fault("dataset:btc_1d", reason="network_error", immediate=True)
    assert res["sent"] is False
    assert notifier.maybe_send_daily_digest(now_utc=datetime(2026, 12, 4, 9, 0, tzinfo=timezone.utc))["sent"] is False


def test_token_url_and_exception_redaction_and_redirect_refused(isolated_cache, caplog):
    store = SupervisorStore()
    caplog.set_level(logging.INFO)

    def leak_exc_transport(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"failed connecting to https://api.telegram.org/bot{TOKEN}/sendMessage for {CHAT_ID}", request=request)

    n1 = TelegramNotifier(store, bot_token=TOKEN, chat_id=CHAT_ID, transport=httpx.MockTransport(leak_exc_transport))
    res1 = n1.record_fault(
        "dataset:fred_liquidity",
        severity="urgent",
        reason=f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        immediate=True,
        now_utc=datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc),
    )
    assert res1["sent"] is False
    assert res1["error_code"] == "network_error"

    # Redirect must be refused (follow_redirects=False)
    n_redir = TelegramNotifier(
        store,
        bot_token=TOKEN,
        chat_id=CHAT_ID,
        transport=httpx.MockTransport(lambda req: httpx.Response(302, headers={"Location": "https://evil.test"})),
    )
    res_redir = n_redir.send_text(f"alert {TOKEN} {CHAT_ID}")
    assert res_redir == {"sent": False, "error_code": "redirect_refused"}

    # Zero tokens, chat IDs, or Telegram API URLs in logs or SQLite alert_state
    log_text = caplog.text
    assert TOKEN not in log_text
    assert CHAT_ID not in log_text
    assert "api.telegram.org" not in log_text
    with sqlite3.connect(store.db_path) as conn:
        rows = conn.execute("SELECT last_payload_json FROM alert_state").fetchall()
    serialized = " ".join(r[0] for r in rows)
    assert TOKEN not in serialized
    assert CHAT_ID not in serialized
    assert "api.telegram.org" not in serialized


def test_hysteresis_dedup_quiet_hours_and_single_recovery_notice(isolated_cache):
    store = SupervisorStore()
    sent_messages: list[str] = []

    def ok_transport(request: httpx.Request) -> httpx.Response:
        import json
        sent_messages.append(json.loads(request.content.decode("utf-8"))["text"])
        return httpx.Response(200, json={"ok": True})

    notifier = TelegramNotifier(
        store,
        bot_token=TOKEN,
        chat_id=CHAT_ID,
        transport=httpx.MockTransport(ok_transport),
        hysteresis_threshold=2,
    )

    day_noon_utc = datetime(2026, 12, 4, 11, 0, tzinfo=timezone.utc)  # 12:00 Brussels (outside quiet hours)
    night_utc = datetime(2026, 12, 4, 23, 30, tzinfo=timezone.utc)    # 00:30 Brussels (inside quiet hours)
    assert is_quiet_hours_brussels(day_noon_utc) is False
    assert is_quiet_hours_brussels(night_utc) is True

    # 1. Transient single failure -> pending_hysteresis, silent resolve -> 0 Telegram sends
    r1 = notifier.record_fault("dataset:transient", severity="warning", reason="timeout", now_utc=day_noon_utc)
    assert r1["action"] == "pending_hysteresis" and r1["sent"] is False
    clr = notifier.resolve_alert("dataset:transient", now_utc=day_noon_utc)
    assert clr["action"] == "cleared_silently" and clr["sent"] is False
    assert sent_messages == []

    # 2. Quiet hours suppresses warning even after hysteresis threshold, while urgent sends
    notifier.record_fault("dataset:quiet_warn", severity="warning", reason="http_5xx", now_utc=night_utc)
    qw = notifier.record_fault("dataset:quiet_warn", severity="warning", reason="http_5xx", now_utc=night_utc)
    assert qw["action"] == "suppressed_quiet_hours" and qw["sent"] is False
    assert sent_messages == []

    # Outside quiet hours, repeated fault sends once and dedups
    s1 = notifier.record_fault("dataset:quiet_warn", severity="warning", reason="http_5xx", now_utc=day_noon_utc)
    assert s1["action"] == "sent" and s1["sent"] is True
    s2 = notifier.record_fault("dataset:quiet_warn", severity="warning", reason="http_5xx", now_utc=day_noon_utc)
    assert s2["action"] == "deduped" and s2["sent"] is False
    assert len(sent_messages) == 1

    # Single recovery notice (repeat resolve is noop)
    rec1 = notifier.resolve_alert("dataset:quiet_warn", now_utc=day_noon_utc)
    rec2 = notifier.resolve_alert("dataset:quiet_warn", now_utc=day_noon_utc)
    assert rec1["action"] == "recovered" and rec1["sent"] is True
    assert rec2["action"] == "noop" and rec2["sent"] is False
    assert len(sent_messages) == 2
    assert "RECOVERED" in sent_messages[1]


def test_daily_brussels_morning_digest_dst_safe_and_once_per_day(isolated_cache):
    store = SupervisorStore()
    sent_messages: list[str] = []

    def ok_transport(request: httpx.Request) -> httpx.Response:
        import json
        sent_messages.append(json.loads(request.content.decode("utf-8"))["text"])
        return httpx.Response(200, json={"ok": True})

    store.upsert_dataset_state(
        dataset_id="btc_1d",
        domain="screener",
        recovery_mode="backfillable",
        status="current",
        auto_healed_count_24h=3,
    )
    store.reserve_budget("bg-etf", 86400, 1, datetime(2026, 7, 15, 5, 0, tzinfo=timezone.utc))

    notifier = TelegramNotifier(
        store,
        bot_token=TOKEN,
        chat_id=CHAT_ID,
        transport=httpx.MockTransport(ok_transport),
    )

    # Summer CEST (UTC+2): 05:30 UTC == 07:30 Brussels -> before 08:00 digest window
    before = notifier.maybe_send_daily_digest(now_utc=datetime(2026, 7, 15, 5, 30, tzinfo=timezone.utc))
    assert before["sent"] is False and before["reason"] == "before_digest_window"

    # 06:05 UTC == 08:05 Brussels -> sends once
    at_window = notifier.maybe_send_daily_digest(now_utc=datetime(2026, 7, 15, 6, 5, tzinfo=timezone.utc))
    assert at_window == {"sent": True, "digest_date_brussels": "2026-07-15"}
    assert len(sent_messages) == 1
    assert "Auto-healed 24h: 3" in sent_messages[0]
    assert "bg-etf:1/1" in sent_messages[0]

    # Same Brussels day later -> already_sent_today
    later = notifier.maybe_send_daily_digest(now_utc=datetime(2026, 7, 15, 18, 0, tzinfo=timezone.utc))
    assert later["sent"] is False and later["reason"] == "already_sent_today"
    assert store.get_heartbeat("freshness-supervisor")["last_digest_date_brussels"] == "2026-07-15"


# --- narrative onboarding stuck digest line (WP5 step 46, AC-A4, OT-05) -------------------------------------------

def _write_pass_record(day: str, *, created: int = 0, skip_counts: dict | None = None) -> None:
    from api.data.attention import llm_onboarding_record as rec_mod

    rec_mod.write_record({
        "day": day,
        "started_at": f"{day}T07:50:00Z",
        "ended_at": f"{day}T07:51:00Z",
        "outcome": "ran",
        "ledger_day": day,
        "ledger_stale": False,
        "attempt": 1,
        "counts": {"checked": 3, "created": created, "sent": created, "queued": 0, "held": 0, "invalid": 0},
        "skip_counts": skip_counts or {},
        "candidates": [],
        "stops": [],
        "error": None,
    })


def test_digest_has_one_stuck_line_when_created_zero_and_stuck(tmp_path, isolated_cache):
    store = SupervisorStore()
    notifier = TelegramNotifier(store)
    _write_pass_record("2026-07-15", created=0, skip_counts={"coin:blocking_held": 2, "coin:blocking_failed": 1})
    msg = notifier.build_digest_message(now_utc=datetime(2026, 7, 15, 7, 0, tzinfo=timezone.utc))
    stuck_lines = [ln for ln in msg.splitlines() if ln.startswith("Narrative onboarding:")]
    assert len(stuck_lines) == 1
    assert "3 stuck" in stuck_lines[0] and "coin:blocking_held" in stuck_lines[0]


def test_digest_has_no_line_when_created_nonzero(tmp_path, isolated_cache):
    store = SupervisorStore()
    notifier = TelegramNotifier(store)
    _write_pass_record("2026-07-15", created=1, skip_counts={"coin:blocking_held": 2})
    msg = notifier.build_digest_message(now_utc=datetime(2026, 7, 15, 7, 0, tzinfo=timezone.utc))
    assert "Narrative onboarding:" not in msg


def test_digest_has_no_line_when_nothing_stuck(tmp_path, isolated_cache):
    store = SupervisorStore()
    notifier = TelegramNotifier(store)
    _write_pass_record("2026-07-15", created=0, skip_counts={"coin:already_placed": 5})
    msg = notifier.build_digest_message(now_utc=datetime(2026, 7, 15, 7, 0, tzinfo=timezone.utc))
    assert "Narrative onboarding:" not in msg


def test_digest_line_names_count_and_most_frequent_reason(tmp_path, isolated_cache):
    store = SupervisorStore()
    notifier = TelegramNotifier(store)
    _write_pass_record("2026-07-15", created=0, skip_counts={"coin:blocking_failed": 1, "coin:expired_twice": 4})
    msg = notifier.build_digest_message(now_utc=datetime(2026, 7, 15, 7, 0, tzinfo=timezone.utc))
    assert "Narrative onboarding: 5 stuck (top: coin:expired_twice)" in msg


def test_digest_ignores_a_record_from_a_previous_day(tmp_path, isolated_cache):
    store = SupervisorStore()
    notifier = TelegramNotifier(store)
    _write_pass_record("2026-07-14", created=0, skip_counts={"coin:blocking_held": 3})
    msg = notifier.build_digest_message(now_utc=datetime(2026, 7, 15, 7, 0, tzinfo=timezone.utc))
    assert "Narrative onboarding:" not in msg


def test_digest_import_failure_degrades_to_no_line(tmp_path, isolated_cache, monkeypatch):
    import builtins

    store = SupervisorStore()
    notifier = TelegramNotifier(store)
    _write_pass_record("2026-07-15", created=0, skip_counts={"coin:blocking_held": 2})

    orig_import = builtins.__import__

    def fail_record_import(name, globals=None, locals=None, fromlist=(), level=0):
        if "llm_onboarding_record" in name or (fromlist and "llm_onboarding_record" in fromlist):
            raise ImportError("simulated missing module")
        return orig_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", fail_record_import)
    msg = notifier.build_digest_message(now_utc=datetime(2026, 7, 15, 7, 0, tzinfo=timezone.utc))
    assert "Daily Freshness Digest" in msg
    assert "Narrative onboarding:" not in msg


def test_telegram_notifier_import_graph_unchanged():
    import ast
    import inspect
    from api.data import telegram_notifier

    tree = ast.parse(inspect.getsource(telegram_notifier))
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith("api.data.attention"), alias.name
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            assert not mod.startswith("api.data.attention"), mod


def _make_store(_tmp_path):
    return SupervisorStore()


def _make_notifier(store: SupervisorStore, sent: list[str]) -> TelegramNotifier:
    import json as _json

    def transport(req: httpx.Request) -> httpx.Response:
        body = _json.loads(req.content.decode("utf-8"))
        sent.append(str(body.get("text") or ""))
        return httpx.Response(200, json={"ok": True, "result": {"message_id": len(sent)}})

    return TelegramNotifier(store, bot_token=TOKEN, chat_id=CHAT_ID, transport=httpx.MockTransport(transport))


def test_digest_names_each_newly_inactive_coin_once(isolated_cache, tmp_path):
    from api.data.attention import onboarding_store

    store = _make_store(tmp_path)
    sent = []
    notifier = _make_notifier(store, sent)
    onboarding_store.append_log("2026-07-15", [
        {"source": "ledger", "action": "inactive", "coin_id": "c1", "symbol": "EX1"},
    ])
    res = notifier.maybe_send_daily_digest(now_utc=datetime(2026, 7, 15, 8, 0, tzinfo=timezone.utc))
    assert res["sent"] is True
    assert "Left the universe (inactive, stored bars kept): EX1" in sent[-1]

    # Next day with no new inactive coins does not repeat EX1
    res2 = notifier.maybe_send_daily_digest(now_utc=datetime(2026, 7, 16, 8, 0, tzinfo=timezone.utc))
    assert res2["sent"] is True
    assert "EX1" not in sent[-1]


def test_a_skipped_digest_still_names_the_coin_once_through_the_cursor(isolated_cache, tmp_path):
    from api.data.attention import onboarding_store

    store = _make_store(tmp_path)
    sent = []
    notifier = _make_notifier(store, sent)
    onboarding_store.append_log("2026-07-14", [
        {"source": "ledger", "action": "inactive", "coin_id": "c1", "symbol": "SKIP1"},
    ])
    # Digest skipped on 07-14, runs on 07-15 -> still names SKIP1
    res = notifier.maybe_send_daily_digest(now_utc=datetime(2026, 7, 15, 8, 0, tzinfo=timezone.utc))
    assert res["sent"] is True
    assert "Left the universe (inactive, stored bars kept): SKIP1" in sent[-1]


def test_cursor_advances_only_after_a_successful_send(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import onboarding_store

    store = _make_store(tmp_path)
    sent = []
    notifier = _make_notifier(store, sent)
    onboarding_store.append_log("2026-07-15", [
        {"source": "ledger", "action": "inactive", "coin_id": "c1", "symbol": "FAIL1"},
    ])
    monkeypatch.setattr(notifier, "send_text", lambda text: {"sent": False, "reason": "net"})
    res = notifier.maybe_send_daily_digest(now_utc=datetime(2026, 7, 15, 8, 0, tzinfo=timezone.utc))
    assert res["sent"] is False
    assert onboarding_store.read_json("exit_digest_cursor.json") is None


def test_digest_import_failure_degrades_to_no_line(isolated_cache, tmp_path, monkeypatch):
    import builtins

    store = _make_store(tmp_path)
    notifier = _make_notifier(store, [])
    orig_import = builtins.__import__

    def fail_gates(name, globals=None, locals=None, fromlist=(), level=0):
        if "llm_onboarding_gates" in name or (fromlist and "llm_onboarding_gates" in fromlist):
            raise ImportError("simulated missing gates")
        return orig_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", fail_gates)
    msg = notifier.build_digest_message(now_utc=datetime(2026, 7, 13, 8, 0, tzinfo=timezone.utc))  # Monday
    assert "Daily Freshness Digest" in msg
    assert "Onboarding gates:" not in msg
    assert "Left the universe" not in msg


