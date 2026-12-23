"""Chaos & regression tests for the 2-layer secret-safe logbook,
FreshnessSupervisor scheduler/bootstrapping invariants, TelegramNotifier
recovery/escalation/quiet-hours flush, adapters, and HTF budget reservation.
"""
from __future__ import annotations

import json
import logging
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.data import (
    cache,
    ccxt_adapter,
    freshness,
    freshness_supervisor,
    logging_config,
    refresh_worker,
    spot_volume_refresh,
    supervisor_adapters,
)
from api.data.dataset_registry import DatasetRegistry, DatasetSpec, REGISTRY, SystemState
from api.data.freshness_supervisor import DatasetRunResult, FreshnessSupervisor, JobContext, _call_handler
from api.data.staging_quarantine import prune_bounded_artifacts
from api.data.supervisor_store import SupervisorStore, iso_z
from api.data.telegram_notifier import TELEGRAM_MAX_MESSAGE_LEN, TelegramNotifier
from api.main import app
from api.scripts import refresh_htf
from api.tests.pair_trading import no_verdict as nv


class FakeClock:
    def __init__(self, start_utc: datetime, start_mono: float = 100.0) -> None:
        self.now_utc = start_utc
        self.now_mono = start_mono

    def utc(self) -> datetime:
        return self.now_utc

    def mono(self) -> float:
        return self.now_mono

    def advance(self, seconds: float) -> None:
        self.now_utc = self.now_utc + timedelta(seconds=seconds)
        self.now_mono += seconds


def _make_tg_transport(sent: list[str]) -> httpx.MockTransport:
    def handler(req: httpx.Request) -> httpx.Response:
        sent.append(json.loads(req.content.decode("utf-8"))["text"])
        return httpx.Response(200, json={"ok": True})

    return httpx.MockTransport(handler)


# ---------------------------------------------------------------------------
# 1. Logbook: SQLite migration, secret redaction, pruning, RotatingFileHandler, API
# ---------------------------------------------------------------------------

def test_supervisor_events_migration_on_existing_db(isolated_cache, tmp_path):
    db_path = tmp_path / "state" / "supervisor.sqlite3"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    # Create legacy v1 DB with ONLY the original 8 tables (no supervisor_events)
    with sqlite3.connect(db_path) as conn:
        for name in (
            "alert_state",
            "circuit_breakers",
            "dataset_state",
            "first_seen_audit",
            "job_checkpoints",
            "quarantine_log",
            "rolling_budgets",
            "supervisor_heartbeat",
        ):
            conn.execute(f"CREATE TABLE {name} (id TEXT PRIMARY KEY)")
        conn.execute("PRAGMA user_version = 1")
        conn.commit()

    store = SupervisorStore(db_path)
    with sqlite3.connect(db_path) as conn:
        tables = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        indexes = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
    assert "supervisor_events" in tables
    assert "idx_supervisor_events_ts_id" in indexes
    row_id = store.record_event("dispatch", dataset_id="btc_1d", status="dispatched")
    assert row_id >= 1


def test_supervisor_events_redaction_truncation_and_rolling_prune(isolated_cache, monkeypatch):
    secrets = {
        "TELEGRAM_BOT_TOKEN": "111222333:SecretBotTokenValueXYZ",
        "TELEGRAM_CHAT_ID": "-100444555666",
        "LSE_API_KEY": "lse-secret-abc-999",
        "PAIR_TRADING_COINGECKO_DEMO_KEY": "cg-demo-secret-888",
        "REDDIT_CLIENT_ID": "reddit-cid-777",
        "REDDIT_CLIENT_SECRET": "reddit-sec-666",
    }
    for k, v in secrets.items():
        monkeypatch.setenv(k, v)

    store = SupervisorStore()
    now = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)
    dirty_detail = (
        f"tok={secrets['TELEGRAM_BOT_TOKEN']} chat={secrets['TELEGRAM_CHAT_ID']} "
        f"lse={secrets['LSE_API_KEY']} cg={secrets['PAIR_TRADING_COINGECKO_DEMO_KEY']} "
        f"rc={secrets['REDDIT_CLIENT_ID']} rs={secrets['REDDIT_CLIENT_SECRET']} "
        f"url=https://api.telegram.org/bot{secrets['TELEGRAM_BOT_TOKEN']}/sendMessage "
        r"win1=C:\Users\jamir\AppData\Local\my_site\secret.dat "
        "win2=D:/secrets/key.txt "
        + ("x" * 700)
    )
    store.record_event(
        "loop_error",
        dataset_id="btc_1d",
        status="error",
        reason=f"failed C:\\Users\\jamir\\file.py {secrets['LSE_API_KEY']}",
        duration_ms=42,
        detail=dirty_detail,
        now_utc=now,
    )
    events = store.list_events(limit=10, dataset_id="btc_1d", event_type="loop_error")
    assert len(events) == 1
    ev = events[0]
    assert len(ev["detail"]) <= 512
    combined = f"{ev['reason']} {ev['detail']}"
    for val in secrets.values():
        assert val not in combined
    assert "api.telegram.org" not in combined
    assert "C:\\Users" not in combined
    assert "D:/secrets" not in combined

    # Rolling prune: deletes >14d rows and bounds to max_rows
    store.record_event("dispatch", dataset_id="eth_1d", now_utc=now - timedelta(days=15))
    for i in range(6):
        store.record_event("dispatch", dataset_id="eth_1d", detail=f"row-{i}", now_utc=now + timedelta(seconds=i))
    removed_age = store.prune_events(now_utc=now + timedelta(seconds=10), max_rows=5000, retention_days=14)
    assert removed_age == 1
    removed_cap = store.prune_events(now_utc=now + timedelta(seconds=10), max_rows=3, retention_days=14)
    assert removed_cap >= 3
    remaining = store.list_events(limit=100)
    assert len(remaining) == 3
    assert [r["detail"] for r in remaining] == ["row-5", "row-4", "row-3"]


def test_rotating_file_handler_secret_redaction_and_pytest_skip(isolated_cache, tmp_path, monkeypatch):
    # Default call under pytest skips file handler creation while suppressing httpx
    assert logging_config.configure_service_logging("api") is None
    assert logging.getLogger("httpx").level >= logging.WARNING
    assert logging.getLogger("httpcore").level >= logging.WARNING

    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "999111222:SecretTestTokenXYZ")
    monkeypatch.setenv("LSE_API_KEY", "lse-top-secret-key")
    monkeypatch.setenv("REDDIT_CLIENT_SECRET", "reddit-top-secret")

    log_dir = tmp_path / "logs"
    log_path = logging_config.configure_service_logging("api", log_dir=log_dir, max_bytes=20000, backup_count=2)
    assert log_path == (log_dir / "api.log").resolve()
    # Idempotent repeat call
    assert logging_config.configure_service_logging("api", log_dir=log_dir) == log_path

    test_logger = logging.getLogger("api.tests.logbook_probe")
    try:
        test_logger.info(
            "config url=https://api.telegram.org/bot999111222:SecretTestTokenXYZ/sendMessage path=C:/Users/jamir/key.dat key=lse-top-secret-key"
        )
        try:
            raise RuntimeError(r"failed reading C:\Users\jamir\telegram.dat with reddit-top-secret")
        except RuntimeError:
            test_logger.exception("boom during probe")
    finally:
        root = logging.getLogger()
        for h in list(root.handlers):
            if getattr(h, "_mysite_service", None) == "api":
                root.removeHandler(h)
                h.close()

    text = log_path.read_text(encoding="utf-8")
    assert "999111222:SecretTestTokenXYZ" not in text
    assert "lse-top-secret-key" not in text
    assert "reddit-top-secret" not in text
    assert "api.telegram.org" not in text
    assert "C:/Users/jamir" not in text
    assert r"C:\Users\jamir" not in text
    assert "Z INFO " in text
    assert "RuntimeError" in text


def test_events_endpoint_and_system_status_recent_events_and_sync_throttle(isolated_cache, monkeypatch):
    monkeypatch.setenv("SCREENER_REFRESH_WORKER", "0")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "555666777:SecretEndpointTok")
    freshness_supervisor.stop_supervisor()

    now = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)
    clock = FakeClock(now)
    store = SupervisorStore()
    store.record_event(
        "dispatch",
        dataset_id="btc_1d",
        status="dispatched",
        reason="scheduled",
        detail="secret=555666777:SecretEndpointTok path=C:\\Users\\jamir\\x",
        now_utc=now,
    )
    store.record_event(
        "finish",
        dataset_id="eth_1d",
        status="current",
        duration_ms=15,
        detail="next_refresh_utc=2026-12-06T12:13:00Z",
        now_utc=now + timedelta(seconds=1),
    )

    client = TestClient(app)
    r_all = client.get("/api/freshness/events")
    assert r_all.status_code == 200
    events = r_all.json()["events"]
    assert len(events) == 2
    assert events[0]["event_type"] == "finish"
    assert "555666777:SecretEndpointTok" not in json.dumps(events)
    assert "C:\\Users\\jamir" not in json.dumps(events)
    assert nv.payload_problems(events) == []

    r_filt = client.get("/api/freshness/events", params={"dataset_id": "btc_1d", "event_type": "dispatch", "limit": 10})
    assert r_filt.status_code == 200
    assert len(r_filt.json()["events"]) == 1
    assert client.get("/api/freshness/events", params={"limit": 201}).status_code == 422

    r_sys = client.get("/api/system/status")
    assert r_sys.status_code == 200
    sys_body = r_sys.json()
    assert len(sys_body["recent_events"]) == 2
    assert nv.payload_problems(sys_body["recent_events"]) == []

    # Sync throttling when live supervisor is running
    sync_calls: list[datetime] = []

    def fake_sync(s, now_utc=None, now_mono=None, notifier=None):
        sync_calls.append(now_utc)
        return True

    monkeypatch.setattr(supervisor_adapters, "sync_pair_trading_telemetry", fake_sync)
    sup = FreshnessSupervisor(
        store=store,
        registry=DatasetRegistry((REGISTRY.get("btc_1d"),)),
        utc_clock=clock.utc,
        mono_clock=clock.mono,
        initial_delay_seconds=3600.0,
        handlers={"btc_1d": lambda ctx: DatasetRunResult(status="current")},
    )
    sup.start()
    freshness_supervisor.set_supervisor(sup, disabled_reason=None)
    try:
        # First call syncs once
        assert client.get("/api/system/status").status_code == 200
        assert len(sync_calls) == 1
        # Within 10s -> throttled on both /api/system/status and /api/freshness/summary
        clock.advance(5.0)
        assert client.get("/api/system/status").status_code == 200
        assert client.get("/api/freshness/summary").status_code == 200
        assert len(sync_calls) == 1
        # Past 10s -> syncs again
        clock.advance(6.0)
        assert client.get("/api/system/status").status_code == 200
        assert len(sync_calls) == 2
    finally:
        freshness_supervisor.stop_supervisor()


