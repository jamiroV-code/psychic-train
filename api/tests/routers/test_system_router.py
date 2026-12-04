"""Phase 3 tests for GET /api/system/status: schema, relative quarantine paths, redaction, and copy guard."""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.data import freshness_supervisor
from api.data.circuit_breaker import CircuitBreaker
from api.data.dataset_registry import REGISTRY
from api.data.staging_quarantine import quarantine_payload
from api.data.supervisor_store import SupervisorStore, iso_z
from api.main import app

BANNED_VERDICT_WORDS = re.compile(r"\b(?:aggressive|delta-neutral|delta\s+neutral|passive|bullish|bearish)\b", re.IGNORECASE)
SECRET_TOKEN = "999888777:AAABBBCCCDDD_secret_bot_token_1234"
SECRET_CHAT = "-100999888777"


@pytest.fixture(autouse=True)
def _isolate(isolated_cache, monkeypatch):
    monkeypatch.setenv("SCREENER_REFRESH_WORKER", "0")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", SECRET_TOKEN)
    monkeypatch.setenv("TELEGRAM_CHAT_ID", SECRET_CHAT)
    monkeypatch.setenv("LSE_API_KEY", "lse-secret-value-xyz")
    freshness_supervisor.stop_supervisor()
    yield
    freshness_supervisor.stop_supervisor()


def test_system_status_contract_redaction_relative_paths_and_no_banned_words(isolated_cache):
    now = datetime(2026, 12, 4, 17, 30, tzinfo=timezone.utc)
    store = SupervisorStore()
    store.upsert_heartbeat(
        worker_name="freshness-supervisor",
        pid=4321,
        started_at_utc=iso_z(now - timedelta(hours=2)),
        last_tick_utc=iso_z(now),
        last_tick_mono=10.0,
        bootstrapping=False,
        revision=7,
    )
    store.upsert_dataset_state(
        dataset_id="fred_liquidity",
        domain="regime",
        recovery_mode="backfillable",
        status="current",
        last_success_utc=iso_z(now),
        last_bar_utc="2026-12-02T00:00:00Z",
        next_refresh_utc=iso_z(now + timedelta(hours=6)),
        auto_healed_count_24h=2,
        now_utc=now,
    )
    store.upsert_dataset_state(
        dataset_id="regime_composite",
        domain="regime",
        recovery_mode="derived",
        status="warning",
        reason="stale_cache",
        upstream_dataset_id="defillama_stablecoins",
        next_attempt_utc=iso_z(now + timedelta(minutes=10)),
        auto_healed_count_24h=1,
        now_utc=now,
    )
    store.reserve_budget("bg-etf", 86400, 1, now_utc=now)
    store.reserve_budget("retry:btc_1d", 60, 1, now_utc=now)  # internal cooldown must not pollute rolling_budgets
    cb = CircuitBreaker(store, failure_threshold=1, cooldown_seconds=900.0)
    cb.record_failure("defillama", "http_5xx", now_utc=now)
    quarantine_payload(
        store,
        dataset_id="fred_liquidity",
        provider="fred",
        reason="schema-drift",
        payload_bytes=b'{"bad":"schema"}',
        now_utc=now,
    )
    # Plant a legacy absolute quarantine row to verify sanitization on read
    store.record_quarantine_entry(
        dataset_id="equities_bars",
        provider="lse",
        reason="malformed-payload",
        quarantine_path="C:/Users/secret/quarantine/equities_bars/bad.bin",
        payload_sha256="abc123",
        created_at_utc=iso_z(now),
    )

    resp = TestClient(app).get("/api/system/status")
    assert resp.status_code == 200
    body = resp.json()

    assert body["freshness_revision"] == 7
    assert body["auto_healed_count_24h"] == 3
    assert [d["dataset_id"] for d in body["datasets"]] == [s.dataset_id for s in REGISTRY.topological_order()]
    fred = next(d for d in body["datasets"] if d["dataset_id"] == "fred_liquidity")
    assert fred["data_day"] == "2026-12-02"
    assert fred["recovery_mode"] == "backfillable"
    assert fred["calendar_profile"] == "macro_lag_2bd"
    comp = next(d for d in body["datasets"] if d["dataset_id"] == "regime_composite")
    assert comp["upstream_dataset_id"] == "defillama_stablecoins"
    assert comp["next_attempt_utc"] is not None

    assert [b["budget_key"] for b in body["rolling_budgets"]] == ["bg-etf"]
    assert body["rolling_budgets"][0]["locked"] is True
    assert len(body["circuit_breakers"]) == 1
    assert body["circuit_breakers"][0]["provider"] == "defillama"
    assert body["circuit_breakers"][0]["state"] == "open"

    assert len(body["quarantine_log"]) == 2
    for q in body["quarantine_log"]:
        qp = q["quarantine_path"]
        assert not Path(qp).is_absolute()
        assert ":" not in qp and not qp.startswith("/") and ".." not in qp

    serialized = json.dumps(body)
    assert SECRET_TOKEN not in serialized
    assert SECRET_CHAT not in serialized
    assert "lse-secret-value-xyz" not in serialized
    assert "api.telegram.org" not in serialized
    assert not BANNED_VERDICT_WORDS.search(serialized)


def test_system_router_and_models_have_no_banned_verdict_words():
    root = Path(__file__).resolve().parents[2]
    for rel in ("routers/system.py", "routers/freshness.py", "models/freshness.py"):
        text = (root / rel).read_text(encoding="utf-8")
        assert not BANNED_VERDICT_WORDS.search(text), rel
