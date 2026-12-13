"""Timetable v2 Slice 1a snapshot (T1a-7, T1a-8, T1a-14, T1a-22) and its writer (TT-3, TT-67, T1a-2 to T1a-6,
T1a-19): revisions resolve "as known on" exactly as a per-entity oracle, the interval split never changes a result,
the 20,000-event snapshot stays under 64 MB, a cold build reads each partition file once and calls no per-coin
loader, bar reader or conditions builder; the writer reloads only what changed and readers never wait."""
from __future__ import annotations

import builtins
import gc
import io
import random
import time
import tracemalloc
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from api.analytics.pair_trading import conditions, supply, timeline_select, unlock_revisions
from api.analytics.pair_trading import timeline_index as ti
from api.analytics.pair_trading import unlock_measures as um
from api.data import cache
from api.data.pair_trading import bar_store
from api.tests.pair_trading import timeline_v2_world as w

DAY = ti.DAY_MS
NOW = w.utc(2026, 12, 12, 12)


# --- T1a-8: superseded_ms against a per-entity oracle -----------------------------------------------------------

def _oracle(rows: list[dict], asof: int) -> dict[str, dict]:
    """Per entity, the newest version known at `asof` (by known time, then version), unless it is a tombstone."""
    best: dict[str, dict] = {}
    for r in rows:
        if r["known"] <= asof and (r["id"] not in best or (r["known"], r["rev"]) > (best[r["id"]]["known"],
                                                                                     best[r["id"]]["rev"])):
            best[r["id"]] = r
    return {i: r for i, r in best.items() if not r["tomb"]}


def _history(rnd: random.Random, n_ent: int) -> list[dict]:
    rows = []
    for e in range(n_ent):
        known, start, alive = rnd.randrange(0, 5) * DAY, rnd.randrange(-20, 40) * DAY, False
        for rev in range(rnd.randrange(1, 6)):
            known += rnd.choice((0, 0, DAY, 2 * DAY, 5 * DAY))           # ties on purpose
            tomb = alive and rnd.random() < 0.25
            if not tomb and rnd.random() < 0.5:
                start += rnd.choice((-3, -1, 1, 4)) * DAY                  # effective-date shifts
            rows.append({"id": f"e{e}", "start": start, "known": known, "rev": rev, "tomb": tomb,
                         "part": rnd.randrange(3)})                       # versions spread over partitions
            alive = not tomb
    return rows


def test_superseded_resolution_equals_the_oracle_on_1000_seeded_cases():
    rnd = random.Random(1_000)
    for case in range(1000):
        rows = _history(rnd, rnd.randrange(1, 8))
        snap = w.snapshot(rows)
        pos = np.arange(snap.n)
        knowns = sorted({r["known"] for r in rows})
        for asof in {k + d for k in knowns for d in (-1, 0, 1)} | {knowns[-1] + 100 * DAY}:
            m = timeline_select.known_mask(snap, pos, asof)
            got = {snap.id[k]: (int(snap.start_ms[k]), int(snap.rev_seq[k])) for k in pos[m]}
            want = {i: (r["start"], r["rev"]) for i, r in _oracle(rows, asof).items()}
            assert got == want, (case, asof)
        live = timeline_select.known_mask(snap, pos, None)
        assert {snap.id[k] for k in pos[live]} == set(_oracle(rows, 10**15)), case


# --- T1a-7: results equal across split thresholds ---------------------------------------------------------------

_span = st.one_of(st.just(0), st.integers(1, 3 * DAY), st.integers(20 * DAY, 400 * DAY), st.just(730 * DAY),
                  st.just(None))


@given(rows=st.lists(st.tuples(st.integers(-800, 800), _span), min_size=1, max_size=60),
       q=st.tuples(st.integers(-900, 900), st.integers(0, 800)))
