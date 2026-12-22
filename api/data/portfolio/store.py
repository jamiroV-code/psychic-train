"""Step 12A storage: the only opener of `<DataRoot>/state/portfolio/portfolio.sqlite3` (spec section (b)).

Raw tables are append-only (triggers refuse UPDATE and DELETE) and keyed so a repeat fetch is a no-op
(`INSERT ... ON CONFLICT DO NOTHING`). Money is integer micro-units (`ROUND_HALF_EVEN`, 1e-6), guarded by CHECK
constraints so a float write fails; sizes and prices are exact Decimal strings. The venue answer is kept verbatim
in `raw_json`, so anything derived later (round trips, NAV, flow classes) can be rebuilt from these rows alone.
The one mutable table, `collector_state`, holds collector bookkeeping (token bucket, cadence stamps, back-off).
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Iterable

from api.data import cache

SCHEMA_VERSION = 1
MICRO = Decimal("0.000001")
ZERO_HASH = "0x" + "0" * 64

_LOCK = threading.RLock()

APPEND_ONLY_TABLES = ("fills", "funding", "ledger_updates", "snapshots", "candles", "events")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS fills (
    account TEXT NOT NULL, tid INTEGER NOT NULL, oid INTEGER NOT NULL, coin TEXT NOT NULL,
    time_ms INTEGER NOT NULL, dex TEXT NOT NULL, side TEXT NOT NULL, px_dec TEXT NOT NULL, sz_dec TEXT NOT NULL,
    start_position_dec TEXT, dir TEXT, closed_pnl_micro INTEGER NOT NULL CHECK (typeof(closed_pnl_micro) = 'integer'),
    fee_dec TEXT NOT NULL, fee_micro INTEGER NOT NULL CHECK (typeof(fee_micro) = 'integer'), fee_token TEXT NOT NULL,
    builder_fee_micro INTEGER NOT NULL CHECK (typeof(builder_fee_micro) = 'integer'),
    crossed INTEGER, hash TEXT NOT NULL, twap INTEGER NOT NULL, raw_json TEXT NOT NULL,
    collected_at_utc TEXT NOT NULL, backfilled INTEGER NOT NULL,
    UNIQUE (account, tid, oid, coin)
);
CREATE INDEX IF NOT EXISTS fills_account_time ON fills (account, time_ms);
CREATE TABLE IF NOT EXISTS funding (
    account TEXT NOT NULL, time_ms INTEGER NOT NULL, coin TEXT NOT NULL, hash TEXT NOT NULL,
    usdc_micro INTEGER NOT NULL CHECK (typeof(usdc_micro) = 'integer'), szi_dec TEXT, funding_rate_dec TEXT,
    n_samples INTEGER, raw_json TEXT NOT NULL, collected_at_utc TEXT NOT NULL,
    UNIQUE (account, time_ms, coin, hash)
);
CREATE INDEX IF NOT EXISTS funding_account_time ON funding (account, time_ms);
CREATE TABLE IF NOT EXISTS ledger_updates (
    account TEXT NOT NULL, time_ms INTEGER NOT NULL, hash TEXT NOT NULL, delta_type TEXT NOT NULL,
    token TEXT NOT NULL, amount_dec TEXT NOT NULL, raw_sha256 TEXT NOT NULL,
    usdc_micro INTEGER NOT NULL CHECK (typeof(usdc_micro) = 'integer'), class TEXT NOT NULL,
    raw_json TEXT NOT NULL, collected_at_utc TEXT NOT NULL,
    UNIQUE (account, time_ms, hash, delta_type, token, amount_dec, raw_sha256)
);
CREATE INDEX IF NOT EXISTS ledger_account_time ON ledger_updates (account, time_ms);
CREATE TABLE IF NOT EXISTS snapshots (
    account TEXT NOT NULL, dex TEXT NOT NULL, time_ms INTEGER NOT NULL, request_type TEXT NOT NULL,
    raw_json TEXT NOT NULL, collected_at_utc TEXT NOT NULL,
    UNIQUE (account, dex, time_ms)
);
CREATE TABLE IF NOT EXISTS candles (
    coin TEXT NOT NULL, interval TEXT NOT NULL, open_ms INTEGER NOT NULL, close_ms INTEGER NOT NULL,
    o TEXT NOT NULL, h TEXT NOT NULL, l TEXT NOT NULL, c TEXT NOT NULL, v TEXT NOT NULL, n INTEGER,
    collected_at_utc TEXT NOT NULL,
    UNIQUE (coin, interval, open_ms)
);
CREATE TABLE IF NOT EXISTS events (
    account TEXT NOT NULL, kind TEXT NOT NULL, time_ms INTEGER NOT NULL, detail TEXT NOT NULL,
    collected_at_utc TEXT NOT NULL,
    UNIQUE (account, kind, time_ms, detail)
);
CREATE TABLE IF NOT EXISTS collector_state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def db_path() -> Path:
    return cache.data_root() / "state" / "portfolio" / "portfolio.sqlite3"


def accounts_path() -> Path:
    """Owner file, never written by software and never committed (spec (a))."""
    return cache.data_root() / "portfolio" / "accounts.json"


def connect(path: Path | None = None) -> sqlite3.Connection:
    target = path or db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=30.0, isolation_level=None)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.executescript(_SCHEMA)
    for table in APPEND_ONLY_TABLES:
        for op in ("UPDATE", "DELETE"):
            conn.execute(
                f"CREATE TRIGGER IF NOT EXISTS {table}_no_{op.lower()} BEFORE {op} ON {table} "
                f"BEGIN SELECT RAISE(ABORT, '{table} is append-only'); END"
            )
    conn.execute("PRAGMA user_version=%d" % SCHEMA_VERSION)
    return conn


# --- numbers ---------------------------------------------------------------------------------------------------

def dec(raw: Any) -> Decimal:
    if raw is None or isinstance(raw, float):
        raise ValueError(f"not an exact venue number: {raw!r}")
    try:
        return Decimal(str(raw))
    except InvalidOperation as exc:
        raise ValueError(f"not a number: {raw!r}") from exc


def micro(raw: Any) -> int:
    """Venue decimal string -> integer micro-units, banker's rounding. Floats are refused."""
    return int((dec(raw) / MICRO).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _insert(conn: sqlite3.Connection, table: str, rows: list[dict[str, Any]]) -> int:
    if not rows:
        return 0
    cols = list(rows[0])
    sql = (f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)}) "
           "ON CONFLICT DO NOTHING")
    with _LOCK:
        before = conn.total_changes
        conn.execute("BEGIN IMMEDIATE")
        try:
            conn.executemany(sql, [tuple(r[c] for c in cols) for r in rows])
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
        return conn.total_changes - before