# ---------------------------------------------------------------------------
# 2. Supervisor Invariants: try...finally, heap_reconcile, starvation, bootstrapping, DAG
# ---------------------------------------------------------------------------

def test_finish_job_exception_discards_in_flight_reschedules_and_logs_loop_error(isolated_cache, caplog):
    caplog.set_level(logging.ERROR)
    store = SupervisorStore()
    clock = FakeClock(datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc))
    spec = REGISTRY.get("btc_1d")
    sup = FreshnessSupervisor(
        store=store,
        registry=DatasetRegistry((spec,)),
        utc_clock=clock.utc,
        mono_clock=clock.mono,
        handlers={"btc_1d": lambda ctx: DatasetRunResult(status="current")},
    )
    sup.initialize()
    sup._in_flight.add("btc_1d")
    sup._scheduled.pop("btc_1d", None)

    orig_upsert = store.upsert_dataset_state

    def boom(**kwargs):
        raise RuntimeError(r"db failure C:\Users\jamir\secret.db")

    store.upsert_dataset_state = boom  # type: ignore[method-assign]
    ctx = JobContext(dataset_id="btc_1d", spec=spec, store=store, now_utc=clock.utc())
    sup._finish_job(ctx, DatasetRunResult(status="current"))
    store.upsert_dataset_state = orig_upsert  # type: ignore[method-assign]

    assert "btc_1d" not in sup._in_flight
    assert "btc_1d" in sup._scheduled
    err_events = store.list_events(dataset_id="btc_1d", event_type="loop_error")
    assert len(err_events) == 1
    assert "C:\\Users\\jamir" not in (err_events[0]["detail"] or "")
    assert "C:\\Users\\jamir" not in caplog.text


def test_heap_reconcile_recovers_missing_and_overdue_datasets(isolated_cache):
    store = SupervisorStore()
    clock = FakeClock(datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc))
    sent: list[str] = []
    notifier = TelegramNotifier(
        store,
        bot_token="123456:TokenABC",
        chat_id="-100999",
        transport=_make_tg_transport(sent),
        hysteresis_threshold=1,
    )
    spec = DatasetSpec(
        dataset_id="btc_1d",
        domain="screener",
        provider="ccxt",
        recovery_mode="backfillable",
        calendar_profile="crypto_24x7",
        freshness_ttl_seconds=300,
        stale_after_seconds=900,
        proactive_lead_seconds=30,
        priority=1,
    )
    runs = {"n": 0}

    def handler(ctx):
        runs["n"] += 1
        return DatasetRunResult(status="current")

    sup = FreshnessSupervisor(
        store=store,
        registry=DatasetRegistry((spec,)),
        notifier=notifier,
        utc_clock=clock.utc,
        mono_clock=clock.mono,
        handlers={"btc_1d": handler},
    )
    sup.step(wait=True)
    assert runs["n"] == 1

    # (a) Missing from _scheduled & _in_flight -> heap_reconcile immediately pushes and runs it
    with sup._lock:
        sup._scheduled.pop("btc_1d", None)
    clock.advance(1.0)
    sup.step(wait=True)
    assert runs["n"] == 2
    reconcile_missing = store.list_events(dataset_id="btc_1d", event_type="heap_reconcile")
    assert any(e["reason"] == "missing_from_schedule" for e in reconcile_missing)

    # (b) Stored next_refresh_utc far in past (> stale_after_seconds=900) while heap due_mono is in future -> nudges + warns
    with sup._lock:
        sup._push_schedule_locked("btc_1d", 1, clock.mono() + 5000.0, force=True)
        store.upsert_dataset_state(
            dataset_id="btc_1d",
            domain="screener",
            recovery_mode="backfillable",
            status="current",
            last_success_utc=iso_z(clock.utc() - timedelta(seconds=1500)),
            next_refresh_utc=iso_z(clock.utc() - timedelta(seconds=1000)),
            now_utc=clock.utc(),
        )
    clock.advance(1.0)
    sup.step(wait=True)
    assert runs["n"] == 3
    reconcile_overdue = store.list_events(dataset_id="btc_1d", event_type="heap_reconcile")
    assert any(e["reason"] == "schedule_overdue" for e in reconcile_overdue)
    assert any("schedule_overdue" in m for m in sent)


def test_enqueue_symbol_does_not_starve_full_screener_or_leak_15m_to_btc_1d(isolated_cache, monkeypatch):
    store = SupervisorStore()
    clock = FakeClock(datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc))
    specs = (REGISTRY.get("screener_ohlcv"), REGISTRY.get("btc_1d"), REGISTRY.get("eth_1d"))
    seen_screener: list[tuple] = []

    def handle_screener(ctx):
        seen_screener.append((clock.mono(), ctx.symbols))
        return DatasetRunResult(status="current")

    sup = FreshnessSupervisor(
        store=store,
        registry=DatasetRegistry(specs),
        utc_clock=clock.utc,
        mono_clock=clock.mono,
        handlers={
            "screener_ohlcv": handle_screener,
            "btc_1d": lambda ctx: DatasetRunResult(status="current"),
            "eth_1d": lambda ctx: DatasetRunResult(status="current"),
        },
    )
    sup.step(wait=True)
    assert len(seen_screener) == 1 and seen_screener[0][1] == ()
    # screener_ohlcv ttl=180, lead=30 -> full pass due at t + 150s (mono=250.0)

    # At t+100s, targeted 15m symbol enqueue runs SOL 15m, must NOT target btc_1d/eth_1d, and must NOT reset full pass!
    clock.advance(100.0)
    targeted = sup.enqueue_symbol("screener", "SOL", timeframe="15m")
    assert targeted == ["screener_ohlcv"]
    btc_targeted = sup.enqueue_symbol("screener", "BTC", timeframe="15m")
    assert btc_targeted == ["screener_ohlcv"]
    sup.step(wait=True)
    assert len(seen_screener) == 2 and set(seen_screener[1][1]) == {("BTC", "15m"), ("SOL", "15m")}

    # At t+150s (50s later, NOT 150s later!), full pass runs!
    clock.advance(50.0)
    sup.step(wait=True)
    assert len(seen_screener) == 3 and seen_screener[2][1] == ()

    # And run_btc_1d always runs "1d" even if ctx.symbols had "15m"
    fetched: list[tuple[str, str]] = []
    monkeypatch.setattr(ccxt_adapter, "retry_markets_if_latched", lambda: False)
    monkeypatch.setattr(refresh_worker, "pair_is_fresh", lambda *a: False)

    def fake_fetch(sym, tf, exchange=None):
        fetched.append((sym, tf))
        return type("Res", (), {"status": "ok", "df": pd.DataFrame()})()

    monkeypatch.setattr(refresh_worker, "_default_fetch", fake_fetch)
    monkeypatch.setattr(cache, "ohlcv_footer_stats", lambda s, t: (0, None))
    ctx_bad = JobContext(
        dataset_id="btc_1d",
        spec=REGISTRY.get("btc_1d"),
        store=store,
        now_utc=clock.utc(),
        symbols=(("BTC", "15m"),),
    )
    supervisor_adapters.run_btc_1d(ctx_bad)
    assert fetched == [("BTC", "1d"), ("BTC", "1w")]


def test_repush_in_flight_cooldown_does_not_ignore_finish_job_schedule(isolated_cache):
    store = SupervisorStore()
    clock = FakeClock(datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc))
    spec = REGISTRY.get("screener_ohlcv")
    sup = FreshnessSupervisor(
        store=store,
        registry=DatasetRegistry((spec,)),
        utc_clock=clock.utc,
        mono_clock=clock.mono,
        handlers={"screener_ohlcv": lambda ctx: DatasetRunResult(status="current")},
    )
    sup.initialize()
    # Pop batch -> screener_ohlcv is now in _in_flight
    batch = sup._pop_due_batch()
    assert len(batch) == 1
    assert "screener_ohlcv" in sup._in_flight

    # Simulate enqueue while in-flight -> _pop_due_batch puts (1, now_mono + 0.5) repush into _scheduled
    sup.enqueue_dataset("screener_ohlcv", force=False, reason="manual")
    # Drain the forced/pending queue check as if a second trigger happened without queued symbols
    sup._pop_due_batch()
    assert sup._scheduled["screener_ohlcv"][1] == pytest.approx(clock.mono() + 0.5)

    # Clear pending reason/forced and finish the in-flight job -> must overwrite 0.5s repush with full ~150s schedule!
    with sup._lock:
        sup._forced.discard("screener_ohlcv")
        sup._queued_symbols.clear()
        sup._queued_gaps.clear()
    sup._finish_job(batch[0], DatasetRunResult(status="current"))
    assert sup._scheduled["screener_ohlcv"][1] >= clock.mono() + 140.0


