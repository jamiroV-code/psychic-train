"""Bar store (Phase 02 Step B; contracts REF 8.1-8.3, decisions I-1, I-2, D-PT-4).

One series per `(coin_or_reference_id, source_id, market)` under `<cache root>/pair_trading/bars/` (never under
`cache/ohlcv/`), one folder per fetched interval, one Parquet file per UTC day (1m), month (15m), year (1h) and one
file for 1d. A write touches only the files its bars fall in and is atomic (`cache._atomic_to_parquet`); reads go
through this module's own UTC-pinned `_connect()`, never `cache._connect()` (see `_connect`).

Rows are REF 8.1 exactly: prices in the native quote per one coin (the adapter already divided by the identity
`multiplier`), only completed bars on the fixed UTC grid. A series is never completed from another source; a source
gap stays a gap. `gaps` are half-open spans `[first missing ts_open, ts_open after the last missing bar)` on the grid
between the series' first bar and the newest bar read. 5m and 4h are derived at read from 1m and 1h (`bar_derive`).

Each series folder keeps `_summary.json`: per partition file its size and mtime, row count, first and newest bar and
the gaps inside it. `write_bars` and `prune` update it; `series_stats` (and with it `/collection` and `coverage`)
reads it instead of the bar files. An entry whose file size or mtime no longer match (a lost update between two
writers, a file changed by hand) or a missing summary is recomputed from that file alone and saved again, so the
summary is a cache that is never trusted against the files; `rebuild_summaries` fills it for an existing store.

State order: source approval, then identity (`identity-unverified`, `no-market-data-source`: no frame), then
`not-collected-yet` (no bars), then the source's own sweep status (`source-unavailable` with the last good bars and
`unavailable_since`; `stale` from the last successful sweep against `stale_after_seconds`, never from bar age).

A reference id whose market is a universe coin's verified market (`btc-reference` on binance-spot BTCUSDT) reads that
coin's series folder (`series_owner`); the collector never fetches it separately.
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from api.data import cache
from api.data.pair_trading import bar_derive, budget, identity, sources, usd_conversion
from api.models.pair_trading.common import Provenance, ValueState
from api.models.pair_trading.universe import Market

FETCHED = ("1m", "15m", "1h", "1d")
STEP_S = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}
# D-PT-4 option A (owner 2026-11-17; REF 8.2). The decision-log entry is owed by the Master Planner.
RETENTION: dict[str, timedelta | None] = {"1m": timedelta(days=31), "15m": timedelta(days=90),
                                          "1h": timedelta(days=730), "1d": None}
# Bar-source order (Phase 02 plan, decision I-4); conversion sources serve the reference ids.
SOURCE_ORDER = ("binance-spot", "binance-usdm", "bybit-spot", "bybit-linear", "hyperliquid-perp",
                "bitstamp-spot", "kraken-spot")
QUOTE_ORDER = ("USDT", "USDC", "USD")
COLUMNS = ["ts_open", "open", "high", "low", "close", "volume_base", "volume_quote", "trade_count", "taker_buy_base",
           "source_id", "market", "quote", "fetched_at"]
NULLABLE = ("volume_quote", "trade_count", "taker_buy_base")
_SAFE = re.compile(r"^[A-Za-z0-9._-]+$")
SUMMARY = "_summary.json"
LOCK = ".write.lock"                                # per series folder: one read-merge-replace at a time
log = logging.getLogger(__name__)


def _connect() -> duckdb.DuckDBPyConnection:
    """A new in-memory DuckDB connection pinned to UTC (the settings `cache._connect()` applies), owned by the caller.

    Every caller closes it with `with`. It is never `cache._connect()`, which the API-server branch turns into one
    cached connection per thread: closing that one would break every later read on the thread (go-live 06-12-26)."""
    conn = duckdb.connect()
    conn.execute("SET TimeZone='UTC'")
    conn.execute("SET enable_external_file_cache=false")
    return conn


def _first_row(conn: duckdb.DuckDBPyConnection, sql: str, params: list) -> tuple | None:
    """The first row, or None. Reads the whole result: on DuckDB 2 a `fetchone()` leaves it open, and the next `sql()`
    or `register()` on the connection fails (`ResourceInUseException`)."""
    rows = conn.execute(sql, params).fetchall()
    return rows[0] if rows else None


class StoreError(ValueError):
    """A write that would break the store's rules; nothing is written."""


@dataclass
class BarSeries:
    frame: pd.DataFrame
    state: ValueState
    interval: str
    source_id: str | None = None
    market: Market | None = None
    prov: Provenance | None = None
    gaps: list[tuple[pd.Timestamp, pd.Timestamp]] = field(default_factory=list)
    first_bar: pd.Timestamp | None = None
    unavailable_since: str | None = None
    reason: str = ""


@dataclass
class UsdBarSeries(BarSeries):
    """`frame` adds `open_usd`, `close_usd`, `volume_usd` (null where the conversion bar is missing) and
    `usd_state`; `conversion_gaps` are spans of bars without a conversion bar; `prov` names `fx_source_id`."""
    conversion_gaps: list[tuple[pd.Timestamp, pd.Timestamp]] = field(default_factory=list)


@dataclass(frozen=True)
class SeriesCoverage:
    source_id: str
    interval: str
    coins: int
    first_bar: pd.Timestamp | None
    last_bar: pd.Timestamp | None
    gap_count: int


