"""Pair Trading collector (Phase 02 Steps E1-E2; D-PT-2 option B: its own process; contracts REF 8, 9).

    PAIR_TRADING_COLLECTOR=1 uv run --project api python -m api.data.pair_trading.collector

`main()` starts nothing unless `PAIR_TRADING_COLLECTOR` is exactly `1` (exit 2), refuses while another collector
holds the single-instance lock on this cache root (exit 3), exits 0 after a clean stop (CTRL+C, CTRL+BREAK,
SIGTERM, console close or logoff) and 4 when it cannot start, the attention collector's codes. No FastAPI import and
no `api/main.py` change: the in-API placement (option A) is not built.

The job list is `collector_jobs.build()`: one explicit ordered list of job factories (Phase 04 adds its one line
there and never edits this file). Built-in jobs (E2):
  - forward sweep per fetched interval (1m every 5 min, 15m every 15 min, 1h every 60 min, 1d daily at 00:05 UTC)
    over every `(coin, source, market)` with a verified identity on an approved bar source, from the newest stored
    bar (so a collector downtime span is fetched again from the same source when the source still serves it,
    decision I-3; a span it no longer serves stays a gap with its real start and end);
  - the conversion sweep of the verified `usdt-usd` / `usdc-usd` reference series on the same cadences;
  - backfill towards the retention start at the lowest priority, one chunk per series per tick and only while the
    host's ledger use is below half its share, so forward sweeps are never starved;
  - prune once a day.
A coin that fails is recorded and the sweep goes on; a host the ledger has halted is skipped until its back-off
ends; `sources.record_status` is called once per source per sweep. Nothing is ever taken from another source.
"""
from __future__ import annotations

import json
import logging
import os
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import httpx
import pandas as pd

from api.data import logging_config
from api.data.pair_trading import (bar_store, bars_binance_spot, bars_bybit_spot, budget, collector_heartbeat,
                                   fx_kraken, identity, sources)
from api.models.pair_trading.universe import Market

log = logging.getLogger(__name__)

EXIT_OK, EXIT_FLAG_OFF, EXIT_REFUSED, EXIT_START_FAILED = 0, 2, 3, 4
FLAG = "PAIR_TRADING_COLLECTOR"
TICK_S = 10.0
PULSE_S = 60.0
PERSISTED_CADENCE_S = 86400                         # jobs this slow keep their last ok run across restarts
FAILED_RETRY_S = 3600                               # a slow job that failed after making requests retries this late
SWEEP_CADENCE_S = {"1m": 300, "15m": 900, "1h": 3600, "1d": 86400}
BEHIND_RETRY_S = 300                                # a sweep that missed the newest closed bar is asked again this soon
BEHIND_RETRIES = 2                                  # at most this often per slot, each wait twice the one before
KRAKEN_WAIT_S = 65.0                                # longest ledger wait of one conversion request (its window is 60 s)
KRAKEN_TIMEOUT_S = 10.0                             # a slow Kraken must not hold up the coin sweeps behind it
CLOSE_DELAY_S = 20                                  # a sweep starts this long after a bar close (the venue has the bar)
SWEEP_ORDER = ("1h", "15m", "1m", "1d")             # within a tick: the hourly bars first, the page reads them
DAILY_AT_S = 300                                    # 00:05 UTC
FIRST_SWEEP_BARS = 1000                             # a series without bars starts this far back; backfill does the rest
BACKFILL_CHUNK_BARS = 1000
ONE_D_HISTORY = timedelta(days=3650)                # 1d retention is "all": backfill looks back ten years at most
HOSTS = {"binance-spot": bars_binance_spot.HOST, "bybit-spot": bars_bybit_spot.HOST, "kraken-spot": fx_kraken.HOST}