def test_bootstrapping_exits_on_p1_warning_unavailable_timeout_and_turned_off(isolated_cache, monkeypatch):
    clock = FakeClock(datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc))
    p1_a = DatasetSpec("p1_a", "screener", "ccxt", "backfillable", "crypto_24x7", 180, 3600, 30, 1)
    p1_b = DatasetSpec("p1_b", "equities", "lse", "backfillable", "xnys_cash", 180, 3600, 30, 1)
    reg = DatasetRegistry((p1_a, p1_b))

    # 1. Warning without last_bar_utc + unavailable -> exits bootstrapping
    store1 = SupervisorStore()
    sup1 = FreshnessSupervisor(
        store=store1,
        registry=reg,
        utc_clock=clock.utc,
        mono_clock=clock.mono,
        handlers={
            "p1_a": lambda ctx: DatasetRunResult(status="warning", reason="degraded"),
            "p1_b": lambda ctx: DatasetRunResult(status="unavailable", reason="network_error"),
        },
    )
    sup1.step(wait=True)
    assert sup1.bootstrapping is False
    assert any(e["event_type"] == "bootstrapping_change" for e in store1.list_events())

    # 2. Timeout fallback -> exits bootstrapping after 120s even if P1 never ran
    store2 = SupervisorStore(isolated_cache / "state" / "sup2.sqlite3")
    sup2 = FreshnessSupervisor(
        store=store2,
        registry=reg,
        utc_clock=clock.utc,
        mono_clock=clock.mono,
        initial_delay_seconds=600.0,
        bootstrap_timeout_seconds=120.0,
    )
    sup2.initialize()
    assert sup2.bootstrapping is True
    clock.advance(121.0)
    sup2.step(wait=True)
    assert sup2.bootstrapping is False

    # 3. Turning off remaining P1 via _record_turned_off_locked refreshes bootstrapping
    store3 = SupervisorStore(isolated_cache / "state" / "sup3.sqlite3")
    sup3 = FreshnessSupervisor(
        store=store3,
        registry=reg,
        utc_clock=clock.utc,
        mono_clock=clock.mono,
        initial_delay_seconds=600.0,
        bootstrap_timeout_seconds=600.0,
    )
    sup3.initialize()
    assert sup3.bootstrapping is True
    turned_off_states = {
        "p1_a": SystemState("p1_a", "dataset", "A", "G", ("/",), "turned_off_manual", False, reason="off"),
        "p1_b": SystemState("p1_b", "dataset", "B", "G", ("/",), "turned_off_manual", False, reason="off"),
    }
    monkeypatch.setattr(sup3, "_system_states", lambda: turned_off_states)
    with sup3._lock:
        sup3._record_turned_off_locked(p1_a, turned_off_states["p1_a"], clock.utc())
    assert sup3.bootstrapping is False


def test_dag_propagation_does_not_rerun_derived_every_150s_tick(isolated_cache):
    store = SupervisorStore()
    clock = FakeClock(datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc))
    specs = (
        DatasetSpec("screener_ohlcv", "screener", "ccxt", "backfillable", "crypto_24x7", 180, 3600, 30, 1),
        DatasetSpec("htf_evidence", "bitcoin_context", "htf", "backfillable", "macro_lag_2bd", 86400, 259200, 900, 2, upstream_ids=("screener_ohlcv",)),
    )
    htf_runs = {"n": 0}
    sup = FreshnessSupervisor(
        store=store,
        registry=DatasetRegistry(specs),
        utc_clock=clock.utc,
        mono_clock=clock.mono,
        priority_stagger_seconds=0.0,
        handlers={
            "screener_ohlcv": lambda ctx: DatasetRunResult(status="current", updated=True),
            "htf_evidence": lambda ctx: htf_runs.__setitem__("n", htf_runs["n"] + 1) or DatasetRunResult(status="current", updated=True),
        },
    )
    sup.step(wait=True)
    assert htf_runs["n"] == 1

    # Advance 150s -> screener_ohlcv runs with updated=True; htf_evidence MUST NOT re-run (TTL=86400s)
    clock.advance(150.0)
    sup.step(wait=True)
    assert htf_runs["n"] == 1


def test_call_handler_does_not_swallow_internal_typeerror(isolated_cache):
    store = SupervisorStore()
    spec = REGISTRY.get("btc_1d")
    ctx = JobContext(dataset_id="btc_1d", spec=spec, store=store, now_utc=datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc))

    calls = {"n": 0}

    def bad_handler(c):
        calls["n"] += 1
        raise TypeError("internal bad type")

    with pytest.raises(TypeError, match="internal bad type"):
        _call_handler(bad_handler, ctx)
    assert calls["n"] == 1
    assert _call_handler(lambda: DatasetRunResult(status="current"), ctx).status == "current"


def test_pair_is_fresh_rejects_stale_bars_and_adapters_populate_last_bar_utc(isolated_cache, monkeypatch):
    now = pd.Timestamp("2026-12-06T12:00:00Z")
    # Write old bars (10 days old) with a brand-new fetched_at -> pair_is_fresh MUST return False!
    old_ts = pd.Timestamp("2026-11-20T00:00:00Z")
    df_old = pd.DataFrame([
        {"timestamp": old_ts, "open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5, "volume": 10.0, "source": "hyperliquid"}
    ])
    cache.write_ohlcv("BTC", "15m", df_old, fetched_at=now - pd.Timedelta(seconds=30))
    assert refresh_worker.pair_is_fresh("BTC", "15m", now) is False

    # run_screener_ohlcv uses live _now() and populates last_bar_utc across current/warning/unavailable
    monkeypatch.setattr(ccxt_adapter, "_now", lambda: now)
    monkeypatch.setattr(ccxt_adapter, "retry_markets_if_latched", lambda: False)
    monkeypatch.setattr(refresh_worker, "_default_symbols", lambda: ["BTC"])
    monkeypatch.setattr(refresh_worker, "_default_universe", lambda: [])
    monkeypatch.setattr(refresh_worker, "BENCHMARK_SYMBOLS", ("BTC",))
    monkeypatch.setattr(refresh_worker, "TICK_TIMEFRAMES", ("15m",))
    monkeypatch.setattr(refresh_worker, "pair_is_fresh", lambda *a: False)
    monkeypatch.setattr(
        refresh_worker,
        "_default_fetch",
        lambda sym, tf, exchange=None: type("Res", (), {"status": "unavailable", "df": pd.DataFrame()})(),
    )
    ctx = JobContext(dataset_id="screener_ohlcv", spec=REGISTRY.get("screener_ohlcv"), store=SupervisorStore(), now_utc=now.to_pydatetime())
    res_unavail = supervisor_adapters.run_screener_ohlcv(ctx)
    assert res_unavail.status == "unavailable"
    assert res_unavail.last_bar_utc == "2026-11-20T00:00:00Z"

    # run_attention_discovery returns warning when symbols non-empty and total_ok == 0 (fact only)
    monkeypatch.setattr(spot_volume_refresh, "_default_symbols", lambda: ["BTC"])
    monkeypatch.setattr(
        spot_volume_refresh,
        "refresh_once",
        lambda *a, **k: {"binance": {"written": 0, "ok": 0, "skipped": 0, "fact": 1, "failed": 0}},
    )
    ctx_att = JobContext(dataset_id="attention_discovery", spec=REGISTRY.get("attention_discovery"), store=SupervisorStore(), now_utc=now.to_pydatetime())
    res_att = supervisor_adapters.run_attention_discovery(ctx_att)
    assert res_att.status == "warning"
    assert res_att.reason == "no_venue_data"


# ---------------------------------------------------------------------------
# 3. Notifier & HTF: retry active_unsent, escalation, clamp, quiet-hours flush, bg-etf
# ---------------------------------------------------------------------------

def test_notifier_active_unsent_retries_warning_to_urgent_escalates_and_clamps(isolated_cache):
    store = SupervisorStore()
    sent: list[str] = []
    fail_mode = {"fail": True}

    def flaky_transport(req: httpx.Request) -> httpx.Response:
        if fail_mode["fail"]:
            raise httpx.ConnectError("down", request=req)
        sent.append(json.loads(req.content.decode("utf-8"))["text"])
        return httpx.Response(200, json={"ok": True})

    notifier = TelegramNotifier(
        store,
        bot_token="123456:TokenXYZ",
        chat_id="-100123",
        transport=httpx.MockTransport(flaky_transport),
        hysteresis_threshold=1,
    )
    day_utc = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)
    night_utc = datetime(2026, 12, 6, 23, 30, tzinfo=timezone.utc)

    # 1. Failed send -> active_unsent; next record_fault after network heals MUST retry instead of deduping!
    r1 = notifier.record_fault("dataset:btc_1d", severity="warning", reason="timeout", now_utc=day_utc)
    assert r1["action"] == "active_unsent"
    fail_mode["fail"] = False
    r2 = notifier.record_fault("dataset:btc_1d", severity="warning", reason="timeout", now_utc=day_utc + timedelta(seconds=10))
    assert r2["action"] == "sent" and r2["sent"] is True
    assert len(sent) == 1

    # 2. Escalation warning -> urgent sends immediately even during quiet hours!
    r3 = notifier.record_fault("dataset:btc_1d", severity="urgent", reason="auth_error", action_required="set-api-key", now_utc=night_utc)
    assert r3["action"] == "sent" and r3["sent"] is True
    assert len(sent) == 2 and "[URGENT]" in sent[1]

    # 3. >4096 char send_text clamps cleanly to < 4096
    res_long = notifier.send_text("A" * 5000)
    assert res_long["sent"] is True
    assert len(sent[-1]) <= TELEGRAM_MAX_MESSAGE_LEN - 1

    # 4. Digest filters idle 0-used pt:* budgets when needed to stay < 4096 chars
    for i in range(80):
        store.upsert_budget_snapshot(
            budget_key=f"pt:idle_host_{i:02d}_long_name_for_overflow",
            window_seconds=60,
            max_units=100,
            used_units=0,
            window_started_utc="2026-12-06T11:59:00Z",
            unlock_at_utc="2026-12-06T12:00:00Z",
            last_attempt_utc="2026-12-06T11:59:00Z",
        )
    store.upsert_budget_snapshot(
        budget_key="pt:active_host",
        window_seconds=60,
        max_units=100,
        used_units=42,
        window_started_utc="2026-12-06T11:59:00Z",
        unlock_at_utc="2026-12-06T12:00:00Z",
        last_attempt_utc="2026-12-06T12:00:00Z",
    )
    digest = notifier.build_digest_message(now_utc=day_utc)
    assert len(digest) < TELEGRAM_MAX_MESSAGE_LEN
    assert "pt:active_host:42/100" in digest
    assert "pt:idle_host_00_long_name_for_overflow" not in digest


