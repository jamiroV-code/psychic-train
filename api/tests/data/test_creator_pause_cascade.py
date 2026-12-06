"""Stage 1 tests for creator-pause ('turned off'), dependency cascade, collectors, API & grouped Telegram digest."""
from __future__ import annotations

import io
import json
import logging
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from api.data import attention_collector, cache, freshness_supervisor
from api.data.dataset_registry import (
    DEFAULT_WORKERS,
    REGISTRY,
    CycleError,
    DatasetRegistry,
    DatasetSpec,
    WorkerSpec,
    get_system_state,
    resolve_system_states,
)
from api.data.freshness_supervisor import DatasetRunResult, FreshnessSupervisor
from api.data.supervisor_store import SupervisorStore
from api.data.telegram_notifier import TelegramNotifier
from api.main import app
from api.scripts import route_feeder


@pytest.fixture(autouse=True)
def _isolate(isolated_cache, monkeypatch):
    monkeypatch.setenv("SCREENER_REFRESH_WORKER", "0")
    freshness_supervisor.stop_supervisor()
    yield
    freshness_supervisor.stop_supervisor()


def test_default_plain_english_names_and_collector_cascade(isolated_cache):
    states = resolve_system_states()

    assert states["narrative_proxies"].display_name == "Narrative Category Trends (Google Trends / CoinGecko / Exchange)"
    assert states["attention_discovery"].display_name == "Coin Spot Volume & Discovery"
    assert states["attention_discovery"].enabled is True
    assert states["attention_discovery"].state == "active"

    mc = states["mysite_collector"]
    assert mc.state == "turned_off_manual"
    assert mc.enabled is False
    assert mc.reason == "due for fixing - choice by creator"

    rf = states["mysite_route_feeder"]
    assert rf.state == "turned_off_cascade"
    assert rf.enabled is False
    assert rf.root_system_id == "mysite_collector"
    assert rf.reason == "auto-paused: X & Reddit Social Collector is turned off (due for fixing - choice by creator)"

    # Aliases resolve cleanly
    assert get_system_state("attention_collector", states) == mc
    assert get_system_state("route_feeder", states) == rf


def test_runtime_toggle_file_env_override_and_cycle_detection(tmp_path, monkeypatch):
    toggles_path = cache.data_root() / "state" / "system_toggles.json"
    toggles_path.parent.mkdir(parents=True, exist_ok=True)
    # Re-enable mysite_collector via runtime toggle file -> feeder also activates
    toggles_path.write_text(json.dumps({"mysite_collector": {"enabled": True}}), encoding="utf-8")
    states = resolve_system_states()
    assert states["mysite_collector"].state == "active"
    assert states["mysite_route_feeder"].state == "active"

    # Disable btc_1d via env override -> cascades to htf_evidence, pairs_cointegration, direction_workbench
    monkeypatch.setenv("SCREENER_DISABLED_SYSTEMS", "btc_1d=exchange maintenance")
    env_states = resolve_system_states()
    assert env_states["btc_1d"].state == "turned_off_manual"
    assert env_states["btc_1d"].reason == "exchange maintenance"
    for dep_id in ("htf_evidence", "pairs_cointegration", "direction_workbench"):
        assert env_states[dep_id].state == "turned_off_cascade"
        assert env_states[dep_id].root_system_id == "btc_1d"
        assert "Bitcoin Daily Benchmark Bars is turned off (exchange maintenance)" in (env_states[dep_id].reason or "")

    # Cycle detection across workers raises CycleError
    w_a = WorkerSpec("w_a", "Worker A", "G", ("/",), depends_on_systems=("w_b",))
    w_b = WorkerSpec("w_b", "Worker B", "G", ("/",), depends_on_systems=("w_a",))
    with pytest.raises(CycleError):
        resolve_system_states(registry=DatasetRegistry(()), workers=(w_a, w_b))


def test_supervisor_skips_turned_off_datasets_without_tripping_breakers(monkeypatch):
    monkeypatch.setenv("SCREENER_DISABLED_SYSTEMS", "btc_1d=due for fixing")
    executed: list[str] = []
    sent_alerts: list[str] = []

    def transport(req: httpx.Request) -> httpx.Response:
        sent_alerts.append(req.content.decode("utf-8"))
        return httpx.Response(200, json={"ok": True})

    store = SupervisorStore()
    notifier = TelegramNotifier(
        store,
        bot_token="123456:secret",
        chat_id="-100123",
        transport=httpx.MockTransport(transport),
        hysteresis_threshold=1,
    )
    handlers = {
        s.dataset_id: (lambda ctx, sid=s.dataset_id: executed.append(sid) or DatasetRunResult(status="current"))
        for s in REGISTRY.all()
    }
    sup = FreshnessSupervisor(
        store=store,
        notifier=notifier,
        handlers=handlers,
        initial_delay_seconds=0.0,
        priority_stagger_seconds=0.0,
    )
    sup.initialize()
    assert sup.enqueue_dataset("btc_1d", force=True) is False
    assert sup.enqueue_dataset("direction_workbench", force=True) is False
    sup.step(wait=True)

    for turned_off_id in ("btc_1d", "htf_evidence", "pairs_cointegration", "direction_workbench"):
        assert turned_off_id not in executed
        row = store.get_dataset_state(turned_off_id)
        assert row is not None
        assert row["status"] in ("turned_off_manual", "turned_off_cascade")
        assert row["consecutive_failures"] == 0
    assert sup.bootstrapping is False
    assert sent_alerts == []


