"""W8e: the PC-side attention worker (SPEC rules 1-3, 6, 7, 9, 10, 15, 16; AC8, AC10, AC21, AC22, AC24, AC37, AC38,
AC40). It runs the X (`xsearch_web`) and Reddit (`reddit_web`) collectors on the owner's host, either as its own
process (`python -m api.data.attention_collector`, mode `standalone`, so restarting the API never interrupts it) or
inside the API process (mode `in_api`).

Off unless `SCREENER_ATTENTION_PC_WORKER` is exactly `1`; the test conftest and the workflows never set it, so tests
and runners never start it. The app lifespan starts it after the equities worker and stops it last
(`start_from_env` / `stop_worker`, the `equities_refresh` pattern); the standalone runner uses the same two calls.
Both modes write the shared heartbeat (`collector_heartbeat`) and a start is refused while another live collector
holds it, so the shared Reddit and X budgets are never spent by two workers.

- Two streams on two threads, each with its own lock in `PASS_LOCKS` (owner Q14): X never waits for Reddit and
  Reddit never waits for X. X goes only through the `x_reader.XReader` seam: the readers come from
  `twscrape_reader.start`, imported lazily when X first starts; the canary and every unit are `x_pool`'s.
- Fetch side: only Discovery sources whose fetch side is `pc_side` run here; every other source is GitHub's. The
  default map is `FETCH_SIDE` (`xsearch` and `reddit` on the PC). A `fetch_side` object in `discovery.json`
  overrides it when present (W8f adds and validates that key); a value other than `pc_side` keeps a source off here.
- Schedule (the T51 `_behind` pattern): at start a source with work is due `BEHIND_DELAY_S` (20 s) later, never
  earlier than the configured minimum delay after its previous unit, also right after a restart (the last unit time
  is persisted, `pc_pace.Trickle.first_due`). A source that is up to date, paused or out of budget waits for the next
  UTC day (00:00 + 20 s); X waiting for an account's in-flight lock (`account_wait`, `x_pool.XPool.resume_at`)
  is due at that lock's end instead. A pass that raised is retried after `RETRY_SECONDS`; unreadable state pauses
  the source, keeps the file and is re-checked after `RECHECK_SECONDS`. A pass begins 20 s before its due time
  because its first unit is scheduled that long after the pass begins.
- Modes (rule 15, AC37): BASELINE once the worker has been up since before 00:00 UTC of the current day, DEGRADED
  otherwise (rule 10, AC24), so a restart is degraded for the rest of that UTC day; never a fixed hour of the day.
  BASELINE spreads the X units over the day (`x_spread_over_day`: at least 24 h / (effective budget / `x_sample_n`)
  apart) and Reddit searches at max(60-120 s, 24 h / coins) with the budget 250; DEGRADED runs at the configured
  pace with the Reddit budget 150. The configured minimum delay always holds.
- Work (rules 2, 6, 9, 16): yesterday first, then the backfill (X `x_backfill_days`; Reddit the completed days its
  `t` filter reaches, at most `REDDIT_BACKFILL_DAYS`); X orders yesterday by the oldest newest-stored day (rotation).
  The X queue is rebuilt from the store before every unit, so a coin-day not finished (host stopped, budget spent,
  missing) stays queued for a later pass inside the backfill limits and is otherwise missing, never 0. Nothing is
  cut to fit time: a unit that started reads its pages; `x_sample_n`, `x_page_cap` and the feed depth are unchanged.
  X runs units only while its daily budget lasts. The per-source state (`pc_pace.PcSource`, under
  `<cache>/attention/_pc_state`) holds the daily counts, pause, effective budget, clean days and last unit time.
- Nothing runs and nothing is stored while the host is off; values are stored only through
  `web_evidence.commit_day` for completed UTC days.
- Unattended weeks (AC40): a rotating log file `<cache>/attention/_logs/attention_pc.log` (size and count from
  `SCREENER_ATTENTION_PC_LOG_MAX_BYTES` and `SCREENER_ATTENTION_PC_LOG_FILES`), X raw pages pruned after
  `x_raw_retention_days`, Reddit ledger partitions and per-day canary and completeness files pruned after
  `ledger_retention_days` (default 400, the SPEC's `reddit_ledger_retention_days`); no in-memory structure grows
  with the number of days. Times are UTC; a naive clock is refused.
- Reddit stream (W8c2w, T222): off unless `SCREENER_ATTENTION_REDDIT_STREAM` is exactly `1`. Then each Reddit pass
  first polls the due `reddit_stream` feeds (`reddit_stream.run_due`, same lock, client, budget and pause state),
  commits every settled open day, and runs the search pass only until the next poll is due (outcome `stream_due`).
  The stream's requests per UTC day are capped by `reddit_stream_budget_share` of the current mode's budget
  (`StreamShare`, counted once in `reddit_stream/_meta/_budget/<day>.json`); no Sources row (owner Q3).

Logs carry a source, an outcome or reason code and an exception class name only.
"""
from __future__ import annotations

import json
import logging
import math
import os
import random
import statistics
import threading
import time as _time
from collections.abc import Callable
from datetime import date, datetime, time, timedelta, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

from api.data import cache
from api.data.attention import (
    collector_heartbeat,
    daily_facts,
    pc_adapter,
    pc_pace,
    reddit_items,
    reddit_stream,
    reddit_web,
    store,
    web_evidence,
    web_queries,
    x_filters,
    x_pool,
    x_raw,
    x_window,
)
from api.data.attention import x_reader as xr

log = logging.getLogger(__name__)

FLAG_ENV = "SCREENER_ATTENTION_PC_WORKER"
# W8c2w (owner Q2): the Reddit stream (`reddit_stream`) polls inside the Reddit pass only when this is exactly `1`.
STREAM_ENV = "SCREENER_ATTENTION_REDDIT_STREAM"
X_SOURCE = "xsearch_web"
REDDIT_SOURCE = reddit_web.SOURCE
STREAM_SOURCE = reddit_stream.SOURCE
PC_SIDE = "pc_side"
GITHUB_SIDE = "github"
# Default fetch side per Discovery source (W8e deviation: W8f adds `fetch_side` to discovery.json and validates it).
FETCH_SIDE = {"xsearch": PC_SIDE, "reddit": PC_SIDE, "trends": GITHUB_SIDE, "wikipedia": GITHUB_SIDE,
              "exchange_activity": GITHUB_SIDE, "defillama": GITHUB_SIDE, "github_dev": GITHUB_SIDE}
