"""Step 12A archive gate PF-G1 plus guards 1-4 (spec section (k)). A fake venue behind httpx.MockTransport; no
live call, no socket (deny_network). Addresses are synthetic."""
from __future__ import annotations

import json
import logging
import sqlite3
from pathlib import Path

import httpx
import pytest

from api.data.portfolio import hl_account, store
from api.tests.network_guard import deny_network

ADDR = "0x" + "1a" * 20
OTHER = "0x" + "2b" * 20
T0 = 1_766_000_000_000  # ms, an arbitrary December 2025 moment
API_DIR = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


class Clock:
    def __init__(self, t: float) -> None:
        self.t = t
        self.slept = 0.0

    def now(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        self.slept += s
        self.t += s


def _fill(i: int, t: int, coin: str = "BTC") -> dict:
    return {"coin": coin, "px": "100000.5", "sz": "0.001", "side": "B", "time": t, "startPosition": "0.0",
            "dir": "Open Long", "closedPnl": "0.0", "hash": "0x" + f"{i:064x}", "oid": 10_000 + i,
            "crossed": True, "fee": "0.0435", "tid": i, "feeToken": "USDC"}


class Venue:
    """Serves a fake account. Only the newest `horizon` fills are served (the venue's 10,000 cap)."""

    def __init__(self) -> None:
        self.fills: list[dict] = []
        self.funding: list[dict] = []
        self.ledger: list[dict] = []
        self.role = "user"
        self.horizon = 10_000
        self.calls: list[dict] = []
        self.rate_limit = False
        self.positions: list[dict] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/info" and request.method == "POST"
        body = json.loads(request.content)
        self.calls.append(body)
        if self.rate_limit:
            return httpx.Response(429, json={})
        t = body["type"]
        if t == "userRole":
            return httpx.Response(200, json={"role": self.role})
        if t == "perpDexs":
            return httpx.Response(200, json=[None, {"name": "xyz"}])
        if t == "userFillsByTime":
            served = sorted(self.fills, key=lambda f: f["time"])[-self.horizon:]
            sel = [f for f in served if body["startTime"] <= f["time"] <= body["endTime"]][:2000]
            return httpx.Response(200, json=sel)
        if t in ("userFunding", "userNonFundingLedgerUpdates"):
            rows = self.funding if t == "userFunding" else self.ledger
            sel = [r for r in sorted(rows, key=lambda r: r["time"])
                   if body["startTime"] <= r["time"] <= body["endTime"]][:500]
            return httpx.Response(200, json=sel)
        if t == "clearinghouseState":
            return httpx.Response(200, json={"assetPositions": self.positions if "dex" not in body else [],
                                             "marginSummary": {"accountValue": "1000.0"}, "time": T0})
        if t == "spotClearinghouseState":
            return httpx.Response(200, json={"balances": [{"coin": "USDC", "total": "5.0", "hold": "0.0"}]})
        if t == "portfolio":
            return httpx.Response(200, json=[["day", {"accountValueHistory": []}]])
        if t == "candleSnapshot":
            req = body["req"]
            step = hl_account.INTERVAL_MS[req["interval"]]
            first = (req["startTime"] // step) * step
            out = []
            for k in range(min(5000, (req["endTime"] - first) // step + 1)):
                o = first + k * step
                out.append({"t": o, "T": o + step - 1, "s": req["coin"], "i": req["interval"], "o": "1.0",
                            "c": "1.1", "h": "1.2", "l": "0.9", "v": "10.5", "n": 3})
            return httpx.Response(200, json=out)
        raise AssertionError(f"unexpected type {t}")


@pytest.fixture
def env(isolated_cache, tmp_path):
    venue = Venue()
    accounts = tmp_path / "accounts.json"
    accounts.write_text(json.dumps([{"label": "main", "venue": "hyperliquid", "network": "mainnet",
                                     "address": ADDR, "include_dexes": "auto",
                                     "active_from_utc": "2025-01-01T00:00:00Z"}]), encoding="utf-8")
    conn = store.connect()
    clock = Clock(T0 / 1000 + 86400)

    def run(deadline_s: float = 10_000.0):
        return hl_account.collect(client_factory=lambda: httpx.Client(transport=httpx.MockTransport(venue.handler)),
                                  now_fn=clock.now, sleep_fn=clock.sleep, deadline_s=deadline_s,
                                  accounts_file=accounts, conn=conn)

    yield venue, conn, clock, run, accounts
    conn.close()


def _fill_calls(venue):
    return [c for c in venue.calls if c["type"] == "userFillsByTime"]


# --- PF-G1 ------------------------------------------------------------------------------------------------------

def test_first_run_pages_10000_fills_in_5_calls_and_repeat_adds_nothing(env):
    venue, conn, clock, run, _ = env
    venue.fills = [_fill(i, T0 - 20_000_000 + i * 1000) for i in range(10_000)]
    res = run()
    assert res.status == "current", res
    calls = _fill_calls(venue)
    assert len(calls) == 6                    # 5 full pages, then 1 call that confirms nothing newer is served
    assert all(c["aggregateByTime"] is False for c in calls)
    assert store.count(conn, "fills", ADDR.lower()) == 10_000
    venue.calls.clear()
    clock.t += 300
    assert run().status == "current"
    assert store.count(conn, "fills", ADDR.lower()) == 10_000
    assert len(_fill_calls(venue)) == 1
    row = conn.execute("SELECT closed_pnl_micro, fee_micro, px_dec, backfilled FROM fills LIMIT 1").fetchone()
    assert row == (0, 43500, "100000.5", 1)


def test_one_millisecond_page_records_overflow_and_ends(env):
    venue, conn, _, run, _ = env
    venue.fills = [_fill(i, T0) for i in range(2000)] + [_fill(5000, T0 + 5)]
    run()
    kinds = [e["kind"] for e in store.events(conn)]
    assert kinds == ["page-ms-overflow"]
    assert store.count(conn, "fills") == 2001
    assert len(_fill_calls(venue)) == 2


def test_moved_horizon_writes_one_fill_gap(env):
    venue, conn, clock, run, _ = env
    venue.fills = [_fill(i, T0 + i * 1000) for i in range(10)]
    assert run().status == "current"
    # collector off; 30 new fills arrive and the venue serves only the newest 20
    venue.fills += [_fill(100 + i, T0 + 3_600_000 + i * 1000) for i in range(30)]
    venue.horizon = 20
    clock.t += 7200
    res = run()
    assert res.status == "warning" and res.reason == "fill_gap"
    gaps = [e for e in store.events(conn) if e["kind"] == "fill-gap"]
    assert len(gaps) == 1 and gaps[0]["time_ms"] == T0 + 9000
    clock.t += 300
    run()
    assert len([e for e in store.events(conn) if e["kind"] == "fill-gap"]) == 1


def test_agent_address_is_refused_with_action(env):
    venue, conn, _, run, _ = env
    venue.role = "agent"
    res = run()
    assert res.status == "unavailable" and res.reason == "account_role_refused"
    assert "agent" in res.action_required and ADDR not in res.action_required
    assert not _fill_calls(venue)


def test_429_backs_off_and_never_loops(env):
    venue, conn, clock, run, _ = env
    venue.rate_limit = True
    res = run()
    assert res.status == "warning" and res.reason == "rate_limited"
    assert len(venue.calls) == 1
    res2 = run()                                   # inside the 30 s back-off: no call at all
    assert res2.reason == "rate_limited" and len(venue.calls) == 1
    clock.t += 31
    run()
    assert len(venue.calls) == 2
    assert store.get_state(conn, "backoff")["n"] == 2   # 60 s next


def test_bucket_capacity_refill_and_post_debit(env):
    venue, conn, clock, run, _ = env
    venue.fills = [_fill(i, T0 - 20_000_000 + i * 1000) for i in range(10_000)]
    levels: list[float] = []
    orig = hl_account.Bucket._save

    def spy(self):
        levels.append(self.level)
        orig(self)

    hl_account.Bucket._save = spy
    try:
        run()
    finally:
        hl_account.Bucket._save = orig
    assert max(levels) <= hl_account.BUCKET_CAPACITY
    assert min(levels) < 0                               # a full page is sent, then debited from its answer
    # 5 full pages (5 x 120) + the rest cannot pass faster than the 60-a-minute refill allows
    assert clock.slept >= (5 * 120 - hl_account.BUCKET_CAPACITY) * 60 / hl_account.BUCKET_REFILL_PER_MIN


def test_deadline_stops_the_run_and_the_next_run_resumes(env):
    venue, conn, clock, run, _ = env
    venue.fills = [_fill(i, T0 - 20_000_000 + i * 1000) for i in range(10_000)]
    res = run(deadline_s=60)
    assert res.reason == "backfill_in_progress"
    partial = store.count(conn, "fills")
    assert 0 < partial < 10_000
    for _ in range(20):
        clock.t += 300
        res = run(deadline_s=240)
        if res.reason is None:
            break
    assert res.status == "current" and store.count(conn, "fills") == 10_000


def test_btc_1m_candles_archived_without_a_btc_position(env):
    venue, conn, _, run, _ = env
    venue.fills = [_fill(1, T0, coin="ETH")]
    run()
    assert store.candle_last_open(conn, "BTC", "1m") is not None
    assert store.candle_last_open(conn, "ETH", "1m") is not None
    assert store.candle_last_open(conn, "ETH", "1d") is not None
    now_ms = int(env[2].now() * 1000)
    open_rows = conn.execute("SELECT COUNT(*) FROM candles WHERE close_ms >= ?", (now_ms,)).fetchone()[0]
    assert open_rows == 0                                # no unclosed candle is stored


def test_funding_ledger_and_snapshots_archived(env):
    venue, conn, _, run, _ = env
    venue.funding = [{"time": T0 + i * 3_600_000, "hash": "0x" + "0" * 64,
                      "delta": {"type": "funding", "coin": "BTC", "usdc": "-0.123456", "szi": "0.01",
                                "fundingRate": "0.0000125", "nSamples": None}} for i in range(3)]
    venue.ledger = [
        {"time": T0, "hash": "0xaa", "delta": {"type": "deposit", "usdc": "1000.0"}},
        {"time": T0 + 1, "hash": "0xbb", "delta": {"type": "internalTransfer", "usdc": "10.0", "user": ADDR,
                                                   "destination": OTHER, "fee": "0.0"}},
        {"time": T0 + 2, "hash": "0xcc", "delta": {"type": "somethingNew", "usdc": "1.0"}},
    ]
    venue.positions = [{"type": "oneWay", "position": {"coin": "SOL", "szi": "-2.0"}}]
    run()
    assert [r[0] for r in conn.execute("SELECT usdc_micro FROM funding")] == [-123456] * 3
    classes = dict(conn.execute("SELECT delta_type, class FROM ledger_updates"))
    assert classes == {"deposit": "deposit", "internalTransfer": "transfer_out", "somethingNew": "unknown"}
    assert conn.execute("SELECT usdc_micro FROM ledger_updates WHERE delta_type='internalTransfer'").fetchone()[0] \
        == -10_000_000
    dexes = {r[0] for r in conn.execute("SELECT dex FROM snapshots")}
    assert dexes == {"", "spot", "portfolio"}
    assert store.candle_last_open(conn, "SOL", "1m") is not None   # open position coin gets 1m candles


def test_missing_or_bad_accounts_file_turns_the_collector_off(env):
    venue, conn, _, run, accounts = env
    accounts.unlink()
    res = run()
    assert res.status == "unavailable" and res.reason == "accounts_file_missing" and res.skip_breaker
    accounts.write_text(json.dumps([{"label": "x", "address": "0x123"}]), encoding="utf-8")
    assert run().reason == "accounts_file_invalid"
    assert venue.calls == []


# --- guards -----------------------------------------------------------------------------------------------------

def test_guard1_closed_request_list_and_no_signing(env):
    venue, conn, clock, _, _ = env
    bucket = hl_account.Bucket(conn, now_fn=clock.now, sleep_fn=clock.sleep, deadline=clock.t + 60)
    client = hl_account.InfoClient("mainnet", bucket, httpx.Client(transport=httpx.MockTransport(venue.handler)))
    with pytest.raises(hl_account.ForbiddenRequest):
        client.post({"type": "order"})
    assert venue.calls == []
    assert set(hl_account.INFO_URLS.values()) == {"https://api.hyperliquid.xyz/info",
                                                 "https://api.hyperliquid-testnet.xyz/info"}
    banned = ("/exchange", "eth_account", "nacl", "private_key", "sign_l1", "import websocket", "wss://")
    for py in (API_DIR / "data" / "portfolio").glob("*.py"):
        text = py.read_text(encoding="utf-8").lower()
        assert not [b for b in banned if b in text], py.name


def test_guard2_addresses_are_masked_in_logs(caplog):
    with caplog.at_level(logging.WARNING, logger="api.data.portfolio"):
        logging.getLogger("api.data.portfolio.hl_account").warning("bad %s", ADDR)
    assert ADDR not in caplog.text and "0x1a1a…1a1a" in caplog.text


def test_guard3_raw_tables_refuse_update_and_delete(env):
    venue, conn, _, run, _ = env
    venue.fills = [_fill(1, T0)]
    venue.funding = [{"time": T0, "hash": "0x01", "delta": {"type": "funding", "coin": "BTC", "usdc": "1.0"}}]
    venue.ledger = [{"time": T0, "hash": "0x02", "delta": {"type": "deposit", "usdc": "1.0"}}]
    run()
    conn.execute("INSERT INTO events VALUES ('a', 'k', 1, 'd', 'now')")
    for table in store.APPEND_ONLY_TABLES:
        assert store.count(conn, table) > 0, table
        with pytest.raises(sqlite3.DatabaseError, match="append-only"):
            conn.execute(f"DELETE FROM {table}")
        with pytest.raises(sqlite3.DatabaseError, match="append-only"):
            conn.execute(f"UPDATE {table} SET collected_at_utc = 'x'")


def test_guard4_float_money_write_fails(env):
    _, conn, _, _, _ = env
    row = store.fill_row(ADDR, _fill(1, T0), collected_at_utc="now", backfilled=False)
    row["fee_micro"] = 43.5
    with pytest.raises(sqlite3.IntegrityError):
        store.add_fills(conn, [row])
    with pytest.raises(ValueError):
        store.micro(0.1)
    assert store.micro("0.0000005") == 0 and store.micro("0.0000015") == 2   # half-even