# --- row builders ----------------------------------------------------------------------------------------------

def fill_row(account: str, raw: dict[str, Any], *, collected_at_utc: str, backfilled: bool) -> dict[str, Any]:
    coin = str(raw["coin"])
    h = str(raw.get("hash") or "")
    fee_token = str(raw.get("feeToken") or "USDC")
    return {
        "account": account,
        "tid": int(raw["tid"]),
        "oid": int(raw["oid"]),
        "coin": coin,
        "time_ms": int(raw["time"]),
        "dex": coin.split(":", 1)[0] if ":" in coin else "",
        "side": str(raw["side"]),
        "px_dec": str(dec(raw["px"])),
        "sz_dec": str(dec(raw["sz"])),
        "start_position_dec": str(dec(raw["startPosition"])) if raw.get("startPosition") is not None else None,
        "dir": raw.get("dir"),
        "closed_pnl_micro": micro(raw.get("closedPnl", "0")),
        "fee_dec": str(dec(raw.get("fee", "0"))),
        "fee_micro": micro(raw.get("fee", "0")),
        "fee_token": fee_token,
        "builder_fee_micro": micro(raw.get("builderFee", "0")),
        "crossed": None if raw.get("crossed") is None else int(bool(raw["crossed"])),
        "hash": h,
        "twap": int(h == ZERO_HASH),
        "raw_json": canonical_json(raw),
        "collected_at_utc": collected_at_utc,
        "backfilled": int(backfilled),
    }