@dataclass
class JobResult:
    ok: bool
    detail: str = ""
    requests: int = 0
    errors: list[str] = field(default_factory=list)
    retry_at: float | None = None                   # a failed daily/weekly job: run again at this time
    behind: bool = False                            # a sweep that missed a series' newest closed bar: asked again soon
    notice: bool = False                            # a condition, not a data-path error: heartbeat `last_notice`


@dataclass
class Context:
    """What a job may use: the ledger, the clock, the source gate and the status recorder (REF 9 order)."""
    clock: Callable[[], float] = time.time
    sleep: Callable[[float], None] = time.sleep
    ledger: object = budget
    permits: Callable[..., bool] = sources.permits
    record_status: Callable[..., None] = sources.record_status
    fetchers: dict[str, Callable] = field(default_factory=dict)
    last_bars: dict[tuple, pd.Timestamp | None] = field(default_factory=dict)
    first_bars: dict[tuple, pd.Timestamp | None] = field(default_factory=dict)
    exhausted: dict[tuple, float] = field(default_factory=dict)
    cutoff: dict[str, datetime] = field(default_factory=dict)   # interval -> end of the conversion sweep just run
    stop: threading.Event | None = None             # set by a stop signal; jobs end at the next series boundary
    on_pulse: Callable[[], None] | None = None      # the heartbeat, called between series of long jobs
    last_pulse: float = float("-inf")

    def stopping(self) -> bool:
        return self.stop is not None and self.stop.is_set()

    def pulse(self) -> None:
        """Beat the heartbeat between series, at most every `PULSE_S`, so a long job never reads `not-running`."""
        now = self.clock()
        if self.on_pulse is not None and now - self.last_pulse >= PULSE_S:
            self.last_pulse = now
            self.on_pulse()

    def now(self) -> datetime:
        return datetime.fromtimestamp(self.clock(), tz=timezone.utc)


@dataclass
class Job:
    name: str
    host: str | None
    cadence_s: int
    priority: int                                   # lower runs first
    run: Callable[[Context], JobResult]
    daily_at_s: int | None = None                   # daily jobs: seconds after 00:00 UTC
    sweep_interval: str | None = None
    on_close: bool = False                          # due at each `cadence_s` slot of the clock, not `cadence_s` after
                                                    # the last run: an hourly sweep runs when the hour closes

    def due(self, now: float, last: float | None) -> bool:
        if last is None:
            return True
        if self.daily_at_s is not None:
            slot = now // 86400 * 86400 + self.daily_at_s
            if now < slot:
                slot -= 86400
            return last < slot <= now
        if self.on_close:
            return last < (now - CLOSE_DELAY_S) // self.cadence_s * self.cadence_s + CLOSE_DELAY_S
        return now - last >= self.cadence_s


# --- fetchers (real adapters; tests inject fakes through Context.fetchers) --------------------------------------------

def _bars_fetcher(module):
    def fetch(market: Market, interval: str, start: datetime, end: datetime, *, now: datetime, ctx: Context):
        return module.fetch_bars(market, interval, start, end, now=now, caller="collector")
    return fetch


def _kraken_fetcher(market: Market, interval: str, start: datetime, end: datetime, *, now: datetime, ctx: Context):
    res = fx_kraken.fetch_bars(market.market, interval, now=now, since=int(start.timestamp()) - 1, caller="collector",
                               timeout_s=KRAKEN_WAIT_S, client_factory=lambda: httpx.Client(timeout=KRAKEN_TIMEOUT_S))
    res.rows = [r for r in res.rows if start <= r["ts_open"] < end]
    return res


DEFAULT_FETCHERS = {"binance-spot": _bars_fetcher(bars_binance_spot), "bybit-spot": _bars_fetcher(bars_bybit_spot),
                    "kraken-spot": _kraken_fetcher}


def _fetcher(ctx: Context, sid: str):
    return ctx.fetchers.get(sid) or DEFAULT_FETCHERS.get(sid)


# --- series --------------------------------------------------------------------------------------------------------