def test_window_results_are_equal_across_split_thresholds_and_brute_force(rows, q):
    spec = [{"id": f"r{i}", "start": s * DAY // 2, "end": ti.INT64_MAX if sp is None else s * DAY // 2 + sp,
             "known": 0} for i, (s, sp) in enumerate(rows)]
    q0 = q[0] * DAY // 2
    q1 = q0 + q[1] * DAY // 2
    results = []
    for split in (DAY, 30 * DAY, 365 * DAY):
        snap = w.snapshot(spec, split_ms=split)
        got = timeline_select.window(snap, q0, q1)
        brute = np.flatnonzero((snap.start_ms <= q1) & (snap.end_ms >= q0))
        assert got.tolist() == brute.tolist()
        results.append(sorted(snap.id[k] for k in got))
    assert results[0] == results[1] == results[2]


def test_window_boundaries_are_inclusive():
    snap = w.snapshot([{"id": "a", "start": 10 * DAY, "end": 12 * DAY, "known": 0},
                       {"id": "b", "start": 20 * DAY, "known": 0}])
    ids = lambda q0, q1: [snap.id[k] for k in timeline_select.window(snap, q0, q1)]   # noqa: E731
    assert ids(12 * DAY, 15 * DAY) == ["a"]              # end == q0
    assert ids(15 * DAY, 20 * DAY) == ["b"]              # start == q1
    assert ids(12 * DAY + 1, 20 * DAY - 1) == []


def test_snapshot_arrays_are_read_only_and_hold_no_reference_to_the_writer():
    snap = w.snapshot([{"id": "a", "start": 0, "known": 0}])
    for name in ("start_ms", "end_ms", "known_ms", "kind", "coin", "superseded_ms", "short_pos", "long_pos",
                 "short_prefix_max_end", "seg_part", "live_size_pct"):
        with pytest.raises(ValueError):
            getattr(snap, name)[...] = 0
    with pytest.raises(TypeError):
        snap.id_rows["x"] = ()                                             # type: ignore[index]
    refs = gc.get_referents(snap)
    assert not any(isinstance(r, (ti.IndexManager,)) or callable(r) and not isinstance(r, type) for r in refs)


# --- T1a-14: memory on the 20,000-event fixture ----------------------------------------------------------------------

@pytest.fixture
def big(seeded, tmp_path, monkeypatch):
    facts = w.big_world(tmp_path, monkeypatch, NOW)
    return facts


def test_the_20000_event_snapshot_stays_under_64_mb_and_reads_do_not_grow_memory(big):
    from api.scripts import pair_trading_timeline_step_zero as sz
    gc.collect()
    tracemalloc.start()
    base = tracemalloc.get_traced_memory()[0]
    t = time.perf_counter()
    m = w.manager(NOW)
    build_s = time.perf_counter() - t
    snap = m.current
    gc.collect()
    held_mb = (tracemalloc.get_traced_memory()[0] - base) / 2**20
    tracemalloc.stop()
    assert snap.n >= 20_000 - 100 and held_mb < 64, (snap.n, held_mb)
    print(f"\n[T1a-14] {snap.n} rows, snapshot and partitions {held_mb:.1f} MB (tracemalloc), cold build "
          f"{build_s:.2f} s")
    q = timeline_select.TimelineQuery(lo_ms=w.ms("2025-01-01T00:00:00Z"), hi_ms=w.ms("2026-12-31T00:00:00Z"),
                                      kinds=frozenset(range(5)))
    for i in range(1000):                                                  # warm-up
        timeline_select.select(m.current, q)
    rss0 = sz.rss_mb()
    for i in range(10_000):
        if i % 1000 == 0:
            m.refresh(force=True)                                          # a swap every 1,000 reads
        timeline_select.select(m.current, q)
    gc.collect()
    rss1 = sz.rss_mb()
    if rss0 and rss1:
        assert rss1 - rss0 < 32, (rss0, rss1)


# --- T1a-22: a cold build reads each file once and calls no loader ------------------------------------------------------

