"""Tests for `api/scripts/deploy_alert.py` (one-shot deploy failure alert through TelegramNotifier)."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from api.data.supervisor_store import SupervisorStore
from api.data.telegram_notifier import TelegramNotifier
from api.scripts import deploy_alert


def _notifier(store: SupervisorStore, sent: list[str]) -> TelegramNotifier:
    def _handler(req: httpx.Request) -> httpx.Response:
        sent.append(json.loads(req.content.decode("utf-8"))["text"])
        return httpx.Response(200, json={"ok": True})

    return TelegramNotifier(
        store, bot_token="123456:SecretToken", chat_id="-100999", transport=httpx.MockTransport(_handler)
    )


def test_fault_alerts_once_then_dedupes_then_resolves(isolated_cache):
    store = SupervisorStore()
    sent: list[str] = []
    notifier = _notifier(store, sent)
    now = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)

    r1 = deploy_alert.raise_alert(key="web_build_failed", reason="build_exit_1", notifier=notifier, now_utc=now)
    r2 = deploy_alert.raise_alert(
        key="web_build_failed", reason="build_exit_1", notifier=notifier, now_utc=now + timedelta(minutes=5)
    )
    assert r1["sent"] is True
    assert r2["sent"] is False
    assert len(sent) == 1
    assert "123456:SecretToken" not in sent[0]

    deploy_alert.resolve(key="web_build_failed", notifier=notifier, now_utc=now + timedelta(minutes=10))
    row = notifier._get_alert_row("system:web_build_failed")
    assert row is not None and row["state"] == "inactive"


def test_the_voices_wake_nobody_and_are_told_every_morning(isolated_cache):
    sent: list[str] = []
    notifier = _notifier(SupervisorStore(), sent)
    for day in (2, 3):
        for hour in (0, 3, 5):                                       # 01:30, 04:30 and 06:30 in Brussels
            deploy_alert.raise_alert(key="attention_voices_failed", reason="6_sources_unavailable", notifier=notifier, now_utc=datetime(2027, 1, day, hour, 30, tzinfo=timezone.utc))
        assert len(sent) == day - 2
        notifier.flush_quiet_hours(now_utc=datetime(2027, 1, day, 6, 1, tzinfo=timezone.utc))
        assert len(sent) == day - 1 and "URGENT" not in sent[-1]
    done = deploy_alert.resolve(key="attention_voices_failed", notifier=notifier, now_utc=datetime(2027, 1, 4, 0, 30, tzinfo=timezone.utc))
    notifier.flush_quiet_hours(now_utc=datetime(2027, 1, 4, 6, 1, tzinfo=timezone.utc))
    assert len(sent) == 2 and not done["sent"] and notifier._get_alert_row("system:attention_voices_failed")["state"] == "inactive"


def test_persistent_fault_is_resent_after_a_day(isolated_cache):
    store = SupervisorStore()
    sent: list[str] = []
    notifier = _notifier(store, sent)
    now = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)

    deploy_alert.raise_alert(key="api_sync_failed", reason="uv_sync_exit_1", notifier=notifier, now_utc=now)
    deploy_alert.raise_alert(
        key="api_sync_failed", reason="uv_sync_exit_1", notifier=notifier, now_utc=now + timedelta(hours=23)
    )
    assert len(sent) == 1
    r = deploy_alert.raise_alert(
        key="api_sync_failed", reason="uv_sync_exit_1", notifier=notifier, now_utc=now + timedelta(hours=24, minutes=1)
    )
    assert r["sent"] is True
    assert len(sent) == 2
    # and deduplicated again right after the reminder
    deploy_alert.raise_alert(
        key="api_sync_failed", reason="uv_sync_exit_1", notifier=notifier, now_utc=now + timedelta(hours=25)
    )
    assert len(sent) == 2


def test_unknown_key_refused():
    with pytest.raises(SystemExit):
        deploy_alert.main(["--key", "anything_else", "--reason", "x"])