def funding_row(account: str, raw: dict[str, Any], *, collected_at_utc: str) -> dict[str, Any]:
    delta = raw.get("delta") or {}
    return {
        "account": account,
        "time_ms": int(raw["time"]),
        "coin": str(delta["coin"]),
        "hash": str(raw.get("hash") or ""),
        "usdc_micro": micro(delta["usdc"]),
        "szi_dec": str(dec(delta["szi"])) if delta.get("szi") is not None else None,
        "funding_rate_dec": str(dec(delta["fundingRate"])) if delta.get("fundingRate") is not None else None,
        "n_samples": int(delta["nSamples"]) if delta.get("nSamples") is not None else None,
        "raw_json": canonical_json(raw),
        "collected_at_utc": collected_at_utc,
    }


# Collector's first classification only; the accounting rebuild reads `raw_json` and may refine it. A type not
# listed here is stored as `unknown`, which blocks NAV until it is classified (spec (d)).
_INTERNAL_TYPES = frozenset({"accountClassTransfer"})
_DIRECTED_TYPES = frozenset({"internalTransfer", "subAccountTransfer", "spotTransfer", "send", "usdSend"})


def ledger_row(account: str, raw: dict[str, Any], *, collected_at_utc: str) -> dict[str, Any]:
    delta = raw.get("delta") or {}
    dtype = str(delta.get("type") or "unknown")
    token = str(delta.get("token") or "USDC")
    amount_raw = delta.get("amount", delta.get("usdc", "0"))
    amount = dec(amount_raw if amount_raw is not None else "0")
    if dtype == "deposit":
        cls, sign = "deposit", 1
    elif dtype == "withdraw":
        cls, sign = "withdrawal", -1
    elif dtype in _INTERNAL_TYPES:
        cls, sign = "internal", 1 if delta.get("toPerp", True) else -1
    elif dtype in _DIRECTED_TYPES:
        incoming = str(delta.get("destination") or "").lower() == account.lower()
        if token != "USDC":
            cls = "spot_token_in" if incoming else "spot_token_out"
        else:
            cls = "transfer_in" if incoming else "transfer_out"
        sign = 1 if incoming else -1
    else:
        cls, sign = "unknown", 1
    usdc = micro(amount) * sign if token == "USDC" else 0
    return {
        "account": account,
        "time_ms": int(raw["time"]),
        "hash": str(raw.get("hash") or ""),
        "delta_type": dtype,
        "token": token,
        "amount_dec": str(amount),
        "raw_sha256": hashlib.sha256(canonical_json(raw).encode("ascii")).hexdigest(),
        "usdc_micro": usdc,
        "class": cls,
        "raw_json": canonical_json(raw),
        "collected_at_utc": collected_at_utc,
    }


def candle_row(raw: dict[str, Any], *, collected_at_utc: str) -> dict[str, Any]:
    return {
        "coin": str(raw["s"]),
        "interval": str(raw["i"]),
        "open_ms": int(raw["t"]),
        "close_ms": int(raw["T"]),
        "o": str(dec(raw["o"])), "h": str(dec(raw["h"])), "l": str(dec(raw["l"])), "c": str(dec(raw["c"])),
        "v": str(dec(raw["v"])),
        "n": int(raw["n"]) if raw.get("n") is not None else None,
        "collected_at_utc": collected_at_utc,
    }


# --- writes ----------------------------------------------------------------------------------------------------