def test_quiet_hours_flush_after_0700_brussels(isolated_cache):
    store = SupervisorStore()
    sent: list[str] = []
    notifier = TelegramNotifier(
        store,
        bot_token="123456:TokenXYZ",
        chat_id="-100123",
        transport=_make_tg_transport(sent),
        hysteresis_threshold=1,
    )
    night_utc = datetime(2026, 12, 6, 23, 30, tzinfo=timezone.utc)   # 00:30 Brussels
    morning_utc = datetime(2026, 12, 7, 6, 5, tzinfo=timezone.utc)  # 07:05 Brussels (CET = UTC+1)

    res = notifier.record_fault("dataset:quiet_item", severity="warning", reason="http_5xx", dataset_id="fred_liquidity", now_utc=night_utc)
    assert res["action"] == "suppressed_quiet_hours"
    # Repeat fault calls during quiet hours must NOT emit duplicate alert_suppressed_quiet_hours events
    res_repeat = notifier.record_fault(
        "dataset:quiet_item",
        severity="warning",
        reason="http_5xx",
        dataset_id="fred_liquidity",
        now_utc=night_utc + timedelta(seconds=15),
    )
    assert res_repeat["action"] == "suppressed_quiet_hours"
    assert len(store.list_events(event_type="alert_suppressed_quiet_hours")) == 1
    assert sent == []

    # Still quiet at 00:35 Brussels -> flush_quiet_hours is a no-op
    assert notifier.flush_quiet_hours(night_utc + timedelta(minutes=5))["flushed"] == 0

    # At 07:05 Brussels -> flush_quiet_hours replays the suppressed warning once
    flushed = notifier.flush_quiet_hours(morning_utc)
    assert flushed == {"flushed": 1, "sent": 1}
    assert len(sent) == 1
    assert "dataset:quiet_item" in sent[0]
    ev_types = [e["event_type"] for e in store.list_events(limit=20)]
    assert "alert_suppressed_quiet_hours" in ev_types
    assert "alert_requeued" in ev_types
    assert "alert_sent" in ev_types


def test_persistent_warning_without_action_required_notifies_after_hysteresis_and_recovers(isolated_cache):
    store = SupervisorStore()
    clock = FakeClock(datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc))
    sent: list[str] = []
    notifier = TelegramNotifier(
        store,
        bot_token="123456:TokenXYZ",
        chat_id="-100123",
        transport=_make_tg_transport(sent),
        hysteresis_threshold=2,
    )
    spec = DatasetSpec("btc_1d", "screener", "ccxt", "backfillable", "crypto_24x7", 300, 3600, 30, 1)
    mode = {"status": "warning"}

    from datetime import time as dtime

    sup = FreshnessSupervisor(
        store=store,
        registry=DatasetRegistry((spec,)),
        notifier=notifier,
        utc_clock=clock.utc,
        mono_clock=clock.mono,
        base_retry_backoff_seconds=30.0,
        digest_time_brussels=dtime(23, 59),
        handlers={
            "btc_1d": lambda ctx: DatasetRunResult(
                status=mode["status"],
                reason="partial_symbol_failure" if mode["status"] == "warning" else None,
            )
        },
    )
    # 1st warning -> pending_hysteresis (no Telegram message)
    sup.step(wait=True)
    assert sent == []
    # 2nd warning -> notifies [WARNING]
    clock.advance(31.0)
    sup.step(wait=True)
    assert len(sent) == 1 and "[WARNING] dataset:btc_1d" in sent[0]
    # Recovery -> notifies [RECOVERED]
    mode["status"] = "current"
    clock.advance(61.0)
    sup.step(wait=True)
    assert len(sent) == 2 and "[RECOVERED] dataset:btc_1d" in sent[1]


def test_bg_etf_budget_migration_on_initialize_and_refresh_htf_reservation(isolated_cache, tmp_path, monkeypatch):
    legacy_dir = tmp_path / "localapp" / "my_site" / "htf-budget"
    legacy_dir.mkdir(parents=True)
    legacy_db = legacy_dir / "budget.sqlite3"
    t0 = datetime(2026, 12, 6, 10, 0, tzinfo=timezone.utc)
    with sqlite3.connect(legacy_db) as conn:
        conn.execute("CREATE TABLE attempts(provider TEXT PRIMARY KEY, attempted REAL NOT NULL)")
        conn.execute("INSERT INTO attempts VALUES('bg-etf', ?)", (t0.timestamp(),))
        conn.commit()
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "localapp"))

    store = SupervisorStore()
    sup = FreshnessSupervisor(
        store=store,
        registry=DatasetRegistry((REGISTRY.get("btc_1d"),)),
        initial_delay_seconds=3600.0,
        handlers={"btc_1d": lambda ctx: DatasetRunResult(status="current")},
    )
    sup.initialize()
    row = store.get_budget("bg-etf")
    assert row is not None and row["used_units"] == 1

    # Direct reserve_etf_request with store= reserves in SupervisorStore without touching legacy DB again
    assert refresh_htf.reserve_etf_request(t0 + timedelta(hours=1), store=store) is False
    assert refresh_htf.reserve_etf_request(t0 + timedelta(hours=25), store=store) is True
    row2 = store.get_budget("bg-etf")
    assert row2["used_units"] == 1
    assert row2["window_started_utc"] == "2026-12-07T11:00:00Z"


def test_sync_pair_trading_telemetry_ignores_zero_errors_message_so_halted_surfaces(isolated_cache):
    store = SupervisorStore()
    now = datetime(2026, 12, 6, 22, 30, tzinfo=timezone.utc)
    pt_root = cache.cache_root() / "pair_trading"
    (pt_root / "_collector").mkdir(parents=True, exist_ok=True)
    (pt_root / "_status").mkdir(parents=True, exist_ok=True)

    (pt_root / "_collector" / "heartbeat.json").write_text(
        json.dumps({
            "pid": 4321,
            "started_at": iso_z(now - timedelta(minutes=10)),
            "last_tick": iso_z(now - timedelta(seconds=10)),
            "last_error": {
                "at": iso_z(now - timedelta(seconds=10)),
                "message": "bars-1m: bars 1m: 0 errors",
            },
        }),
        encoding="utf-8",
    )
    (pt_root / "_status" / "bybit-spot.json").write_text(
        json.dumps({
            "last_attempt_at": iso_z(now - timedelta(seconds=10)),
            "last_success_at": iso_z(now - timedelta(minutes=5)),
            "unavailable_since": iso_z(now - timedelta(minutes=2)),
            "reason": "host halted by the ledger",
        }),
        encoding="utf-8",
    )

    assert supervisor_adapters.sync_pair_trading_telemetry(store, now_utc=now) is True
    col = store.get_dataset_state("pair_trading_collector")
    assert col is not None
    assert col["status"] == "warning"
    assert col["reason"] == "halted"


def test_cached_only_skips_refresh_hook_for_known_bad_symbols_and_dedups_fallbacks(isolated_cache, monkeypatch):
    hook_calls: list[tuple[str, str]] = []
    monkeypatch.setattr(ccxt_adapter, "_known_bad_symbols", {"PIEVERSE"})
    monkeypatch.setattr(ccxt_adapter, "_refresh_hook", lambda s, tf: hook_calls.append((s, tf)))
    monkeypatch.setenv("SCREENER_FALLBACK_PROVIDERS", "gate,mexc")

    with ccxt_adapter.cached_reads_only():
        # Known bad symbol with empty primary & fallback caches -> 0 refresh_hook calls
        res_bad = ccxt_adapter.fetch_ohlcv("PIEVERSE", "15m")
        assert res_bad.status == "bad_symbol"
        assert res_bad.note is None
        assert hook_calls == []

        # Unknown (not yet in _known_bad_symbols) with empty caches -> hook called at most once across fallbacks
        res_new = ccxt_adapter.fetch_ohlcv("NEWCOIN", "15m")
        assert res_new.status == "unavailable"
        assert hook_calls == [("NEWCOIN", "15m")]


def test_enqueue_symbol_coalesces_page_reads_and_btc_1d_no_duplicate_run(isolated_cache):
    store = SupervisorStore()
    clock = FakeClock(datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc))
    specs = (REGISTRY.get("screener_ohlcv"), REGISTRY.get("btc_1d"))
    runs: list[tuple[str, tuple]] = []

    sup = FreshnessSupervisor(
        store=store,
        registry=DatasetRegistry(specs),
        utc_clock=clock.utc,
        mono_clock=clock.mono,
        initial_delay_seconds=30.0,
        handlers={
            "screener_ohlcv": lambda ctx: runs.append(("screener_ohlcv", ctx.symbols)) or DatasetRunResult(status="current"),
            "btc_1d": lambda ctx: runs.append(("btc_1d", ctx.symbols)) or DatasetRunResult(status="current"),
        },
    )
    sup.initialize()

    # Targeted force=False symbol_enqueue before cold boot runs -> coalesces within 0.75s batch window
    sup.enqueue_symbol("screener", "BTC", timeframe="1d", force=False)
    sup.enqueue_symbol("screener", "ETH", timeframe="15m", force=False)
    sup.enqueue_symbol("screener", "SOL", timeframe="15m", force=False)
    # Before 0.75s elapses, step() does not fire early micro-jobs
    sup.step(wait=True)
    assert runs == []

    # At +0.75s: runs one batched screener_ohlcv job AND one btc_1d job
    clock.advance(0.75)
    sup.step(wait=True)
    screener_runs = [r for r in runs if r[0] == "screener_ohlcv"]
    btc_runs = [r for r in runs if r[0] == "btc_1d"]
    assert len(screener_runs) == 1
    assert set(screener_runs[0][1]) == {("BTC", "1d"), ("ETH", "15m"), ("SOL", "15m")}
    assert len(btc_runs) == 1

    # Advance past cold-boot delay (30s) -> btc_1d MUST NOT run a duplicate back-to-back run!
    clock.advance(35.0)
    sup.step(wait=True)
    btc_runs_after = [r for r in runs if r[0] == "btc_1d"]
    assert len(btc_runs_after) == 1
    # And btc_1d's next scheduled run is ~780s in the future (900 - 120), NOT in the past
    assert sup._scheduled["btc_1d"][1] > clock.mono() + 700.0


