"""Collector core (Phase 02 Steps E1-E5) with a fake clock, fake sources and a recording ledger. No network."""
from __future__ import annotations

import json
import os
import threading
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pandas as pd
import pytest

from api.data.pair_trading import bar_store, budget, collector, collector_heartbeat, collector_jobs, sources
from api.data.pair_trading.bars_binance_spot import FetchResult
from api.tests.pair_trading.fixtures.bars.helpers import install
from api.data.pair_trading import coingecko_coin_profile, supply_inputs_coingecko
from api.data.pair_trading import activity_coingecko_derivatives, activity_coingecko_tickers
from api.data.pair_trading import coingecko_categories, coingecko_global, coingecko_market_chart    # Phase 08
from api.data.pair_trading import supply_treasury_coingecko                                          # Phase 06 S2
from api.data.pair_trading import headlines_jobs                                                     # Phase 05a

DAY0 = datetime(2026, 11, 21, tzinfo=timezone.utc)
WEIGHT = {"api.binance.com": 2, "api.bybit.com": 1, "api.kraken.com": 1}
UNLOCK_STAGE1_JOB_FACTORIES = [supply_inputs_coingecko.collector_jobs, coingecko_coin_profile.collector_jobs]
PHASE04_JOB_FACTORIES = [activity_coingecko_tickers.collector_jobs, activity_coingecko_derivatives.collector_jobs]
PHASE08_JOB_FACTORIES = [coingecko_market_chart.collector_jobs, coingecko_global.collector_jobs,  # Phase 08 (R-4)
                         coingecko_categories.collector_jobs]
PHASE06_S2_JOB_FACTORIES = [supply_treasury_coingecko.collector_jobs]                     # Phase 06 Stage 2 (R-4)
PHASE05A_JOB_FACTORIES = [headlines_jobs.collector_jobs]                                  # Phase 05a (R-4)