def _root() -> Path:
    return cache.cache_root() / "pair_trading" / "bars"


def _part(name: str) -> str:
    if not _SAFE.match(name):
        raise StoreError(f"bar_store: unsafe path part {name!r}")
    return name


def series_dir(coin_id: str, source_id: str, market: str, interval: str) -> Path:
    return _series_dir(_root(), coin_id, source_id, market, interval)


@lru_cache(maxsize=4096)
def _series_dir(root: Path, coin_id: str, source_id: str, market: str, interval: str) -> Path:
    """The folder path (pure: the same parts give the same path), built once per root and parts."""
    return root / _part(coin_id) / _part(source_id) / _part(market) / _part(interval)


def _key(t: pd.Timestamp, interval: str) -> str:
    return {"1m": t.strftime("%Y-%m-%d"), "15m": t.strftime("%Y-%m"), "1h": t.strftime("%Y"), "1d": "all"}[interval]


def _key_end(key: str) -> pd.Timestamp | None:
    if key == "all":
        return None
    if len(key) == 10:
        return pd.Timestamp(key, tz="UTC") + pd.Timedelta(days=1)
    if len(key) == 7:
        return pd.Timestamp(key + "-01", tz="UTC") + pd.offsets.MonthBegin(1)
    return pd.Timestamp(f"{int(key) + 1}-01-01", tz="UTC")


def _key_start(key: str) -> pd.Timestamp | None:
    if key == "all":
        return None
    if len(key) == 10:
        return pd.Timestamp(key, tz="UTC")
    if len(key) == 7:
        return pd.Timestamp(key + "-01", tz="UTC")
    return pd.Timestamp(f"{int(key)}-01-01", tz="UTC")


def _naive(t) -> datetime:
    """A naive UTC datetime for DuckDB parameters (the connection is pinned to UTC; no pytz needed)."""
    return pd.Timestamp(t).tz_convert("UTC").tz_localize(None).to_pydatetime()


def _iso(t) -> str:
    return pd.Timestamp(t).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def _normalize(rows) -> pd.DataFrame:
    f = pd.DataFrame(rows).copy() if not isinstance(rows, pd.DataFrame) else rows.copy()
    missing = [c for c in COLUMNS if c not in f.columns]
    if missing:
        raise StoreError(f"bar_store: rows lack {missing}")
    f = f[COLUMNS]
    f["ts_open"] = pd.to_datetime(f["ts_open"], utc=True)
    f["fetched_at"] = pd.to_datetime(f["fetched_at"], utc=True)
    for c in ("open", "high", "low", "close", "volume_base", "volume_quote", "taker_buy_base"):
        f[c] = pd.to_numeric(f[c], errors="raise").astype("float64")
    f["trade_count"] = pd.to_numeric(f["trade_count"], errors="raise").astype("Int64")
    for c in ("source_id", "market", "quote"):
        f[c] = f[c].astype(str)
    return f


def _query_files(conn, files: list[Path], where: str, params: list | None) -> pd.DataFrame:
    return conn.execute("SELECT * REPLACE (ts_open::TIMESTAMP AS ts_open, fetched_at::TIMESTAMP AS fetched_at) "
                        f"FROM read_parquet(?) {where} ORDER BY ts_open",
                        [[str(p) for p in files], *(params or [])]).df()


def _read_files(files: list[Path], where: str = "", params: list | None = None, conn=None) -> pd.DataFrame:
    """`conn`: a caller's open connection to reuse (one connect per read, not per query)."""
    if not files:
        return pd.DataFrame(columns=COLUMNS)
    if conn is None:
        with _connect() as own:
            f = _query_files(own, files, where, params)
    else:
        f = _query_files(conn, files, where, params)
    for c in ("ts_open", "fetched_at"):
        f[c] = pd.to_datetime(f[c], utc=True)
    f["trade_count"] = f["trade_count"].astype("Int64")
    return f[COLUMNS]


def write_bars(coin_id: str, source_id: str, market: str, interval: str, rows, *, now: datetime) -> int:
    """Store completed bars of one series; idempotent on `ts_open` (a re-fetched bar replaces the stored one)."""
    if interval not in FETCHED:
        raise StoreError(f"bar_store: interval {interval} is not stored (5m and 4h are derived at read)")
    f = _normalize(rows)
    if f.empty:
        return 0
    step = STEP_S[interval]
    if (f["ts_open"].dt.floor(f"{step}s") != f["ts_open"]).any():
        raise StoreError(f"bar_store: a bar is off the {interval} grid")
    if (f["ts_open"] + pd.Timedelta(seconds=step) > pd.Timestamp(now)).any():
        raise StoreError("bar_store: a bar is not completed yet")
    if set(f["source_id"]) != {source_id} or set(f["market"]) != {market}:
        raise StoreError("bar_store: rows name another source or market than the series")
    quotes = set(f["quote"])
    d = series_dir(coin_id, source_id, market, interval)
    if any(d.glob("*.parquet")):
        # A series' quote never changes, but the read still takes the series lock: DuckDB reads a file's footer and
        # its row groups in separate opens, so a writer's `os.replace` between them made it fail with
        # "TProtocolException: Invalid data" (seen with 8 concurrent writers under CPU load).
        with budget._Lock(path=d / LOCK):
            existing = sorted(d.glob("*.parquet"))
            with _connect() as conn:
                stored = _first_row(conn, "SELECT quote FROM read_parquet(?) LIMIT 1", [str(existing[0])])
        if stored:
            quotes.add(stored[0])
    if len(quotes) != 1:
        raise StoreError(f"bar_store: a series has one quote; got {sorted(quotes)}")
    d.mkdir(parents=True, exist_ok=True)
    f = f.drop_duplicates("ts_open", keep="last")
    for key, part in f.groupby(f["ts_open"].map(lambda t: _key(t, interval))):
        # One partition at a time under the series lock (held well under `budget.LOCK_STALE_S`), so two writers
        # of one series (a backfill and a sweep) lose no bar and the summary entry pairs this file with its bars.
        with budget._Lock(path=d / LOCK):
            p = d / f"{key}.parquet"
            old = _read_files([p]) if p.exists() else pd.DataFrame(columns=COLUMNS)
            merged = pd.concat([old[~old["ts_open"].isin(part["ts_open"])], part]) if not old.empty else part
            merged = merged.sort_values("ts_open").reset_index(drop=True)
            cache._atomic_to_parquet(merged, p)
            _save_summary(d, {key: _entry(p, merged["ts_open"], step)})
    return len(f)