def collected_sources(rows: dict[str, sources.SourceRow] | None = None) -> set[str]:
    """Bar source ids that have a fetcher in `DEFAULT_FETCHERS` and are approved for collection."""
    rows = sources.load() if rows is None else rows
    return {sid for sid, row in rows.items()
            if row.family == "bars" and sid in DEFAULT_FETCHERS and sources.permits(sid, "collect", rows)}


_LEDGER_FAIL_LOGGED = False
INACTIVE_GRACE = timedelta(hours=24)


def _parse_iso_utc(raw: str | None) -> datetime | None:
    if not isinstance(raw, str) or not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _inactive_over_grace(now: datetime) -> set[str]:
    """CoinGecko ids inactive for >= 24 hours; fail open on unreadable/missing ledger (logged once per job run)."""
    global _LEDGER_FAIL_LOGGED
    try:
        from api.data.attention import onboarding_store
        doc, state = onboarding_store.read_ledger_cached()
    except Exception as exc:  # noqa: BLE001 - fail open on ledger read failure
        if not _LEDGER_FAIL_LOGGED:
            _LEDGER_FAIL_LOGGED = True
            log.warning("collector: onboarding ledger read failed (%s); collecting all series", exc)
        return set()
    if state == "corrupt":
        if not _LEDGER_FAIL_LOGGED:
            _LEDGER_FAIL_LOGGED = True
            log.warning("collector: onboarding ledger unreadable (%s); collecting all series", state)
        return set()
    if state != "ok" or not isinstance(doc, dict):
        return set()
    skip: set[str] = set()
    for cid, entry in (doc.get("coins") or {}).items():
        if not isinstance(entry, dict) or entry.get("state") != "inactive":
            continue
        since = _parse_iso_utc(entry.get("inactive_since"))
        if since is not None and now >= since + INACTIVE_GRACE:
            skip.add(cid)
    return skip


def series(kind: str = "bars", *, now: datetime | None = None) -> list[tuple[str, str, Market]]:
    """`(coin_or_reference_id, source_id, market)` for every verified market on an approved source with a fetcher:
    universe coins for `bars`, the conversion references for `conversion`."""
    reg = identity.load_registry()
    rows = sources.load()
    block = reg.coins if kind == "bars" else {k: v for k, v in reg.references.items() if k in fx_kraken.REFERENCE.values()}
    family = "bars" if kind == "bars" else "conversion"
    skip = _inactive_over_grace(now or datetime.now(timezone.utc)) if kind == "bars" else set()
    out = []
    for cid, coin in block.items():
        if cid in skip:
            continue
        for m in coin.markets:
            row = rows.get(m.source_id)
            if (m.status == "verified" and m.valid_to is None and row and row.family == family
                    and m.source_id in DEFAULT_FETCHERS and sources.permits(m.source_id, "collect", rows)):
                out.append((cid, m.source_id, m))
    return out


def _retention_start(interval: str, now: datetime) -> datetime:
    keep = bar_store.RETENTION[interval]
    return now - (keep if keep is not None else ONE_D_HISTORY)


def _halted(ctx: Context, host: str) -> bool:
    snap = ctx.ledger.snapshot(clock=ctx.clock).get(host)
    return bool(snap and snap.halted_until)


def _write(cid: str, sid: str, m: Market, interval: str, rows: list[dict], now: datetime, ctx: Context) -> str | None:
    """Store rows; a write failure (for example `PermissionError` from `os.replace` while a reader holds the file on
    Windows) is that series' error for this sweep, and the next sweep or backfill writes the bars."""
    if not rows:
        return None
    try:
        bar_store.write_bars(cid, sid, m.market, interval, rows, now=now)
    except (OSError, bar_store.StoreError) as exc:
        return f"{cid} {sid} {m.market} {interval}: {type(exc).__name__}: {exc}"
    key = (cid, sid, m.market, interval)
    newest = max(pd.Timestamp(r["ts_open"]) for r in rows)
    oldest = min(pd.Timestamp(r["ts_open"]) for r in rows)
    old = ctx.last_bars.get(key)
    ctx.last_bars[key] = newest if old is None or newest > old else old
    if key in ctx.first_bars:
        first = ctx.first_bars[key]
        ctx.first_bars[key] = oldest if first is None or oldest < first else first
    return None


