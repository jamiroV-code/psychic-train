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