def test_run_screener_ohlcv_refreshes_soon_to_expire_forming_pairs_on_scheduled_sweep(isolated_cache, monkeypatch):
    now = pd.Timestamp("2026-12-06T12:04:00Z")
    # Write FIL 1h fetched 200s ago (FORMING_TTL=300s -> 100s remaining < 150s cadence!)
    df_fil = pd.DataFrame([
        {"timestamp": pd.Timestamp("2026-12-06T12:00:00Z"), "open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5, "volume": 10.0, "source": "hyperliquid"}
    ])
    cache.write_ohlcv("FIL", "1h", df_fil, fetched_at=now - pd.Timedelta(seconds=200))
    # Write BTC 1h fetched 10s ago (290s remaining > 150s -> still fresh!)
    cache.write_ohlcv("BTC", "1h", df_fil, fetched_at=now - pd.Timedelta(seconds=10))

    monkeypatch.setattr(ccxt_adapter, "_now", lambda: now)
    monkeypatch.setattr(ccxt_adapter, "retry_markets_if_latched", lambda: False)
    monkeypatch.setattr(refresh_worker, "_default_symbols", lambda: ["FIL", "BTC"])
    monkeypatch.setattr(refresh_worker, "_default_universe", lambda: [])
    monkeypatch.setattr(refresh_worker, "BENCHMARK_SYMBOLS", ("BTC",))
    monkeypatch.setattr(refresh_worker, "TICK_TIMEFRAMES", ("1h",))

    fetched: list[tuple[str, str]] = []

    def fake_fetch(sym, tf, exchange=None):
        fetched.append((sym, tf))
        return type("Res", (), {"status": "ok", "df": df_fil})()

    monkeypatch.setattr(refresh_worker, "_default_fetch", fake_fetch)

    ctx = JobContext(
        dataset_id="screener_ohlcv",
        spec=REGISTRY.get("screener_ohlcv"),
        store=SupervisorStore(),
        now_utc=now.to_pydatetime(),
        force=False,
        symbols=(),
    )
    res = supervisor_adapters.run_screener_ohlcv(ctx)
    assert res.status == "current"
    assert fetched == [("FIL", "1h")]


def test_probe_api_survives_single_transient_timeout_and_flags_repeated_timeouts(isolated_cache):
    from api.scripts import probe_api_health

    assert probe_api_health.DEFAULT_TIMEOUT_SECONDS == 8.0
    store = SupervisorStore()
    sent: list[str] = []
    notifier = TelegramNotifier(
        store,
        bot_token="123456:TokenXYZ",
        chat_id="-100123",
        transport=_make_tg_transport(sent),
        hysteresis_threshold=1,
    )
    now = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)

    # 1. Single transient TimeoutException -> retried once and succeeds with 0 alerts
    calls = {"n": 0}

    def flaky_timeout(req: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.ReadTimeout("slow health", request=req)
        return httpx.Response(200, json={"status": "ok"})

    r_ok = probe_api_health.probe_once(
        base_url="http://100.64.0.10:8000",
        store=store,
        notifier=notifier,
        transport=httpx.MockTransport(flaky_timeout),
        now_utc=now,
    )
    assert calls["n"] == 2
    assert r_ok["ok"] is True and r_ok["exit_code"] == 0
    assert sent == []

    # 2. Repeated TimeoutException on both attempts -> flags timeout
    def always_timeout(req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("hung", request=req)

    r_down = probe_api_health.probe_once(
        base_url="http://100.64.0.10:8000",
        store=store,
        notifier=notifier,
        transport=httpx.MockTransport(always_timeout),
        now_utc=now + timedelta(seconds=30),
    )
    assert r_down["ok"] is False and r_down["exit_code"] == 1
    assert r_down["reason"] == "timeout"
    assert len(sent) == 1 and "reason=timeout" in sent[0]


def test_freshness_summary_and_retry_block_redact_secrets(isolated_cache, monkeypatch):
    from fastapi.testclient import TestClient

    from api.data.dataset_registry import SystemState
    from api.data.telegram_notifier import redact_secrets
    from api.main import app
    from api.routers import freshness as freshness_router

    monkeypatch.setenv("X_BEARER_TOKEN", "x-bearer-secret-999")
    monkeypatch.setenv("DUNE_API_KEY", "dune-secret-key-888")
    assert redact_secrets("tok=x-bearer-secret-999 key=dune-secret-key-888") == "tok=[REDACTED] key=[REDACTED]"

    fred_spec = REGISTRY.get("fred_liquidity")
    store = SupervisorStore()
    now = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)
    store.upsert_dataset_state(
        dataset_id="fred_liquidity",
        domain=fred_spec.domain,
        recovery_mode=fred_spec.recovery_mode,
        status="unavailable",
        reason="failed with x-bearer-secret-999 at C:\\secret\\file.txt",
        now_utc=now,
    )
    store.upsert_dataset_state(
        dataset_id="btc_1d",
        domain="screener",
        recovery_mode="backfillable",
        status="unavailable",
        reason="auth dune-secret-key-888",
        action_required="set-api-key",
        now_utc=now,
    )

    # evaluate_spec_retry_block redacts ds["reason"] and sys_st.reason
    blk_ds = freshness_router.evaluate_spec_retry_block(store, REGISTRY.get("btc_1d"), now)
    assert blk_ds is not None
    assert "dune-secret-key-888" not in str(blk_ds[1]["reason"])
    assert "[REDACTED]" in str(blk_ds[1]["reason"])

    disabled_state = {
        "btc_1d": SystemState("btc_1d", "dataset", "BTC", "Screener", ("/screener",), "turned_off_manual", False, reason="disabled x-bearer-secret-999")
    }
    blk_sys = freshness_router.evaluate_spec_retry_block(store, REGISTRY.get("btc_1d"), now, system_states=disabled_state)
    assert blk_sys is not None
    assert "x-bearer-secret-999" not in str(blk_sys[1]["reason"])
    assert "[REDACTED]" in str(blk_sys[1]["reason"])

    # get_summary redacts alerts and turned_off_reason
    sys_map = freshness_router.resolve_system_states()
    sys_map["btc_1d"] = disabled_state["btc_1d"]
    monkeypatch.setattr(freshness_router, "resolve_system_states", lambda: sys_map)

    client = TestClient(app)
    resp = client.get("/api/freshness/summary")
    assert resp.status_code == 200
    body = resp.json()
    fred_domain = body["domains"][fred_spec.domain]
    assert all("x-bearer-secret-999" not in a and "C:\\secret" not in a for a in fred_domain["alerts"])
    assert any("[REDACTED]" in a and "[PATH]" in a for a in fred_domain["alerts"])
    screener = body["domains"]["screener"]
    assert screener["turned_off_reason"] is not None
    assert "x-bearer-secret-999" not in screener["turned_off_reason"]
    assert "[REDACTED]" in screener["turned_off_reason"]


def test_configure_service_logging_attaches_filter_to_root_and_uvicorn_handlers_once(isolated_cache, tmp_path, monkeypatch):
    import io

    from api.data.logging_config import SecretRedactingFilter, configure_service_logging

    monkeypatch.setenv("X_BEARER_TOKEN", "x-stream-secret-111")
    monkeypatch.setenv("DUNE_API_KEY", "dune-stream-secret-222")

    root = logging.getLogger()
    uv_access = logging.getLogger("uvicorn.access")
    root_buf = io.StringIO()
    uv_buf = io.StringIO()
    root_stream = logging.StreamHandler(root_buf)
    uv_stream = logging.StreamHandler(uv_buf)
    root.addHandler(root_stream)
    uv_access.addHandler(uv_stream)
    prev_uv_level = uv_access.level
    uv_access.setLevel(logging.INFO)
    try:
        log_path = configure_service_logging("pr254-handler-test", log_dir=tmp_path / "logs")
        configure_service_logging("pr254-handler-test", log_dir=tmp_path / "logs")
        assert log_path is not None

        assert sum(isinstance(f, SecretRedactingFilter) for f in root_stream.filters) == 1
        assert sum(isinstance(f, SecretRedactingFilter) for f in uv_stream.filters) == 1

        uv_access.info("req token=x-stream-secret-111 dune=dune-stream-secret-222 path=C:\\Users\\alice\\key.txt")
        uv_text = uv_buf.getvalue()
        assert "x-stream-secret-111" not in uv_text
        assert "dune-stream-secret-222" not in uv_text
        assert "C:\\Users\\alice" not in uv_text
        assert "[REDACTED]" in uv_text and "[PATH]" in uv_text
    finally:
        uv_access.setLevel(prev_uv_level)
        uv_access.removeHandler(uv_stream)
        root.removeHandler(root_stream)
        for h in list(root.handlers):
            if getattr(h, "_mysite_service", None) == "pr254-handler-test":
                root.removeHandler(h)
                h.close()


def _redacted_line(formatter: logging.Formatter, msg: str, *args) -> tuple[str, logging.LogRecord]:
    """What one handler with the redacting filter writes, and the record it leaves for the next handler."""
    import io

    from api.data.logging_config import SecretRedactingFilter

    buf, seen = io.StringIO(), []
    handler = logging.StreamHandler(buf)
    handler.setFormatter(formatter)
    handler.addFilter(SecretRedactingFilter())
    handler.addFilter(lambda record: seen.append(record) or True)
    logger = logging.Logger("redaction-test")                       # stands alone: no parent, no global state
    logger.addHandler(handler)
    logger.info(msg, *args)
    return buf.getvalue(), seen[0]


def test_uvicorn_writes_one_redacted_line_per_request(monkeypatch, capsys):
    """uvicorn's access formatter unpacks five values from `record.args`. The filter emptied them, so every request
    wrote a traceback of some 80 lines instead of its own line (23-12-26)."""
    from uvicorn.config import LOGGING_CONFIG
    from uvicorn.logging import AccessFormatter

    monkeypatch.setenv("DUNE_API_KEY", "dune-access-secret-333")
    access = AccessFormatter(LOGGING_CONFIG["formatters"]["access"]["fmt"], use_colors=False)
    line, _ = _redacted_line(access, '%s - "%s %s HTTP/%s" %d', "127.0.0.1:50123", "GET",
                             "/api/x?key=dune-access-secret-333&file=C:\\Users\\alice\\k.txt", "1.1", 200)
    assert line == 'INFO:     127.0.0.1:50123 - "GET /api/x?key=[REDACTED]&file=[PATH] HTTP/1.1" 200 OK\n'
    assert capsys.readouterr().err == ""                            # no "--- Logging error ---"


@pytest.mark.parametrize("msg, args, expected", [
    ("key=%s", ("dune-args-secret-444",), "key=[REDACTED]"),
    ("%s failed: %s", ("dune", ValueError("bad key dune-args-secret-444")), "dune failed: bad key [REDACTED]"),
    ("key=%r", ("dune-args-secret-444",), "key='[REDACTED]'"),
    ("key=%(key)s", ({"key": "dune-args-secret-444"},), "key=[REDACTED]"),
    ("chat %d, try %d", (-100987654, 2), "chat [REDACTED], try 2"),                # a secret that is a number
    ("key=dune-args-%s", ("secret-444",), "key=[REDACTED]"),                       # a secret only the whole text shows
    ("reading C:\\%s", ("Users\\alice\\k.txt",), "reading [PATH]"),
    ("100% of dune-args-secret-444", (), "100% of [REDACTED]"),
    ("%s and %s", ("dune-args-secret-444",), "%s and %s"),                         # a broken call still logs its text
    ("%s rows in %.1f s", (12, 0.25), "12 rows in 0.2 s"),
])
def test_redaction_covers_the_message_and_the_arguments(monkeypatch, capsys, msg, args, expected):
    monkeypatch.setenv("DUNE_API_KEY", "dune-args-secret-444")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "-100987654")
    line, record = _redacted_line(logging.Formatter("%(message)s"), msg, *args)
    assert line == expected + "\n"
    left = f"{record.msg!r} {record.args!r}"                        # a later handler reads the same record
    assert not any(part in left for part in ("secret-444", "100987654", "alice"))
    assert capsys.readouterr().err == ""