def _last(ctx: Context, cid: str, sid: str, market: str, interval: str) -> pd.Timestamp | None:
    key = (cid, sid, market, interval)
    if key not in ctx.last_bars:
        ctx.last_bars[key] = bar_store.last_bar(cid, sid, market, interval)
    return ctx.last_bars[key]


def _sweep(interval: str, kind: str) -> Callable[[Context], JobResult]:
    step = timedelta(seconds=bar_store.STEP_S[interval])

    def run(ctx: Context) -> JobResult:
        global _LEDGER_FAIL_LOGGED
        _LEDGER_FAIL_LOGGED = False
        now = ctx.now()
        res = JobResult(ok=True)
        failed_sources: dict[str, str] = {}
        touched: set[str] = set()
        current: set[str] = set()                   # sources with a series that already holds the newest bar
        attempts: dict[str, int] = {}
        successes: dict[str, int] = {}
        first_error: dict[str, str] = {}
        # The coin sweep ends where the conversion sweep before it ended, also when a bar closes between the two.
        end = now if kind == "conversion" else min(now, ctx.cutoff.pop(interval, now))
        if kind == "conversion":
            ctx.cutoff[interval] = now
        # On the bar grid: the venues keep a bar that opened before `end` and closed by `now`, so a raw second would
        # let through the bar that closed between the two sweeps.
        end = pd.Timestamp(end).floor(step).to_pydatetime()
        newest = pd.Timestamp(end) - step
        for cid, sid, m in series(kind, now=now):
            if ctx.stopping():
                break
            ctx.pulse()
            host = HOSTS[sid]
            touched.add(sid)
            if sid in failed_sources or _halted(ctx, host):
                failed_sources.setdefault(sid, "host halted by the ledger")
                continue
            last = _last(ctx, cid, sid, m.market, interval)
            if last is not None and last >= newest:     # a retry asks only for the series that are behind
                current.add(sid)
                continue
            start = max(last + step if last is not None else now - step * FIRST_SWEEP_BARS,
                        _retention_start(interval, now))
            r = _fetcher(ctx, sid)(m, interval, start.to_pydatetime() if hasattr(start, "to_pydatetime") else start,
                                   end, now=now, ctx=ctx)
            res.requests += r.requests
            attempts[sid] = attempts.get(sid, 0) + 1
            if r.state != "ok":
                res.errors.append(f"{cid} {sid} {m.market} {interval}: {r.state} {r.reason}")
                first_error.setdefault(sid, r.reason or r.state)
                if r.state == "source-not-approved" or r.reason == "rate-limited" or "ledger refused" in r.reason:
                    failed_sources[sid] = r.reason or r.state
                continue
            successes[sid] = successes.get(sid, 0) + 1
            err = _write(cid, sid, m, interval, r.rows, now, ctx)
            if err:
                res.errors.append(err)
            elif (got := _last(ctx, cid, sid, m.market, interval)) is None or got < newest:
                res.behind = True
        res.behind = res.behind or bool(res.errors or failed_sources)
        for sid, n in attempts.items():               # every request of the source failed: the source is down
            if n and not successes.get(sid) and sid not in current:     # a few failing coins are not a source down
                failed_sources.setdefault(sid, first_error[sid])
        at = now.strftime("%Y-%m-%dT%H:%M:%SZ")
        for sid in sorted(touched):
            if sid not in failed_sources and not successes.get(sid):
                continue                            # nothing answered in this partial sweep: nothing new is known
            ctx.record_status(sid, ok=sid not in failed_sources, at=at, reason=failed_sources.get(sid, ""))
        res.ok = not failed_sources
        res.detail = f"{kind} {interval}: {len(res.errors)} errors"
        return res
    return run


