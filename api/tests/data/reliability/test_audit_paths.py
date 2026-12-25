"""Step R R1: the audit on the real write paths and in the supervisor (A6, A7, A12, A13, A15, A18, A19).

Fake exchanges and fake handlers only; no provider is called.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

import pandas as pd
import pytest

from api.data import cache, ccxt_adapter, freshness_supervisor, refresh_worker, supervisor_adapters
from api.data.dataset_registry import REGISTRY
from api.data.freshness_supervisor import DatasetRunResult, FreshnessSupervisor, JobContext
from api.data.reliability import audit, status
from api.data.supervisor_store import SupervisorStore
from api.scripts import snapshot_chain_growth, snapshot_narrative
from api.tests.data.reliability._frames import bars, walk
from api.tests.data.test_ccxt_fallback import FakeProvider, _bars
from api.tests.data.test_ccxt_tail_fetch import Clock, TailExchange, _bar_open

NOW = pd.Timestamp("2026-11-02T12:07:00Z")


class MalformedExchange:
    """Hyperliquid answering with bars whose close lies below their low."""

    id = "hyperliquid"
    markets = {"BTC/USDC:USDC": {"swap": True, "spot": False, "base": "BTC", "baseName": "BTC", "active": True}}

    def __init__(self, good: bool = False):
        self.good = good

    def fetch_ohlcv(self, symbol, timeframe="1d", since=None, limit=None):
        rows = _bars(timeframe, base=100.0)
        if self.good:
            return rows
        return [[t, o, h, l, l - 5.0, v] for t, o, h, l, c, v in rows]


@pytest.fixture
def env(isolated_cache, monkeypatch):
    monkeypatch.setattr(ccxt_adapter, "_now", lambda: NOW)
    ccxt_adapter.reset_exchange_cache()
    ccxt_adapter.set_refresh_hook(None)
    monkeypatch.setattr(ccxt_adapter, "_known_bad_symbols", set())
    monkeypatch.setenv("SCREENER_FALLBACK_PROVIDERS", "gate")
    hl = MalformedExchange()
    monkeypatch.setattr(ccxt_adapter, "_exchange", lambda: hl)
    gate = FakeProvider("gate", listed=("BTC",))
    monkeypatch.setattr(ccxt_adapter, "_fallback_exchange", lambda name: gate if name == "gate" else None)
    yield hl, gate
    ccxt_adapter.reset_exchange_cache()


# ------------------------------------------------------------------ ccxt write path (A7, A13, A15)


def test_refused_batch_with_an_empty_cache_is_unavailable_and_the_next_provider_is_tried(env):
    _, gate = env
    r = ccxt_adapter.fetch_ohlcv("BTC", "1d")
    assert r.source == "gate" and r.status == "ok" and not r.df.empty
    assert gate.calls == [("BTC/USDT", "1d")]
    assert cache.read_ohlcv("BTC", "1d").empty


def test_refused_batch_leaves_the_cache_byte_identical(env, monkeypatch):
    hl, _ = env
    hl.good = True
    ccxt_adapter.fetch_ohlcv("BTC", "1h")
    path = cache.ohlcv_path("BTC", "1h")
    before = path.read_bytes()
    hl.good = False
    monkeypatch.setattr(ccxt_adapter, "_now", lambda: NOW + pd.Timedelta(hours=2))  # the cache is due again
    calls = []
    real = hl.fetch_ohlcv
    monkeypatch.setattr(hl, "fetch_ohlcv", lambda *a, **k: calls.append(a) or real(*a, **k))
    r = ccxt_adapter._fetch_one("BTC", "1h", exchange=hl)
    assert calls, "the refetch must reach the exchange"
    assert path.read_bytes() == before
    assert r.note == "audit:contract" and not r.df.empty


def test_refused_batch_with_an_explicit_since_is_unavailable(env):
    hl, _ = env
    hl.good = True
    ccxt_adapter.fetch_ohlcv("BTC", "1d")
    hl.good = False
    since = int((NOW - pd.Timedelta(days=30)).timestamp() * 1000)
    r = ccxt_adapter.fetch_ohlcv("BTC", "1d", since=since)
    assert r.status == "unavailable" and r.note == "audit:contract"


def test_a_tail_ending_in_a_forming_bar_is_written_byte_identical(isolated_cache, monkeypatch):
    """A13: the audit changes nothing on a good tail; the forming bar stays."""
    clock = Clock()
    monkeypatch.setattr(ccxt_adapter, "_now", clock)
    ccxt_adapter.reset_exchange_cache()
    ex = TailExchange(clock)
    audited = ccxt_adapter.fetch_ohlcv("BTC", "1h", exchange=ex)
    assert audited.df["timestamp"].max() == _bar_open("1h", clock())

    def no_audit(dataset_id, df, ctx):
        return audit.AuditVerdict("pass", (), df)

    monkeypatch.setattr(ccxt_adapter.audit, "audit_batch", no_audit)
    ccxt_adapter.fetch_ohlcv("ETH", "1h", exchange=ex)
    assert cache.ohlcv_path("BTC", "1h").read_bytes() == cache.ohlcv_path("ETH", "1h").read_bytes()


# ------------------------------------------------------------------ the planned pair (A19, P14)


@dataclass
class _Res:
    status: str
    df: pd.DataFrame
    note: str | None = None


def _pair(monkeypatch, res):
    monkeypatch.setattr(refresh_worker, "_default_fetch", lambda sym, tf, exchange=None: res)
    return supervisor_adapters._fetch_pair("BTC", "1h")


def test_an_audit_note_makes_the_pair_fail(monkeypatch):
    df = bars("2026-11-01", walk(5, seed=1))
    ok, _, row = _pair(monkeypatch, _Res("stale", df, "audit:contract"))
    assert not ok and (row["status"], row["reason"]) == ("warning", "audit:contract")
    ok, _, row = _pair(monkeypatch, _Res("unavailable", df.iloc[0:0], "audit:soft-403"))
    assert not ok and row["status"] == "unavailable"


def test_a_good_answer_and_a_refetch_note_keep_the_pair_current(monkeypatch):
    df = bars("2026-11-01", walk(5, seed=1))
    ok, _, row = _pair(monkeypatch, _Res("ok", df, "gap-replaced"))
    assert ok and (row["status"], row["reason"]) == ("current", None)


# ------------------------------------------------------------------ supervisor (A6, A12, A18)


def _ctx(store, dataset_id, symbols=()):
    return JobContext(dataset_id=dataset_id, spec=REGISTRY.get(dataset_id), store=store,
                      now_utc=datetime(2026, 11, 2, 12, 7, tzinfo=timezone.utc), symbols=symbols)


def test_call_handler_merges_audited_subsources_into_the_result(isolated_cache):
    store = SupervisorStore()
    history = bars("2026-10-30T00:00Z", walk(80, seed=2))

    def handler(ctx):
        audit.audit_batch("screener_ohlcv", history.tail(3).drop(columns=["close"]), audit.AuditContext(
            provider="gate", subsource_id="SHIB@gate/1h", now_utc=NOW, history=history, timeframe="1h"))
        return DatasetRunResult(status="current", subsources=[{"subsource_id": "SHIB/1h", "status": "current"}],
                                known_subsource_ids=("SHIB/1h", "BTC/1h"))

    res = freshness_supervisor._call_handler(handler, _ctx(store, "screener_ohlcv"))
    (row,) = res.subsources
    assert row["subsource_id"] == "SHIB/1h" and row["status"] == "warning" and row["reason"] == "audit:contract"
    assert any(r["check_id"] == "contract" for r in store.list_audit_results("screener_ohlcv"))


def test_a_handler_without_rows_gets_one_per_audited_subsource(isolated_cache):
    store = SupervisorStore()

    def handler(ctx):
        frame = pd.DataFrame({"date": pd.date_range("2026-01-01", periods=10), "value": range(10, 20)})
        audit.audit_batch("defillama_stablecoins", frame, audit.AuditContext(
            provider="defillama", subsource_id="stablecoin_supply", now_utc=NOW, time_column="date",
            full_history=True))
        return DatasetRunResult(status="current")

    res = freshness_supervisor._call_handler(handler, _ctx(store, "defillama_stablecoins"))
    assert [(r["subsource_id"], r["status"]) for r in res.subsources] == [("stablecoin_supply", "current")]


def test_handler_exception_passes_on_and_a_failing_store_keeps_the_result(isolated_cache, monkeypatch):
    store = SupervisorStore()

    def boom(ctx):
        raise RuntimeError("handler broke")

    with pytest.raises(RuntimeError, match="handler broke"):
        freshness_supervisor._call_handler(boom, _ctx(store, "screener_ohlcv"))

    def locked(*a, **k):
        raise RuntimeError("database is locked")

    monkeypatch.setattr(store, "add_audit_counts", locked)
    monkeypatch.setattr(store, "write_subsources", locked)

    def refused(ctx):
        audit.audit_batch("screener_ohlcv", pd.DataFrame({"timestamp": [NOW]}), audit.AuditContext(
            provider="x", subsource_id="X/1h", now_utc=NOW, timeframe="1h"))
        return DatasetRunResult(status="current", subsources=[{"subsource_id": "X/1h", "status": "current"}])

    res = freshness_supervisor._call_handler(refused, _ctx(store, "screener_ohlcv"))
    assert res.status == "current"
    sup = FreshnessSupervisor(store=store, handlers={})
    sup._write_subsources("screener_ohlcv", res, NOW.to_pydatetime())  # logs, never raises


def test_turned_off_dataset_gives_no_fault_no_breaker_and_no_audit_row(isolated_cache, monkeypatch):
    """A6 and P17."""
    monkeypatch.setenv("SCREENER_REFRESH_WORKER", "0")
    monkeypatch.setenv("SCREENER_DISABLED_SYSTEMS", "btc_1d=owner switch")
    store = SupervisorStore()
    ran: list[str] = []

    def audited(ctx, sid):
        ran.append(sid)
        audit.audit_batch(sid, pd.DataFrame({"timestamp": [NOW]}), audit.AuditContext(
            provider="x", subsource_id="BTC/1d", now_utc=NOW, timeframe="1d"))
        return DatasetRunResult(status="current")

    handlers = {s.dataset_id: (lambda ctx, sid=s.dataset_id: audited(ctx, sid)) for s in REGISTRY.all()}
    sup = FreshnessSupervisor(store=store, handlers=handlers, initial_delay_seconds=0.0,
                              priority_stagger_seconds=0.0)
    sup.initialize()
    sup.step(wait=True)
    assert "btc_1d" not in ran
    row = store.get_dataset_state("btc_1d")
    assert row["consecutive_failures"] == 0
    assert status.data_state(row["status"], row.get("reason")) == "creator_disabled"
    assert store.list_audit_results("btc_1d") == []
    assert store.list_subsources("btc_1d") == []


def test_data_state_of_the_other_rows():
    assert status.data_state("current") == "healthy_single"
    assert status.data_state("warning", "audit:contract") == "quarantined_broken"
    assert status.data_state("warning", "stale") == "stale_last_good"


# ------------------------------------------------------------------ the six partial paths (A12)


def _fake_fetch(failing: set[tuple[str, str]]):
    def fetch(sym, tf, exchange=None):
        df = bars("2026-11-01", walk(3, seed=1))
        if (sym, tf) in failing:
            return _Res("unavailable", df.iloc[0:0])
        return _Res("ok", df)

    return fetch


@pytest.fixture
def ohlcv_env(isolated_cache, monkeypatch):
    monkeypatch.setattr(ccxt_adapter, "retry_markets_if_latched", lambda: None)
    monkeypatch.setattr(ccxt_adapter, "_now", lambda: NOW)
    monkeypatch.setattr(refresh_worker, "pair_is_fresh", lambda sym, tf, now: False)
    monkeypatch.setattr(refresh_worker, "_default_symbols", lambda: ["AAA"])
    monkeypatch.setattr(refresh_worker, "_default_universe", lambda: [])
    return SupervisorStore()


def test_screener_partial_run_leaves_one_row_per_pair(ohlcv_env, monkeypatch):
    monkeypatch.setattr(refresh_worker, "_default_fetch", _fake_fetch({("AAA", "1h")}))
    res = supervisor_adapters.run_screener_ohlcv(_ctx(ohlcv_env, "screener_ohlcv"))
    rows = {r["subsource_id"]: r for r in res.subsources}
    coins = ("AAA", *refresh_worker.BENCHMARK_SYMBOLS)
    assert set(rows) == {f"{c}/{tf}" for c in coins for tf in refresh_worker.TICK_TIMEFRAMES}
    assert rows["AAA/1h"]["status"] == "unavailable" and rows["AAA/4h"]["status"] == "current"
    assert res.status == "warning" and set(res.known_subsource_ids) == set(rows)


def test_screener_targeted_run_and_btc_1d_partial(ohlcv_env, monkeypatch):
    monkeypatch.setattr(refresh_worker, "_default_fetch", _fake_fetch({("BTC", "1d")}))
    res = supervisor_adapters.run_screener_ohlcv(_ctx(ohlcv_env, "screener_ohlcv", symbols=(("AAA", "1h"),)))
    assert res.known_subsource_ids is None  # a targeted run leaves the other rows alone
    res = supervisor_adapters.run_btc_1d(_ctx(ohlcv_env, "btc_1d"))
    assert [(r["subsource_id"], r["status"]) for r in res.subsources] == [("BTC/1d", "unavailable")]


def test_equities_partial_run(isolated_cache, monkeypatch):
    from api.data import equities_refresh, equities_store

    monkeypatch.setattr(equities_store, "load_tickers", lambda: ["AAPL", "VOD"])
    monkeypatch.setattr(equities_refresh, "refresh_ticker",
                        lambda t: {"status": "ok"} if t == "AAPL" else {"status": "unavailable", "reason": "audit:contract"})
    monkeypatch.setattr(equities_refresh, "current_worker", lambda: None)
    monkeypatch.setattr(supervisor_adapters, "_ticker_has_bars", lambda t, now: t == "VOD")
    res = supervisor_adapters.run_equities_bars(_ctx(SupervisorStore(), "equities_bars"))
    rows = {r["subsource_id"]: (r["status"], r["reason"]) for r in res.subsources}
    # A failed ticker with stored bars is `warning`; without any it would be `unavailable` (plan status table).
    assert rows == {"AAPL": ("current", None), "VOD": ("warning", "audit:contract")}
    monkeypatch.setattr(supervisor_adapters, "_ticker_has_bars", lambda t, now: False)
    res = supervisor_adapters.run_equities_bars(_ctx(SupervisorStore(), "equities_bars"))
    assert {r["subsource_id"]: r["status"] for r in res.subsources}["VOD"] == "unavailable"


def test_fred_partial_run(isolated_cache, monkeypatch):
    from api.data import fred_adapter

    def fetch(sid, store=None, now_utc=None):
        df = pd.DataFrame({"date": pd.date_range("2026-10-01", periods=3), "value": [1.0, 2.0, 3.0]})
        return fred_adapter.FredSeriesResult(series_id=sid, df=df, status="stale" if sid == fred_adapter.RRP else "ok")

    monkeypatch.setattr(fred_adapter, "fetch_series", fetch)
    res = supervisor_adapters.run_fred_liquidity(_ctx(SupervisorStore(), "fred_liquidity"))
    rows = {r["subsource_id"]: r["status"] for r in res.subsources}
    assert len(rows) == 5 and rows[fred_adapter.RRP] == "warning" and res.status == "warning"


def test_narrative_partial_run(isolated_cache, monkeypatch):
    summaries = [
        snapshot_narrative.SourceSummary(source="gdelt", written=0, failed=3, total=3, reason="timespan"),
        snapshot_narrative.SourceSummary(source="coingecko", written=5, total=5),
    ]
    monkeypatch.setattr(snapshot_narrative, "run_snapshot", lambda today=None: summaries)
    res = supervisor_adapters.run_narrative_proxies(_ctx(SupervisorStore(), "narrative_proxies"))
    rows = {r["subsource_id"]: (r["status"], r["reason"]) for r in res.subsources}
    assert rows == {"gdelt": ("unavailable", "timespan"), "coingecko": ("current", None)}


def test_onchain_partial_run(isolated_cache, monkeypatch):
    summaries = [
        snapshot_chain_growth.SeriesSummary(source="l2beat", chain_id="base", metric="uops", ok=False, reason="http-500"),
        snapshot_chain_growth.SeriesSummary(source="l2beat", chain_id="arbitrum", metric="uops", ok=True,
                                            last="2026-11-01"),
    ]
    monkeypatch.setattr(snapshot_chain_growth, "run_snapshot", lambda **kw: (summaries, None))
    res = supervisor_adapters.run_onchain_growth(_ctx(SupervisorStore(), "onchain_growth"))
    rows = {r["subsource_id"]: (r["status"], r["reason"]) for r in res.subsources}
    assert rows == {"l2beat/base/uops": ("unavailable", "http-500"), "l2beat/arbitrum/uops": ("current", None)}
    assert res.status == "warning"