class Clock:
    def __init__(self, t: datetime):
        self.t = t.timestamp()

    def __call__(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        self.t += s


class Ledger:
    """In-memory ledger with the real share file's rolling windows; keeps a full log of every grant."""

    def __init__(self):
        self.rows = budget.load_shares()
        self.grants: dict[str, list[tuple[float, int]]] = defaultdict(list)     # full log, for the assertions
        self.live: dict[str, deque] = defaultdict(deque)                        # grants inside the window
        self.total: dict[str, int] = defaultdict(int)
        self.halted: dict[str, float] = {}

    def _used(self, host, now):
        w = self.rows[host].windows[0].window_seconds
        q = self.live[host]
        while q and q[0][0] <= now - w:
            self.total[host] -= q.popleft()[1]
        return self.total[host]

    def acquire(self, host, weight, *, caller, timeout_s, clock, sleep):
        share = self.rows[host].windows[0].share
        deadline = clock() + timeout_s
        while True:
            now = clock()
            if self.halted.get(host, 0) > now:
                return budget.Refused(host, "halted", self.halted[host])
            if self._used(host, now) + weight <= share:
                self.grants[host].append((now, weight))
                self.live[host].append((now, weight))
                self.total[host] += weight
                return budget.Grant(host, weight, caller, now)
            w = self.rows[host].windows[0].window_seconds
            wait = self.live[host][0][0] + w - now + 1e-6
            if now + wait > deadline:
                return budget.Refused(host, "share-exhausted", now + wait)
            sleep(wait)

    def snapshot(self, *, clock):
        now = clock()
        return {h: SimpleNamespace(used=self._used(h, now), share=r.windows[0].share,
                                   halted_until=self.halted[h] if self.halted.get(h, 0) > now else None)
                for h, r in self.rows.items()}

    def max_in_window(self, host):
        """Largest total inside any rolling window ending at a grant (two-pointer walk)."""
        w = self.rows[host].windows[0].window_seconds
        ts, best, total, lo = self.grants[host], 0, 0, 0
        for t, x in ts:
            total += x
            while ts[lo][0] <= t - w:
                total -= ts[lo][1]
                lo += 1
            best = max(best, total)
        return best


class Source:
    """A fake venue serving every grid bar from `listing` up to now, at most `depth` bars back."""

    def __init__(self, host, *, listing=DAY0 - timedelta(days=4000), depth=None, fail_coins=(), calls=None,
                 sparse=False):
        self.host, self.listing, self.depth, self.fail_coins = host, listing, depth, set(fail_coins)
        self.sparse = sparse                                    # first and last bar only (memory store in the day run)
        self.calls = calls if calls is not None else []

    def __call__(self, market, interval, start, end, *, now, ctx):
        self.calls.append((market.market, interval, start, end))
        g = ctx.ledger.acquire(self.host, WEIGHT[self.host], caller="t", timeout_s=60, clock=ctx.clock,
                               sleep=ctx.sleep)
        if isinstance(g, budget.Refused):
            return FetchResult([], "source-unavailable", f"ledger refused {self.host}: {g.reason}", 0)
        if market.market in self.fail_coins:
            return FetchResult([], "source-unavailable", "HTTP 500", 1)
        step = bar_store.STEP_S[interval]
        start_s, end_s, now_s = (int(pd.Timestamp(x).timestamp()) for x in (start, end, now))
        lo = max(start_s, int(self.listing.timestamp()))
        lo = -(-lo // step) * step
        newest = now_s // step * step - step
        if self.depth is not None:
            lo = max(lo, newest - step * (self.depth - 1))
        hi = min(newest, -(-end_s // step) * step - step)
        if hi < lo:
            return FetchResult([], "ok", "", 1)
        ts = lambda x: pd.Timestamp(x, unit="s", tz="UTC")  # noqa: E731
        if self.sparse:
            return FetchResult([_row(ts(lo), market), _row(ts(hi), market)], "ok", "", 1)
        return FetchResult([_row(ts(t), market) for t in range(lo, hi + 1, step)], "ok", "", 1)


def _row(t, market):
    return {"ts_open": t.to_pydatetime(), "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume_base": 1.0,
            "volume_quote": 1.0, "trade_count": 1, "taker_buy_base": 1.0, "source_id": market.source_id,
            "market": market.market, "quote": market.quote, "fetched_at": DAY0}


class MemoryStore:
    """Replaces the store in the simulated day: keeps first and newest bar per series only."""

    def __init__(self):
        self.first, self.last, self.writes = {}, {}, 0

    def write(self, cid, sid, market, interval, rows, *, now):
        k = (cid, sid, market, interval)
        ts = [pd.Timestamp(r["ts_open"]) for r in rows]
        self.first[k] = min([*ts, self.first.get(k, max(ts))])
        self.last[k] = max([*ts, self.last.get(k, min(ts))])
        self.writes += 1
        return len(rows)


@pytest.fixture
def real_sources(tmp_path, monkeypatch, isolated_cache):
    """The committed registry and source file (approved binance-spot, bybit-spot, kraken-spot), real shares."""
    monkeypatch.setenv("PAIR_TRADING_IDENTITY_PATH", str(collector.identity.DEFAULT_PATH))
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(sources.DEFAULT_PATH))
    monkeypatch.setattr(budget, "SHARES_PATH", budget.DEFAULT_SHARES_PATH)


def _ctx(clock, ledger, fetchers):
    return collector.Context(clock=clock, sleep=clock.sleep, ledger=ledger, fetchers=fetchers)


def test_simulated_day_inside_every_share(real_sources, monkeypatch):
    store = MemoryStore()
    monkeypatch.setattr(collector.bar_store, "write_bars", store.write)
    monkeypatch.setattr(collector.bar_store, "last_bar", lambda *k: store.last.get(k))
    monkeypatch.setattr(collector.bar_store, "first_bar", lambda *k: store.first.get(k))
    monkeypatch.setattr(collector.bar_store, "prune", lambda now: 0)
    clock, ledger = Clock(DAY0), Ledger()
    fetchers = {sid: Source(collector.HOSTS[sid], sparse=True) for sid in ("binance-spot", "bybit-spot", "kraken-spot")}
    ctx = _ctx(clock, ledger, fetchers)
    jobs = [j for f in (collector.bar_sweep_jobs, collector.conversion_jobs, collector.backfill_jobs,
                        collector.prune_jobs) for j in f()]
    bar_series = collector.series("bars")
    assert len(bar_series) == 203                               # 103 Binance + 100 Bybit verified spot markets
    last, runs = {}, defaultdict(int)
    end = (DAY0 + timedelta(days=1)).timestamp()
    while clock() < end:
        for name, r in collector.run_once(clock(), jobs, last, ctx):
            runs[name] += 1
        clock.sleep(collector.TICK_S)
    for host in ("api.binance.com", "api.bybit.com", "api.kraken.com"):
        assert 0 < ledger.max_in_window(host) <= ledger.rows[host].windows[0].share
    assert runs["bars-1m"] >= 280 and runs["bars-15m"] >= 94 and runs["bars-1h"] >= 23 and runs["bars-1d"] in (1, 2)   # at start, then 00:05 UTC
    now = pd.Timestamp(clock(), unit="s", tz="UTC")
    for cid, sid, m in bar_series:                               # forward sweeps kept up all day
        assert now - store.last[(cid, sid, m.market, "1m")] <= pd.Timedelta(minutes=12)
        for iv in ("1m", "15m", "1h"):                          # backfill reached the retention start
            assert store.first[(cid, sid, m.market, iv)] <= now - bar_store.RETENTION[iv] + pd.Timedelta(hours=1)


def test_backfill_yields_to_forward_sweeps(real_sources):
    jobs = [j for f in (collector.backfill_jobs, collector.bar_sweep_jobs) for j in f()]
    order = []
    for j in jobs:
        j.run = (lambda name: lambda ctx: order.append(name) or collector.JobResult(ok=True))(j.name)
    collector.run_once(DAY0.timestamp() + 300, jobs, {}, _ctx(Clock(DAY0), Ledger(), {}))
    assert order[-1] == "backfill" and order[0].startswith("bars-")


def test_backfill_is_held_to_half_the_host_share(tmp_path, monkeypatch, isolated_cache):
    install(tmp_path, monkeypatch)
    monkeypatch.setattr(budget, "SHARES_PATH", budget.DEFAULT_SHARES_PATH)
    clock, ledger = Clock(DAY0), Ledger()
    ledger.grants["api.binance.com"] = [(clock(), 600)]          # half of 1,200 already used this minute
    ledger.live["api.binance.com"].append((clock(), 600))
    ledger.total["api.binance.com"] = 600
    calls = []
    src = Source("api.binance.com", calls=calls)
    bar_store.write_bars("bitcoin", "binance-spot", "BTCUSDT", "1h",
                         [_row(pd.Timestamp(DAY0 - timedelta(hours=2)), SimpleNamespace(
                             source_id="binance-spot", market="BTCUSDT", quote="USDT"))], now=DAY0)
    collector._backfill(_ctx(clock, ledger, {"binance-spot": src, "bybit-spot": src}))
    assert not [c for c in calls if c[0] == "BTCUSDT"]


def test_a_failed_coin_is_recorded_and_the_rest_continue(tmp_path, monkeypatch, isolated_cache):
    install(tmp_path, monkeypatch)
    clock = Clock(DAY0 + timedelta(hours=1))
    fetch = Source("api.binance.com", fail_coins={"BTCUSDC"})
    res = collector._sweep("1h", "bars")(_ctx(clock, Ledger(), {"binance-spot": fetch,
                                                                 "bybit-spot": Source("api.bybit.com")}))
    assert any("BTCUSDC" in e and "HTTP 500" in e for e in res.errors)
    assert bar_store.last_bar("bitcoin", "binance-spot", "BTCUSDT", "1h") is not None
    assert bar_store.last_bar("bitcoin", "bybit-spot", "BTCUSDT", "1h") is not None
    assert sources._read_status("binance-spot")["unavailable_since"] is None     # a coin failure, not the source


def test_a_halted_host_is_skipped_and_resumes(tmp_path, monkeypatch, isolated_cache):
    install(tmp_path, monkeypatch)
    clock, ledger = Clock(DAY0 + timedelta(hours=1)), Ledger()
    ledger.halted["api.binance.com"] = clock() + 600
    bn = Source("api.binance.com")
    ctx = _ctx(clock, ledger, {"binance-spot": bn, "bybit-spot": Source("api.bybit.com")})
    res = collector._sweep("1h", "bars")(ctx)
    assert bn.calls == [] and not res.ok
    assert sources._read_status("binance-spot")["reason"] == "host halted by the ledger"
    assert sources._read_status("bybit-spot")["unavailable_since"] is None
    clock.sleep(601)
    assert collector._sweep("1h", "bars")(ctx).ok and bn.calls


def test_restart_refetches_downtime_from_the_same_source_or_leaves_a_real_gap(tmp_path, monkeypatch, isolated_cache):
    install(tmp_path, monkeypatch, approved=("binance-spot",))
    t1 = DAY0 + timedelta(hours=1)
    clock = Clock(t1)
    collector._sweep("1m", "bars")(_ctx(clock, Ledger(), {"binance-spot": Source("api.binance.com")}))
    clock.sleep(3 * 3600)                                       # collector down for three hours, then restarted
    serving = Source("api.binance.com")
    collector._sweep("1m", "bars")(_ctx(clock, Ledger(), {"binance-spot": serving}))
    s = bar_store.read_bars("bitcoin", "1m", DAY0, DAY0 + timedelta(hours=5), source_id="binance-spot",
                            now=datetime.fromtimestamp(clock(), timezone.utc))
    assert s.gaps == [] and serving.calls[0][2] == t1                  # fetched again from the newest stored bar
    # A source that serves only its newest 60 bars: the older part of the downtime stays a gap.
    install(tmp_path, monkeypatch, approved=("bybit-spot",))
    clock2 = Clock(t1)
    collector._sweep("1m", "bars")(_ctx(clock2, Ledger(), {"bybit-spot": Source("api.bybit.com")}))
    clock2.sleep(3 * 3600)
    collector._sweep("1m", "bars")(_ctx(clock2, Ledger(), {"bybit-spot": Source("api.bybit.com", depth=60)}))
    s = bar_store.read_bars("bitcoin", "1m", DAY0, DAY0 + timedelta(hours=5), source_id="bybit-spot",
                            now=datetime.fromtimestamp(clock2(), timezone.utc))
    assert s.gaps == [(pd.Timestamp(t1), pd.Timestamp(t1 + timedelta(hours=2)))]
    assert set(s.frame["source_id"]) == {"bybit-spot"}            # nothing from another source


def test_write_permission_error_is_that_series_error(tmp_path, monkeypatch, isolated_cache):
    install(tmp_path, monkeypatch, approved=("binance-spot",))
    real = os.replace

    def flaky(src, dst):
        if "BTCUSDC" in str(dst):
            raise PermissionError(32, "The process cannot access the file")
        return real(src, dst)

    monkeypatch.setattr(os, "replace", flaky)
    res = collector._sweep("1h", "bars")(_ctx(Clock(DAY0 + timedelta(hours=2)), Ledger(),
                                               {"binance-spot": Source("api.binance.com")}))
    assert any("BTCUSDC" in e and "PermissionError" in e for e in res.errors)
    assert bar_store.last_bar("bitcoin", "binance-spot", "BTCUSDT", "1h") is not None


def test_extra_job_runs_without_collector_edit(tmp_path, monkeypatch, isolated_cache):
    install(tmp_path, monkeypatch)
    ran = []

    def extra_jobs():
        return [collector.Job("phase04-activity", None, 60, 3, lambda ctx: ran.append(ctx.now()) or
                              collector.JobResult(ok=True)),
                collector.Job("phase04-broken", None, 60, 1, lambda ctx: 1 / 0)]

    monkeypatch.setattr(collector_jobs, "JOB_FACTORIES", [collector.bar_sweep_jobs, extra_jobs])
    clock = Clock(DAY0 + timedelta(hours=1))
    ctx = _ctx(clock, Ledger(), {"binance-spot": Source("api.binance.com"), "bybit-spot": Source("api.bybit.com")})
    out = collector.run_once(clock(), collector_jobs.build(), {}, ctx)
    names = {n: r for n, r in out}
    assert ran and not names["phase04-broken"].ok and "ZeroDivisionError" in names["phase04-broken"].detail
    assert names["bars-1m"].ok                                  # the failing job did not stop the bar sweeps


def test_the_committed_job_list_is_explicit_and_ordered():
    assert collector_jobs.JOB_FACTORIES == [collector.bar_sweep_jobs, collector.conversion_jobs,
                                            collector.backfill_jobs, collector.prune_jobs,
                                            collector.identity_probe_jobs] + UNLOCK_STAGE1_JOB_FACTORIES + PHASE04_JOB_FACTORIES \
        + PHASE08_JOB_FACTORIES + PHASE06_S2_JOB_FACTORIES + PHASE05A_JOB_FACTORIES


def test_daily_job_runs_once_after_00_05_utc():
    job = collector.Job("d", None, 86400, 0, lambda ctx: None, daily_at_s=300)
    t = DAY0.timestamp()
    assert not job.due(t + 200, t - 3600) and job.due(t + 301, t - 3600) and not job.due(t + 4000, t + 301)


def test_a_sweep_is_due_at_the_bar_close_whatever_minute_the_collector_started():
    """Counted from the last run, the hourly sweep kept the start minute and drifted: bars came 45 minutes late."""
    job = next(j for j in collector.bar_sweep_jobs() if j.name == "bars-1h")
    t = DAY0.timestamp()
    started = t + 29 * 60                                       # a first run at 00:29
    assert job.due(started, None) and not job.due(t + 3600 + 10, started)
    assert job.due(t + 3600 + collector.CLOSE_DELAY_S, started)
    late = t + 3600 + 180                                       # a busy tick ran it at 01:03; the next is still 02:00
    assert not job.due(t + 7200 + 10, late) and job.due(t + 7200 + collector.CLOSE_DELAY_S, late)


def test_the_conversion_of_an_interval_runs_right_before_its_coin_bars():
    """The page reads `conversion unavailable` while a coin bar is stored without the rate of the same slot."""
    jobs = [j for f in (collector.bar_sweep_jobs, collector.conversion_jobs, collector.backfill_jobs,
                        collector.prune_jobs) for j in f()]
    order = []
    for j in jobs:
        j.run = (lambda name: lambda ctx: order.append(name) or collector.JobResult(ok=True))(j.name)
    collector.run_once(DAY0.timestamp() + 3600 + 30, jobs, {}, _ctx(Clock(DAY0), Ledger(), {}))
    assert order == ["conversion-1h", "bars-1h", "conversion-15m", "bars-15m", "conversion-1m", "bars-1m",
                     "conversion-1d", "bars-1d", "prune", "backfill"]


def _hour_job(kind):
    factory = collector.conversion_jobs if kind == "conversion" else collector.bar_sweep_jobs
    return next(j for j in factory() if j.name == f"{kind}-1h")


def test_a_sweep_that_missed_the_newest_bar_asks_again_soon_and_only_for_what_is_behind(tmp_path, monkeypatch,
                                                                                         isolated_cache):
    install(tmp_path, monkeypatch)
    clock, calls, down = Clock(DAY0 + timedelta(hours=1, seconds=30)), [], {"on": True}

    def fetch(market, interval, start, end, *, now, ctx):
        calls.append(market.market)
        if down["on"] and len(calls) == 1:
            return FetchResult([], "source-unavailable", "HTTP 500", 1)
        return FetchResult([_row(pd.Timestamp(DAY0), market)], "ok", "", 1)

    ctx, last, jobs = _ctx(clock, Ledger(), {"binance-spot": fetch, "bybit-spot": fetch}), {}, [_hour_job("bars")]
    out = collector.run_once(clock(), jobs, last, ctx)
    assert len(calls) > 1 and out[0][1].behind
    failed, down["on"] = calls[0], False
    calls.clear()
    clock.sleep(60)
    assert collector.run_once(clock(), jobs, last, ctx) == []
    clock.sleep(collector.BEHIND_RETRY_S)
    out = collector.run_once(clock(), jobs, last, ctx)
    assert calls == [failed] and not out[0][1].behind
    clock.sleep(collector.BEHIND_RETRY_S * 2)
    assert collector.run_once(clock(), jobs, last, ctx) == []


def test_one_coin_that_keeps_failing_is_retried_twice_and_never_marks_its_source_down(tmp_path, monkeypatch,
                                                                                        isolated_cache):
    install(tmp_path, monkeypatch)
    clock, calls, status = Clock(DAY0 + timedelta(hours=1, seconds=30)), [], []

    def fetch(market, interval, start, end, *, now, ctx):
        calls.append(market.market)
        if market.market == calls[0]:
            return FetchResult([], "source-unavailable", "HTTP 400", 1)
        return FetchResult([_row(pd.Timestamp(DAY0), market)], "ok", "", 1)

    ctx, last, jobs = _ctx(clock, Ledger(), {"binance-spot": fetch, "bybit-spot": fetch}), {}, [_hour_job("bars")]
    ctx.record_status = lambda sid, *, ok, **kw: status.append((sid, ok))
    same = collector.series("bars")
    assert len([m for _, sid, m in same if sid == same[0][1]]) > 1      # the failing coin's source has another coin
    runs = 0
    while clock() < (DAY0 + timedelta(hours=1, minutes=59)).timestamp():
        runs += len(collector.run_once(clock(), jobs, last, ctx))
        clock.sleep(collector.TICK_S)
    assert runs == 1 + collector.BEHIND_RETRIES
    assert status and all(ok for _, ok in status)


def test_coin_bars_end_where_the_conversion_before_them_ended(tmp_path, monkeypatch, isolated_cache):
    """An hour that closes between the two sweeps is left for the next slot: no coin bar without its rate."""
    install(tmp_path, monkeypatch)
    clock, got = Clock(DAY0 + timedelta(hours=1, minutes=59, seconds=59)), []

    def fetch(market, interval, start, end, *, now, ctx):       # the venues' own filter: opened before end, closed by now
        opens = [pd.Timestamp(DAY0) + timedelta(hours=h) for h in range(4)]
        rows = [_row(t, market) for t in opens if t < end and t + timedelta(hours=1) <= now]
        got.extend(r["ts_open"].hour for r in rows)
        return FetchResult(rows, "ok", "", 1)

    ctx = _ctx(clock, Ledger(), {sid: fetch for sid in ("binance-spot", "bybit-spot", "kraken-spot")})
    _hour_job("conversion").run(ctx)
    clock.sleep(5)                                              # 02:00:04: the 01:00 bar has closed in between
    got.clear()
    _hour_job("bars").run(ctx)
    assert set(got) == {0}
    _hour_job("bars").run(ctx)                                  # a later run without a conversion sweep before it
    assert set(got) == {0, 1}


def test_flag_off_and_lock_held_start_nothing(isolated_cache):
    assert collector.main({}) == collector.EXIT_FLAG_OFF
    assert collector.main({"PAIR_TRADING_COLLECTOR": "true"}) == collector.EXIT_FLAG_OFF
    assert not (isolated_cache / "pair_trading" / "_collector" / "heartbeat.json").exists()


def test_weekly_identity_probe_needs_the_demo_key(monkeypatch):
    monkeypatch.delenv("PAIR_TRADING_COINGECKO_DEMO_KEY", raising=False)
    r = collector._identity_probe(collector.Context())
    assert (r.ok, r.detail) == (False, "Demo key missing")


def test_the_heartbeat_beats_after_every_job_not_only_after_a_tick(isolated_cache, monkeypatch):
    """A first tick can take many minutes (every series from scratch); the heartbeat must stay fresh within it."""
    from api.data.pair_trading import collector_heartbeat
    clock = Clock(DAY0)
    ticks = []
    monkeypatch.setattr(collector_heartbeat, "beat", lambda now, **k: ticks.append(now))

    def slow(ctx):
        clock.sleep(400)                                        # longer than the heartbeat's freshness limit
        return collector.JobResult(ok=True)

    jobs = [collector.Job(f"slow-{i}", None, 60, i, slow) for i in range(3)]
    collector.run_forever(jobs, ctx=_ctx(clock, Ledger(), {}), stop=threading.Event(), max_ticks=1)
    gaps = [(b - a).total_seconds() for a, b in zip(ticks, ticks[1:])]
    assert len(ticks) >= 4 and max(gaps) <= 400


def test_a_stop_signal_ends_the_tick_at_the_next_series_or_job(tmp_path, monkeypatch, isolated_cache):
    """A first tick can run for minutes; a stop must not wait for it (found in H3)."""
    install(tmp_path, monkeypatch)
    stop = threading.Event()
    calls = []

    def fetch(market, interval, start, end, *, now, ctx):
        calls.append(market.market)
        stop.set()                                              # the signal arrives during the first fetch
        return FetchResult([], "ok", "", 1)

    ctx = _ctx(Clock(DAY0 + timedelta(hours=1)), Ledger(), {"binance-spot": fetch, "bybit-spot": fetch})
    ctx.stop = stop
    jobs = collector.bar_sweep_jobs()
    out = collector.run_once(ctx.clock(), jobs, {}, ctx)
    assert len(calls) == 1 and [n for n, _ in out] == ["bars-1h"]


# --- review fixes 2026-11-21 ------------------------------------------------------------------------------------------

def test_a_restart_does_not_rerun_the_weekly_probe(isolated_cache):
    """H1: last-run times of jobs with a cadence of a day or more survive a restart."""
    runs = []
    weekly = collector.Job("weekly", None, 7 * 86400, 0, lambda ctx: runs.append(ctx.now()) or
                           collector.JobResult(ok=True))
    clock = Clock(DAY0)
    collector.run_forever([weekly], ctx=_ctx(clock, Ledger(), {}), stop=threading.Event(), max_ticks=1)
    clock.sleep(3600)                                           # the process restarts an hour later
    collector.run_forever([weekly], ctx=_ctx(clock, Ledger(), {}), stop=threading.Event(), max_ticks=1)
    assert len(runs) == 1
    clock.sleep(7 * 86400)
    collector.run_forever([weekly], ctx=_ctx(clock, Ledger(), {}), stop=threading.Event(), max_ticks=1)
    assert len(runs) == 2


def test_a_source_whose_every_request_failed_is_recorded_unavailable(tmp_path, monkeypatch, isolated_cache):
    """H2: network errors, timeouts, 5xx and venue codes on every series make the source unavailable."""
    install(tmp_path, monkeypatch)

    def down(market, interval, start, end, *, now, ctx):
        return FetchResult([], "source-unavailable", "HTTP 503", 1)

    ctx = _ctx(Clock(DAY0 + timedelta(hours=1)), Ledger(), {"binance-spot": down,
                                                             "bybit-spot": Source("api.bybit.com")})
    res = collector._sweep("1h", "bars")(ctx)
    st = sources._read_status("binance-spot")
    assert not res.ok and st["unavailable_since"] is not None and "HTTP 503" in st["reason"]
    assert sources._read_status("bybit-spot")["unavailable_since"] is None


def test_the_heartbeat_beats_between_series_of_a_long_sweep(tmp_path, monkeypatch, isolated_cache):
    """M3: a sweep over many slow series keeps the heartbeat fresh."""
    install(tmp_path, monkeypatch)
    clock = Clock(DAY0 + timedelta(hours=1))
    pulses = []

    def slow(market, interval, start, end, *, now, ctx):
        clock.sleep(200)
        return FetchResult([], "ok", "", 1)

    ctx = _ctx(clock, Ledger(), {"binance-spot": slow, "bybit-spot": slow})
    ctx.on_pulse = lambda: pulses.append(clock())
    collector._sweep("1h", "bars")(ctx)
    assert len(pulses) >= 4 and max(b - a for a, b in zip(pulses, pulses[1:])) <= 400


def test_the_identity_probe_job_reports_a_stopped_run(monkeypatch, tmp_path, isolated_cache):
    """M1/M3: a rejected Demo key or a stop ends the run and the job is not ok; the stop and pulse reach it."""
    from api.scripts import pair_trading_identity_probe as probe
    monkeypatch.setenv(probe.COINGECKO_KEY_ENV, "k")
    seen = {}

    def fake_run(**kw):
        seen.update(kw)
        out = tmp_path / "run"
        out.mkdir(exist_ok=True)
        (out / "proposal.json").write_text('{"stopped": "Demo key rejected"}')
        return out

    monkeypatch.setattr(probe, "run", fake_run)
    ctx = collector.Context(stop=threading.Event())
    r = collector._identity_probe(ctx)
    assert (r.ok, r.detail) == (False, "Demo key rejected") and seen["stop"] is ctx.stop and seen["pulse"]


def test_a_failed_weekly_job_reruns_at_the_next_tick_and_is_not_persisted(isolated_cache):
    """Re-check Low 1: a probe that failed without a request (Demo key missing) or was stopped is retried at the next
    tick; only an ok run is saved. A failed run that made requests waits an hour, not seven days."""
    results = [collector.JobResult(ok=False, detail="Demo key missing"), collector.JobResult(ok=True)]
    runs = []

    def run(ctx):
        runs.append(ctx.clock())
        return results.pop(0)

    weekly = collector.Job("weekly", None, 7 * 86400, 0, run)
    clock = Clock(DAY0)
    collector.run_forever([weekly], ctx=_ctx(clock, Ledger(), {}), stop=threading.Event(), max_ticks=1)
    assert collector_heartbeat.load_job_runs() == {}
    collector.run_forever([weekly], ctx=_ctx(clock, Ledger(), {}), stop=threading.Event(), max_ticks=1)
    assert len(runs) == 2 and "weekly" in collector_heartbeat.load_job_runs()

    calls = []
    busy = collector.Job("busy", None, 7 * 86400, 0, lambda ctx: calls.append(1) or collector.JobResult(
        ok=False, detail="api.coingecko.com answered 429", requests=3))
    last: dict[str, float] = {}
    ctx = _ctx(clock, Ledger(), {})
    collector.run_once(clock(), [busy], last, ctx)
    collector.run_once(clock() + 60, [busy], last, ctx)
    collector.run_once(clock() + 3600, [busy], last, ctx)
    assert len(calls) == 2


# --- review re-check 2 (2026-11-21): retry of failed daily/weekly jobs --------------------------------------------------

def _probe_job(monkeypatch, tmp_path, stopped: str | None, calls: dict | None = None, key: str | None = "k"):
    from api.scripts import pair_trading_identity_probe as probe
    if key:
        monkeypatch.setenv(probe.COINGECKO_KEY_ENV, key)
    else:
        monkeypatch.delenv(probe.COINGECKO_KEY_ENV, raising=False)
    runs = []

    def fake_run(**kw):
        runs.append(1)
        out = tmp_path / f"run{len(runs)}"
        out.mkdir()
        (out / "proposal.json").write_text(json.dumps({"stopped": stopped, "calls": calls or {}}))
        return out

    monkeypatch.setattr(probe, "run", fake_run)
    job, = collector.identity_probe_jobs()
    counted = []
    real = job.run
    job.run = lambda ctx: counted.append(1) or real(ctx)
    return job, counted


def _ticks(job, clock, offsets):
    last: dict[str, float] = {}
    ctx = _ctx(clock, Ledger(), {})
    t0 = clock()
    for off in offsets:
        clock.t = t0 + off
        collector.run_once(clock(), [job], last, ctx)


def test_a_slow_job_that_raises_waits_the_failed_retry(isolated_cache):
    """Medium: an exception says nothing about the requests made; the job is retried after FAILED_RETRY_S."""
    calls = []

    def boom(ctx):
        calls.append(1)
        raise ValueError("damaged")

    job = collector.Job("weekly", None, 7 * 86400, 0, boom)
    _ticks(job, Clock(DAY0), [0, 60, collector.FAILED_RETRY_S - 1, collector.FAILED_RETRY_S])
    assert len(calls) == 2


def test_a_rejected_demo_key_keeps_the_weekly_cadence(monkeypatch, tmp_path, isolated_cache):
    """Low A."""
    job, runs = _probe_job(monkeypatch, tmp_path, "Demo key rejected", {"api.coingecko.com": 1, "api.binance.com": 1})
    _ticks(job, Clock(DAY0), [0, 3600, 6 * 86400, 7 * 86400])
    assert len(runs) == 2


def test_a_monthly_budget_refusal_waits_for_the_next_month(monkeypatch, tmp_path, isolated_cache):
    """Low A: the CoinGecko monthly budget resets on the 1st UTC."""
    job, runs = _probe_job(monkeypatch, tmp_path, "ledger refused api.coingecko.com: monthly-budget-reached",
                           {"api.coingecko.com": 40})
    first_of_month = datetime(2026, 12, 1, tzinfo=timezone.utc).timestamp() - DAY0.timestamp()
    _ticks(job, Clock(DAY0), [0, 3600, first_of_month - 1, first_of_month])
    assert len(runs) == 2


def test_a_429_stop_retries_in_an_hour(monkeypatch, tmp_path, isolated_cache):
    """Low A: 429 and transient ledger refusals stay on the one-hour retry."""
    job, runs = _probe_job(monkeypatch, tmp_path, "api.coingecko.com answered 429", {"api.coingecko.com": 40})
    _ticks(job, Clock(DAY0), [0, 60, collector.FAILED_RETRY_S])
    assert len(runs) == 2


def test_a_missing_demo_key_is_checked_hourly_and_does_not_mask_errors(monkeypatch, tmp_path, isolated_cache):
    """Low B: no request is made; the check repeats hourly, and the heartbeat keeps it apart from last_error."""
    job, runs = _probe_job(monkeypatch, tmp_path, None, key=None)
    _ticks(job, Clock(DAY0), [0, 60, collector.FAILED_RETRY_S - 1, collector.FAILED_RETRY_S])
    assert len(runs) == 2

    failing = collector.Job("bars-1m", None, 60, 0, lambda ctx: collector.JobResult(ok=False, detail="sweep failed"))
    probe_job, _ = _probe_job(monkeypatch, tmp_path / "b", None, key=None)
    (tmp_path / "b").mkdir()
    collector.run_forever([failing, probe_job], ctx=_ctx(Clock(DAY0), Ledger(), {}), stop=threading.Event(),
                          max_ticks=1)
    doc = collector_heartbeat.read()
    assert doc["last_error"]["message"].startswith("bars-1m: sweep failed")
    assert doc["last_notice"]["message"].startswith("identity-probe-weekly: Demo key missing")


def test_collected_sources_matches_the_series_predicate(monkeypatch, tmp_path):
    from api.data.pair_trading import identity, sources

    rows = sources.load()
    cs = collector.collected_sources(rows)
    assert "hyperliquid-perp" not in cs
    for sid in cs:
        assert sid in collector.DEFAULT_FETCHERS
        assert rows[sid].family == "bars"
        assert sources.permits(sid, "collect", rows)
    # Every source id returned by series("bars") is in collected_sources()
    for _cid, sid, _m in collector.series("bars"):
        assert sid in cs


# --- WP6 Step 51: 24h inactive collector hook (AC-B3, AC-B4, OT-18) -------------------------------------------------

def _ledger_entry(sym: str, state: str = "member", inactive_since: str | None = None) -> dict:
    return {
        "symbol": sym,
        "state": state,
        "class": "normal",
        "class_source": "auto",
        "class_evidence": {},
        "seeded": False,
        "consecutive_top100": 14,
        "consecutive_outside120": 14 if state == "inactive" else 0,
        "first_seen": "2026-01-01",
        "updated": "2026-11-18",
        "last_in_top100": "2026-11-01",
        "last_in_top120": "2026-11-01",
        "inactive_since": inactive_since,
        "resolver": {},
    }


def test_a_coin_inactive_for_more_than_24_hours_is_skipped_by_series(tmp_path, monkeypatch, isolated_cache):
    from api.data.attention import onboarding_store

    install(tmp_path, monkeypatch)
    onboarding_store.write_ledger({
        "rule_version": 2,
        "coins": {"bitcoin": _ledger_entry("BTC", "inactive", "2026-11-17T00:00:00Z")},
    })
    got = collector.series("bars", now=datetime(2026, 11, 18, 0, 1, tzinfo=timezone.utc))
    assert all(cid != "bitcoin" for cid, _, _ in got)
    assert any(cid == "usdc-coin-fixture" for cid, _, _ in got)


def test_a_coin_inactive_for_less_than_24_hours_is_still_collected(tmp_path, monkeypatch, isolated_cache):
    from api.data.attention import onboarding_store

    install(tmp_path, monkeypatch)
    onboarding_store.write_ledger({
        "rule_version": 2,
        "coins": {"bitcoin": _ledger_entry("BTC", "inactive", "2026-11-17T12:00:00Z")},
    })
    got = collector.series("bars", now=datetime(2026, 11, 18, 11, 59, tzinfo=timezone.utc))
    assert any(cid == "bitcoin" for cid, _, _ in got)


def test_a_returned_coin_resumes(tmp_path, monkeypatch, isolated_cache):
    from api.data.attention import onboarding_store

    install(tmp_path, monkeypatch)
    onboarding_store.write_ledger({
        "rule_version": 2,
        "coins": {"bitcoin": _ledger_entry("BTC", "watching", None)},
    })
    got = collector.series("bars", now=datetime(2026, 11, 18, 12, 0, tzinfo=timezone.utc))
    assert any(cid == "bitcoin" for cid, _, _ in got)


def test_a_coin_absent_from_the_ledger_keeps_collecting(tmp_path, monkeypatch, isolated_cache):
    from api.data.attention import onboarding_store

    install(tmp_path, monkeypatch)
    onboarding_store.write_ledger({"rule_version": 2, "coins": {}})
    got = collector.series("bars", now=datetime(2026, 11, 18, 12, 0, tzinfo=timezone.utc))
    assert any(cid == "bitcoin" for cid, _, _ in got)


def test_an_unreadable_or_missing_ledger_collects_everything_and_reports_the_read_failure(
    tmp_path, monkeypatch, isolated_cache, caplog
):
    import logging
    from api.data.attention import onboarding_store

    install(tmp_path, monkeypatch)
    p = onboarding_store.ledger_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("{corrupt", encoding="utf-8")
    collector._LEDGER_FAIL_LOGGED = False
    caplog.set_level(logging.WARNING)
    got = collector.series("bars", now=datetime(2026, 11, 18, 12, 0, tzinfo=timezone.utc))
    assert any(cid == "bitcoin" for cid, _, _ in got)
    assert any("ledger" in r.message.lower() for r in caplog.records)


def test_conversion_references_are_never_skipped(tmp_path, monkeypatch, isolated_cache):
    from api.data.attention import onboarding_store

    onboarding_store.write_ledger({
        "rule_version": 2,
        "coins": {"usdt-usd": _ledger_entry("USDT", "inactive", "2026-01-01T00:00:00Z")},
    })
    got = collector.series("conversion", now=datetime(2026, 11, 18, 12, 0, tzinfo=timezone.utc))
    assert len(got) >= 1


def test_the_ledger_read_is_stat_cached(tmp_path, monkeypatch, isolated_cache):
    from api.data.attention import onboarding_store

    onboarding_store.write_ledger({"rule_version": 2, "coins": {}})
    calls = []
    orig = onboarding_store.read_ledger

    def counting():
        calls.append(1)
        return orig()

    monkeypatch.setattr(onboarding_store, "read_ledger", counting)
    onboarding_store._LEDGER_CACHE = None
    doc1, st1 = onboarding_store.read_ledger_cached()
    doc2, st2 = onboarding_store.read_ledger_cached()
    assert st1 == "ok" and st2 == "ok" and doc1 == doc2 and len(calls) == 1


def test_a_ledger_read_failure_logs_one_line_per_job_run_and_the_flag_resets_for_the_next_run(
    tmp_path, monkeypatch, isolated_cache, caplog
):
    import logging
    from api.data.attention import onboarding_store

    install(tmp_path, monkeypatch)
    p = onboarding_store.ledger_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("{corrupt", encoding="utf-8")
    caplog.set_level(logging.WARNING)

    def ok_fetch(market, interval, start, end, *, now, ctx):
        return FetchResult([], "ok", "", 1)

    ctx = _ctx(Clock(DAY0 + timedelta(hours=1)), Ledger(), {"binance-spot": ok_fetch, "bybit-spot": ok_fetch})
    # First sweep: even if series() is called multiple times inside, only one warning
    collector._sweep("1h", "bars")(ctx)
    collector.series("bars", now=ctx.now())
    first_count = sum(1 for r in caplog.records if "ledger" in r.message.lower())
    assert first_count == 1
    # Second sweep resets the flag and logs a second warning
    collector._sweep("1h", "bars")(ctx)
    second_count = sum(1 for r in caplog.records if "ledger" in r.message.lower())
    assert second_count == 2


def test_an_overlay_coin_is_collected_at_the_next_sweep(tmp_path, monkeypatch, isolated_cache):
    from api.data.attention import llm_onboarding_overlay as ov
    from api.data.pair_trading import identity

    install(tmp_path, monkeypatch)
    monkeypatch.delenv(identity.ENV, raising=False)
    monkeypatch.setattr(identity, "DEFAULT_PATH", tmp_path / "identity-bars.json")
    monkeypatch.setattr(ov, "ROOT_OVERRIDE", tmp_path / "llm_ov")
    ov.reset_caches()
    doc = ov.empty(ov.PAIR_IDENTITY)
    doc["entries"] = {
        "newcoin-1": {
            "symbol": "NEWC",
            "proposal_id": "rec-newc-1",
            "decided_at": "2026-11-18T00:00:00Z",
            "markets": [
                {
                    "source_id": "binance-spot",
                    "market": "NEWCUSDT",
                    "kind": "spot",
                    "quote": "USDT",
                    "multiplier": 1,
                    "status": "verified",
                    "evidence": {"method": "venue-field", "ref": "rule-1", "checked_at": "2026-11-18"},
                    "listing_start": {"date": "2026-11-01", "at": None, "basis": "venue-onboard-field"},
                    "valid_from": None,
                    "valid_to": None,
                    "flags": [],
                }
            ],
        }
    }
    res = ov.apply_all({ov.PAIR_IDENTITY: doc})
    assert res.ok, res.error
    seen = []

    def ok_fetch(market, interval, start, end, *, now, ctx):
        seen.append(market.market)
        return FetchResult([], "ok", "", 1)

    ctx = _ctx(Clock(DAY0 + timedelta(hours=1)), Ledger(), {"binance-spot": ok_fetch, "bybit-spot": ok_fetch})
    collector._sweep("1h", "bars")(ctx)
    assert "NEWCUSDT" in seen


def test_a_coin_inactive_for_more_than_24_hours_is_also_skipped_by_backfill(tmp_path, monkeypatch, isolated_cache):
    from api.data.attention import onboarding_store

    install(tmp_path, monkeypatch)
    onboarding_store.write_ledger({
        "rule_version": 2,
        "coins": {"bitcoin": _ledger_entry("BTC", "inactive", "2026-11-17T00:00:00Z")},
    })
    seen = []

    def ok_fetch(market, interval, start, end, *, now, ctx):
        seen.append(market.market)
        return FetchResult([], "ok", "", 1)

    ctx = _ctx(Clock(DAY0 + timedelta(days=2)), Ledger(), {"binance-spot": ok_fetch, "bybit-spot": ok_fetch})
    ctx.first_bars[("bitcoin", "binance-spot", "BTCUSDT", "1h")] = pd.Timestamp(DAY0 + timedelta(days=1))
    ctx.first_bars[("usdc-coin-fixture", "bybit-spot", "UCXUSDC", "1h")] = pd.Timestamp(DAY0 + timedelta(days=1))
    collector._backfill(ctx)
    assert "BTCUSDT" not in seen and "UCXUSDC" in seen