def _backfill(ctx: Context) -> JobResult:
    """One chunk per series and interval towards the retention start, while the host uses under half its share."""
    global _LEDGER_FAIL_LOGGED
    _LEDGER_FAIL_LOGGED = False
    now = ctx.now()
    res = JobResult(ok=True)
    full: set[str] = set()
    for cid, sid, m in series("bars", now=now):
        if ctx.stopping():
            break
        ctx.pulse()
        host = HOSTS[sid]
        if host in full:
            continue
        for interval in bar_store.FETCHED:
            snap = ctx.ledger.snapshot(clock=ctx.clock).get(host)
            if snap is None or snap.halted_until or snap.used * 2 >= snap.share:
                full.add(host)
                break
            key = (cid, sid, m.market, interval)
            if ctx.clock() - ctx.exhausted.get(key, float("-inf")) < 86400:
                continue
            if key not in ctx.first_bars:
                ctx.first_bars[key] = bar_store.first_bar(cid, sid, m.market, interval)
            first = ctx.first_bars[key]
            target = _retention_start(interval, now)
            step = timedelta(seconds=bar_store.STEP_S[interval])
            if first is None or first - step < pd.Timestamp(target):
                continue
            start = max(pd.Timestamp(target), first - step * BACKFILL_CHUNK_BARS)
            r = _fetcher(ctx, sid)(m, interval, start.to_pydatetime(), first.to_pydatetime(), now=now, ctx=ctx)
            res.requests += r.requests
            if r.state != "ok":
                res.errors.append(f"backfill {cid} {sid} {interval}: {r.state} {r.reason}")
                continue
            if not r.rows:                          # the source no longer serves this span: it stays a gap
                ctx.exhausted[key] = ctx.clock()
                continue
            err = _write(cid, sid, m, interval, r.rows, now, ctx)
            if err:
                res.errors.append(err)
    res.detail = f"backfill: {res.requests} requests"
    return res


def _prune(ctx: Context) -> JobResult:
    n = bar_store.prune(ctx.now(), pulse=ctx.pulse)
    ctx.last_bars.clear()
    ctx.first_bars.clear()
    return JobResult(ok=True, detail=f"pruned {n} rows")


def _sweep_job(kind: str, interval: str) -> Job:
    """One sweep job. Per interval the conversion bars come right before the coin bars, and both stop at the same bar
    (`Context.cutoff`), so a coin bar has the US-dollar rate of its own slot unless Kraken failed. Every sweep runs
    before the other jobs (negative priorities)."""
    daily = interval == "1d"
    conversion = kind == "conversion"
    rank = SWEEP_ORDER.index(interval) - len(SWEEP_ORDER)
    return Job(f"{kind}-{interval}", fx_kraken.HOST if conversion else None, SWEEP_CADENCE_S[interval],
               2 * rank + (not conversion), _sweep(interval, kind), DAILY_AT_S if daily else None, interval,
               on_close=not daily)


def bar_sweep_jobs() -> list[Job]:
    return [_sweep_job("bars", iv) for iv in bar_store.FETCHED]


def conversion_jobs() -> list[Job]:
    return [_sweep_job("conversion", iv) for iv in bar_store.FETCHED]


def backfill_jobs() -> list[Job]:
    return [Job("backfill", None, 60, 9, _backfill)]


def prune_jobs() -> list[Job]:
    return [Job("prune", None, 86400, 5, _prune, DAILY_AT_S + 600)]