def test_collectors_exit_zero_with_paused_status_when_turned_off(tmp_path, caplog):
    caplog.set_level(logging.INFO)
    # attention_collector: with SCREENER_ATTENTION_PC_WORKER=1 and default turned_off_manual -> exit 0 paused
    code = attention_collector.run(
        env={"SCREENER_ATTENTION_PC_WORKER": "1"},
        respect_system_toggle=True,
    )
    assert code == 0
    assert "status=paused" in caplog.text
    assert "due for fixing - choice by creator" in caplog.text

    # route_feeder: with respect_system_toggle=True and default turned_off_cascade -> exit 0 paused without running
    q_path = tmp_path / "queries.json"
    q_path.write_text("{}", encoding="utf-8")
    out = io.StringIO()
    rf_code = route_feeder.main(
        ["--queries", str(q_path), "--once"],
        out=out,
        respect_system_toggle=True,
    )
    assert rf_code == 0
    assert "status=paused" in out.getvalue()
    assert "turned_off_cascade" in out.getvalue()
    assert "due for fixing - choice by creator" in out.getvalue()


def test_retry_returns_409_and_summary_and_system_expose_paused_state(monkeypatch):
    monkeypatch.setenv("SCREENER_DISABLED_SYSTEMS", "narrative_proxies=due for fixing - choice by creator")
    client = TestClient(app)

    retry_res = client.post("/api/freshness/retry", json={"dataset_id": "narrative_proxies"})
    assert retry_res.status_code == 409
    assert retry_res.json()["detail"]["reason"] == "due for fixing - choice by creator"

    summary = client.get("/api/freshness/summary").json()
    assert summary["turned_off_count"] >= 1
    assert summary["domains"]["narrative"]["status"] == "turned_off_manual"
    assert summary["domains"]["narrative"]["retry_allowed"] is False
    assert summary["domains"]["narrative"]["turned_off_reason"] == "due for fixing - choice by creator"

    sys_status = client.get("/api/system/status").json()
    mc = next(w for w in sys_status["workers"] if w["worker_id"] == "mysite_collector")
    rf = next(w for w in sys_status["workers"] if w["worker_id"] == "mysite_route_feeder")
    assert mc["state"] == "turned_off_manual"
    assert mc["reason"] == "due for fixing - choice by creator"
    assert rf["state"] == "turned_off_cascade"
    assert "X & Reddit Social Collector" in rf["reason"]


def test_grouped_digest_and_toggle_notice_redacted_and_deduped():
    store = SupervisorStore()
    sent: list[str] = []

    def ok_transport(req: httpx.Request) -> httpx.Response:
        sent.append(json.loads(req.content.decode("utf-8"))["text"])
        return httpx.Response(200, json={"ok": True})

    token = "123456789:SecretBotTokenXYZ"
    chat_id = "-100998877"
    notifier = TelegramNotifier(
        store,
        bot_token=token,
        chat_id=chat_id,
        transport=httpx.MockTransport(ok_transport),
    )

    now = datetime(2026, 12, 6, 9, 0, tzinfo=timezone.utc)
    store.upsert_dataset_state(
        dataset_id="screener_ohlcv",
        domain="screener",
        recovery_mode="backfillable",
        status="current",
        auto_healed_count_24h=2,
        now_utc=now,
    )
    store.upsert_dataset_state(
        dataset_id="fred_liquidity",
        domain="regime",
        recovery_mode="backfillable",
        status="warning",
        reason=r"failed reading C:\Users\secret\file.parquet",
        now_utc=now,
    )

    digest = notifier.build_digest_message(now_utc=now)
    assert len(digest) < 4096
    assert "RUNNING:" in digest
    assert "Crypto Screener:" in digest
    assert "[/, /bitcoin-context, /pairs, /screener]" in digest
    assert "TURNED OFF BY CREATOR:" in digest
    assert "X & Reddit Social Collector — due for fixing - choice by creator" in digest
    assert "Free-Proxy Route Feeder — auto-paused: X & Reddit Social Collector is turned off" in digest
    assert "DEGRADED / UNAVAILABLE:" in digest
    assert "Auto-healed 24h: 2" in digest
    assert "Breakers:" in digest
    assert "Quotas:" in digest
    assert r"C:\Users\secret" not in digest
    assert "[PATH]" in digest
    assert token not in digest

    # Toggle notices: [PAUSED] sends once, dedups repeat, then [RESUMED] sends once
    p1 = notifier.record_toggle_notice("mysite_collector", enabled=False, reason="due for fixing - choice by creator", now_utc=now)
    p2 = notifier.record_toggle_notice("mysite_collector", enabled=False, reason="due for fixing - choice by creator", now_utc=now)
    assert p1["action"] == "sent" and p2["action"] == "deduped"
    r1 = notifier.record_toggle_notice("mysite_collector", enabled=True, reason="fixed by creator", now_utc=now)
    assert r1["action"] == "sent"
    assert len(sent) == 2
    assert sent[0].startswith("[PAUSED] X & Reddit Social Collector")
    assert "Free-Proxy Route Feeder" in sent[0]
    assert sent[1].startswith("[RESUMED] X & Reddit Social Collector")
