"""Venue budget ledger (Phase 02 Step A; contracts REF 9, 16.2) on a fake clock. No network."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from api.data.pair_trading import budget

T0 = datetime(2026, 11, 19, 12, 0, 0, tzinfo=timezone.utc).timestamp()


class Clock:
    def __init__(self, t: float = T0):
        self.t = t
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        self.slept.append(s)
        self.t += s


def _row(limit, share, window, unit="requests", **extra):
    return {"documented_limit": limit, "unit": unit, "window_seconds": window, "share": share,
            "limit_ref": "https://docs.example/limits", "added_by": "02",
            "approval_ref": "phase-02-collection_REPORT_16-11-26.md", "approved_on": "2026-11-17", **extra}


HOSTS = {
    "fast.example": _row(600, 10, 5),
    "slow.example": _row(10000, 20, 600),
    "api.binance.com": _row(6000, 1200, 60, unit="weight"),
    "api.coingecko.com": _row(100, 50, 60, windows=[
        {"documented_limit": 10000, "share": 9500, "window": "utc-month"}]),
    "monthly.example": _row(100, 3, 60, windows=[{"documented_limit": 10, "share": 5, "window": "utc-month"}]),
}


@pytest.fixture
def shares(tmp_path, monkeypatch):
    p = tmp_path / "budget_shares.json"
    p.write_text(json.dumps({"as_of": "2026-11-19", "hosts": HOSTS}))
    monkeypatch.setattr(budget, "SHARES_PATH", p)
    return p


@pytest.fixture
def clock():
    return Clock()


def _acq(clock, host, weight=1, timeout_s=0.0):
    return budget.acquire(host, weight, caller="test", timeout_s=timeout_s, clock=clock, sleep=clock.sleep)


def _rep(clock, host, status, header=None):
    budget.report(host, used_weight_header=header, status=status, clock=clock)


def test_grants_never_exceed_share_in_host_window(shares, clock):
    for host, window, share, step, steps in (("fast.example", 5, 10, 0.25, 160), ("slow.example", 600, 20, 10.0, 150)):
        start, ts = clock.t, []
        for _ in range(steps):                                 # 40 s and 25 min of steady requests
            if isinstance(_acq(clock, host), budget.Grant):
                ts.append(clock.t)
            clock.t += step
        assert len(ts) > share                                 # the window rolls at its own length
        assert max(sum(1 for u in ts if t - window < u <= t) for t in ts) == share


def test_request_above_remaining_share_waits_for_the_window(shares, clock):
    for _ in range(10):
        assert isinstance(_acq(clock, "fast.example"), budget.Grant)
    g = _acq(clock, "fast.example", timeout_s=10.0)            # waits for the window to roll
    assert isinstance(g, budget.Grant) and clock.t - T0 >= 5.0


def test_weight_above_the_share_is_refused_at_once(shares, clock):
    r = _acq(clock, "fast.example", weight=11, timeout_s=100.0)
    assert isinstance(r, budget.Refused) and not clock.slept


def test_used_weight_header_above_the_local_count_slows_grants(shares, clock):
    assert isinstance(_acq(clock, "api.binance.com", weight=2), budget.Grant)
    _rep(clock, "api.binance.com", 200, header=1150)
    assert isinstance(_acq(clock, "api.binance.com", weight=100), budget.Refused)
    assert isinstance(_acq(clock, "api.binance.com", weight=40), budget.Grant)
    clock.t += 61                                              # the header's minute has passed
    assert isinstance(_acq(clock, "api.binance.com", weight=100), budget.Grant)


@pytest.mark.parametrize("status,seconds", [(429, 60), (403, 600), (418, 3600)])
def test_error_status_halts_the_host_for_its_back_off(shares, clock, status, seconds):
    _rep(clock, "fast.example", status)
    r = _acq(clock, "fast.example", timeout_s=0)
    assert isinstance(r, budget.Refused) and r.reason == "halted" and r.retry_at == pytest.approx(T0 + seconds)
    assert isinstance(_acq(clock, "slow.example"), budget.Grant)   # other hosts continue
    clock.t = T0 + seconds - 1
    assert isinstance(_acq(clock, "fast.example"), budget.Refused)
    clock.t = T0 + seconds
    assert isinstance(_acq(clock, "fast.example"), budget.Grant)


def test_repeated_418_doubles_up_to_three_days(shares, clock):
    lengths = []
    for _ in range(9):
        _rep(clock, "fast.example", 418)
        until = budget.snapshot(clock=clock)["fast.example"].halted_until
        lengths.append(until - clock.t)
        clock.t = until
    assert lengths[:4] == [3600, 7200, 14400, 28800]
    assert max(lengths) == 3 * 86400


def test_a_429_after_a_418_does_not_double(shares, clock):
    _rep(clock, "fast.example", 418)
    _rep(clock, "fast.example", 429)
    assert budget.snapshot(clock=clock)["fast.example"].halted_until == pytest.approx(T0 + 3600)


def test_unknown_host_is_refused(shares, clock):
    r = _acq(clock, "nowhere.example", timeout_s=10)
    assert isinstance(r, budget.Refused) and r.reason == "no-share" and not clock.slept


def test_malformed_share_row_fails_loudly(tmp_path, monkeypatch, clock):
    p = tmp_path / "bad.json"
    p.write_text(json.dumps({"as_of": "2026-11-19", "hosts": {"x.example": {"share": "lots"}}}))
    monkeypatch.setattr(budget, "SHARES_PATH", p)
    with pytest.raises(budget.BudgetConfigError, match="x.example"):
        _acq(clock, "x.example")
    p.write_text(json.dumps({"as_of": "2026-11-19", "hosts": {"x.example": _row(10, 20, 5)}}))
    with pytest.raises(budget.BudgetConfigError, match="share above"):
        budget.load_shares()


def test_snapshot_reports_share_used_halt_and_header(shares, clock):
    _acq(clock, "api.binance.com", weight=6)
    _rep(clock, "api.binance.com", 200, header=40)
    _rep(clock, "fast.example", 429)
    snap = budget.snapshot(clock=clock)
    b = snap["api.binance.com"]
    assert (b.share, b.used, b.window_seconds, b.halted_until, b.last_header) == (1200, 40, 60, None, 40)
    assert snap["fast.example"].halted_until == pytest.approx(T0 + 60)
    assert set(snap) == set(HOSTS)


def test_monthly_window_refuses_with_its_state_until_the_first(shares, clock):
    clock.t = datetime(2026, 11, 30, 23, 0, tzinfo=timezone.utc).timestamp()
    got = []
    for _ in range(8):
        got.append(_acq(clock, "monthly.example", timeout_s=120))   # the 60 s window waits, the month does not
    assert sum(isinstance(g, budget.Grant) for g in got) == 5
    r = got[-1]
    first = datetime(2026, 12, 1, tzinfo=timezone.utc).timestamp()
    assert isinstance(r, budget.Refused) and r.reason == "monthly-budget-reached" and r.retry_at == first
    before = clock.t
    r2 = _acq(clock, "monthly.example", timeout_s=7200)       # refused at once, never waits for the month
    assert isinstance(r2, budget.Refused) and r2.reason == "monthly-budget-reached" and clock.t == before
    snap = budget.snapshot(clock=clock)["monthly.example"]
    assert (snap.month_used, snap.month_share) == (5, 5)
    clock.t = first                                            # rollover on the 1st, 00:00 UTC
    assert isinstance(_acq(clock, "monthly.example"), budget.Grant)
    assert budget.snapshot(clock=clock)["monthly.example"].month_used == 1


def test_both_coingecko_windows_are_enforced(shares, clock):
    got = [_acq(clock, "api.coingecko.com") for _ in range(51)]
    assert sum(isinstance(g, budget.Grant) for g in got) == 50
    assert got[-1].reason == "share-exhausted"


def test_ledger_lives_under_the_cache_root_at_call_time(shares, clock, isolated_cache):
    _acq(clock, "fast.example")
    assert (isolated_cache / "pair_trading" / "_budget" / "fast.example.json").exists()


PHASE05A_STATUS_HOSTS = ("status.kraken.com", "status.coinbase.com", "status.solana.com", "status.base.org",  # 05a
                         "status.arbitrum.io", "status.optimism.io")                                         # 05a
PHASE05B_SHARES = {"www.sec.gov": (40, 60, 600), "data.sec.gov": (20, 60, 600),                          # Phase 05b
                   "www.federalreserve.gov": (6, 60, 60), "www.cftc.gov": (6, 60, 60),                   # CR-P05-12
                   "www.bls.gov": (6, 60, 60), "www.ecb.europa.eu": (6, 60, 60),                         # Phase 05b
                   "api.gdeltproject.org": (1, 60, 12), "rekt.news": (3, 60, 30),                        # Phase 05b
                   "github.com": (6, 60, 60), "api.github.com": (6, 3600, 60),                           # Phase 05b
                   "hub.snapshot.org": (10, 60, 100)}                                                    # Phase 05b


P1A_SHARES = {
    "binance_futures_data": (900, 300, 1000),
    "dexscreener": (240, 60, 300),
}
P1B_SHARES = {
    "telegram_preview": (1, 2, 1),
    "news_feeds": (1, 2, 1),
    "discourse": (30, 10, 50),
    "hn_algolia": (100, 3600, 10000),
}
P1C_SHARES = {
    "data.binance.vision": (30, 60, 60),
    "api.llama.fi": (30, 60, 60),
}
P2_SHARES = {
    "github_graphql": (4000, 3600, 5000, "weight"),
    "youtube": (1000, 60, 10000, "weight"),
    "neynar": (30, 60, 60, "requests"),
    "monid": (40, 3600, 45, "requests"),   # 24-12-26: share 40, 5 under the documented 45
}
OI_CEX_SHARES = {"www.okx.com": (3, 2, 5)}   # narrative perp OI (Bybit/OKX), owner card 2026-12-21


def test_committed_share_file_holds_the_owner_approved_rows():
    rows = budget.load_shares(budget.DEFAULT_SHARES_PATH)
    assert {h: (r.windows[0].share, r.windows[0].window_seconds) for h, r in rows.items()} == {
        "api.binance.com": (1200, 60), "api.bybit.com": (50, 5), "www.bitstamp.net": (600, 600),
        "api.coingecko.com": (50, 60), "api.kraken.com": (10, 60),           # Kraken: owner O-12, 2026-11-20
        "fapi.binance.com": (240, 60), "api.hyperliquid.xyz": (120, 60),     # probe verification: O-19, 2026-11-21
        **{h: (6, 60) for h in PHASE05A_STATUS_HOSTS},                       # Phase 05a CR-P05-2, owner 2026-12-09
        **{h: v[:2] for h, v in PHASE05B_SHARES.items()},                    # Phase 05b CR-P05-12, owner 2026-12-09
        **{h: v[:2] for h, v in P1A_SHARES.items()},                         # P1a rows are owner-approved additions
        **{h: v[:2] for h, v in P1B_SHARES.items()},                         # P1b rows are owner-approved additions
        **{h: v[:2] for h, v in P1C_SHARES.items()},                         # P1c rows are owner-approved additions
        **{h: v[:2] for h, v in P2_SHARES.items()},                          # P2 rows are owner-approved additions
        **{h: v[:2] for h, v in OI_CEX_SHARES.items()}}                      # narrative perp OI, owner card 2026-12-21
    cg = rows["api.coingecko.com"].windows
    assert (cg[1].share, cg[1].calendar) == (9500, "utc-month")
    assert all(r.added_by == "02" for h, r in rows.items()
               if h not in PHASE05A_STATUS_HOSTS and h not in PHASE05B_SHARES and h not in P1A_SHARES
               and h not in P1B_SHARES and h not in P1C_SHARES and h not in P2_SHARES and h not in OI_CEX_SHARES)
    assert all((rows[h].added_by, rows[h].unit, rows[h].windows[0].documented_limit, rows[h].approved_on)
               == ("narrative-oi-cex", "requests", v[2], "2026-12-21") for h, v in OI_CEX_SHARES.items())
    assert all((rows[h].added_by, rows[h].unit, rows[h].windows[0].documented_limit, rows[h].approved_on)  # Phase 05b
               == ("05", "requests", v[2], "2026-12-09") for h, v in PHASE05B_SHARES.items())          # Phase 05b
    assert all((rows[h].added_by, rows[h].unit, rows[h].windows[0].documented_limit, rows[h].approved_on)
               == ("narrative-p1a", "requests", v[2], "2026-12-14") for h, v in P1A_SHARES.items())
    assert all((rows[h].added_by, rows[h].unit, rows[h].windows[0].documented_limit, rows[h].approved_on)
               == ("narrative-p1b", "requests", v[2], "2026-12-14") for h, v in P1B_SHARES.items())
    assert all((rows[h].added_by, rows[h].unit, rows[h].windows[0].documented_limit, rows[h].approved_on)
               == ("narrative-p1c", "requests", v[2], "2026-12-16") for h, v in P1C_SHARES.items())
    assert all((rows[h].added_by, rows[h].unit, rows[h].windows[0].documented_limit, rows[h].approved_on)
               == ("narrative-p2", v[3], v[2], "2026-12-16") for h, v in P2_SHARES.items())
    assert rows["www.sec.gov"].windows[0].share + rows["data.sec.gov"].windows[0].share <= 60            # Phase 05b
    assert all((rows[h].added_by, rows[h].unit, rows[h].windows[0].documented_limit, rows[h].approved_on)  # Phase 05a
               == ("05", "requests", 60, "2026-12-09") for h in PHASE05A_STATUS_HOSTS)                 # Phase 05a


def test_a_ledger_write_retries_while_a_reader_holds_the_file(shares, clock, monkeypatch):
    """Windows: `os.replace` raises PermissionError while another process reads the target (found in H3)."""
    import os
    real, fails = os.replace, {"n": 2}

    def flaky(src, dst):
        if fails["n"]:
            fails["n"] -= 1
            raise PermissionError(5, "Access is denied")
        return real(src, dst)

    monkeypatch.setattr(os, "replace", flaky)
    assert isinstance(_acq(clock, "fast.example"), budget.Grant) and fails["n"] == 0
    assert budget.snapshot(clock=clock)["fast.example"].used == 1


WINDOWS_ONLY = pytest.mark.skipif(__import__("os").name != "nt", reason="Windows share-mode semantics")


@WINDOWS_ONLY
def test_a_ledger_write_waits_out_a_reader_that_holds_the_file_for_seconds(tmp_path):
    """Live 2026-12-08: a handle opened without FILE_SHARE_DELETE (any Python `open()`, a scanner) makes `os.replace`
    fail with WinError 5; one held past the old 2 s window errored the bars job. A holder that lets go within the
    window must not fail the write, and the write stays atomic."""
    import os
    import threading
    target = tmp_path / "api.bybit.com.json"
    target.write_text('{"old":1}', encoding="utf-8")
    fh = open(target, "rb")                                   # Python open(): share read|write, no share-delete
    probe = tmp_path / ".probe.tmp"
    probe.write_text("{}")
    with pytest.raises(PermissionError):
        os.replace(probe, target)
    threading.Timer(2.5, fh.close).start()
    budget.write_json_retrying({"new": 2}, target)
    assert fh.closed
    assert json.loads(target.read_text(encoding="utf-8")) == {"new": 2}
    assert not list(tmp_path.glob(".api.bybit.com.json.*.tmp"))                # no temp file left behind


@WINDOWS_ONLY
def test_a_ledger_write_held_off_past_the_window_grants_nothing_and_counts_stay_exact(shares, clock, monkeypatch):
    """CoinGecko 9,500/month: a grant is only returned once its count is on disk, so a failed write cannot under-count."""
    for _ in range(2):
        assert isinstance(_acq(clock, "monthly.example"), budget.Grant)
    monkeypatch.setattr(budget, "REPLACE_RETRY_S", 0.05)
    with open(budget._dir() / "monthly.example.json", "rb"):
        with pytest.raises(PermissionError):
            _acq(clock, "monthly.example")
    assert budget.snapshot(clock=clock)["monthly.example"].month_used == 2
    assert isinstance(_acq(clock, "monthly.example"), budget.Grant)
    assert budget.snapshot(clock=clock)["monthly.example"].month_used == 3


def test_a_wait_past_the_deadline_is_refused_at_once(shares, clock):
    """L3: no sleeping out the whole timeout when the wait cannot end before the deadline."""
    for _ in range(10):
        _acq(clock, "fast.example")
    r = _acq(clock, "fast.example", timeout_s=2.0)
    assert isinstance(r, budget.Refused) and r.reason == "share-exhausted" and clock.slept == []
    assert r.retry_at == pytest.approx(T0 + 5, abs=0.01)


def test_a_later_success_resets_the_418_doubling(shares, clock):
    """L2."""
    _rep(clock, "fast.example", 418)
    clock.t += 3600
    _rep(clock, "fast.example", 200)
    _rep(clock, "fast.example", 418)
    assert budget.snapshot(clock=clock)["fast.example"].halted_until == pytest.approx(clock.t + 3600)


def test_probe_verification_hosts_have_owner_approved_rows():
    """L4 / O-19 (2026-11-21) + OD-B6/OD-B14: identity-probe verification calls and daily venue-list reads."""
    rows = budget.load_shares(budget.DEFAULT_SHARES_PATH)
    assert (rows["fapi.binance.com"].windows[0].share, rows["fapi.binance.com"].windows[0].window_seconds) == (240, 60)
    assert (rows["api.hyperliquid.xyz"].windows[0].share, rows["api.hyperliquid.xyz"].unit) == (120, "weight")


def _queue_ahead(clock, host, pid, weight=1, until_s=60.0):
    budget._dir().mkdir(parents=True, exist_ok=True)
    events = [[clock.t - 1.0, 1]] * 9                              # fast.example: 9 of 10 used, one slot free
    (budget._dir() / f"{host}.json").write_text(json.dumps({"events": events, "queue": [
        {"id": "other-waiter", "pid": pid, "weight": weight, "until": clock.t + until_s}]}))


def test_a_free_slot_goes_to_the_waiter_queued_first_not_a_newcomer(shares, clock):
    import os
    _queue_ahead(clock, "fast.example", os.getpid())
    r = _acq(clock, "fast.example", timeout_s=0.0)                 # a newcomer cannot jump the queue
    assert isinstance(r, budget.Refused)
    assert budget._read("fast.example")["queue"][0]["id"] == "other-waiter"


def test_a_queued_waiter_whose_process_died_or_expired_does_not_block(shares, clock):
    import subprocess
    import sys
    dead = subprocess.Popen([sys.executable, "-c", "pass"])
    dead.wait()
    _queue_ahead(clock, "fast.example", dead.pid)
    assert isinstance(_acq(clock, "fast.example"), budget.Grant)
    _queue_ahead(clock, "fast.example", __import__("os").getpid(), until_s=-1.0)
    assert isinstance(_acq(clock, "fast.example"), budget.Grant)
    assert budget._read("fast.example")["queue"] == []


def test_waiters_take_freed_slots_in_arrival_order(shares, clock):
    for _ in range(10):
        assert isinstance(_acq(clock, "fast.example"), budget.Grant)
    order = []
    real_sleep = clock.sleep

    def sleep(s):                                                  # while the first waiter sleeps, a second queues
        if not order:
            order.append("second")
            assert isinstance(budget.acquire("fast.example", 1, caller="b", timeout_s=0.0, clock=clock,
                                             sleep=real_sleep), budget.Refused)
        real_sleep(s)
    g = budget.acquire("fast.example", 1, caller="a", timeout_s=10.0, clock=clock, sleep=sleep)
    assert isinstance(g, budget.Grant) and budget._read("fast.example")["queue"] == []


def test_a_waiter_that_wakes_just_past_its_deadline_keeps_its_reserved_slot(shares, clock):
    """A waiter whose sleep ends a moment after its deadline (scheduler overshoot) must not lose the slot it queued
    for to a process that re-acquires in a tight loop (Linux CI: one child got no grant in 5 s)."""
    for i in range(10):                                            # one slot frees at T0 + 5, nine at T0 + 6
        clock.t = T0 + (0 if i == 0 else 1)
        assert isinstance(_acq(clock, "fast.example"), budget.Grant)
    clock.t = T0 + 4.9
    seen = []

    def overshoot(s):
        clock.t += s + 0.002                                       # woke 2 ms late, past its own deadline
        seen.append(budget.acquire("fast.example", 1, caller="b", timeout_s=0.0, clock=clock, sleep=clock.sleep))
    g = budget.acquire("fast.example", 1, caller="a", timeout_s=0.1 + 1e-3, clock=clock, sleep=overshoot)
    assert isinstance(seen[0], budget.Refused)                     # the newcomer did not jump the waiter
    assert isinstance(g, budget.Grant)
    assert budget._read("fast.example")["queue"] == []


def test_a_waiter_that_raises_after_queueing_removes_its_entry(shares, clock):
    for i in range(10):                                            # one slot frees at T0 + 5, nine at T0 + 6
        clock.t = T0 + (0 if i == 0 else 1)
        assert isinstance(_acq(clock, "fast.example"), budget.Grant)
    clock.t = T0 + 4.9

    def boom(s):
        raise RuntimeError("interrupted while waiting")
    with pytest.raises(RuntimeError, match="interrupted"):
        budget.acquire("fast.example", 1, caller="a", timeout_s=1.0, clock=clock, sleep=boom)
    assert budget._read("fast.example")["queue"] == []
    clock.t = T0 + 5.01
    assert isinstance(_acq(clock, "fast.example"), budget.Grant)  # a second caller is not held up


def test_a_lock_timeout_after_queueing_raises_without_a_second_lock_wait(shares, clock, monkeypatch):
    for _ in range(10):
        assert isinstance(_acq(clock, "fast.example"), budget.Grant)
    clock.t = T0 + 4.9
    locked = []

    def lock_times_out(self):
        locked.append(self.path)
        raise TimeoutError("budget: lock held")

    def sleep(s):                                                  # queued; the next lock attempt times out
        monkeypatch.setattr(budget._Lock, "__enter__", lock_times_out)
    with pytest.raises(TimeoutError):
        budget.acquire("fast.example", 1, caller="a", timeout_s=1.0, clock=clock, sleep=sleep)
    assert len(locked) == 1                                        # no cleanup lock wait delays the error