def test_resolve_alert_survives_corrupt_last_payload_json(isolated_cache):
    store = SupervisorStore()
    sent: list[str] = []
    notifier = TelegramNotifier(
        store,
        bot_token="123456:TokenXYZ",
        chat_id="-100123",
        transport=_make_tg_transport(sent),
        hysteresis_threshold=1,
    )
    now = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)
    conn = store._connect()
    try:
        conn.execute(
            """
            INSERT INTO alert_state(alert_key, severity, state, first_seen_utc, last_sent_utc, occurrence_count, resolved_utc, last_payload_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            ("dataset:corrupt_test", "warning", "active", iso_z(now), iso_z(now), 2, None, "{not-valid-json"),
        )
    finally:
        conn.close()

    res = notifier.resolve_alert("dataset:corrupt_test", now_utc=now + timedelta(minutes=1))
    assert res["action"] == "recovered"
    assert res["sent"] is True
    assert len(sent) == 1 and "[RECOVERED] dataset:corrupt_test" in sent[0]
    row = notifier._get_alert_row("dataset:corrupt_test")
    assert row is not None and row["state"] == "inactive"


# ---------------------------------------------------------------------------
# 4. Venue job: pacing, day-scoped facts, bounded retry/stop (WP7 step 56, AC-A10..AC-A12)
# ---------------------------------------------------------------------------

def _sv_day():
    from datetime import date
    return date(2026, 10, 31)


def test_venue_job_runs_sequentially_with_real_pacing(isolated_cache, monkeypatch):
    from api.data.attention import defillama
    from api.tests.data import test_spot_volume as tsv

    monkeypatch.setattr(defillama, "_directory_cache", None)
    monkeypatch.setattr(defillama, "_ids_cache", {"BTC": "bitcoin"})
    sleeps: list[float] = []
    with httpx.Client(transport=httpx.MockTransport(tsv._handler)) as c:
        spot_volume_refresh.refresh_once(["BTC"], today=_sv_day(), client=c, sleep=sleeps.append)
    assert sleeps == [pace for _, (_, _, pace) in spot_volume_refresh.SOURCES.items()]


def test_not_listed_is_remembered_for_the_utc_day(isolated_cache, monkeypatch):
    from api.data.attention import defillama, venue_status as vs
    from api.tests.data import test_spot_volume as tsv

    monkeypatch.setattr(defillama, "_directory_cache", None)
    monkeypatch.setattr(defillama, "_ids_cache", {})
    calls = []

    def h(req):
        calls.append(req.url.host)
        return tsv._handler(req)

    with httpx.Client(transport=httpx.MockTransport(h)) as c:
        r1 = spot_volume_refresh.refresh_once(["NOPE"], today=_sv_day(), client=c, sleep=lambda s: None)
        assert r1["binance"]["fact"] == 1 and r1["kraken"]["fact"] == 1
        assert vs.facts_path("binance").is_file()
        calls.clear()
        r2 = spot_volume_refresh.refresh_once(["NOPE"], today=_sv_day(), client=c, sleep=lambda s: None)
        assert r2["binance"]["fact"] == 1 and r2["kraken"]["fact"] == 1
        assert calls == []


def test_no_protocol_and_empty_are_remembered_for_the_utc_day(isolated_cache, monkeypatch):
    from api.data.attention import defillama
    from api.data.attention.types import SourceSeries

    called = []

    def fake_fetch(sym, client, today):
        called.append(sym)
        reason = "no protocol" if sym == "NOPROTO" else "empty response"
        return SourceSeries("defillama", sym, [], "unavailable", reason)

    monkeypatch.setattr(spot_volume_refresh, "SOURCES", {"defillama": (fake_fetch, defillama.SOURCE, 0.3)})
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200))) as c:
        r1 = spot_volume_refresh.refresh_once(["NOPROTO", "EMPTY"], today=_sv_day(), client=c, sleep=lambda s: None)
        assert r1["defillama"]["fact"] == 2 and called == ["NOPROTO", "EMPTY"]
        called.clear()
        r2 = spot_volume_refresh.refresh_once(["NOPROTO", "EMPTY"], today=_sv_day(), client=c, sleep=lambda s: None)
        assert r2["defillama"]["fact"] == 2 and called == []


def test_remembered_fact_not_fetched_again_same_day(isolated_cache, monkeypatch):
    from api.data.attention.types import SourceSeries

    called = []

    def fake_fetch(sym, client, today):
        called.append(sym)
        return SourceSeries("exchange_volume", sym, [], "unavailable", "not listed")

    monkeypatch.setattr(spot_volume_refresh, "SOURCES", {"binance": (fake_fetch, "exchange_volume", 0.1)})
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200))) as c:
        spot_volume_refresh.refresh_once(["ZZZ"], today=_sv_day(), client=c, sleep=lambda s: None)
        assert called == ["ZZZ"]
        called.clear()
        r2 = spot_volume_refresh.refresh_once(["ZZZ"], today=_sv_day(), client=c, sleep=lambda s: None)
        assert called == [] and r2["binance"]["fact"] == 1


def test_facts_expire_at_utc_midnight(isolated_cache, monkeypatch):
    from api.data.attention.types import SourceSeries

    called = []

    def fake_fetch(sym, client, today):
        called.append((sym, today))
        return SourceSeries("exchange_volume", sym, [], "unavailable", "not listed")

    monkeypatch.setattr(spot_volume_refresh, "SOURCES", {"binance": (fake_fetch, "exchange_volume", 0.1)})
    d1 = _sv_day()
    d2 = d1 + timedelta(days=1)
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200))) as c:
        spot_volume_refresh.refresh_once(["ZZZ"], today=d1, client=c, sleep=lambda s: None)
        spot_volume_refresh.refresh_once(["ZZZ"], today=d1, client=c, sleep=lambda s: None)
        assert len(called) == 1
        spot_volume_refresh.refresh_once(["ZZZ"], today=d2, client=c, sleep=lambda s: None)
        assert len(called) == 2 and called[-1] == ("ZZZ", d2)


def test_in_run_backoff_is_bounded(isolated_cache, monkeypatch):
    from api.data.attention import venue_status as vs
    from api.data.attention.types import SourceSeries

    # 1. Kraken rate-limited: one wait of KRAKEN_RATE_LIMIT_BACKOFF_SECONDS (5s) + one retry, then venue stops
    k_calls = []

    def fake_kraken(sym, client, today):
        k_calls.append(sym)
        return SourceSeries("kraken_volume", sym, [], "unavailable", "rate-limited: EAPI:Rate limit exceeded")

    # 2. Binance 429: stops immediately, no retry, no extra backoff
    b_calls = []

    def fake_binance(sym, client, today):
        b_calls.append(sym)
        return SourceSeries("exchange_volume", sym, [], "unavailable", "fetch-failed: HTTPStatusError HTTP 429")

    # 3. Coinbase 503: up to 2 retries waiting 1s and 2s, then coin-level failure
    cb_calls = []

    def fake_coinbase(sym, client, today):
        cb_calls.append(sym)
        return SourceSeries("coinbase_volume", sym, [], "unavailable", "fetch-failed: HTTPStatusError HTTP 503")

    monkeypatch.setattr(spot_volume_refresh, "SOURCES", {
        "kraken": (fake_kraken, "kraken_volume", 1.2),
        "binance": (fake_binance, "exchange_volume", 0.1),
        "coinbase": (fake_coinbase, "coinbase_volume", 0.2),
    })
    sleeps: list[float] = []
    report = vs.VenueReport()
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200))) as c:
        out = spot_volume_refresh.refresh_once(["A", "B"], today=_sv_day(), client=c, sleep=sleeps.append, report=report)

    assert k_calls == ["A", "A"]  # 1 initial + 1 retry after 5s backoff, then stopped (B not asked)
    assert spot_volume_refresh.KRAKEN_RATE_LIMIT_BACKOFF_SECONDS in sleeps
    assert out["kraken"]["failed"] == 1 and report.for_venue("kraken").attempted == 1
    assert report.for_venue("kraken").stopped is True and report.for_venue("kraken").stop_cause == "rate limited"

    assert b_calls == ["A"]  # stopped at once, no retry, B not asked
    assert out["binance"]["failed"] == 1 and report.for_venue("binance").attempted == 1
    assert report.for_venue("binance").stopped is True

    assert cb_calls == ["A", "A", "A", "B", "B", "B"]  # 1 + 2 retries per coin (1s, 2s)
    assert 1.0 in sleeps and 2.0 in sleeps
    assert out["coinbase"]["failed"] == 2 and report.for_venue("coinbase").attempted == 2


def test_rate_limited_venue_stops_for_the_run(isolated_cache, monkeypatch):
    from api.data.attention import venue_status as vs
    from api.data.attention.types import SourceSeries

    seen = {"binance": [], "coinbase": []}

    def b451(sym, client, today):
        seen["binance"].append(sym)
        return SourceSeries("exchange_volume", sym, [], "unavailable", "fetch-failed: HTTPStatusError HTTP 451")

    def cb429(sym, client, today):
        seen["coinbase"].append(sym)
        return SourceSeries("coinbase_volume", sym, [], "unavailable", "fetch-failed: HTTPStatusError HTTP 429")

    monkeypatch.setattr(spot_volume_refresh, "SOURCES", {
        "binance": (b451, "exchange_volume", 0.1),
        "coinbase": (cb429, "coinbase_volume", 0.2),
    })
    report = vs.VenueReport()
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200))) as c:
        out = spot_volume_refresh.refresh_once(["A", "B", "C"], today=_sv_day(), client=c, sleep=lambda s: None, report=report)

    assert seen["binance"] == ["A"]
    assert out["binance"] == {"written": 0, "ok": 0, "skipped": 0, "fact": 0, "failed": 1}
    assert report.for_venue("binance").attempted == 1 and report.for_venue("binance").stop_cause == "blocked"
    assert seen["coinbase"] == ["A"]
    assert out["coinbase"] == {"written": 0, "ok": 0, "skipped": 0, "fact": 0, "failed": 1}
    assert report.for_venue("coinbase").attempted == 1 and report.for_venue("coinbase").stop_cause == "rate limited"


def test_three_consecutive_network_failures_stop_the_venue(isolated_cache, monkeypatch):
    from api.data.attention import venue_status as vs
    from api.data.attention.types import SourceSeries

    asked: list[str] = []

    def fake_fetch(sym, client, today):
        asked.append(sym)
        if sym == "OK1":
            return SourceSeries("exchange_volume", sym, [], "unavailable", "not listed")  # resets consecutive count
        return SourceSeries("exchange_volume", sym, [], "unavailable", "fetch-failed: ConnectTimeout")

    monkeypatch.setattr(spot_volume_refresh, "SOURCES", {"binance": (fake_fetch, "exchange_volume", 0.1)})
    report = vs.VenueReport()
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200))) as c:
        # F1, F2 (2 failures), OK1 (resets), F3, F4, F5 (3 consecutive -> stops), F6 (never asked)
        out = spot_volume_refresh.refresh_once(
            ["F1", "F2", "OK1", "F3", "F4", "F5", "F6"], today=_sv_day(), client=c, sleep=lambda s: None, report=report
        )
    assert "F6" not in asked
    assert out["binance"]["failed"] == 5 and out["binance"]["fact"] == 1
    assert report.for_venue("binance").attempted == 6
    assert report.for_venue("binance").stopped is True
    assert report.for_venue("binance").stop_cause == "network errors"


def test_defillama_429_counts_as_fact_for_the_run_but_is_not_remembered(isolated_cache, monkeypatch):
    from api.data.attention.types import SourceSeries

    calls = []

    def dl429(sym, client, today):
        calls.append(sym)
        return SourceSeries("defillama", sym, [], "unavailable", "fetch-failed: HTTPStatusError HTTP 429")

    monkeypatch.setattr(spot_volume_refresh, "SOURCES", {"defillama": (dl429, "defillama", 0.3)})
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200))) as c:
        r1 = spot_volume_refresh.refresh_once(["BTC"], today=_sv_day(), client=c, sleep=lambda s: None)
        r2 = spot_volume_refresh.refresh_once(["BTC"], today=_sv_day(), client=c, sleep=lambda s: None)
    assert r1["defillama"]["fact"] == 1 and r2["defillama"]["fact"] == 1
    assert calls == ["BTC", "BTC"]  # NOT remembered for the day


def test_defillama_protocols_level_4xx_is_not_remembered_for_the_day(isolated_cache, monkeypatch):
    from api.data.attention.types import SourceSeries

    calls = []

    def dl403(sym, client, today):
        calls.append(sym)
        return SourceSeries("defillama", sym, [], "unavailable", "fetch-failed: HTTPStatusError HTTP 403")

    monkeypatch.setattr(spot_volume_refresh, "SOURCES", {"defillama": (dl403, "defillama", 0.3)})
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200))) as c:
        r1 = spot_volume_refresh.refresh_once(["BTC"], today=_sv_day(), client=c, sleep=lambda s: None)
        r2 = spot_volume_refresh.refresh_once(["BTC"], today=_sv_day(), client=c, sleep=lambda s: None)
    assert r1["defillama"]["fact"] == 1 and r2["defillama"]["fact"] == 1
    assert calls == ["BTC", "BTC"]


def test_facts_file_is_written_into_a_fresh_status_folder(isolated_cache, monkeypatch):
    from api.data.attention import venue_status as vs
    from api.data.attention.types import SourceSeries

    assert not vs.status_dir().exists()
    monkeypatch.setattr(
        spot_volume_refresh,
        "SOURCES",
        {"binance": (lambda sym, client, today: SourceSeries("exchange_volume", sym, [], "unavailable", "not listed"),
                     "exchange_volume", 0.1)},
    )
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200))) as c:
        spot_volume_refresh.refresh_once(["NOPE"], today=_sv_day(), client=c, sleep=lambda s: None)
    assert vs.facts_path("binance").is_file()


def test_facts_write_failure_does_not_change_the_counts(isolated_cache, monkeypatch):
    from api.data import cache as cache_mod
    from api.data.attention.types import SourceSeries

    monkeypatch.setattr(
        spot_volume_refresh,
        "SOURCES",
        {"binance": (lambda sym, client, today: SourceSeries("exchange_volume", sym, [], "unavailable", "not listed"),
                     "exchange_volume", 0.1)},
    )
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200))) as c:
        expected = spot_volume_refresh.refresh_once(["NOPE"], today=_sv_day(), client=c, sleep=lambda s: None)

    write_calls = []

    def boom(obj, path):
        write_calls.append(path)
        raise OSError("disk full")

    monkeypatch.setattr(cache_mod, "_atomic_write_json", boom)
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200))) as c:
        actual = spot_volume_refresh.refresh_once(["OTHER"], today=_sv_day(), client=c, sleep=lambda s: None)
    assert write_calls, "facts write must have been attempted"
    assert actual == expected


# ---------------------------------------------------------------------------
# 5. Supervisor adapter run_attention_discovery five-branch result (WP7 step 58, AC-A10..AC-A12, OT-12)
# ---------------------------------------------------------------------------

def _att_ctx(now: datetime | None = None):
    ts = now or datetime(2026, 12, 8, 8, 0, tzinfo=timezone.utc)
    return JobContext(
        dataset_id="attention_discovery",
        spec=REGISTRY.get("attention_discovery"),
        store=SupervisorStore(),
        now_utc=ts,
    )


def _mock_refresh(monkeypatch, counts: dict, details: dict | None = None, *, symbols=("BTC", "ETH")):
    monkeypatch.setattr(spot_volume_refresh, "_default_symbols", lambda: list(symbols))

    def fake_refresh(syms, *, today, client, sleep, stopping=None, report=None):
        if report is not None and details:
            for venue, kw in details.items():
                det = report.for_venue(venue)
                det.attempted = kw.get("attempted", 0)
                det.stopped = kw.get("stopped", False)
                det.stop_cause = kw.get("stop_cause")
                for s in kw.get("samples", []):
                    det.add_sample(s["coin"], s["reason"])
        return counts

    monkeypatch.setattr(spot_volume_refresh, "refresh_once", fake_refresh)


def test_only_single_coin_failures_end_in_warning_naming_them(isolated_cache, monkeypatch):
    _mock_refresh(
        monkeypatch,
        counts={
            "binance": {"written": 100, "ok": 1, "skipped": 0, "fact": 0, "failed": 1},
            "kraken": {"written": 200, "ok": 2, "skipped": 0, "fact": 0, "failed": 0},
        },
        details={
            "binance": {"attempted": 2, "stopped": False},
            "kraken": {"attempted": 2, "stopped": False},
        },
    )
    res = supervisor_adapters.run_attention_discovery(_att_ctx())
    assert res.status == "warning"
    assert res.reason == "binance: 1 coin"


def test_coin_level_failure_sets_next_attempt_to_next_daily_slot(isolated_cache, monkeypatch):
    now = datetime(2026, 12, 8, 8, 0, tzinfo=timezone.utc)
    _mock_refresh(
        monkeypatch,
        counts={
            "binance": {"written": 100, "ok": 1, "skipped": 0, "fact": 0, "failed": 1},
            "kraken": {"written": 100, "ok": 1, "skipped": 0, "fact": 0, "failed": 0},
        },
        details={"binance": {"attempted": 2}, "kraken": {"attempted": 1}},
    )
    res = supervisor_adapters.run_attention_discovery(_att_ctx(now))
    assert res.status == "warning"
    assert res.next_attempt_utc == spot_volume_refresh.next_run_after(now, retry=False)


def test_venue_wide_failure_with_another_venue_ok_is_unavailable_without_breaker(isolated_cache, monkeypatch):
    _mock_refresh(
        monkeypatch,
        counts={
            "binance": {"written": 100, "ok": 2, "skipped": 0, "fact": 0, "failed": 0},
            "kraken": {"written": 0, "ok": 0, "skipped": 0, "fact": 0, "failed": 1},
        },
        details={
            "binance": {"attempted": 2, "stopped": False},
            "kraken": {"attempted": 1, "stopped": True, "stop_cause": "rate limited"},
        },
    )
    res = supervisor_adapters.run_attention_discovery(_att_ctx())
    assert res.status == "unavailable"
    assert res.error_code == "network_error"
    assert res.skip_breaker is True
    assert res.next_attempt_utc is None
    assert "kraken: 1 coin, rate limited" in (res.reason or "")


def test_nothing_succeeded_and_something_failed_is_unavailable_network_error(isolated_cache, monkeypatch):
    _mock_refresh(
        monkeypatch,
        counts={
            "binance": {"written": 0, "ok": 0, "skipped": 0, "fact": 0, "failed": 2},
            "kraken": {"written": 0, "ok": 0, "skipped": 0, "fact": 0, "failed": 2},
        },
        details={
            "binance": {"attempted": 2, "stopped": False},
            "kraken": {"attempted": 2, "stopped": False},
        },
    )
    res = supervisor_adapters.run_attention_discovery(_att_ctx())
    assert res.status == "unavailable"
    assert res.error_code == "network_error"
    assert res.skip_breaker is False
    assert res.reason == "network_error (binance: 2 coins, kraken: 2 coins)"


def test_clean_run_is_current(isolated_cache, monkeypatch):
    _mock_refresh(
        monkeypatch,
        counts={"binance": {"written": 100, "ok": 2, "skipped": 0, "fact": 0, "failed": 0}},
        details={"binance": {"attempted": 2}},
    )
    res = supervisor_adapters.run_attention_discovery(_att_ctx())
    assert res.status == "current"


def test_warning_reason_names_each_failing_venue_with_count(isolated_cache, monkeypatch):
    _mock_refresh(
        monkeypatch,
        counts={
            "binance": {"written": 100, "ok": 1, "skipped": 0, "fact": 0, "failed": 1},
            "kraken": {"written": 100, "ok": 1, "skipped": 0, "fact": 0, "failed": 2},
            "coinbase": {"written": 100, "ok": 2, "skipped": 0, "fact": 0, "failed": 0},
        },
        details={
            "binance": {"attempted": 2},
            "kraken": {"attempted": 3},
            "coinbase": {"attempted": 2},
        },
    )
    res = supervisor_adapters.run_attention_discovery(_att_ctx())
    assert res.status == "warning"
    assert res.reason == "binance: 1 coin, kraken: 2 coins"


def test_branch_order_nothing_succeeded_then_venue_wide_then_coin_level_then_no_venue_data_then_current(isolated_cache, monkeypatch):
    # Branch 1: nothing succeeded + something failed -> unavailable (breaker active)
    _mock_refresh(
        monkeypatch,
        counts={"binance": {"written": 0, "ok": 0, "skipped": 0, "fact": 0, "failed": 1}},
        details={"binance": {"attempted": 1, "stopped": True, "stop_cause": "blocked"}},
    )
    r1 = supervisor_adapters.run_attention_discovery(_att_ctx())
    assert r1.status == "unavailable" and r1.skip_breaker is False and "binance: 1 coin" in r1.reason

    # Branch 2: some succeeded + venue-wide failure -> unavailable (skip_breaker=True)
    _mock_refresh(
        monkeypatch,
        counts={
            "binance": {"written": 100, "ok": 1, "skipped": 0, "fact": 0, "failed": 0},
            "kraken": {"written": 0, "ok": 0, "skipped": 0, "fact": 0, "failed": 2},
        },
        details={"binance": {"attempted": 1}, "kraken": {"attempted": 2}},
    )
    r2 = supervisor_adapters.run_attention_discovery(_att_ctx())
    assert r2.status == "unavailable" and r2.skip_breaker is True and r2.next_attempt_utc is None

    # Branch 3: some succeeded + coin-level failure only -> warning with daily next_attempt_utc
    _mock_refresh(
        monkeypatch,
        counts={
            "binance": {"written": 100, "ok": 1, "skipped": 0, "fact": 0, "failed": 1},
        },
        details={"binance": {"attempted": 2}},
    )
    r3 = supervisor_adapters.run_attention_discovery(_att_ctx())
    assert r3.status == "warning" and r3.next_attempt_utc is not None

    # Branch 4: nothing failed + nothing succeeded + non-empty symbols -> warning no_venue_data
    _mock_refresh(
        monkeypatch,
        counts={"binance": {"written": 0, "ok": 0, "skipped": 0, "fact": 1, "failed": 0}},
        details={"binance": {"attempted": 1}},
    )
    r4 = supervisor_adapters.run_attention_discovery(_att_ctx())
    assert r4.status == "warning" and r4.reason == "no_venue_data"

    # Branch 5: clean -> current
    _mock_refresh(
        monkeypatch,
        counts={"binance": {"written": 0, "ok": 0, "skipped": 1, "fact": 0, "failed": 0}},
        details={"binance": {"attempted": 0}},
    )
    r5 = supervisor_adapters.run_attention_discovery(_att_ctx())
    assert r5.status == "current"


def test_no_report_with_failed_counts_is_not_no_venue_data(isolated_cache, monkeypatch):
    monkeypatch.setattr(spot_volume_refresh, "_default_symbols", lambda: ["BTC", "ETH"])
    monkeypatch.setattr(
        spot_volume_refresh,
        "refresh_once",
        lambda *a, **k: {
            "binance": {"written": 100, "ok": 1, "skipped": 0, "fact": 0, "failed": 1},
        },
    )
    res = supervisor_adapters.run_attention_discovery(_att_ctx())
    assert res.status == "warning"
    assert res.reason == "binance: 1 coin"
    assert res.next_attempt_utc is not None


def test_empty_symbol_list_is_current(isolated_cache, monkeypatch):
    _mock_refresh(monkeypatch, counts={"binance": {"written": 0, "ok": 0, "skipped": 0, "fact": 0, "failed": 0}}, symbols=())
    res = supervisor_adapters.run_attention_discovery(_att_ctx())
    assert res.status == "current"


def test_single_attempted_coin_failing_is_coin_level_not_venue_wide(isolated_cache, monkeypatch):
    _mock_refresh(
        monkeypatch,
        counts={
            "binance": {"written": 100, "ok": 1, "skipped": 0, "fact": 0, "failed": 0},
            "kraken": {"written": 0, "ok": 0, "skipped": 0, "fact": 0, "failed": 1},
        },
        details={
            "binance": {"attempted": 1, "stopped": False},
            "kraken": {"attempted": 1, "stopped": False},
        },
    )
    res = supervisor_adapters.run_attention_discovery(_att_ctx())
    assert res.status == "warning"
    assert res.reason == "kraken: 1 coin"
    assert res.next_attempt_utc is not None


def test_empty_report_keeps_the_no_venue_data_reason(isolated_cache, monkeypatch):
    monkeypatch.setattr(spot_volume_refresh, "_default_symbols", lambda: ["BTC"])
    monkeypatch.setattr(
        spot_volume_refresh,
        "refresh_once",
        lambda *a, **k: {"binance": {"written": 0, "ok": 0, "skipped": 0, "fact": 1, "failed": 0}},
    )
    res = supervisor_adapters.run_attention_discovery(_att_ctx())
    assert res.status == "warning" and res.reason == "no_venue_data"


def test_supervisor_job_passes_declared_paces_unclamped(isolated_cache, monkeypatch):
    captured = {}
    recorded_sleeps = []

    monkeypatch.setattr(spot_volume_refresh, "_default_symbols", lambda: ["BTC"])
    monkeypatch.setattr(supervisor_adapters.time, "sleep", recorded_sleeps.append)

    def fake_refresh(syms, *, today, client, sleep, stopping=None, report=None):
        captured["sleep"] = sleep
        for _, (_, _, pace) in spot_volume_refresh.SOURCES.items():
            sleep(pace)
        return {"binance": {"written": 0, "ok": 1, "skipped": 0, "fact": 0, "failed": 0}}

    monkeypatch.setattr(spot_volume_refresh, "refresh_once", fake_refresh)
    supervisor_adapters.run_attention_discovery(_att_ctx())
    expected = [pace for _, (_, _, pace) in spot_volume_refresh.SOURCES.items()]
    assert recorded_sleeps == expected
    assert 1.2 in recorded_sleeps and 0.3 in recorded_sleeps


def test_supervisor_job_uses_ipv4_client(isolated_cache, monkeypatch):
    from api.data.attention import venue_client

    built = []
    seen_clients = []

    def fake_make_client(**kw):
        c = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200)))
        built.append(c)
        return c

    monkeypatch.setattr(venue_client, "make_client", fake_make_client)
    monkeypatch.setattr(spot_volume_refresh, "_default_symbols", lambda: ["BTC"])
    monkeypatch.setattr(
        spot_volume_refresh,
        "refresh_once",
        lambda syms, *, today, client, sleep, stopping=None, report=None: (
            seen_clients.append(client) or {"binance": {"written": 0, "ok": 1, "skipped": 0, "fact": 0, "failed": 0}}
        ),
    )
    supervisor_adapters.run_attention_discovery(_att_ctx())
    assert len(built) == 1 and seen_clients == built


def test_job_writes_the_status_file_after_every_run(isolated_cache, monkeypatch):
    from api.data.attention import venue_status as vs

    _mock_refresh(
        monkeypatch,
        counts={"binance": {"written": 50, "ok": 1, "skipped": 0, "fact": 0, "failed": 0}},
        details={"binance": {"attempted": 1}},
    )
    assert not vs.status_path().exists()
    supervisor_adapters.run_attention_discovery(_att_ctx())
    doc = vs.read_status()
    assert doc is not None and doc["venues"]["binance"]["ok"] == 1 and doc["venues"]["binance"]["attempted"] == 1


def test_status_write_failure_does_not_change_the_result(isolated_cache, monkeypatch):
    from api.data.attention import venue_status as vs

    _mock_refresh(
        monkeypatch,
        counts={"binance": {"written": 50, "ok": 1, "skipped": 0, "fact": 0, "failed": 0}},
        details={"binance": {"attempted": 1}},
    )
    called = []

    def boom(*a, **kw):
        called.append(1)
        raise OSError("disk full")

    monkeypatch.setattr(vs, "write_status", boom)
    res = supervisor_adapters.run_attention_discovery(_att_ctx())
    assert called == [1]
    assert res.status == "current"