# --- per-series summary -------------------------------------------------------------------------------------------

def _stat(p: Path) -> tuple[int, int] | None:
    try:
        st = p.stat()
    except FileNotFoundError:
        return None
    return st.st_mtime_ns, st.st_size


def _entry(p: Path, ts: pd.Series, step: int, stat: tuple[int, int] | None = None) -> dict | None:
    """Summary entry of one partition file from its sorted `ts_open` values (as written)."""
    stat = stat or _stat(p)
    if stat is None:
        return None
    secs = [int(t.timestamp()) for t in ts]
    gaps = sum(1 for a, b in zip(secs, secs[1:]) if b - a > step)
    return {"mtime_ns": stat[0], "size": stat[1], "rows": len(secs), "first": secs[0] if secs else None,
            "last": secs[-1] if secs else None, "gaps": gaps}


def _load_summary(d: Path) -> dict:
    try:
        doc = json.loads((d / SUMMARY).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    parts = doc.get("parts") if isinstance(doc, dict) else None
    return parts if isinstance(parts, dict) else {}


def _save_summary(d: Path, changes: dict[str, dict | None]) -> dict:
    """Merge `changes` (None removes a partition) into the saved summary. A failed save (a Windows sharing violation
    while another process replaces the file) only leaves an entry that the next read recomputes."""
    parts = _load_summary(d)
    for key, e in changes.items():
        if e is None:
            parts.pop(key, None)
        else:
            parts[key] = e
    try:
        cache._atomic_write_json({"parts": parts}, d / SUMMARY)
    except OSError as exc:
        log.warning("bar summary of %s not saved: %s", d, exc)
    return parts


def _scan_parts(files: dict[str, Path], step: int, conn=None) -> dict[str, tuple[int, int | None, int | None, int]]:
    """(rows, first, newest, gaps inside) per partition key, read from the files in one query (on `conn` when
    given, so a rebuild opens one connection for the whole store)."""
    if conn is None:
        with _connect() as own:
            return _scan_parts(files, step, own)
    got = conn.execute(
        "SELECT filename, count(*), epoch(min(ts_open))::BIGINT, epoch(max(ts_open))::BIGINT, "
        "count(*) FILTER (WHERE epoch(ts_open) - epoch(prev) > ?) FROM "
        "(SELECT filename, ts_open, lag(ts_open) OVER (PARTITION BY filename ORDER BY ts_open) AS prev "
        "FROM read_parquet(?, filename = true)) GROUP BY filename",
        [step, [str(p) for p in files.values()]]).fetchall()
    by_name = {Path(name).stem: (int(n), lo, hi, int(g)) for name, n, lo, hi, g in got}
    return {key: by_name.get(key, (0, None, None, 0)) for key in files}


def _parts(d: Path, interval: str, conn=None) -> tuple[list[dict] | None, bool]:
    """Summary entries of every partition file of a series folder, in time order; entries that do not match their
    file are recomputed from that file and saved. None when the folder holds no partition file; the flag says
    whether the summary was written."""
    try:
        with os.scandir(d) as it:
            files = {e.name[:-8]: (Path(e.path), (e.stat().st_mtime_ns, e.stat().st_size))
                     for e in it if e.name.endswith(".parquet") and not e.name.startswith(".")}
    except (FileNotFoundError, NotADirectoryError):
        return None, False
    if not files:
        return None, False
    parts = _load_summary(d)
    stale = {k: p for k, (p, st) in files.items()
             if not isinstance(parts.get(k), dict) or (parts[k].get("mtime_ns"), parts[k].get("size")) != st}
    changes: dict[str, dict | None] = {k: None for k in parts if k not in files}
    if stale:
        for k, (n, lo, hi, g) in _scan_parts(stale, STEP_S[interval], conn).items():
            changes[k] = {"mtime_ns": files[k][1][0], "size": files[k][1][1], "rows": n, "first": lo, "last": hi,
                          "gaps": g}
    if changes:
        _save_summary(d, changes)
        parts.update({k: e for k, e in changes.items() if e is not None})
    return [parts[k] for k in sorted(files)], bool(changes)


def rebuild_summaries(pulse: Callable[[], None] | None = None) -> int:
    """Bring every series folder's summary up to date (only files without a matching entry are read), on one
    database connection. Returns the number of folders whose summary was written."""
    root = _root()
    if not root.exists():
        return 0
    n = 0
    with _connect() as conn:
        for interval in FETCHED:
            for d in root.glob(f"*/*/*/{interval}"):
                if pulse is not None:
                    pulse()
                n += _parts(d, interval, conn)[1]
    return n


def last_bar(coin_id: str, source_id: str, market: str, interval: str) -> pd.Timestamp | None:
    """Newest stored `ts_open` of a fetched-interval series (reads only the newest partition file)."""
    files = sorted(series_dir(coin_id, source_id, market, interval).glob("*.parquet"))
    if not files:
        return None
    with _connect() as conn:
        t, = _first_row(conn, "SELECT max(ts_open)::TIMESTAMP FROM read_parquet(?)", [str(files[-1])])
    return pd.Timestamp(t, tz="UTC") if t is not None else None


def first_bar(coin_id: str, source_id: str, market: str, interval: str) -> pd.Timestamp | None:
    """Oldest stored `ts_open` of a fetched-interval series (reads only the oldest partition file)."""
    files = sorted(series_dir(coin_id, source_id, market, interval).glob("*.parquet"))
    if not files:
        return None
    with _connect() as conn:
        t, = _first_row(conn, "SELECT min(ts_open)::TIMESTAMP FROM read_parquet(?)", [str(files[0])])
    return pd.Timestamp(t, tz="UTC") if t is not None else None


# --- reading -------------------------------------------------------------------------------------------------------

def _verified(coin, source_id: str) -> list[Market]:
    ms = [m for m in coin.markets if m.source_id == source_id and m.status == "verified" and m.valid_to is None]
    return sorted(ms, key=lambda m: QUOTE_ORDER.index(m.quote) if m.quote in QUOTE_ORDER else 9)


def primary_series(coin_id: str, interval: str) -> tuple[str, str] | None:
    """(source_id, market) of the first approved source, in `SOURCE_ORDER`, with a verified market (USDT first)."""
    coin = identity.entry(coin_id)
    if coin is None:
        return None
    rows = sources.load()
    for sid in SOURCE_ORDER:
        if sid in rows and sources.permits(sid, "display", rows):
            ms = _verified(coin, sid)
            if ms:
                return sid, ms[0].market
    return None


def series_owner(series_id: str, source_id: str, market: str, reg: identity.Registry | None = None) -> str:
    """The id whose series folder holds `(source_id, market)` bars for `series_id`. A reference whose market is a
    universe coin's verified current market reads that coin's series (REF 5 rule 8: `btc-reference` points at BTC's
    verified markets): no second copy and no second request. Otherwise the id itself (`usdt-usd`, `usdc-usd`)."""
    reg = reg or identity.load_registry()
    if series_id not in reg.references:
        return series_id
    for cid, coin in reg.coins.items():
        if any(m.source_id == source_id and m.market == market and m.status == "verified" and m.valid_to is None
               for m in coin.markets):
            return cid
    return series_id


def _empty(state: ValueState, interval: str, **kw) -> BarSeries:
    return BarSeries(frame=pd.DataFrame(columns=COLUMNS), state=state, interval=interval, **kw)


def _base(interval: str) -> str:
    return bar_derive.DERIVED[interval][0] if interval in bar_derive.DERIVED else interval


def _gaps(present: pd.Series, lo: pd.Timestamp, hi: pd.Timestamp, step: int) -> list[tuple]:
    if hi < lo:
        return []
    grid = pd.date_range(lo, hi, freq=f"{step}s", tz="UTC")
    missing = grid.difference(pd.DatetimeIndex(present))
    out, run = [], []
    for t in missing:
        if run and t - run[-1] != pd.Timedelta(seconds=step):
            out.append((run[0], run[-1] + pd.Timedelta(seconds=step)))
            run = []
        run.append(t)
    if run:
        out.append((run[0], run[-1] + pd.Timedelta(seconds=step)))
    return out


def _source_state(sid: str, now: datetime) -> tuple[str, str | None]:
    row = sources.get(sid)
    st = sources._read_status(sid) or {}
    state = sources._state(row, st.get("last_success_at"), st.get("unavailable_since"), now)
    return state, st.get("unavailable_since")


def read_bars(coin_id: str, interval: str, start, end, *, source_id: str | None = None,
              now: datetime | None = None) -> BarSeries:
    """Bars of one series with `start <= ts_open < end`, native quote. `coin_id` may be a reference id."""
    now = now or datetime.now(timezone.utc)
    if source_id is not None and not sources.permits(source_id, "display"):
        return _empty("source-not-approved", interval, source_id=source_id)
    reg = identity.load_registry()
    coin = identity.entry(coin_id, reg)
    if coin is None:
        return _empty("no-market-data-source", interval)
    if source_id is None:
        ps = primary_series(coin_id, interval)
        sid, market = ps if ps else (None, None)
    else:
        ms = _verified(coin, source_id)
        sid, market = (source_id, ms[0].market) if ms else (None, None)
    if sid is None:
        candidates = {source_id} if source_id else {s for s in sources.load() if sources.permits(s, "display")}
        unverified = any(m.source_id in candidates and m.status in ("unverified", "legacy") for m in coin.markets)
        return _empty("identity-unverified" if unverified else "no-market-data-source", interval,
                      source_id=source_id)
    mkt = next(m for m in coin.markets if m.source_id == sid and m.market == market)
    base = _base(interval)
    files = sorted(series_dir(series_owner(coin_id, sid, market, reg), sid, market, base).glob("*.parquet"))
    if not files:
        return _empty("not-collected-yet", interval, source_id=sid, market=mkt)
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    with _connect() as conn:
        first, = _first_row(conn, "SELECT min(ts_open)::TIMESTAMP FROM read_parquet(?)", [[str(p) for p in files]])
        step = STEP_S[interval]
        first_bar = pd.Timestamp(first, tz="UTC")
        if interval != base:
            first_bar = first_bar.ceil(f"{step}s")
            lo_read = start.floor(f"{step}s")
        else:
            lo_read = start
        frame = _read_files(files, "WHERE ts_open::TIMESTAMP >= ? AND ts_open::TIMESTAMP < ?",
                            [_naive(lo_read), _naive(end)], conn)
    newest = frame["ts_open"].iloc[-1] if not frame.empty else None
    if interval != base:
        if newest is not None:                              # the last derived slot the base bars have closed
            newest = (newest + pd.Timedelta(seconds=STEP_S[base])).floor(f"{step}s") - pd.Timedelta(seconds=step)
        frame = bar_derive.derive(frame, interval)
    frame = frame[(frame["ts_open"] >= start) & (frame["ts_open"] < end)].reset_index(drop=True)
    gaps = []
    if newest is not None:
        gaps = _gaps(frame["ts_open"], max(start.ceil(f"{step}s"), first_bar), min(newest, end - pd.Timedelta(
            seconds=step)), step)
    row = sources.get(sid)
    src_state, since = _source_state(sid, now)
    state: ValueState = {"unavailable": "source-unavailable", "stale": "stale"}.get(src_state, "ok")
    observed = _iso(frame["ts_open"].iloc[-1] + pd.Timedelta(seconds=step)) if not frame.empty else None
    fetched = _iso(frame["fetched_at"].max()) if not frame.empty else None
    prov = Provenance(source_id=sid, source_label=row.label, venue=row.label, observed_at=observed,
                      fetched_at=fetched, unit=f"{mkt.quote} per coin", quote=mkt.quote)
    return BarSeries(frame=frame, state=state, interval=interval, source_id=sid, market=mkt, prov=prov, gaps=gaps,
                     first_bar=first_bar, unavailable_since=since if state == "source-unavailable" else None)


def read_usd_bars(coin_id: str, interval: str, start, end, *, source_id: str | None = None,
                  now: datetime | None = None) -> UsdBarSeries:
    """`read_bars` plus US-dollar values by the REF 8.6 rule (`usd_conversion`)."""
    s = read_bars(coin_id, interval, start, end, source_id=source_id, now=now)
    ref = usd_conversion.REFERENCE_FOR_QUOTE.get(s.market.quote) if s.market and s.market.quote != "USD" else None
    return _usd_tail(s, read_bars(ref, interval, start, end, now=now) if ref else None, interval)


def _usd_tail(s: BarSeries, conv: BarSeries | None, interval: str) -> UsdBarSeries:
    """US-dollar values of `s` from its conversion series `conv` (REF 8.6). The conversion series is a source like
    any other (REF 4): when its source has failed, every converted value reads `source-unavailable` with that
    `unavailable_since`, keeping the last good values."""
    base = {k: getattr(s, k) for k in ("state", "interval", "source_id", "market", "prov", "gaps", "first_bar",
                                       "unavailable_since", "reason")}
    if s.market is None:
        frame = s.frame.copy()
        for c in usd_conversion.USD_COLUMNS:
            frame[c] = pd.Series(dtype="float64" if c != "usd_state" else "object")
        return UsdBarSeries(frame=frame, **base)
    quote, fx, fx_prov, reason = s.market.quote, None, None, ""
    if quote != "USD":
        ref = usd_conversion.REFERENCE_FOR_QUOTE.get(quote)
        if conv is None:
            reason = f"no conversion series for quote {quote}"
        elif conv.market is None or conv.frame.empty:
            reason = f"conversion {ref} for quote {quote}: {conv.state}"
        else:
            fx, fx_prov = conv.frame, conv.prov
            if conv.state == "source-unavailable" and base["state"] in ("ok", "stale"):
                base.update(state="source-unavailable", unavailable_since=conv.unavailable_since)
    frame = usd_conversion.convert(s.frame, quote, fx)
    step = pd.Timedelta(seconds=STEP_S[interval])
    # Runs of consecutive stored bars that lack a conversion bar: (first bar's open, last bar's open + one step),
    # found with one vector pass instead of a loop over every bar.
    bad = (frame["usd_state"] == "conversion-unavailable").to_numpy(dtype=bool)
    cgaps: list[tuple[pd.Timestamp, pd.Timestamp]] = []
    if bad.any():
        starts = np.flatnonzero(bad & ~np.r_[False, bad[:-1]])
        ends = np.flatnonzero(bad & ~np.r_[bad[1:], False])
        ts = frame["ts_open"]
        cgaps = [(ts.iloc[a], ts.iloc[b] + step) for a, b in zip(starts.tolist(), ends.tolist())]
    prov = s.prov.model_copy(update={"fx_source_id": fx_prov.source_id if fx_prov else None,
                                     "fx_observed_at": fx_prov.observed_at if fx_prov else None}) if s.prov else None
    base.update(prov=prov, reason=reason or s.reason)
    return UsdBarSeries(frame=frame, conversion_gaps=cgaps, **base)


# --- batched read (Phase 03 Step P, R-P03-5; the functions above are unchanged) -----------------------------------

# Partition file lists by folder, kept with the folder's mtime_ns: adding, removing or renaming a file changes it, so
# a new or dropped partition is seen at once; a rewrite in place is caught by the per-file stats the callers take.
_LISTED: dict[Path, tuple[int, tuple[Path, ...]]] = {}


def _parquet_files(folder: Path) -> list[Path]:
    """`sorted(folder.glob("*.parquet"))`, listed again only when the folder changed."""
    try:
        m = os.stat(folder).st_mtime_ns
    except OSError:
        return []
    hit = _LISTED.get(folder)
    if hit is None or hit[0] != m:
        hit = _LISTED[folder] = (m, tuple(sorted(folder.glob("*.parquet"))))
    return list(hit[1])


@dataclass
class _Plan:
    """What `read_bars` resolves before it reads bars: an early answer, or the series and its files."""
    early: BarSeries | None = None
    sid: str | None = None
    mkt: Market | None = None
    files: list[Path] = field(default_factory=list)


def _plan(coin_id: str, interval: str, reg: identity.Registry, rows: dict) -> _Plan:
    coin = identity.entry(coin_id, reg)
    if coin is None:
        return _Plan(early=_empty("no-market-data-source", interval))
    sid = market = None
    for s in SOURCE_ORDER:
        if s in rows and sources.permits(s, "display", rows):
            ms = _verified(coin, s)
            if ms:
                sid, market = s, ms[0].market
                break
    if sid is None:
        candidates = {s for s in rows if sources.permits(s, "display", rows)}
        unverified = any(m.source_id in candidates and m.status in ("unverified", "legacy") for m in coin.markets)
        return _Plan(early=_empty("identity-unverified" if unverified else "no-market-data-source", interval,
                                  source_id=None))
    mkt = next(m for m in coin.markets if m.source_id == sid and m.market == market)
    files = _parquet_files(series_dir(series_owner(coin_id, sid, market, reg), sid, market, _base(interval)))
    if not files:
        return _Plan(early=_empty("not-collected-yet", interval, source_id=sid, market=mkt))
    return _Plan(sid=sid, mkt=mkt, files=files)


def _batch_frames(files: list[Path], lo, hi) -> tuple[pd.DataFrame, dict[str, pd.Timestamp]]:
    """One connection: the bars of every file with `lo <= ts_open < hi` (with their `filename`) and each file's
    oldest `ts_open`. Reads no summary and writes nothing."""
    names = [str(p) for p in files]
    with _connect() as conn:
        firsts = {name: t for name, t in conn.execute(
            "SELECT filename, min(ts_open)::TIMESTAMP FROM read_parquet(?, filename = true, union_by_name = true) "
            "GROUP BY filename", [names]).fetchall()}
        f = conn.execute("SELECT * REPLACE (ts_open::TIMESTAMP AS ts_open, fetched_at::TIMESTAMP AS fetched_at) "
                         "FROM read_parquet(?, filename = true, union_by_name = true) "
                         "WHERE ts_open::TIMESTAMP >= ? AND ts_open::TIMESTAMP < ? ORDER BY ts_open",
                         [names, _naive(lo), _naive(hi)]).df()
    return f, firsts


def _series_from(p: _Plan, f: pd.DataFrame, firsts: dict, interval: str, start, end, now: datetime,
                 rows: dict, status: dict, rows_of: dict | None = None) -> BarSeries:
    """The tail of `read_bars` on frames read by `_batch_frames`. `rows_of`: each file's row positions in `f` (one
    grouping for the whole batch); the coin's rows are those positions in `f`'s order, as the filename mask gives."""
    names = {str(x) for x in p.files}
    base = _base(interval)
    if rows_of is not None:
        parts = [rows_of[n] for n in names if n in rows_of]
        at = np.sort(np.concatenate(parts)) if parts else np.empty(0, dtype=np.int64)
        frame = f.iloc[at].drop(columns="filename").reset_index(drop=True)
    else:
        frame = f[f["filename"].isin(names)].drop(columns="filename").reset_index(drop=True)
    if frame.empty:                                     # no bar in the window: the single reader's empty frame
        lo = start.floor(f"{STEP_S[interval]}s") if interval != base else start
        frame = _read_files(p.files, "WHERE ts_open::TIMESTAMP >= ? AND ts_open::TIMESTAMP < ?",
                            [_naive(lo), _naive(end)])
    else:
        for c in ("ts_open", "fetched_at"):
            col = frame[c]                  # naive UTC from DuckDB: localised directly (same values and unit)
            naive = isinstance(col.dtype, np.dtype) and col.dtype.kind == "M"
            frame[c] = col.dt.tz_localize("UTC") if naive else pd.to_datetime(col, utc=True)
        frame["trade_count"] = frame["trade_count"].astype("Int64")
        frame = frame[COLUMNS]
    step = STEP_S[interval]
    first_bar = pd.Timestamp(min((firsts[n] for n in names if firsts.get(n) is not None), default=None), tz="UTC")
    if interval != base:
        first_bar = first_bar.ceil(f"{step}s")
    newest = frame["ts_open"].iloc[-1] if not frame.empty else None
    if interval != base:
        if newest is not None:
            newest = (newest + pd.Timedelta(seconds=STEP_S[base])).floor(f"{step}s") - pd.Timedelta(seconds=step)
        frame = bar_derive.derive(frame, interval)
    frame = frame[(frame["ts_open"] >= start) & (frame["ts_open"] < end)].reset_index(drop=True)
    gaps = []
    if newest is not None:
        gaps = _gaps(frame["ts_open"], max(start.ceil(f"{step}s"), first_bar), min(newest, end - pd.Timedelta(
            seconds=step)), step)
    row = rows[p.sid]
    if p.sid not in status:
        st = sources._read_status(p.sid) or {}
        status[p.sid] = (sources._state(row, st.get("last_success_at"), st.get("unavailable_since"), now),
                         st.get("unavailable_since"))
    src_state, since = status[p.sid]
    state: ValueState = {"unavailable": "source-unavailable", "stale": "stale"}.get(src_state, "ok")
    observed = _iso(frame["ts_open"].iloc[-1] + pd.Timedelta(seconds=step)) if not frame.empty else None
    fetched = _iso(frame["fetched_at"].max()) if not frame.empty else None
    prov = Provenance(source_id=p.sid, source_label=row.label, venue=row.label, observed_at=observed,
                      fetched_at=fetched, unit=f"{p.mkt.quote} per coin", quote=p.mkt.quote)
    return BarSeries(frame=frame, state=state, interval=interval, source_id=p.sid, market=p.mkt, prov=prov, gaps=gaps,
                     first_bar=first_bar, unavailable_since=since if state == "source-unavailable" else None)


def _read_planned(plans: dict[str, _Plan], interval: str, start, end, now, rows, status) -> dict[str, BarSeries]:
    """Bars of every planned id on one connection; a read error retries the batch once, then reads each id alone so
    one replaced file never fails the others (a coin whose own read still fails names the error)."""
    base = _base(interval)
    lo = start.floor(f"{STEP_S[interval]}s") if interval != base else start
    todo = {cid: p for cid, p in plans.items() if p.early is None}
    out = {cid: p.early for cid, p in plans.items() if p.early is not None}
    if not todo:
        return out
    files = sorted({x for p in todo.values() for x in p.files})
    for _ in range(2):
        try:
            f, firsts = _batch_frames(files, lo, end)
        except (OSError, RuntimeError, ValueError) as exc:      # duckdb errors derive from RuntimeError/ValueError
            log.warning("batched bar read failed, retrying: %s", exc)
            continue
        rows_of = f.groupby("filename", sort=False).indices if not f.empty else {}
        out.update({cid: _series_from(p, f, firsts, interval, start, end, now, rows, status, rows_of)
                    for cid, p in todo.items()})
        return out
    for cid, p in todo.items():
        try:
            f, firsts = _batch_frames(p.files, lo, end)
            out[cid] = _series_from(p, f, firsts, interval, start, end, now, rows, status)
        except (OSError, RuntimeError, ValueError) as exc:
            out[cid] = _empty("source-unavailable", interval, source_id=p.sid, market=p.mkt,
                              unavailable_since=_iso(pd.Timestamp(now)), reason=f"bar file could not be read: {exc}")
    return out


def read_usd_bars_many(coin_ids: list[str], interval: str, start, end, *,
                       now: datetime | None = None) -> dict[str, UsdBarSeries]:
    """`read_usd_bars` for many ids at once (same result per id), with one registry load, one source-registry load,
    one connection for every coin file and the conversion series read once and shared by every coin of that quote.
    Keys in the order given."""
    now = now or datetime.now(timezone.utc)
    rows = sources.load()
    reg = identity.load_registry(rows)
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    plans = {cid: _plan(cid, interval, reg, rows) for cid in dict.fromkeys(coin_ids)}
    quotes = {p.mkt.quote for p in plans.values() if p.mkt is not None and p.mkt.quote != "USD"}
    refs = {usd_conversion.REFERENCE_FOR_QUOTE[q] for q in quotes if q in usd_conversion.REFERENCE_FOR_QUOTE}
    for ref in refs:
        plans.setdefault(f"\0{ref}", _plan(ref, interval, reg, rows))
    status: dict = {}
    read = _read_planned(plans, interval, start, end, now, rows, status)
    out: dict[str, UsdBarSeries] = {}
    for cid in dict.fromkeys(coin_ids):
        s = read[cid]
        ref = usd_conversion.REFERENCE_FOR_QUOTE.get(s.market.quote) if s.market and s.market.quote != "USD" else None
        out[cid] = _usd_tail(s, (read.get(f"\0{ref}") or read.get(ref)) if ref else None, interval)
    return out


# --- per-market batched read (Phase 04 Step C2a, CR-P04-3; the functions above are unchanged) --------------------

def _plan_market(coin_id: str, source_id: str, market: str, interval: str, reg: identity.Registry,
                 rows: dict) -> _Plan:
    """`read_bars(coin_id, ..., source_id=source_id)` resolution for one named market of that source."""
    if not sources.permits(source_id, "display", rows):
        return _Plan(early=_empty("source-not-approved", interval, source_id=source_id))
    coin = identity.entry(coin_id, reg)
    if coin is None:
        return _Plan(early=_empty("no-market-data-source", interval))
    mkt = next((m for m in _verified(coin, source_id) if m.market == market), None)
    if mkt is None:
        unverified = any(m.source_id == source_id and m.market == market and m.status in ("unverified", "legacy")
                         for m in coin.markets)
        return _Plan(early=_empty("identity-unverified" if unverified else "no-market-data-source", interval,
                                  source_id=source_id))
    files = _parquet_files(series_dir(series_owner(coin_id, source_id, market, reg), source_id, market,
                                      _base(interval)))
    if not files:
        return _Plan(early=_empty("not-collected-yet", interval, source_id=source_id, market=mkt))
    return _Plan(sid=source_id, mkt=mkt, files=files)


def _usd_from(s: BarSeries, read: dict, interval: str) -> UsdBarSeries:
    """The `read_usd_bars` tail on a series whose conversion series sit in `read` under `"\\0<reference id>"`."""
    ref = usd_conversion.REFERENCE_FOR_QUOTE.get(s.market.quote) if s.market and s.market.quote != "USD" else None
    return _usd_tail(s, read.get(f"\0{ref}") if ref else None, interval)


def read_usd_markets_many(keys: list[tuple[str, str, str]], interval: str, start, end, *,
                          now: datetime | None = None) -> dict[tuple[str, str, str], UsdBarSeries]:
    """`read_usd_bars(coin_id, ..., source_id=source_id)` for named `(coin_id, source_id, market)` keys at once:
    the same result per key as that reader gives for that market, with one registry load, one source-registry
    load, one connection for every file and each conversion series read once. Keys in the order given."""
    now = now or datetime.now(timezone.utc)
    rows = sources.load()
    reg = identity.load_registry(rows)
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    plans: dict = {k: _plan_market(k[0], k[1], k[2], interval, reg, rows) for k in dict.fromkeys(keys)}
    quotes = {p.mkt.quote for p in plans.values() if p.mkt is not None and p.mkt.quote != "USD"}
    for q in quotes:
        ref = usd_conversion.REFERENCE_FOR_QUOTE.get(q)
        if ref:
            plans.setdefault(f"\0{ref}", _plan(ref, interval, reg, rows))
    read = _read_planned(plans, interval, start, end, now, rows, {})
    return {k: _usd_from(read[k], read, interval) for k in dict.fromkeys(keys)}


def series_stats(coin_id: str, source_id: str, market: str, interval: str
                 ) -> tuple[pd.Timestamp, pd.Timestamp, int] | None:
    """(first bar, newest bar, gap count) of a fetched-interval series; None when nothing is stored. Read from the
    series summary: partitions in time order, the gaps inside each plus one where the next partition's first bar
    is more than one step after the previous partition's newest bar."""
    parts, _ = _parts(series_dir(coin_id, source_id, market, interval), interval)
    step = STEP_S[interval]
    lo = hi = None
    gaps = 0
    for e in parts or []:
        if not e["rows"]:
            continue
        if hi is not None and e["first"] - hi > step:
            gaps += 1
        lo = e["first"] if lo is None else lo
        hi = e["last"]
        gaps += e["gaps"]
    if lo is None:
        return None
    return pd.Timestamp(lo, unit="s", tz="UTC"), pd.Timestamp(hi, unit="s", tz="UTC"), gaps


def coverage(interval: str) -> dict[str, SeriesCoverage]:
    """Per approved bar source: universe coins with bars, first and newest bar, and gap count. Reference ids are
    never counted."""
    reg = identity.load_registry()
    rows = sources.load()
    base = _base(interval)
    out = {}
    for sid, row in rows.items():
        if row.family != "bars" or not sources.permits(sid, "display", rows):
            continue
        coins, firsts, lasts, gaps = 0, [], [], 0
        for cid in reg.coins:
            for m in _verified(reg.coins[cid], sid):
                st = series_stats(cid, sid, m.market, base)
                if st is None:
                    continue
                coins += 1
                firsts.append(st[0])
                lasts.append(st[1])
                gaps += st[2]
                break                                       # one series per coin per source counts once
        out[sid] = SeriesCoverage(sid, interval, coins, min(firsts) if firsts else None,
                                  max(lasts) if lasts else None, gaps)
    return out


def prune(now: datetime, *, pulse: Callable[[], None] | None = None) -> int:
    """Remove bars older than the D-PT-4 retention per interval, and nothing else. Returns rows removed. A partition
    that starts at or after the cutoff holds no old bar and is not read; `pulse` (the collector heartbeat) runs per
    partition read."""
    removed = 0
    root = _root()
    if not root.exists():
        return 0
    for interval, keep in RETENTION.items():
        if keep is None:
            continue
        cutoff = pd.Timestamp(now) - keep
        for p in root.glob(f"*/*/*/{interval}/*.parquet"):
            start = _key_start(p.stem)
            if start is not None and start >= cutoff:
                continue
            if pulse is not None:
                pulse()
            end = _key_end(p.stem)
            with budget._Lock(path=p.parent / LOCK):
                f = _read_files([p])
                if end is not None and end <= cutoff:
                    removed += len(f)
                    p.unlink()
                    _save_summary(p.parent, {p.stem: None})
                    continue
                old = f["ts_open"] < cutoff
                if old.any():
                    removed += int(old.sum())
                    kept = f[~old].reset_index(drop=True)
                    cache._atomic_to_parquet(kept, p)
                    _save_summary(p.parent, {p.stem: _entry(p, kept["ts_open"], STEP_S[interval])})
        for d in root.glob(f"*/*/*/{interval}"):
            if d.is_dir() and not any(d.glob("*.parquet")):
                try:
                    shutil.rmtree(d)
                except OSError as exc:              # Windows: a reader is saving its summary there; next prune
                    log.warning("empty series folder %s not removed yet: %s", d, exc)
    return removed