STREAM_SOURCES = {"xsearch": X_SOURCE, "reddit": REDDIT_SOURCE}  # Discovery source -> the stream that fetches it
DISCOVERY_PATH = Path(__file__).resolve().parent / "discovery.json"
PASS_LOCKS = {X_SOURCE: threading.Lock(), REDDIT_SOURCE: threading.Lock()}
X_METHOD = "xsearch_web_read_sample_v1"
BEHIND_DELAY_S = pc_pace.BEHIND_DELAY_S
LOCKED_RETRY_SECONDS = 60.0
RETRY_SECONDS = 600.0
RECHECK_SECONDS = 3600.0
STOP_JOIN_TIMEOUT_SECONDS = 10.0
DAY_S = 86400.0
REDDIT_BACKFILL_DAYS = 5  # `t=week` reaches 7 days back from the request: 5 completed days before yesterday
TRAILING_DAYS = 28
LEDGER_RETENTION_DAYS_DEFAULT = 400
LOG_MAX_BYTES_ENV = "SCREENER_ATTENTION_PC_LOG_MAX_BYTES"
LOG_FILES_ENV = "SCREENER_ATTENTION_PC_LOG_FILES"
LOG_MAX_BYTES_DEFAULT = 5_000_000
LOG_FILES_DEFAULT = 5
LOG_NAME = "attention_pc.log"
LOG_LOGGERS = (__name__, "api.data.attention")
# Outcomes after which the source waits for the next UTC day.
NEXT_DAY = ("done", "paused", "budget_spent", "not_configured")


class _Stopped(BaseException):
    """The worker is stopping: unwinds a pass from inside a wait (never caught by a collector's `except Exception`)."""


def _utc(t: datetime) -> datetime:
    if t.tzinfo is None:
        raise ValueError("clock must be timezone-aware UTC")
    return t.astimezone(timezone.utc)


def _day_start(t: datetime) -> datetime:
    return datetime.combine(_utc(t).date(), time(0), tzinfo=timezone.utc)


def _next_day(t: datetime) -> datetime:
    """The next UTC day's first due time: 00:00 plus the behind delay."""
    return _day_start(t) + timedelta(days=1, seconds=BEHIND_DELAY_S)


def _stored(source: str, symbols) -> dict[str, set[date]]:
    return {s: {d for d, _v in store.read_points(source, s)} for s in symbols}


def _trailing_median(source: str, symbol: str, day: date) -> float | None:
    start = day - timedelta(days=TRAILING_DAYS)
    vals = [v for d, v in store.read_points(source, symbol) if start <= d < day]
    return statistics.median(vals) if vals else None


def _prune_day_files(folder: Path, today: date, keep_days: int) -> int:
    """Delete `<YYYY-MM-DD>.json` files older than `keep_days`; any other file is never touched."""
    removed = 0
    if not folder.is_dir():
        return 0
    for p in folder.glob("*.json"):
        try:
            day = date.fromisoformat(p.stem)
        except ValueError:
            continue
        if (today - day).days > keep_days:
            p.unlink()
            removed += 1
    return removed


# --- defaults (the owner's host) ------------------------------------------------------------------------------------

def _default_clock() -> datetime:
    return datetime.now(timezone.utc)


def _default_wait(seconds: float, stopping: threading.Event) -> bool:
    return stopping.wait(seconds)


def _default_symbols(q: web_queries.Queries, source: str) -> list[str]:
    return web_queries.coin_set(q, source, web_queries.placed_symbols())


def _default_x_start(config: web_queries.CollectorConfig):
    from api.data.attention import twscrape_reader  # lazy: the X library is never loaded before X starts

    return twscrape_reader.start(config)


def _default_x_cleanup() -> None:
    from api.data.attention import twscrape_reader

    twscrape_reader.clean_dumps([twscrape_reader.LIBRARY_DUMP_ROOT, twscrape_reader.private_tmp()])


def _default_ledger() -> reddit_items.Ledger | None:
    try:
        return reddit_items.Ledger(reddit_items.AuthorHasher(reddit_items.load_salt(create=True)))
    except (reddit_items.SaltError, OSError, ValueError) as exc:
        log.warning("attention pc %s item ledger off: %s", REDDIT_SOURCE, type(exc).__name__)
        return None