def add_fills(conn, rows: Iterable[dict[str, Any]]) -> int:
    return _insert(conn, "fills", list(rows))


def add_funding(conn, rows: Iterable[dict[str, Any]]) -> int:
    return _insert(conn, "funding", list(rows))


def add_ledger(conn, rows: Iterable[dict[str, Any]]) -> int:
    return _insert(conn, "ledger_updates", list(rows))


def add_candles(conn, rows: Iterable[dict[str, Any]]) -> int:
    return _insert(conn, "candles", list(rows))


def add_snapshot(conn, *, account: str, dex: str, time_ms: int, request_type: str, raw: Any,
                 collected_at_utc: str) -> int:
    return _insert(conn, "snapshots", [{
        "account": account, "dex": dex, "time_ms": int(time_ms), "request_type": request_type,
        "raw_json": canonical_json(raw), "collected_at_utc": collected_at_utc,
    }])


def add_event(conn, *, account: str, kind: str, time_ms: int, detail: str, collected_at_utc: str) -> int:
    return _insert(conn, "events", [{
        "account": account, "kind": kind, "time_ms": int(time_ms), "detail": detail,
        "collected_at_utc": collected_at_utc,
    }])


# --- reads -----------------------------------------------------------------------------------------------------

def last_time(conn, table: str, account: str) -> int | None:
    if table not in ("fills", "funding", "ledger_updates"):
        raise ValueError(table)
    row = conn.execute(f"SELECT MAX(time_ms) FROM {table} WHERE account = ?", (account,)).fetchone()
    return int(row[0]) if row and row[0] is not None else None


def tids_at_or_after(conn, account: str, time_ms: int) -> set[int]:
    return {int(r[0]) for r in conn.execute(
        "SELECT tid FROM fills WHERE account = ? AND time_ms >= ?", (account, time_ms))}


def traded_coins_since(conn, account: str, since_ms: int) -> set[str]:
    return {str(r[0]) for r in conn.execute(
        "SELECT DISTINCT coin FROM fills WHERE account = ? AND time_ms >= ?", (account, since_ms))}


def all_traded_coins(conn) -> set[str]:
    return {str(r[0]) for r in conn.execute("SELECT DISTINCT coin FROM fills")}


def traded_dexes_since(conn, account: str, since_ms: int) -> set[str]:
    return {str(r[0]) for r in conn.execute(
        "SELECT DISTINCT dex FROM fills WHERE account = ? AND time_ms >= ? AND dex != ''", (account, since_ms))}


def candle_last_open(conn, coin: str, interval: str) -> int | None:
    row = conn.execute("SELECT MAX(open_ms) FROM candles WHERE coin = ? AND interval = ?",
                       (coin, interval)).fetchone()
    return int(row[0]) if row and row[0] is not None else None


def count(conn, table: str, account: str | None = None) -> int:
    if table not in APPEND_ONLY_TABLES:
        raise ValueError(table)
    if account is None or table == "candles":
        return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
    return int(conn.execute(f"SELECT COUNT(*) FROM {table} WHERE account = ?", (account,)).fetchone()[0])


def events(conn, account: str | None = None) -> list[dict[str, Any]]:
    sql = "SELECT account, kind, time_ms, detail FROM events"
    args: tuple = ()
    if account is not None:
        sql += " WHERE account = ?"
        args = (account,)
    return [dict(zip(("account", "kind", "time_ms", "detail"), r)) for r in conn.execute(sql + " ORDER BY rowid", args)]


def get_state(conn, key: str, default: Any = None) -> Any:
    row = conn.execute("SELECT value FROM collector_state WHERE key = ?", (key,)).fetchone()
    return json.loads(row[0]) if row else default


def set_state(conn, key: str, value: Any) -> None:
    with _LOCK:
        conn.execute("INSERT INTO collector_state (key, value) VALUES (?, ?) "
                     "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, json.dumps(value)))


def integrity_ok(conn) -> bool:
    return conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