def _identity_probe(ctx: Context) -> JobResult:
    """Weekly identity probe v2 in proposal-only mode (owner O-10): writes a dated proposal and difference report
    under `cache/pair_trading/identity_probe/`, never `identity.json`. Needs the CoinGecko Demo key (REF 16.3: no
    keyless run from the collector); its CoinGecko requests go through the ledger's two windows."""
    import httpx

    from api.scripts import pair_trading_identity_probe as probe
    if not os.environ.get(probe.COINGECKO_KEY_ENV):  # no request made; checked again in an hour
        return JobResult(ok=False, detail="Demo key missing", retry_at=ctx.clock() + FAILED_RETRY_S, notice=True)
    out = probe.run(factory=lambda: httpx.Client(timeout=20.0, headers={"User-Agent": "my_site identity probe"}),
                    stop=ctx.stop, pulse=ctx.pulse)
    doc = json.loads((out / "proposal.json").read_text(encoding="utf-8"))
    stopped = doc.get("stopped")
    if stopped:                                     # Demo key rejected, rate-limited, ledger refusal or a stop
        return JobResult(ok=False, detail=stopped, retry_at=_probe_retry_at(stopped, ctx),
                         requests=0 if stopped == probe.STOPPED else sum((doc.get("calls") or {}).values()))
    return JobResult(ok=True, detail=f"proposal written to {out}")