def _forbid(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("the snapshot build must not call a per-coin loader, read bars or build conditions")
    for mod, name in ((supply, "unlocks"), (supply, "unlock_events"), (unlock_revisions, "history"),
                      (um, "load_supply"), (um, "load_price"), (conditions, "build_conditions"),
                      (bar_store, "_connect"), (bar_store, "read_usd_bars")):
        monkeypatch.setattr(mod, name, boom)
    import duckdb
    monkeypatch.setattr(duckdb, "connect", boom)


def _count_opens(monkeypatch, root: Path) -> Counter:
    opens: Counter = Counter()
    real = io.open

    def counting(file, *a, **k):
        try:
            p = Path(file).resolve()
            if p.is_relative_to(root):
                opens[p] += 1
        except (TypeError, ValueError, OSError):
            pass
        return real(file, *a, **k)
    monkeypatch.setattr(builtins, "open", counting)
    monkeypatch.setattr(io, "open", counting)
    return opens


def test_a_cold_build_opens_each_partition_file_once_and_calls_no_loader(big, monkeypatch):
    _forbid(monkeypatch)
    root = (cache.cache_root() / "pair_trading").resolve()
    opens = _count_opens(monkeypatch, root)
    m = ti.IndexManager(now=lambda: NOW)
    t = time.perf_counter()
    m.refresh(force=True)
    print(f"\n[T1a-22] cold build of the 20,000-event fixture: {time.perf_counter() - t:.2f} s")
    monkeypatch.undo()
    snap = m.current
    assert snap.n > 20_000 - 100 and any(snap.kind == 0)
    assert opens and max(opens.values()) == 1, opens.most_common(3)
    members = {p.resolve() for src in m.discover().values() for _, p in src.files if p.resolve().is_relative_to(root)}
    assert members <= set(opens)                                            # every partition file was read


def test_a_two_year_archive_builds_once_per_file_and_its_cold_time_is_recorded(seeded, monkeypatch):
    w.setup(monkeypatch)
    start = date(2025, 1, 1)
    for k in range(0, 730, 1):
        d = start + timedelta(days=k)
        w.curated_day(d, {"sui": [w.unlock_ev("a", "2027-01-01", tokens=str(1000 + (k // 30)), checked="2024-12-01")]},
                      approved="2024-12-01")
        w.supply_day(d, {"sui": str(10**9 + k)})
    now = datetime(2027, 1, 1, 12, tzinfo=timezone.utc)
    _forbid(monkeypatch)
    m = ti.IndexManager(now=lambda: now)
    t = time.perf_counter()
    m.refresh(force=True)
    secs = time.perf_counter() - t
    print(f"\n[T1a-22] two-year synthetic archive (730 curated + 730 supply days): cold build {secs:.2f} s")
    snap = m.current
    assert len(snap.id_rows["sui:a"]) == 25 and len(snap.supply_archive.day_iso) == 730


# --- the writer (TT-3, TT-67, T1a-2 to T1a-6, T1a-19) ------------------------------------------------------------------

import asyncio  # noqa: E402
import json as _json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import threading  # noqa: E402

from hypothesis import settings  # noqa: E402
from hypothesis.stateful import RuleBasedStateMachine, invariant, rule, run_state_machine_as_test  # noqa: E402

from api.analytics.pair_trading import timeline_wire as wire  # noqa: E402
from api.data.pair_trading import headline_store, supply_archive  # noqa: E402
from api.models.pair_trading.timeline import EVENT_KINDS  # noqa: E402

WNOW = w.utc(2026, 12, 10, 12)
PARAMS = wire.ViewParams(start="2026-09-01", end="2027-06-30", default=False, long=None, short=None, narr=(),
                         kinds=EVENT_KINDS)


class Clock:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


def _body(m: ti.IndexManager) -> bytes:
    return re.sub(rb'"snapshot_gen":\d+', b'"snapshot_gen":0', wire.timeline_payload(m.current, m.status, PARAMS,
                                                                                     WNOW))


def _fresh(clock_now=WNOW) -> ti.IndexManager:
    m = ti.IndexManager(now=lambda: clock_now)
    m.refresh(force=True)
    return m


def _month(m: str) -> Path:
    return headline_store.root() / f"items-{m}.json"


def _write_month(m: str, n: int, tag: str = "") -> None:
    items = [w.item(f"{m}-{tag}{i}", published=f"{m}-0{1 + i % 8}T10:00:00Z", first_seen=f"{m}-0{1 + i % 8}T10:05:00Z",
                    coins=(("pepe", "PEPE"),)) for i in range(n)]
    p = _month(m)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(_json.dumps({"items": items}))


@pytest.fixture
def small(seeded, tmp_path, monkeypatch):
    w.setup(monkeypatch)
    w.spaces(tmp_path, monkeypatch, {})
    _write_month("2026-10", 3)
    _write_month("2026-12", 2)
    w.curated_day(date(2026, 12, 1), {"pepe": [w.unlock_ev("a", "2026-12-20")]})
    w.supply_day(date(2026, 12, 1), {"pepe": "400000000"})
    return tmp_path


def test_cold_start_barrier_50_waiters_share_one_build(small):
    m = ti.IndexManager(now=lambda: WNOW)

    async def go():
        return await asyncio.gather(*(m.ready() for _ in range(50)))
    snaps = asyncio.run(go())
    m.close()
    assert m.builds == 1 and all(s is snaps[0] for s in snaps) and snaps[0].gen == 1


def test_concurrent_refreshes_start_one_rebuild(small, monkeypatch):
    m = _fresh()
    real = m.discover
    gate = threading.Event()

    def slow():
        gate.wait(2)
        return real()
    monkeypatch.setattr(m, "discover", slow)
    _write_month("2026-11", 1)                                              # a new partition: reload at once
    results: list[bool] = []
    threads = [threading.Thread(target=lambda: results.append(m.refresh())) for _ in range(8)]
    for t in threads:
        t.start()
    time.sleep(0.2)
    gate.set()
    for t in threads:
        t.join()
    assert results.count(True) == 1 and m.builds == 2


def test_a_write_during_a_build_is_picked_up_by_the_next_check(small, monkeypatch):
    m = _fresh()
    real = m.discover

    def write_after_listing():
        found = real()
        _write_month("2026-10", 4, tag="late")                             # lands after the fingerprints were taken
        return found
    monkeypatch.setattr(m, "discover", write_after_listing)
    _write_month("2026-11", 1)
    assert m.refresh()
    monkeypatch.setattr(m, "discover", real)
    assert m.refresh()                                                      # the changed fingerprint is seen
    assert "2026-10-late3" in m.current.id_rows


def test_a_corrupt_or_locked_file_keeps_the_last_good_partition_with_its_reason(small, monkeypatch):
    clock = Clock()
    m = ti.IndexManager(now=lambda: WNOW, monotonic=clock, sleep=lambda s: None)
    m.refresh(force=True)
    before = set(m.current.id_rows)
    _month("2026-10").write_text("{not json")
    clock.t += 1
    assert m.refresh()
    st, why = m.current.partition_state["headlines:2026-10"]
    assert st == "stale" and why.startswith("file unreadable since") and "showing the version read at" in why
    assert set(m.current.id_rows) == before                                 # last good copy kept
    body = _json.loads(wire.timeline_payload(m.current, m.status, PARAMS, WNOW))
    assert {ln["lane"]: ln["state"] for ln in body["lane_health"]}["headlines"] == "source-unavailable"
    attempts = []
    real_open = builtins.open

    def locked_open(p, *a, **k):
        if Path(p).name == "items-2026-12.json":
            raise PermissionError(13, "The process cannot access the file", str(p))
        return real_open(p, *a, **k)
    monkeypatch.setattr(ti, "open", locked_open, raising=False)
    m._sleep = attempts.append
    _write_month("2026-12", 3)
    clock.t += 20
    m.refresh()
    assert attempts == list(ti.RETRY_DELAYS_S)                             # 10, 20, 40 ms
    assert m.current.partition_state["headlines:2026-12"][0] == "stale"
    fresh = ti.IndexManager(now=lambda: WNOW, sleep=lambda s: None)                 # file still locked
    fresh.refresh(force=True)
    assert fresh.current.partition_state["headlines:2026-12"][0] == "unreadable"   # no good copy: never a 500


def test_same_size_same_mtime_replacement_is_detected_through_st_ino(small, tmp_path):
    p = tmp_path / "f.json"
    p.write_bytes(b"aaaa")
    fp1 = ti.fingerprint(p, "f.json")
    st = os.stat(p)
    tmp = tmp_path / "g.json"
    tmp.write_bytes(b"bbbb")
    os.utime(tmp, ns=(st.st_atime_ns, st.st_mtime_ns))
    os.replace(tmp, p)                                                      # same size, same mtime, new inode
    fp2 = ti.fingerprint(p, "f.json")
    assert fp1[:3] == fp2[:3]
    if st.st_ino:
        assert fp1 != fp2
    from types import SimpleNamespace
    fps = []
    for ino in (11, 12, 0):                                                 # same size and mtime, other inode
        fake = SimpleNamespace(st_size=4, st_mtime_ns=5, st_ino=ino)
        monkeypatch_stat = lambda _p, fake=fake: fake                       # noqa: E731
        real = ti.os.stat
        ti.os.stat = monkeypatch_stat
        try:
            fps.append(ti.fingerprint(p, "f.json"))
        finally:
            ti.os.stat = real
    assert fps == [("f.json", 4, 5, 11), ("f.json", 4, 5, 12), ("f.json", 4, 5)]   # st_ino 0: omitted


def test_discovery_picks_up_new_and_removed_files_and_debounces_hot_only_changes(small):
    clock = Clock()
    m = ti.IndexManager(now=lambda: WNOW, monotonic=clock)
    m.refresh(force=True)
    gen = m.current.gen
    _write_month("2026-12", 5)                                              # hot (current month) only
    clock.t += 1
    assert m.refresh()                                                      # first hot rebuild: none before
    _write_month("2026-12", 6)
    clock.t += 5
    assert not m.refresh()                                                  # within 15 s of the last hot rebuild
    clock.t += 11
    assert m.refresh() and len([i for i in m.current.id_rows if i.startswith("2026-12")]) == 6
    _write_month("2026-12", 7)
    _write_month("2026-11", 1)                                              # a new month file: at once, hot included
    clock.t += 1
    assert m.refresh() and "2026-11-0" in m.current.id_rows and "2026-12-6" in m.current.id_rows
    w.curated_day(date(2026, 12, 9), {"pepe": [w.unlock_ev("a", "2026-12-21")]})    # a new day folder
    clock.t += 1
    assert m.refresh() and len(m.current.id_rows["pepe:a"]) == 2
    _month("2026-10").unlink()                                              # a removed file
    clock.t += 1
    assert m.refresh() and not any(i.startswith("2026-10") for i in m.current.id_rows)
    assert m.current.gen > gen and "headlines:2026-10" not in m.current.fingerprints


def test_an_idle_writer_still_checks_on_its_interval_without_a_request(small, monkeypatch):
    """No request pokes the writer, yet a new partition file and a status write become visible within one interval
    plus a build: staleness is bounded by time, not by the next request."""
    monkeypatch.setattr(ti, "CHECK_EVERY_S", 0.05)
    m = ti.IndexManager(now=lambda: WNOW)
    try:
        snap = asyncio.run(m.ready())
        before = m.status
        _write_month("2026-11", 1)                                          # a new month file: rebuilt at once
        status = cache.cache_root() / "pair_trading" / "_status" / "headlines.json"
        status.parent.mkdir(parents=True, exist_ok=True)
        status.write_text(_json.dumps({"last_success_at": "2026-12-10T09:00:00Z"}))
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and (m.current.gen == snap.gen or m.status is before):
            time.sleep(0.02)
        assert m.current.gen > snap.gen and "2026-11-0" in m.current.id_rows
        assert m.status.docs["headlines"][0] == "2026-12-10T09:00:00Z"
    finally:
        m.close()


def test_the_check_lists_folders_and_never_uses_direntry_stat(small, monkeypatch):
    m = _fresh()
    m.refresh(force=True)
    calls = Counter()
    real_stat = os.stat
    monkeypatch.setattr(ti.os, "stat", lambda p, *a, **k: calls.update(["stat"]) or real_stat(p, *a, **k))
    real_scandir = os.scandir

    class Guard:
        def __init__(self, it):
            self.it = it

        def __enter__(self):
            return (_NoStat(e) for e in self.it.__enter__())

        def __exit__(self, *exc):
            return self.it.__exit__(*exc)

    class _NoStat:
        def __init__(self, e):
            self._e = e
            self.name, self.path = e.name, e.path

        def is_dir(self):
            return self._e.is_dir()

        def is_file(self):
            return self._e.is_file()

        def stat(self, *a, **k):
            raise AssertionError("DirEntry.stat reports st_ino 0 on Windows")
    monkeypatch.setattr(ti.os, "scandir", lambda p: Guard(real_scandir(p)))
    m.discover()
    assert calls["stat"] > 0


# --- TT-67: lock-free readers ---------------------------------------------------------------------------------------

def test_50_concurrent_readers_each_see_one_snapshot_and_never_wait(seeded):
    snaps = [w.snapshot([{"id": f"r{i}", "start": g, "end": g, "known": g} for i in range(200)], gen=g)
             for g in range(1, 21)]
    m = ti.IndexManager(now=lambda: WNOW)
    m.current = snaps[0]
    stop = threading.Event()
    torn, waits, reads = [], [], Counter()
    barrier = threading.Barrier(51)

    def writer():
        barrier.wait()
        i = 0
        with m._lock:                                                       # a rebuild holds the writer lock
            while not stop.is_set():
                m.current = snaps[i % len(snaps)]
                i += 1

    def reader(k):
        barrier.wait()
        for _ in range(400):
            t = time.perf_counter()
            snap = m.current
            g = snap.gen
            ok = (snap.start_ms == g).all() and (snap.known_ms == g).all() and (snap.end_ms == g).all()
            waits.append(time.perf_counter() - t)
            if not ok:
                torn.append(g)
            reads[k] += 1
    threads = [threading.Thread(target=writer)] + [threading.Thread(target=reader, args=(k,)) for k in range(50)]
    for t in threads:
        t.start()
    for t in threads[1:]:
        t.join()
    stop.set()
    threads[0].join()
    assert torn == [] and sum(reads.values()) == 50 * 400
    assert sorted(waits)[int(len(waits) * 0.99)] < 0.05                     # a read never waits on the writer
    with pytest.raises(ValueError):
        snaps[0].start_ms[0] = 99


def test_50_concurrent_asgi_requests_during_rebuilds_all_succeed(small):
    import httpx

    from api.main import app
    m = ti.IndexManager(now=lambda: WNOW)
    ti.reset_manager(m)
    m.refresh(force=True)
    stop = threading.Event()

    def rebuild():
        while not stop.is_set():
            m.refresh(force=True)
    t = threading.Thread(target=rebuild)
    t.start()

    async def go():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
            return await asyncio.gather(*(c.get("/api/pair-trading/timeline", params={"v": 2}) for _ in range(50)))
    try:
        res = asyncio.run(go())
    finally:
        stop.set()
        t.join()
    assert [r.status_code for r in res] == [200] * 50
    gens = {r.json()["snapshot_gen"] for r in res}
    assert gens and all(g >= 1 for g in gens)


# --- TT-3: one changed file reloads only its partition; equal to a fresh build ------------------------------------------

def test_partition_reload_state_machine(small, monkeypatch):
    clock = Clock()
    base_files = {p: p.read_bytes() for p in headline_store.root().glob("items-*.json")}
    arch = supply_archive.archive_root()
    arch_copy = small / "_arch0"
    if arch_copy.exists():
        shutil.rmtree(arch_copy)
    shutil.copytree(arch, arch_copy)

    class Machine(RuleBasedStateMachine):
        def __init__(self):
            super().__init__()
            for p in headline_store.root().glob("items-*.json"):
                p.unlink()
            for p, raw in base_files.items():
                p.write_bytes(raw)
            for name in os.listdir(arch):
                shutil.rmtree(arch / name, onerror=_force)
            for name in os.listdir(arch_copy):
                shutil.copytree(arch_copy / name, arch / name)
            supply_archive.clear_cache()
            self.m = ti.IndexManager(now=lambda: WNOW, monotonic=clock, sleep=lambda s: None)
            self.m.refresh(force=True)
            self.corrupt: str | None = None
            self.good_bytes = b""
            self.day = date(2026, 12, 2)

        def _step(self) -> dict:
            before = {k: id(p) for k, p in self.m._good.items()}
            fps = dict(self.m.current.fingerprints)
            clock.t += 20
            self.m.refresh()
            after = self.m._good
            return {"before": before, "fps": fps, "after": after}

        def _check_ids(self, r: dict, touched: set[str]) -> None:
            for k, pid in r["before"].items():
                if k in touched or k not in r["after"] or r["fps"].get(k) != self.m.current.fingerprints.get(k):
                    continue
                if k.startswith(("unlocks:", "headlines:")) and "gov-spaces" in touched:
                    continue
                assert id(r["after"][k]) == pid, k                             # unchanged partitions are reused

        @rule(n=st.integers(1, 4))
        def add_items(self, n):
            _write_month("2026-12", 2 + n, tag="a")
            self._check_ids(self._step(), {"headlines:2026-12"})

        @rule()
        def change_cold_month(self):
            _write_month("2026-10", 5, tag="c")
            self.corrupt = None
            self._check_ids(self._step(), {"headlines:2026-10"})

        @rule()
        def same_size_replace(self):
            p = _month("2026-10")
            if not p.exists():
                return
            raw = p.read_bytes()
            st_ = os.stat(p)
            new = raw.replace(b'"Notice ', b'"Notize ', 1)
            tmp = p.with_suffix(".tmp")
            tmp.write_bytes(new)
            os.utime(tmp, ns=(st_.st_atime_ns, st_.st_mtime_ns))
            os.replace(tmp, p)
            self._check_ids(self._step(), {"headlines:2026-10"})

        @rule()
        def delete_month(self):
            if _month("2026-10").exists():
                _month("2026-10").unlink()
                if self.corrupt == "2026-10":
                    self.corrupt = None
                self._check_ids(self._step(), {"headlines:2026-10"})

        @rule()
        def corrupt_month(self):
            if _month("2026-10").exists() and self.corrupt is None:
                self.good_bytes = _month("2026-10").read_bytes()
                _month("2026-10").write_text("{broken")
                self.corrupt = "2026-10"
                self._step()

        @rule()
        def repair_month(self):
            if self.corrupt is not None:
                _write_month("2026-10", 3, tag="r")
                self.corrupt = None
                self._check_ids(self._step(), {"headlines:2026-10"})

        @rule()
        def new_month_file(self):
            _write_month("2026-11", 2, tag="n")
            self._check_ids(self._step(), {"headlines:2026-11"})

        @rule()
        def new_day_folder(self):
            self.day += timedelta(days=1)
            w.curated_day(self.day, {"pepe": [w.unlock_ev("a", f"2026-12-{10 + self.day.day:02d}")]})
            w.supply_day(self.day, {"pepe": str(4 * 10**8 + self.day.day)})
            self._check_ids(self._step(), {f"unlocks:{self.day.isoformat()}"})

        @invariant()
        def equals_a_fresh_build(self):
            assert self.m.current.index_as_of
            if self.corrupt is not None:
                assert self.m.current.partition_state[f"headlines:{self.corrupt}"][0] == "stale"
                served = _json.loads(_body(self.m))
                assert {ln["lane"]: ln["state"] for ln in served["lane_health"]}["headlines"] == "source-unavailable"
                bad, good = _month(self.corrupt), self.good_bytes
                real = ti.read_bytes
                ti.read_bytes = lambda p, sleep=time.sleep: good if Path(p) == bad else real(p, sleep)
                try:
                    supply_archive.clear_cache()
                    fresh = _json.loads(_body(_fresh()))
                finally:
                    ti.read_bytes = real
                assert served["stubs"] == fresh["stubs"]                       # the last good copy is served
                return
            supply_archive.clear_cache()
            assert _body(self.m) == _body(_fresh())

    run_state_machine_as_test(Machine, settings=settings(stateful_step_count=8))


def _force(func, path, _exc):
    os.chmod(path, 0o666)
    func(path)
