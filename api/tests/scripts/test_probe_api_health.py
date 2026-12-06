"""Tests for `api/scripts/probe_api_health.py` (dead API & expired heartbeat escalation)."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from api.data.supervisor_store import SupervisorStore, iso_z
from api.data.telegram_notifier import TelegramNotifier
from api.scripts import probe_api_health


def test_probe_api_health_unreachable_hysteresis_escalation_and_recovery(isolated_cache):
    store = SupervisorStore()
    sent: list[str] = []

    def tg_transport(req: httpx.Request) -> httpx.Response:
        sent.append(json.loads(req.content.decode("utf-8"))["text"])
        return httpx.Response(200, json={"ok": True})

    notifier = TelegramNotifier(
        store,
        bot_token="123456:SecretToken",
        chat_id="-100999",
        transport=httpx.MockTransport(tg_transport),
        hysteresis_threshold=2,
    )

    def down_api(_req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    now = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)
    # 1st failure -> pending hysteresis, exits 1, no Telegram spam yet
    r1 = probe_api_health.probe_once(
        base_url="http://100.64.0.10:8000",
        store=store,
        notifier=notifier,
        transport=httpx.MockTransport(down_api),
        hysteresis_threshold=2,
        now_utc=now,
    )
    assert r1["ok"] is False and r1["exit_code"] == 1
    assert r1["reason"] == "network_error"
    assert sent == []

    # 2nd failure -> sends urgent Telegram alert once
    r2 = probe_api_health.probe_once(
        base_url="http://100.64.0.10:8000",
        store=store,
        notifier=notifier,
        transport=httpx.MockTransport(down_api),
        hysteresis_threshold=2,
        now_utc=now + timedelta(seconds=30),
    )
    assert r2["ok"] is False and r2["exit_code"] == 1
    assert len(sent) == 1
    assert "system:api_unreachable" in sent[0]
    assert "123456:SecretToken" not in sent[0]

    # Recovery -> clears alert and emits single recovery notice
    def up_api(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"status": "ok"})

    r3 = probe_api_health.probe_once(
        base_url="http://100.64.0.10:8000",
        store=store,
        notifier=notifier,
        transport=httpx.MockTransport(up_api),
        now_utc=now + timedelta(seconds=60),
    )
    assert r3["ok"] is True and r3["exit_code"] == 0
    assert len(sent) == 2
    assert "RECOVERED" in sent[1]


def test_probe_detects_expired_supervisor_heartbeat(isolated_cache, monkeypatch):
    monkeypatch.delenv("SCREENER_REFRESH_WORKER", raising=False)
    store = SupervisorStore()
    now = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)
    stale_ts = iso_z(now - timedelta(seconds=300))
    store.upsert_heartbeat(
        worker_name="freshness-supervisor",
        pid=999,
        started_at_utc=stale_ts,
        last_tick_utc=stale_ts,
        last_tick_mono=1.0,
    )
    notifier = TelegramNotifier(store, hysteresis_threshold=1)
    res = probe_api_health.probe_once(
        base_url="http://100.64.0.10:8000",
        store=store,
        notifier=notifier,
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, json={"status": "ok"})),
        heartbeat_threshold_seconds=120.0,
        now_utc=now,
    )
    assert res["ok"] is False
    assert res["exit_code"] == 1
    assert res["reason"] == "supervisor_heartbeat_expired"