def _probe_retry_at(stopped: str, ctx: Context) -> float | None:
    """A rejected Demo key waits for the normal weekly run; a reached monthly CoinGecko budget waits for the 1st UTC.
    Other stops (429, transient ledger refusals) take the one-hour retry; a collector stop the next tick."""
    from api.scripts import pair_trading_identity_probe as probe
    if stopped == probe.KEY_REJECTED:
        return ctx.clock() + 7 * 86400
    if stopped.endswith("monthly-budget-reached"):
        now = ctx.now()
        first = datetime(now.year + now.month // 12, now.month % 12 + 1, 1, tzinfo=timezone.utc)
        return first.timestamp()
    return None


def identity_probe_jobs() -> list[Job]:
    return [Job("identity-probe-weekly", "api.coingecko.com", 7 * 86400, 8, _identity_probe)]


# --- loop ----------------------------------------------------------------------------------------------------------

def _retry_last(job: Job, now: float, at: float) -> float:
    """The in-memory last-run time that makes `job` due again at `at` (a daily job: at its next daily slot)."""
    return now if job.daily_at_s is not None else at - job.cadence_s


def run_once(now: float, jobs: list[Job], last: dict[str, float], ctx: Context,
             after_job: Callable[[Job, JobResult], None] | None = None) -> list[tuple[str, JobResult]]:
    """Run every due job once, by priority. `after_job` runs after each job (the heartbeat), so a long first tick
    still beats between jobs."""
    out = []
    for job in sorted(jobs, key=lambda j: j.priority):
        if ctx.stopping():
            break
        retry, tries = f"{job.name}#retry", f"{job.name}#tries"
        if job.due(now, last.get(job.name)):
            last[tries] = 0
        elif now >= last.get(retry, float("inf")):
            last[tries] += 1
        else:
            continue
        last.pop(retry, None)
        raised = False
        try:
            r = job.run(ctx)
        except Exception as exc:  # noqa: BLE001 - a failing job never stops the bar sweeps
            log.exception("job %s failed", job.name)
            r, raised = JobResult(ok=False, detail=f"{type(exc).__name__}: {exc}"), True
        if r.ok or job.cadence_s < PERSISTED_CADENCE_S:
            last[job.name] = now
        elif r.retry_at is not None:                # the job named its next run (rejected key, monthly budget, no key)
            last[job.name] = _retry_last(job, now, r.retry_at)
        elif raised or r.requests:                  # requests made or unknown (an exception): retry in an hour
            last[job.name] = _retry_last(job, now, now + FAILED_RETRY_S)
        else:                                       # returned before any request (a collector stop): next tick
            last.pop(job.name, None)
        if job.on_close and (raised or r.behind) and last[tries] < BEHIND_RETRIES:
            last[retry] = ctx.clock() + BEHIND_RETRY_S * 2 ** last[tries]       # from the end of a long sweep
        out.append((job.name, r))
        if after_job is not None:
            after_job(job, r)
    return out


def run_forever(jobs: list[Job], *, ctx: Context, stop: threading.Event, tick_s: float = TICK_S,
                max_ticks: int | None = None) -> None:
    slow = {j.name for j in jobs if j.cadence_s >= PERSISTED_CADENCE_S}
    last: dict[str, float] = {k: v for k, v in collector_heartbeat.load_job_runs().items() if k in slow}
    collector_heartbeat.beat(ctx.now(), started_at=ctx.now())
    ctx.on_pulse = lambda: collector_heartbeat.beat(ctx.now())
    ticks = 0

    def after_job(job: Job, r: JobResult) -> None:
        if job.name in slow and r.ok:               # a restart does not rerun a daily or weekly job that succeeded
            collector_heartbeat.save_job_run(job.name, last[job.name])
        at = ctx.now()
        sweep = ({job.sweep_interval: at.strftime("%Y-%m-%dT%H:%M:%SZ")}
                 if job.sweep_interval and r.ok and job.name.startswith("bars-") else None)
        error = f"{job.name}: {r.detail} {'; '.join(r.errors[:2])}".strip() if not r.ok or r.errors else None
        if r.notice:                                # kept apart, so it never hides a sweep error on /collection
            collector_heartbeat.beat(at, sweep=sweep, notice=error)
        else:
            collector_heartbeat.beat(at, sweep=sweep, error=error)

    while not stop.is_set() and (max_ticks is None or ticks < max_ticks):
        run_once(ctx.clock(), jobs, last, ctx, after_job)
        collector_heartbeat.beat(ctx.now())
        ticks += 1
        if stop.is_set() or (max_ticks is not None and ticks >= max_ticks):
            break
        if ctx.sleep is time.sleep:
            stop.wait(tick_s)                       # a stop signal ends the wait at once
        else:
            ctx.sleep(tick_s)


def main(env=None, *, stop: threading.Event | None = None, ctx: Context | None = None,
         max_ticks: int | None = None, install_signals: bool = True) -> int:
    logging_config.configure_service_logging("pair-collector")
    env = os.environ if env is None else env
    if env.get(FLAG) != "1":
        log.info("%s is not exactly 1: nothing started", FLAG)
        return EXIT_FLAG_OFF
    ctx = ctx or Context()
    if not collector_heartbeat.acquire_lock(ctx.now()):
        log.info("another collector holds the lock on this cache root")
        return EXIT_REFUSED
    stop = stop or threading.Event()
    ctx.stop = stop
    restore = lambda: None  # noqa: E731
    try:
        from api.data.pair_trading import collector_jobs
        jobs = collector_jobs.build()
        if install_signals:
            from api.data.attention_collector import _install_signal_handlers
            done = threading.Event()
            undo = _install_signal_handlers(stop, done)

            def restore() -> None:
                done.set()
                undo()
    except Exception:  # noqa: BLE001
        log.exception("collector could not start")
        collector_heartbeat.release_lock()
        return EXIT_START_FAILED
    try:
        try:                                        # a store written before the summaries existed: fill them once
            n = bar_store.rebuild_summaries()
            if n:
                log.info("bar summaries written for %d series folders", n)
        except Exception:  # noqa: BLE001 - /collection recomputes a missing summary itself
            log.exception("bar summaries not rebuilt")
        run_forever(jobs, ctx=ctx, stop=stop, max_ticks=max_ticks)
    finally:
        collector_heartbeat.mark_stopped(ctx.now())
        collector_heartbeat.release_lock()
        restore()
    return EXIT_OK


if __name__ == "__main__":
    logging.Formatter.converter = time.gmtime          # the trailing Z in the format is true: log times are UTC
    logging.basicConfig(level=logging.INFO, format="%(asctime)sZ %(levelname)s %(name)s %(message)s",
                        datefmt="%Y-%m-%dT%H:%M:%S", stream=sys.stdout)
    logging_config.configure_service_logging("pair-collector")
    sys.exit(main())