def pc_sources(path: Path | None = None) -> list[str]:
    """The streams this worker runs: the Discovery sources whose fetch side is `pc_side`, X first."""
    sides = dict(FETCH_SIDE)
    try:
        doc = json.loads((path or DISCOVERY_PATH).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        log.warning("attention pc discovery config unreadable: %s", type(exc).__name__)
        return []
    raw = doc.get("fetch_side") if isinstance(doc, dict) else None
    if raw is not None:
        if not isinstance(raw, dict):
            log.warning("attention pc fetch_side is not an object: no PC source runs")
            return []
        sides.update(raw)
    return [stream for key, stream in STREAM_SOURCES.items() if sides.get(key) == PC_SIDE]


# --- streams --------------------------------------------------------------------------------------------------------

class Stream:
    """One source's schedule and pass; the X and Reddit subclasses plug in their collector."""

    def __init__(self, worker: AttentionPcWorker, source: str, rng: random.Random):
        self.worker, self.source, self.rng = worker, source, rng

    @property
    def lock(self) -> threading.Lock:
        return PASS_LOCKS[self.source]

    # --- per source ---
    def source_state(self, q: web_queries.Queries | None = None) -> pc_pace.PcSource:
        raise NotImplementedError

    def _symbols(self, q: web_queries.Queries) -> list[str]:
        raise NotImplementedError

    def _backfill_days(self, config: web_queries.CollectorConfig) -> int:
        raise NotImplementedError

    def _trickle(self, q: web_queries.Queries, n_coins: int) -> pc_pace.Trickle:
        raise NotImplementedError

    def _held(self, q: web_queries.Queries) -> str | None:
        """Why the source cannot run before the next day (or `state_error`), beyond pause and budget."""
        return None

    def _resume_at(self, q: web_queries.Queries) -> datetime | None:
        """A short hold that is not a day pause: the source's first unit waits until then (X: an in-flight lock)."""
        return None

    def _pass(self, q, src, syms, stop_at) -> str:
        raise NotImplementedError

    def _prune(self, q: web_queries.Queries) -> None:
        return None

    def close(self) -> None:
        return None

    rotation = False
    _snapshot_day: date | None = None

    def _snapshot(self, q: web_queries.Queries, syms: list[str]) -> None:
        """Contract D: the day's universe for this stream's Discovery source, once per UTC day (never stops a pass)."""
        now = _utc(self.worker.clock())
        if self._snapshot_day == now.date():
            return
        x = self.source == X_SOURCE
        amb = q.ambiguous[X_SOURCE if x else REDDIT_SOURCE]
        try:
            daily_facts.write_universe_snapshot(
                now.date(), "xsearch" if x else "reddit", eligible_symbols=[s for s in syms if s not in amb],
                ambiguous_symbols=sorted(amb & set(q.coins)), now=now, switches=x_pool.facts_switches(q.config),
                method_order=[X_SOURCE] if x else list(q.config.reddit_impl_order))
            self._snapshot_day = now.date()
        except Exception as exc:  # noqa: BLE001 - facts never stop collection
            log.warning("attention pc %s universe snapshot skipped: %s", self.source, type(exc).__name__)

    def _health_schedule(self, q, src, syms) -> None:
        """Persist the actual scheduling mode and upper interval, never a consumer-side guess."""
        now = _utc(self.worker.clock())
        gap = self._trickle(q, len(syms)).max_s
        if self.source == X_SOURCE and self.worker.x_spread_over_day and self.worker.mode(now) == "baseline":
            gap = max(gap, DAY_S / max(1, src.effective_budget() // q.config.x_sample_n))
        path = pc_pace.state_path(self.source).with_name(f"{self.source}_health.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        cache._atomic_write_json({"mode": self.worker.mode(now), "expected_gap_s": gap,
                                  "observed_at": now.isoformat(), **self._sizing(q, src, syms)}, path)

    def _sizing(self, q, src, syms) -> dict:
        return {}

    def _completeness(self, syms, day, *, symbol=None, reason="not_reached", attempted=False, result=None):
        """Reddit-compatible target-day evidence; one latest record per coin-day, never canary or page counts.

        A dispatched unit is durable before its first reader call. A power cut leaves `unit_interrupted`;
        retries replace that record instead of adding another fetched coin-day.
        """
        path = cache.CACHE_ROOT / "attention" / self.source / "_meta" / "_completeness" / f"{day.isoformat()}.json"
        if path.exists():
            doc = json.loads(path.read_text(encoding="utf-8"))
        else:
            doc = {"day": day.isoformat(), "coins": {}, "requests": 0, "budget_cut": False, "canary": None}
        for sym in syms:
            previous = doc["coins"].get(sym)
            if previous is None or previous["reason"] == "unit_interrupted":
                stored = web_evidence.read_rows(self.source, sym).get(day)
                if stored and day not in dict(store.read_points(self.source, sym)):
                    stored = None
                if previous is None or stored:
                    doc["coins"][sym] = {
                        "attempted": previous["attempted"] if previous else None if stored else False,
                        "reason": "fetched" if stored else reason,
                        "capped": bool(stored and (stored.capped or stored.pagecap)),
                        "collected_at": stored.collected_at.isoformat() if stored else None,
                        "n": stored.n if stored else None, "newest": None}
        if symbol is not None:
            previous = doc["coins"][symbol]
            doc["coins"][symbol] = {
                "attempted": attempted or previous["attempted"],
                "reason": reason, "capped": bool(result and (result.capped or result.pagecap)),
                "collected_at": _utc(self.worker.clock()).isoformat(),
                "n": result.n if result else None, "newest": None}
        path.parent.mkdir(parents=True, exist_ok=True)
        cache._atomic_write_json(reddit_web._summarize(doc), path)

    # --- shared ---
    def queue(self, q: web_queries.Queries | None = None, syms: list[str] | None = None) -> list[tuple[str, date]]:
        """(symbol, completed day) work, yesterday first, rebuilt from the store."""
        q = q or self.worker.queries_for(self.source)
        syms = self._symbols(q) if syms is None else syms
        return pc_pace.build_queue(syms, now=_utc(self.worker.clock()), stored=_stored(self.source, syms),
                                   backfill_days=self._backfill_days(q.config), rotation=self.rotation)

    def schedule(self, outcome: str | None = None) -> datetime:
        """When the next pass's first unit is due, after `outcome` (None: the worker just started)."""
        now = _utc(self.worker.clock())
        if outcome == "locked":
            return now + timedelta(seconds=LOCKED_RETRY_SECONDS)
        if outcome == "failed":
            return now + timedelta(seconds=RETRY_SECONDS)
        if outcome in ("state_error", "start_refused"):
            return now + timedelta(seconds=RECHECK_SECONDS)
        if outcome in NEXT_DAY and not (outcome == "done" and self._wakes_between_days()):
            return _next_day(now)
        return self._behind(now)

    # --- hooks: a second wake source besides the search queue (the Reddit stream); X keeps the defaults ---
    def _idle(self, q: web_queries.Queries, syms: list[str]) -> bool:
        """Nothing to do in this pass (default: the queue is empty)."""
        return not self.queue(q, syms)

    def _wakes_between_days(self) -> bool:
        """Whether `done` may wake before the next UTC day (default: no)."""
        return False

    def _extra_wake(self, q: web_queries.Queries, src: pc_pace.PcSource, now: datetime) -> datetime | None:
        """When the second wake source is next due (default: None, there is none)."""
        return None

    def _control(self, q, src) -> str | None:
        """Sources without separate control-plane work have nothing to run here."""
        return None

    def _behind(self, now: datetime) -> datetime:
        try:
            q = self.worker.queries_for(self.source)
        except web_queries.QueriesError:
            return now + timedelta(seconds=RECHECK_SECONDS)
        try:
            src = self.source_state(q)
        except pc_pace.PcStateError:
            return now + timedelta(seconds=RECHECK_SECONDS)
        syms = self._symbols(q)
        queued = bool(self.queue(q, syms))
        if src.is_paused() or src.budget_spent():
            return _next_day(now)
        extra = self._extra_wake(q, src, now)
        if not queued and extra is None:
            return _next_day(now)
        held = self._held(q)
        if held == "state_error":
            return now + timedelta(seconds=RECHECK_SECONDS)
        if held:
            return _next_day(now)
        if not queued:
            return extra
        due = self._trickle(q, len(syms)).first_due(now, src.last_unit_at())
        resume = self._resume_at(q)
        if resume is not None:
            due = max(due, resume)
        return due if extra is None else min(due, extra)

    def run_pass(self, stop_at: datetime | None = None) -> str:
        stop_at = None if stop_at is None else _utc(stop_at)
        if not self.lock.acquire(blocking=False):
            return "locked"
        try:
            try:
                q = self.worker.queries_for(self.source)
            except web_queries.QueriesError:
                if self.source == X_SOURCE:
                    return "start_refused"
                raise
            try:
                src = self.source_state(q)
            except pc_pace.PcStateError:
                log.warning("attention pc %s state unreadable: source paused, file kept", self.source)
                return "state_error"
            syms = self._symbols(q)
            self._snapshot(q, syms)
            control_reason = self._control(q, src)
            if control_reason is not None:
                return control_reason
            self._health_schedule(q, src, syms)
            today = _utc(self.worker.clock()).date()
            hold = src.pause_reason() or ("budget_spent" if src.budget_spent() else "not_reached")
            for offset in range(1, self._backfill_days(q.config) + 2):
                self._completeness(syms, today - timedelta(days=offset), reason=hold)
            if self._idle(q, syms):
                return "done"
            if src.is_paused():
                return "paused"
            if src.budget_spent():
                return "budget_spent"
            try:
                outcome = self._pass(q, src, syms, stop_at)
            finally:
                self._health_schedule(q, src, syms)
            try:
                self._prune(q)
            except Exception as exc:
                log.warning("attention pc %s prune skipped: %s", self.source, type(exc).__name__)
            return outcome
        finally:
            self.lock.release()


class XStream(Stream):
    """X: the daily canary and coin-day units across the account pool, inside the global read budget."""

    def __init__(self, worker, source, rng):
        super().__init__(worker, source, rng)
        self._start = None
        self._mixed_units = 0
        self._ordinary_stale: set[str] = set()

    @property
    def rotation(self) -> bool:  # owner Q10: X runs in rotation mode
        return self.worker.x_rotation

    def source_state(self, q=None) -> pc_pace.PcSource:
        c = (q or self.worker.queries_for(self.source)).config
        return pc_pace.PcSource(X_SOURCE, configured_budget=c.x_daily_post_budget, floor=c.x_sample_n,
                                adaptive=True, clock=self.worker.clock)

    def _symbols(self, q):
        return [s for s in self.worker.symbols(q, X_SOURCE) if x_window.coin_terms(q, s) is not None]

    def _backfill_days(self, config):
        return config.x_backfill_days

    def _trickle(self, q, n_coins):
        return pc_pace.Trickle.for_source(q.config, X_SOURCE, self.rng)

    def _pool(self, config) -> x_pool.XPool:
        return x_pool.from_config(config, clock=self.worker.clock)

    def schedule(self, outcome: str | None = None) -> datetime:
        due = super().schedule(outcome)
        q = self.worker.queries()
        if q.config.x_proxy_policy_path is None:
            return due
        try:
            wake = self._pool(q.config).proxy_health_wake(q.config.x_proxy_health_interval_seconds)
        except x_pool.XPoolStateError:
            return min(due, _utc(self.worker.clock()) + timedelta(seconds=RECHECK_SECONDS))
        if wake is None:
            return due
        now = _utc(self.worker.clock())
        return min(due, max(wake, now + timedelta(seconds=RECHECK_SECONDS)))

    def _control(self, q, src) -> str | None:
        if q.config.x_proxy_policy_path is None and not q.config.x_proxy_required:
            return None
        if not q.config.x_accounts:
            return "not_configured"
        start = self._reader(q.config)
        if start is None:
            return "start_refused"
        try:
            start.reconcile(q.config, self._pool(q.config))
        except Exception as failure:
            from api.data.attention.x_proxy import ProxyFailure
            if isinstance(failure, ProxyFailure):
                return failure.reason
            raise
        return None

    def _sizing(self, q, src, syms) -> dict:
        from api.data.attention import x_capacity

        if not q.config.x_accounts:
            return {}
        try:
            pool = self._pool(q.config)
        except (x_pool.XPoolStateError, ValueError):
            return {}
        target = _utc(self.worker.clock()).date() - timedelta(days=1)
        queued = self.queue(q, syms)
        target_count = sum(day == target for _, day in queued)
        per_unit = x_capacity.per_unit_reads(sample_n=q.config.x_sample_n,
                                             page_cap=q.config.x_page_cap, page_size=xr.PAGE_ENTRIES)
        return {"sizing_day": target.isoformat(), **x_capacity.sizing(
            global_room=0 if src.budget_spent() else src.remaining(), remaining_caps=pool.remaining_caps(),
            queued_target=target_count, backlog=len(queued) - target_count, per_unit=per_unit,
            canary_pages=0 if pool.canary_passed_today() else len(pool.canary_accounts()),
            page_size=xr.PAGE_ENTRIES)}

    def _held(self, q):
        if not q.config.x_accounts:
            return "not_configured"
        try:
            pool = self._pool(q.config)
            return "paused" if pool.is_paused() and pool.resume_at() is None else None
        except (x_pool.XPoolStateError, ValueError):
            return "state_error"

    def _resume_at(self, q):
        try:
            return self._pool(q.config).resume_at() if q.config.x_accounts else None
        except (x_pool.XPoolStateError, ValueError):
            return None

    def _reader(self, config):
        start = self._start
        if start is not None and set(config.x_accounts) <= set(start.readers):
            return start
        self.close()
        try:
            self._start = self.worker.x_start(config)
        except Exception as exc:  # noqa: BLE001 - a refused start pauses X; the reasons are codes, never values
            detail = str(exc) if type(exc).__name__ == "XStartRefused" else type(exc).__name__
            log.warning("attention pc %s reader did not start: %s", X_SOURCE, detail)
            return None
        return self._start

    def close(self) -> None:
        start, self._start = self._start, None
        if start is None:
            return
        try:
            start.close()
        finally:
            self.worker.x_cleanup()

    def _next_due(self, trickle: pc_pace.Trickle, src: pc_pace.PcSource, config, *, label=None, pool=None) -> datetime:
        """The configured delay from the end of the last unit; spread over the day in BASELINE."""
        w = self.worker
        now = _utc(w.clock())
        due = trickle.next_due(now)
        if w.x_spread_over_day and w.mode(now) == "baseline":
            units = max(1, src.effective_budget() // config.x_sample_n)
            due = max(due, now + timedelta(seconds=DAY_S / units))
        if config.x_variation_enabled and label:
            from api.data.attention import x_behaviour
            variation = x_behaviour.variation(label, now.date(), page_cap=xr.PAGE_ENTRIES, enabled=True)
            due = now + (due - now) * variation.pause_multiplier
        if pool is not None and not pool.usable():
            ends = [hold[1] for x in pool.labels if (hold := pool.b3_hold(x)) and hold[1]]
            if ends:
                due = max(due, min(ends))
        return due

    @staticmethod
    def vary_order(items, config, label, today):
        from itertools import groupby
        from api.data.attention import x_behaviour
        variation = x_behaviour.variation(label or "", today, page_cap=xr.PAGE_ENTRIES,
                                          enabled=config.x_variation_enabled)
        return [item for group in variation.order_groups(
            [list(group) for _, group in groupby(items, key=lambda item: item[1])]) for item in group]

    def _pass(self, q, src, syms, stop_at):
        w, c = self.worker, q.config
        if not c.x_accounts:
            return "not_configured"
        try:
            pool = self._pool(c)
            pool.begin_pass()
        except x_pool.XPoolStateError:
            log.warning("attention pc %s pool state unreadable: source paused, file kept", X_SOURCE)
            return "state_error"
        except ValueError:
            return "start_refused"
        if pool.is_paused() and pool.resume_at() is None:
            return "paused"
        start = self._reader(c)
        if start is None:
            return "start_refused"
        trickle = self._trickle(q, len(syms))
        due = trickle.first_due(_utc(w.clock()), src.last_unit_at())
        tried: set[tuple[str, date]] = set()  # this pass only: a missing coin-day waits for a later pass
        while True:
            items = [item for item in self.queue(q, syms) if item not in tried]
            items = self.vary_order(items, c, pool.peek(), _utc(w.clock()).date())
            if not items:
                return "done"
            if src.is_paused() or (pool.is_paused() and pool.resume_at() is None):
                return "paused"
            if pool.resume_at() is not None:  # an account's in-flight lock: wait it out, never the day
                due = max(due, pool.resume_at())
            if not src.can_spend(xr.PAGE_ENTRIES):
                src.mark_spent()
                return "budget_spent"
            if stop_at is not None and due >= stop_at:
                return "host_stopped"
            w._wait_until(due)
            # Reconcile private/config snapshots at EVERY unit boundary, including
            # a pending canary. A route revision never shares a partial sample.
            q = w.queries()
            c = q.config
            boundary = getattr(start, "query_boundary", None)  # S-XDrift: static check, then bind the active ID
            try:
                if hasattr(start, "reconcile"):
                    start.reconcile(c, pool)
                if boundary is not None:
                    boundary(c, pool, cache.CACHE_ROOT, _utc(w.clock()))
            except Exception as exc:
                from api.data.attention.x_proxy import ProxyFailure
                if isinstance(exc, ProxyFailure):
                    return exc.reason
                raise
            harvest = getattr(start, "harvest", None)  # S-Cookie-X CX-1: between units, never inside one
            if harvest is not None and c.x_cookie_harvest_enabled:
                try:
                    harvest(c, pool, _utc(w.clock()))
                except Exception as exc:  # noqa: BLE001 - a harvest never stops collection; the class only
                    log.warning("attention pc %s harvest failed: %s", X_SOURCE, type(exc).__name__)
            if not pool.canary_passed_today():
                canary = x_pool.run_daily_canary(pool, start.readers, src, c, rng=self.rng, sleep=w._sleep,
                                                 fallback=start.fallback)
                due = self._next_due(trickle, src, c)
                if canary.passed:
                    continue
                if canary.reason in ("budget_spent", "too_early"):
                    return canary.reason
                if pool.resume_at() is not None:
                    log.warning("attention pc %s canary waits for an account lock until %s", X_SOURCE,
                                pool.resume_at().isoformat())
                    return "account_wait"
                log.warning("attention pc %s canary did not pass: %s", X_SOURCE, canary.reason)
                return "paused"
            symbol, day = items[0]
            tried.add((symbol, day))
            entry = q.coins[symbol]
            policy = x_filters.FilterPolicy.from_config(c, entry)
            query = x_window.build_query(x_window.coin_terms(q, symbol), day, syntax=c.x_window_syntax,
                                         lang=policy.lang)
            self._completeness(syms, day, symbol=symbol, reason="unit_interrupted", attempted=True)
            log_start = len(pool.log)
            try:
                out = x_pool.run_unit(pool, start.readers, src, c, symbol=symbol, day=day, query=query,
                                      coin=x_filters.Coin(symbol, entry["name"]), policy=policy, rng=self.rng,
                                      sleep=w._sleep, fallback=start.fallback,
                                      bind=getattr(start, "bind_query", None))
                for message in pool.log[log_start:]:
                    if " parse drop " in message:
                        log.warning("attention pc %s", message)
            except Exception:
                self._completeness(syms, day, symbol=symbol, reason="failed", attempted=True)
                raise
            stored = False
            if out.result is not None:
                stored = web_evidence.commit_day(
                    X_SOURCE, symbol, day, out.result,
                    canary_ok=bool(out.row and out.row.get("canary_ok") is True),
                    trailing_median=_trailing_median(X_SOURCE, symbol, day),
                    now=_utc(w.clock()), method=X_METHOD)
            self._completeness(syms, day, symbol=symbol,
                               reason="fetched" if stored else "zero_unconfirmed" if out.result else out.reason,
                               attempted=out.attempts > 0, result=out.result if stored else None)
            self._health_schedule(q, src, syms)
            if out.result is not None:
                self._mixed_units += 1
            if x_pool.run_mixed(pool, start.readers, src, c, units_since_last=self._mixed_units,
                                stale=self._ordinary_stale):
                self._mixed_units = 0
            due = self._next_due(trickle, src, c, label=out.label, pool=pool)
            if out.reason in ("budget_spent", "too_early"):
                return out.reason
            if pool.resume_at() is not None:
                log.warning("attention pc %s waits for an account lock until %s", X_SOURCE,
                            pool.resume_at().isoformat())
                return "account_wait"
            if pool.is_paused() or src.is_paused():
                log.warning("attention pc %s paused: %s", X_SOURCE, pool.pause_reason() or src.pause_reason())
                return "paused"

    def _prune(self, q):
        x_raw.prune(now=_utc(self.worker.clock()), retention_days=q.config.x_raw_retention_days)
        _prune_day_files(cache.CACHE_ROOT / "attention" / X_SOURCE / "_meta" / "_completeness",
                         _utc(self.worker.clock()).date(), q.config.x_raw_retention_days)


def stream_budget_path(day: date) -> Path:
    """The stream's request count of one UTC day (W11, W12): `reddit_stream/_meta/_budget/<day>.json`."""
    return reddit_stream.seen_path(day).parent.parent / "_budget" / f"{day.isoformat()}.json"


def read_stream_budget(day: date) -> dict | None:
    """The stream's day record, or None when the stream sent nothing that day (no entry, never 0)."""
    path = stream_budget_path(day)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


class StreamShare:
    """The shared Reddit `PcSource` capped by the stream's share (owner Q1 option b; W11, W11b, W12).

    The ONE counting path of the stream's requests: `reddit_stream.run_poll` calls `spend(1)` immediately before
    every request it sends, so `spend` writes the UTC day's count first and then delegates to the shared source; a
    refused delegate restores the count (a crash in between over-counts by one, never under-counts). A request
    starts only while the persisted count is below the cap of the CURRENT mode, `floor(share * budget)` (112 of 250
    BASELINE, 67 of 150 DEGRADED at 0.45); the count is never refunded or rescaled. The shared budget stays the hard
    limit; a share that ran out never marks it spent (the searches keep the rest) and is recorded in the day file as
    `share_exhausted` with the cap and budget in force. Every other attribute is the shared source's.
    """

    def __init__(self, src: pc_pace.PcSource, *, share: float, budget: Callable[[], int]):
        self.src, self.share, self._budget = src, share, budget

    def __getattr__(self, name):
        return getattr(self.src, name)

    def budget(self) -> int:
        return self._budget()

    def cap(self) -> int:
        return math.floor(self.share * self.budget())

    def _doc(self) -> dict:
        day = _utc(self.src.clock()).date()
        return read_stream_budget(day) or {"day": day.isoformat(), "requests": 0, "cap": None, "budget": None,
                                           "share_exhausted": False, "exhausted_at": None}

    @staticmethod
    def _write(doc: dict) -> None:
        path = stream_budget_path(date.fromisoformat(doc["day"]))
        path.parent.mkdir(parents=True, exist_ok=True)
        cache._atomic_write_json(doc, path)

    def requests(self) -> int:
        return self._doc()["requests"]

    def _fits(self, n: int, doc: dict) -> bool:
        return doc["requests"] + n <= self.cap()

    def share_spent(self) -> bool:
        return not self._fits(1, self._doc())

    def _exhausted(self, doc: dict) -> None:
        if not doc["share_exhausted"]:
            doc.update(share_exhausted=True, exhausted_at=_utc(self.src.clock()).isoformat(), cap=self.cap(),
                       budget=self.budget())
            self._write(doc)

    def can_spend(self, n: int) -> bool:
        if not self.src.can_spend(n):
            return False
        doc = self._doc()
        if self._fits(n, doc):
            return True
        self._exhausted(doc)
        return False

    def spend(self, n: int) -> None:
        doc = self._doc()
        if not self._fits(n, doc):
            self._exhausted(doc)
            raise pc_adapter.BudgetSpent()
        before = doc["requests"]
        doc["requests"] = before + n
        if not doc["share_exhausted"]:
            doc["cap"], doc["budget"] = self.cap(), self.budget()
        self._write(doc)
        try:
            self.src.spend(n)
        except Exception:
            doc["requests"] = before
            self._write(doc)
            raise

    def mark_spent(self) -> None:
        if self.src.can_spend(1):
            self._exhausted(self._doc())  # the share is the reason: the shared budget stays open for the searches
        else:
            self.src.mark_spent()


class RedditStream(Stream):
    """Reddit: the daily canary and one `search.rss` request per coin-day (`reddit_web.run_pass`); with
    `SCREENER_ATTENTION_REDDIT_STREAM=1` also the stream polls (`reddit_stream.run_due`) in the same pass, under the
    same lock, budget and pause state (W8c2w)."""

    def __init__(self, worker, source, rng):
        super().__init__(worker, source, rng)
        self._ledger: reddit_items.Ledger | None = None
        self._ledger_ready = False
        # per feed kind, when its last poll failed with no poll stored (5xx, network): it waits its interval like a
        # stored poll, so a failing feed is not retried at the request spacing and never crowds out the searches
        self._failed_at: dict[str, datetime] = {}
        # with the stream on the search pass is sliced at each poll: the UTC days a canary was sent on (Q7), so a
        # failed canary is not retried once per slice; only today is kept
        self._canary_days: set[date] = set()

    def _degraded(self) -> bool:
        return self.worker.mode(_utc(self.worker.clock())) == "degraded"

    def source_state(self, q=None) -> pc_pace.PcSource:
        c = (q or self.worker.queries_for(self.source)).config
        return reddit_web.reddit_source(c, degraded=self._degraded(), clock=self.worker.clock)

    def _symbols(self, q):
        return [s for s in self.worker.symbols(q, REDDIT_SOURCE) if reddit_web.search_terms(q, s) is not None]

    def _backfill_days(self, config):
        span = reddit_web.TIME_FILTER_SPAN[config.reddit_search_time_filter]
        if span is None:
            return REDDIT_BACKFILL_DAYS
        return max(0, min(REDDIT_BACKFILL_DAYS, span.days - 2))

    def _trickle(self, q, n_coins):
        return reddit_web.search_trickle(q.config, n_coins, degraded=self._degraded(), rng=self.rng)

    def _ledger_obj(self) -> reddit_items.Ledger | None:
        if not self._ledger_ready:
            self._ledger, self._ledger_ready = self.worker.reddit_ledger(), True
        return self._ledger

    # --- the stream (W8c2w) ---
    def _streaming(self) -> bool:
        """The switch is on and the item ledger exists (without it nothing is stored, W7)."""
        return self.worker.reddit_stream and self._ledger_obj() is not None

    def stream_share(self, q: web_queries.Queries, src: pc_pace.PcSource) -> StreamShare:
        return StreamShare(src, share=q.config.reddit_stream_budget_share,
                           budget=lambda: reddit_web.daily_budget(q.config, degraded=self._degraded()))

    def next_poll_due(self, q: web_queries.Queries, now: datetime) -> datetime | None:
        """When the next stream poll is due: `reddit_stream.due_kinds` read ahead from the stored polls (interval per
        kind, daily poll cap) and the day's share; None while the stream is off."""
        if not self._streaming():
            return None
        now, c = _utc(now), q.config
        intervals = {"comments": c.reddit_comments_poll_interval_s, "new": c.reddit_posts_poll_interval_s}
        back = max(intervals.values()) // int(DAY_S) + 1
        recent = reddit_stream.read_polls(now.date() - timedelta(days=back), now.date())
        tomorrow = _day_start(now) + timedelta(days=1)
        dues = []
        for kind in reddit_stream.KINDS:
            mine = [p for p in recent if p.kind == kind]
            due = mine[-1].collected_at + timedelta(seconds=intervals[kind]) if mine else now
            failed = self._failed_at.get(kind)
            if failed is not None and (not mine or failed > mine[-1].collected_at):
                due = max(due, failed + timedelta(seconds=intervals[kind]))
            if sum(p.collected_at.date() == now.date() for p in mine) >= c.reddit_stream_polls_per_day_cap:
                due = max(due, tomorrow)
            dues.append(due)
        due = min(dues)
        share = self.stream_share(q, self.source_state(q))
        return max(due, tomorrow) if share.share_spent() else due

    def _wakes_between_days(self) -> bool:
        return self._streaming()

    def _idle(self, q, syms):
        if not self._streaming():
            return super()._idle(q, syms)
        now = _utc(self.worker.clock())
        return not self.queue(q, syms) and self.next_poll_due(q, now) > now + timedelta(seconds=BEHIND_DELAY_S)

    def _extra_wake(self, q, src, now):
        due = self.next_poll_due(q, now)
        if due is None:
            return None
        lo = q.config.reddit_request_delay_min_s
        return max(due, pc_pace.Trickle(lo, q.config.reddit_request_delay_max_s, self.rng).first_due(
            now, src.last_unit_at()))

    def _commit_open_days(self, q, ledger) -> None:
        now = _utc(self.worker.clock())
        for day in reddit_stream.open_days(now):
            try:
                reddit_stream.commit_day(day, q, ledger, now=now)
            except Exception as exc:  # noqa: BLE001 - a day that fails to commit stays open; the pass goes on
                log.warning("attention pc %s commit skipped: %s", STREAM_SOURCE, type(exc).__name__)

    def _stream_round(self, client, q, src, ledger, stop_at) -> str | None:
        """The due polls, then the commit of every settled open day; an outcome ends the pass, None goes on."""
        w = self.worker
        now = _utc(w.clock())
        due = self.next_poll_due(q, now)
        if now < due <= now + timedelta(seconds=BEHIND_DELAY_S) and (stop_at is None or due < stop_at):
            w._wait_until(due)  # the pass began the behind delay before its first unit
        share = self.stream_share(q, src)
        if not share.share_spent():
            res = reddit_stream.run_due(client, share, q, ledger=ledger, clock=w.clock, sleep=w._sleep,
                                        rng=self.rng, stop_at=stop_at)
            for out in res.outcomes:
                if out.poll is None and out.requests > 0:
                    self._failed_at[out.kind] = _utc(w.clock())
            if src.is_paused():
                return "paused"
            if src.budget_spent():
                return "budget_spent"
            if res.stop == "host_stopped":
                return "host_stopped"
        self._commit_open_days(q, ledger)
        return None

    def _pass(self, q, src, syms, stop_at):
        w = self.worker
        ledger = self._ledger_obj()
        streaming = self._streaming()
        if w.reddit_stream and not streaming:
            log.warning("attention pc %s held for this pass: ledger_unavailable", STREAM_SOURCE)
        client = w.reddit_client()
        try:
            slice_stop = stop_at
            if streaming:
                held = self._stream_round(client, q, src, ledger, stop_at)
                if held is not None:
                    return held
                poll_due = self.next_poll_due(q, _utc(w.clock()))
                slice_stop = poll_due if stop_at is None else min(stop_at, poll_due)
            queue = self.queue(q, syms)
            if not queue:
                return "done"
            sliced = {}
            if streaming:
                self._canary_days.intersection_update({_utc(w.clock()).date()})
                sliced["canary_days"] = self._canary_days
            res = reddit_web.run_pass(client, src, q, queue=queue, clock=w.clock, sleep=w._sleep,
                                      rng=self.rng, degraded=self._degraded(), ledger=ledger, stop_at=slice_stop,
                                      n_coins=len(syms), **sliced)
        finally:
            client.close()
        if streaming and res.stop == "host_stopped" and (stop_at is None or slice_stop < stop_at):
            return "stream_due"  # the next poll is due before the host stops: the schedule wakes for it
        return res.stop

    def _prune(self, q):
        today, keep = _utc(self.worker.clock()).date(), self.worker.ledger_retention_days
        _prune_day_files(reddit_items.ledger_path(today).parent, today, keep)
        _prune_day_files(reddit_web.canary_path(today).parent, today, keep)
        _prune_day_files(reddit_web.completeness_path(today).parent, today, keep)
        # the stream's seen ids, completeness and budget day files (W6; `reddit_stream` prunes only its poll files)
        _prune_day_files(reddit_stream.seen_path(today).parent, today, keep)
        _prune_day_files(reddit_stream.completeness_path(today).parent, today, keep)
        _prune_day_files(stream_budget_path(today).parent, today, keep)


# --- the worker -----------------------------------------------------------------------------------------------------

class AttentionPcWorker:
    """The two streams and their threads. Every input is injectable, so tests run on a fake clock and fakes."""

    def __init__(self, *, clock: Callable[[], datetime] | None = None,
                 wait: Callable[[float, threading.Event], bool] | None = None,
                 queries: Callable[[], web_queries.Queries] | None = None,
                 symbols: Callable[[web_queries.Queries, str], list[str]] | None = None,
                 x_start: Callable | None = None, x_cleanup: Callable[[], None] | None = None,
                 reddit_client: Callable | None = None,
                 reddit_ledger: Callable[[], reddit_items.Ledger | None] | None = None,
                 seed: int | None = None, discovery_path: Path | None = None,
                 ledger_retention_days: int = LEDGER_RETENTION_DAYS_DEFAULT, x_spread_over_day: bool = True,
                 x_rotation: bool = True, reddit_stream: bool | None = None,
                 queries_path: Path | None = None, live_methods: Callable | None = None):
        self.clock = clock or _default_clock
        self.started_at = _utc(self.clock())  # refuses a naive clock
        if not isinstance(ledger_retention_days, int) or isinstance(ledger_retention_days, bool) \
                or ledger_retention_days < 1:
            raise ValueError("ledger retention must be at least one day")
        self._wait = wait or _default_wait
        if queries_path is not None and not Path(queries_path).is_absolute():
            raise ValueError("trusted query path must be absolute")
        self.queries_path = Path(queries_path) if queries_path is not None else None
        self._queries_injected = queries is not None
        self.queries = queries or (lambda: web_queries.load_merged(self.queries_path))
        self.symbols = symbols or _default_symbols
        if x_start is None and self.queries_path is not None:
            def trusted_start(config):
                from api.data.attention import twscrape_reader
                return twscrape_reader.start(config, config_path=self.queries_path)
            self.x_start = trusted_start
        else:
            self.x_start = x_start or _default_x_start
        self.x_cleanup = x_cleanup or _default_x_cleanup
        self.reddit_client = reddit_client or reddit_web.make_client
        self.reddit_ledger = reddit_ledger or _default_ledger
        self.ledger_retention_days = ledger_retention_days
        self.x_spread_over_day = x_spread_over_day
        self.x_rotation = x_rotation
        self.reddit_stream = reddit_stream is True  # None: off here; `start_from_env` reads `STREAM_ENV`
        self._stopping = threading.Event()
        self._state_lock = threading.Lock()
        self.threads: dict[str, threading.Thread] = {}
        kinds = {X_SOURCE: XStream, REDDIT_SOURCE: RedditStream}
        self.streams: dict[str, Stream] = {s: kinds[s](self, s, random.Random(seed)) for s in pc_sources(discovery_path)}
        if REDDIT_SOURCE in self.streams:  # S-RCore-B: one stream per enabled live method; none named: unchanged
            from api.data import attention_pc_live  # lazy: it subclasses `Stream`
            from api.data.attention import reddit_core
            self.streams.update(attention_pc_live.build(self, live_methods or reddit_core.resolve_methods,
                                                        random.Random(seed)))

    def queries_for(self, source: str) -> web_queries.Queries:
        """Resolve one owner/runtime snapshot per stream operation."""
        if self._queries_injected:
            return self.queries()
        if self.queries_path is not None:
            return web_queries.load_merged(self.queries_path)
        if source == X_SOURCE:
            return web_queries.load_runtime_merged()
        if source == REDDIT_SOURCE:
            return web_queries.load_merged()
        raise ValueError("unknown collector source")

    def mode(self, now: datetime) -> str:
        """`baseline` when up since before 00:00 UTC of `now`'s day, else `degraded` (host uptime, never an hour)."""
        return "baseline" if self.started_at <= _day_start(now) else "degraded"

    # --- waits ---
    def _wait_until(self, due: datetime) -> None:
        while True:
            if self._stopping.is_set():
                raise _Stopped()
            left = (_utc(due) - _utc(self.clock())).total_seconds()
            if left <= 0:
                return
            if self._wait(left, self._stopping):
                raise _Stopped()

    def _sleep(self, seconds: float) -> None:
        self._wait_until(_utc(self.clock()) + timedelta(seconds=seconds))

    # --- lifecycle ---
    @property
    def running(self) -> bool:
        return (not self._stopping.is_set()) and any(t.is_alive() for t in self.threads.values())

    def start(self) -> None:
        with self._state_lock:
            if self.threads or not self.streams:
                return
            self._stopping.clear()
            for source, stream in self.streams.items():
                self.threads[source] = threading.Thread(target=self._loop, args=(stream,),
                                                        name=f"attention-pc-{source}", daemon=True)
            for t in self.threads.values():
                t.start()

    def stop(self, timeout: float = STOP_JOIN_TIMEOUT_SECONDS) -> None:
        """Stop both streams, join their threads and close the X readers (idempotent)."""
        self._stopping.set()
        for t in list(self.threads.values()):
            if t is not threading.current_thread():
                t.join(timeout)
        for source, stream in self.streams.items():
            t = self.threads.get(source)
            if t is not None and t.is_alive():
                continue  # still inside a request: never close what it uses
            try:
                stream.close()
            except Exception as exc:  # noqa: BLE001 - stopping must not raise
                log.warning("attention pc %s close skipped: %s", source, type(exc).__name__)

    def _loop(self, stream: Stream) -> None:
        outcome: str | None = None
        lead = timedelta(seconds=BEHIND_DELAY_S)
        while not self._stopping.is_set():
            try:
                due = stream.schedule(outcome)
                self._wait_until(due - lead)
                outcome = stream.run_pass()
                log.info("attention pc %s pass: %s", stream.source, outcome)
                self._daily_report()
            except _Stopped:
                break
            except Exception as exc:  # noqa: BLE001 - the loop must never die; never the message
                log.warning("attention pc %s pass failed: %s", stream.source, type(exc).__name__)
                outcome = "failed"

    def _daily_report(self) -> None:
        """S-Report RP-3: at each pass end rebuild the recent days whose evidence changed (a settle revises D)."""
        try:
            from api.analytics.attention import daily_report  # analytics layer: imported at use
            daily_report.rebuild_recent(_utc(self.clock()))
        except Exception as exc:  # noqa: BLE001 - the report never stops collection; never the message
            log.warning("attention pc daily report skipped: %s", type(exc).__name__)


# --- log rotation -----------------------------------------------------------------------------------------------------

def _positive_int(value, default: int) -> int:
    try:
        n = int(str(value).strip())
    except (TypeError, ValueError):
        return default
    return n if n >= 1 else default


def log_settings(env=None) -> tuple[int, int]:
    """(max bytes per file, rotated file count) from the environment; a missing or invalid value is the default."""
    env = os.environ if env is None else env
    return (_positive_int(env.get(LOG_MAX_BYTES_ENV), LOG_MAX_BYTES_DEFAULT),
            _positive_int(env.get(LOG_FILES_ENV), LOG_FILES_DEFAULT))


def log_dir() -> Path:
    return cache.CACHE_ROOT / "attention" / "_logs"


def install_log_handler(directory: Path, *, max_bytes: int = LOG_MAX_BYTES_DEFAULT,
                        files: int = LOG_FILES_DEFAULT) -> RotatingFileHandler:
    """A size-rotated UTC log file for the worker and the attention collectors."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(directory / LOG_NAME, maxBytes=max_bytes, backupCount=files, encoding="utf-8")
    fmt = logging.Formatter("%(asctime)sZ %(levelname)s %(name)s %(message)s", "%Y-%m-%dT%H:%M:%S")
    fmt.converter = _time.gmtime
    handler.setFormatter(fmt)
    handler.setLevel(logging.INFO)
    handler.attention_pc = True
    for name in LOG_LOGGERS:
        logging.getLogger(name).addHandler(handler)
    return handler


def remove_log_handler(handler: logging.Handler) -> None:
    for name in LOG_LOGGERS:
        logging.getLogger(name).removeHandler(handler)
    handler.close()


# --- process-wide registry (the app lifespan or the standalone runner owns it) ----------------------------------------

_registry_lock = threading.Lock()
_worker: AttentionPcWorker | None = None
_handler: logging.Handler | None = None
_heartbeat: collector_heartbeat.Heartbeat | None = None
_disabled_reason = "not-started"


def enabled(env=None) -> bool:
    env = os.environ if env is None else env
    return env.get(FLAG_ENV) == "1"


def stream_enabled(env=None) -> bool:
    """The Reddit stream switch: `SCREENER_ATTENTION_REDDIT_STREAM` exactly `1`; anything else is off."""
    env = os.environ if env is None else env
    return env.get(STREAM_ENV) == "1"


def start_from_env(env=None, *, mode: str = "in_api", **worker_kwargs) -> AttentionPcWorker | None:
    """Lifespan or standalone entry: start only with `SCREENER_ATTENTION_PC_WORKER=1` and while no other live
    collector holds the heartbeat (`collector_heartbeat.blocking`); never raises."""
    global _worker, _handler, _heartbeat, _disabled_reason
    env = os.environ if env is None else env
    if not enabled(env):
        with _registry_lock:
            _disabled_reason = "flag-off"
        return None
    try:
        other = collector_heartbeat.blocking(_default_clock())
        if other is not None:  # checked before the log handler: two processes never rotate one log file
            log.warning("attention pc worker did not start: another_instance mode=%s", other["mode"])
            with _registry_lock:
                _disabled_reason = "another-instance"
            return None
        max_bytes, files = log_settings(env)
        handler = install_log_handler(log_dir(), max_bytes=max_bytes, files=files)
        with _registry_lock:
            old_handler, _handler = _handler, handler
        if old_handler is not None:
            remove_log_handler(old_handler)
        worker_kwargs.setdefault("reddit_stream", stream_enabled(env))
        worker = AttentionPcWorker(**worker_kwargs)
        with _registry_lock:
            previous, _worker = _worker, worker
            old_beat, _heartbeat = _heartbeat, None
        if previous is not None:
            previous.stop()
        if old_beat is not None:
            old_beat.stop()
        worker.start()
        beat = collector_heartbeat.Heartbeat(mode=mode, sources=list(worker.streams))
        with _registry_lock:
            _heartbeat = beat
        beat.start()
        log.info("attention pc worker started: mode=%s sources=%s", mode, ",".join(worker.streams) or "none")
        return worker
    except Exception as exc:  # noqa: BLE001 - the API starts whatever happens here
        log.warning("attention pc worker did not start: %s", type(exc).__name__)
        stop_worker()
        with _registry_lock:
            _disabled_reason = "start-failed"
        return None


def stop_worker() -> None:
    """Lifespan or runner exit: stop and unregister the worker, mark its heartbeat stopped and remove its log file
    handler (idempotent, never raises)."""
    global _worker, _handler, _heartbeat, _disabled_reason
    with _registry_lock:
        worker, _worker = _worker, None
        handler, _handler = _handler, None
        beat, _heartbeat = _heartbeat, None
        _disabled_reason = "not-started"
    if worker is not None:
        try:
            worker.stop()
        except Exception as exc:  # noqa: BLE001
            log.warning("attention pc worker stop skipped: %s", type(exc).__name__)
    if beat is not None:
        try:
            beat.stop()
        except Exception as exc:  # noqa: BLE001
            log.warning("attention pc heartbeat stop skipped: %s", type(exc).__name__)
    if handler is not None:
        remove_log_handler(handler)


def current_worker() -> AttentionPcWorker | None:
    return _worker


def disabled_reason() -> str:
    return _disabled_reason
