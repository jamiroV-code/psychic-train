"""London Strategic Edge (LSE) equities adapter — daily/weekly US equity bars (S3).

Private use only: LSE data may not be redistributed without a separate licence
(`process/context/data-sources/all-data-sources.md` §Licensing), so every
result carries `redistributable=False` and every cached parquet carries the
footer tag `mysite.redistributable=false`.

Verified behaviour (`lse-data-verification_17-09-26/findings.md`, and the
live service probed by the user on 2026-10-12): `GET BASE_URL + CANDLES_PATH`
with the bare key in the `x-api-key` header and query `symbol`, `timeframe`,
`order`, `limit` (at most 5000), `start`/`end` (ISO dates). Success is a bare
JSON list of rows `{ts, symbol, open, high, low, close, volume}` where `ts` is
a timezone-less string like `"2026-09-01 00:00:00.000000"`; `ts` is renamed to
`timestamp` here and read as that UTC calendar date. An unknown ticker 404s
(survivorship bias: delisted tickers too), a malformed request 400s with an
empty body, a missing or bad key 401s. The feed also has bars on NYSE-closed
days (filtered here by an explicit session calendar); series are
split-adjusted only; the daily close can include extended-hours trades.

Public contract: `fetch_equity_ohlcv` never raises past this module and never
logs; `reason` is a closed enum string, never exception text. The API key is
read from the environment at call time and travels only in a request header.
"""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal
from uuid import uuid4

import httpx
import pandas as pd

from api.data import cache
from api.data.ccxt_adapter import _derive_weekly_from_daily
from api.data import equities_calendar
from api.data.equities_store import TICKER_RE

BASE_URL = "https://api.londonstrategicedge.com/vault"
CANDLES_PATH = "/candles"
AUTH_HEADER = "x-api-key"  # value is the bare key, no scheme prefix
TIMEOUT = httpx.Timeout(15.0)
MAX_ROWS_PER_REQUEST = 5000
DAILY_HISTORY_DAYS = 2500  # ~7 years of sessions, well under the 5000-row cap
FRESH_TTL_SECONDS = 6 * 60 * 60
STALE_AFTER = pd.Timedelta(days=6)  # longest normal NYSE gap is a 4-day weekend
SOURCE = "lse"
SIDECAR_SCHEMA = 1

Status = Literal["ok", "unavailable", "stale", "bad_symbol"]
Reason = Literal[
    "fresh-cache",
    "fetched",
    "missing-key",
    "unsupported-timeframe",
    "invalid-ticker",
    "unknown-ticker",
    "auth-rejected",
    "rate-limited",
    "http-error",
    "timeout",
    "network-error",
    "bad-payload",
    "no-data",
    "newest-bar-old",
]

CAVEATS = (
    "split-adjusted-only",
    "close-may-include-extended-hours",
    "survivorship-bias",
    "cash-session-reference",
)
PARQUET_ATTRS = {"mysite.redistributable": "false", "source": SOURCE}
OHLCV_COLUMNS = cache.OHLCV_COLUMNS


@dataclass
class EquityOhlcvResult:
    symbol: str
    timeframe: str
    df: pd.DataFrame  # cache.OHLCV_COLUMNS
    status: Status
    reason: Reason
    redistributable: bool = False
    source: str = SOURCE
    caveats: list[str] = field(default_factory=lambda: list(CAVEATS))


def _now() -> pd.Timestamp:
    return pd.Timestamp.now(tz="UTC")




# --- parsing -----------------------------------------------------------------


def extract_rows(payload) -> list[dict]:
    """The row list of a candles response: a bare list (the live shape), or a
    list under a wrapper key. The live `ts` key is renamed to `timestamp`.
    Raises ValueError on any other shape."""
    rows = None
    if isinstance(payload, list):
        rows = payload
    elif isinstance(payload, dict):
        for key in ("data", "candles", "rows", "results"):
            if isinstance(payload.get(key), list):
                rows = payload[key]
                break
    if rows is None:
        raise ValueError("unrecognised candles payload")
    return [_rename_ts(r) for r in rows]


def _rename_ts(row):
    if isinstance(row, dict) and "ts" in row and "timestamp" not in row:
        row = {("timestamp" if k == "ts" else k): v for k, v in row.items()}
    return row


def parse_candles(payload) -> pd.DataFrame:
    """Documented row shape -> `cache.OHLCV_COLUMNS` frame of NYSE sessions.

    Bars are keyed by the UTC calendar date of `timestamp` (live `ts`; a
    timezone-less value is read as UTC), normalised to
    00:00 UTC like the crypto daily bars; non-session days are dropped and a
    duplicated date keeps its last row.
    """
    rows = extract_rows(payload)
    if not rows:
        return pd.DataFrame(columns=OHLCV_COLUMNS)
    df = pd.DataFrame(rows)
    missing = {"timestamp", "open", "high", "low", "close", "volume"} - set(df.columns)
    if missing:
        raise ValueError("candles rows missing required keys")
    out = pd.DataFrame(
        {
            "timestamp": pd.to_datetime(df["timestamp"], utc=True).dt.floor("D"),
            **{c: pd.to_numeric(df[c]).astype("float64") for c in ("open", "high", "low", "close", "volume")},
        }
    )
    sessions = out["timestamp"].map(lambda ts: equities_calendar.is_nyse_session(ts.date()))
    out = out[sessions].drop_duplicates(subset="timestamp", keep="last")
    out = out.sort_values("timestamp").reset_index(drop=True)
    out["source"] = SOURCE
    return out[OHLCV_COLUMNS]


# --- cache -------------------------------------------------------------------


CACHE_DIR = "equities"


def equity_cache_dir(symbol: str, root: str = CACHE_DIR) -> Path:
    # cache.CACHE_ROOT is read at call time so `isolated_cache` redirects it.
    # `root` lets the Hyperliquid fallback keep its own bars beside, never inside, the LSE ones.
    return cache.safe_cache_path(cache.CACHE_ROOT, root, symbol)


def equity_parquet_path(symbol: str, timeframe: str, root: str = CACHE_DIR) -> Path:
    return cache.safe_cache_path(cache.CACHE_ROOT, root, symbol, f"{timeframe}.parquet")


def _sidecar_path(symbol: str, timeframe: str, root: str = CACHE_DIR) -> Path:
    return cache.safe_cache_path(cache.CACHE_ROOT, root, symbol, f"{timeframe}.meta.json")


def _write_cache(symbol: str, timeframe: str, df: pd.DataFrame, fetched_at: pd.Timestamp,
                 root: str = CACHE_DIR, attrs: dict | None = None) -> None:
    path = equity_parquet_path(symbol, timeframe, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    tagged = df.copy()
    tagged.attrs = dict(PARQUET_ATTRS if attrs is None else attrs)
    identity = uuid4().hex
    tagged.attrs["frame_identity"] = identity
    cache._atomic_to_parquet(tagged, path)
    sidecar = _sidecar_path(symbol, timeframe, root)
    fd, tmp = tempfile.mkstemp(dir=sidecar.parent, prefix=f".{sidecar.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as fh:
            json.dump({"fetched_at": fetched_at.isoformat(), "schema": SIDECAR_SCHEMA, "frame_identity": identity}, fh)
            fh.flush()
            os.fsync(fh.fileno())
        cache._replace_atomic(tmp, sidecar)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def read_cache_pair(symbol: str, timeframe: str, root: str = CACHE_DIR):
    """Prices survive metadata loss, but fetch quality never becomes fabricated."""
    try:
        df = pd.read_parquet(equity_parquet_path(symbol, timeframe, root))
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
        if df["timestamp"].isna().any():
            raise ValueError("invalid-candle-time")
        for column in ("open", "high", "low", "close", "volume"):
            values = pd.to_numeric(df[column], errors="raise")
            if values.isna().any() or values.isin([float("inf"), -float("inf")]).any():
                raise ValueError("invalid-candle-value")
            df[column] = values
        frame_identity = df.attrs.get("frame_identity")
        df = df[OHLCV_COLUMNS]
    except Exception:
        return None, None
    try:
        meta = json.loads(_sidecar_path(symbol, timeframe, root).read_text())
        if meta.get("schema") != SIDECAR_SCHEMA or not frame_identity or meta.get("frame_identity") != frame_identity:
            raise ValueError("cache-metadata-inconsistent")
        at = pd.Timestamp(meta["fetched_at"]).tz_convert("UTC")
        if pd.isna(at):
            raise ValueError("unknown-fetch-time")
    except Exception:
        at = None
    return df, at


def _read_cache(symbol: str, timeframe: str, root: str = CACHE_DIR) -> pd.DataFrame | None:
    return read_cache_pair(symbol, timeframe, root)[0]


def _fetched_at(symbol: str, timeframe: str, root: str = CACHE_DIR) -> pd.Timestamp | None:
    return read_cache_pair(symbol, timeframe, root)[1]


def cached_fetched_at(symbol: str, timeframe: str = "1d") -> pd.Timestamp | None:
    """Public: when the cached `symbol`/`timeframe` was fetched (None: no or unreadable sidecar)."""
    return _fetched_at(symbol, timeframe)


def _is_fresh(symbol: str, timeframe: str, now: pd.Timestamp) -> bool:
    fetched = _fetched_at(symbol, timeframe)
    if fetched is None or not equity_parquet_path(symbol, timeframe).exists():
        return False
    return pd.Timedelta(0) <= now - fetched < pd.Timedelta(seconds=FRESH_TTL_SECONDS)


# --- network -----------------------------------------------------------------


def _request_daily(symbol: str, key: str, now: pd.Timestamp, transport) -> tuple[pd.DataFrame | None, Status, Reason]:
    params = {
        "symbol": symbol,
        "timeframe": "1d",
        "start": (now - pd.Timedelta(days=DAILY_HISTORY_DAYS)).date().isoformat(),
        "limit": MAX_ROWS_PER_REQUEST,
        "order": "asc",
    }
    try:
        with httpx.Client(transport=transport, timeout=TIMEOUT) as client:
            resp = client.get(
                BASE_URL + CANDLES_PATH,
                params=params,
                headers={AUTH_HEADER: key},
                timeout=TIMEOUT,
            )
    except httpx.TimeoutException:
        return None, "unavailable", "timeout"
    except httpx.HTTPError:
        return None, "unavailable", "network-error"
    except Exception:
        return None, "unavailable", "network-error"

    code = resp.status_code
    if code == 404:
        return None, "bad_symbol", "unknown-ticker"
    if code in (401, 403):
        return None, "unavailable", "auth-rejected"
    if code == 429:
        return None, "unavailable", "rate-limited"
    if code != 200:
        return None, "unavailable", "http-error"
    try:
        df = parse_candles(resp.json())
    except Exception:
        return None, "unavailable", "bad-payload"
    if df.empty:
        return None, "unavailable", "no-data"
    return df, "ok", "fetched"


def _with_cached(symbol: str, timeframe: str, status: Status, reason: Reason) -> EquityOhlcvResult:
    """A failure result that still serves any cached bars (as `stale`)."""
    cached = _read_cache(symbol, timeframe)
    if status == "unavailable" and cached is not None and not cached.empty and reason != "missing-key":
        status = "stale"
    df = cached if cached is not None else pd.DataFrame(columns=OHLCV_COLUMNS)
    return EquityOhlcvResult(symbol, timeframe, df, status, reason)


def fetch_equity_ohlcv(symbol: str, timeframe: str, transport=None, now=None) -> EquityOhlcvResult:
    """Daily (`1d`) or Monday-anchored weekly (`1w`) bars for one US equity.

    Serves the cache when its `fetched_at` sidecar is under 6 h old; otherwise
    one GET for ~7 years of daily bars. `1w` is always derived from the daily
    bars with `ccxt_adapter._derive_weekly_from_daily`. Never raises.
    """
    ticker = symbol.strip().upper() if isinstance(symbol, str) else ""
    empty = pd.DataFrame(columns=OHLCV_COLUMNS)
    if timeframe not in ("1d", "1w"):
        return EquityOhlcvResult(ticker, timeframe, empty, "unavailable", "unsupported-timeframe")
    if not TICKER_RE.match(ticker):
        return EquityOhlcvResult(ticker, timeframe, empty, "bad_symbol", "invalid-ticker")
    now = _now() if now is None else pd.Timestamp(now)
    now = now.tz_localize("UTC") if now.tzinfo is None else now.tz_convert("UTC")

    if _is_fresh(ticker, timeframe, now):
        cached = _read_cache(ticker, timeframe)
        if cached is not None:
            return _finish(ticker, timeframe, cached, now, "fresh-cache")

    key = os.environ.get("LSE_API_KEY")
    if not key:
        return _with_cached(ticker, timeframe, "unavailable", "missing-key")

    daily, status, reason = _request_daily(ticker, key, now, transport)
    if daily is None:
        return _with_cached(ticker, timeframe, status, reason)
    daily = audited_daily(ticker, daily, now)
    if daily is None:
        return _with_cached(ticker, timeframe, "unavailable", "bad-payload")

    weekly = _publish_daily(ticker, daily, now)
    return _finish(ticker, timeframe, daily if timeframe == "1d" else weekly, now, reason)


def _finish(symbol: str, timeframe: str, df: pd.DataFrame, now: pd.Timestamp, reason: Reason) -> EquityOhlcvResult:
    if df.empty:
        return EquityOhlcvResult(symbol, timeframe, df, "unavailable", "no-data")
    # Weekly bars are judged on the newest daily bar they contain (label is the
    # Monday open), so use the daily leg's freshness rule on the last open + 4d.
    newest = df["timestamp"].iloc[-1] + (pd.Timedelta(days=4) if timeframe == "1w" else pd.Timedelta(0))
    if now - newest > STALE_AFTER:
        return EquityOhlcvResult(symbol, timeframe, df, "stale", "newest-bar-old")
    return EquityOhlcvResult(symbol, timeframe, df, "ok", reason)


def audited_daily(ticker, daily, now, *, provider=SOURCE, root=CACHE_DIR, subsource=None):
    """Step R (R1): the daily bars that may be written, or None when the audit refuses the batch.

    The feed sends its full history and overwrites the stored file, so a malformed newest bar refuses the batch and an
    older one is replaced by its stored row (the writer would otherwise erase a good value). A row without a volume is
    refused: one empty volume makes the whole stored file unreadable (A20)."""
    from api.data.reliability import audit

    stored, _ = read_cache_pair(ticker, "1d", root)
    verdict = audit.audit_batch(
        "equities_bars",
        daily,
        audit.AuditContext(
            provider=provider,
            subsource_id=subsource or f"{ticker}/{provider}/1d",
            now_utc=now,
            history=stored,
            timeframe="1d",
            full_history=True,
        ),
    )
    if verdict.verdict == "quarantine":
        return None
    return verdict.accepted


def _publish_daily(ticker, daily, now):
    # Local import avoids a provider import cycle; acquisition finishes before locking.
    from api.data.equities_hyperliquid import ticker_lock
    weekly = _derive_weekly_from_daily(daily, SOURCE)
    attrs = dict(PARQUET_ATTRS, batch_identity=uuid4().hex)
    with ticker_lock(ticker):
        _write_cache(ticker, "1d", daily, now, attrs=attrs)
        _write_cache(ticker, "1w", weekly, now, attrs=attrs)
    return weekly


# --- S9A: cache-only read and forced refresh ----------------------------------

from api.data.freshness import as_utc  # noqa: E402  (S9A: added, no existing line changed)


# Tickers the provider answered 404 for. A cache-only read has nothing for
# them and would call it an outage; this keeps the real reason. In-process
# only: the next refresh re-establishes it.
_known_bad_tickers: set[str] = set()


def read_cached_equity(symbol: str, timeframe: str, now=None) -> tuple[EquityOhlcvResult, pd.Timestamp | None]:
    """The cached bars and their sidecar `fetched_at`, never the network.

    Validates like `fetch_equity_ohlcv` and never reads `LSE_API_KEY`. No
    cached file gives `unavailable/no-data`; a newest bar older than
    `STALE_AFTER` gives `stale/newest-bar-old`. The closed `Reason` has no
    cache-read value, so a served cache reports `fresh-cache` whatever its
    age; `fetched_at` (None when unknown) carries the real fetch time.
    Never raises.
    """
    ticker = symbol.strip().upper() if isinstance(symbol, str) else ""
    empty = pd.DataFrame(columns=OHLCV_COLUMNS)
    if timeframe not in ("1d", "1w"):
        return EquityOhlcvResult(ticker, timeframe, empty, "unavailable", "unsupported-timeframe"), None
    if not TICKER_RE.match(ticker):
        return EquityOhlcvResult(ticker, timeframe, empty, "bad_symbol", "invalid-ticker"), None
    now = as_utc(_now() if now is None else now)
    cached = _read_cache(ticker, timeframe)
    if cached is None or cached.empty:
        if ticker in _known_bad_tickers:
            return EquityOhlcvResult(ticker, timeframe, empty, "bad_symbol", "unknown-ticker"), None
        return EquityOhlcvResult(ticker, timeframe, empty, "unavailable", "no-data"), None
    return _finish(ticker, timeframe, cached, now, "fresh-cache"), _fetched_at(ticker, timeframe)


def refresh_equity(symbol: str, transport=None, now=None) -> EquityOhlcvResult:
    """`fetch_equity_ohlcv` for `1d` without its 6 h fresh-cache branch: one
    GET (when a key is set), then both `1d` and `1w` are written. Used by the
    manual refresh and the market-hours tick, which must fetch even within
    6 h of the last fetch. Closed reasons; never raises.
    """
    try:
        ticker = symbol.strip().upper() if isinstance(symbol, str) else ""
        empty = pd.DataFrame(columns=OHLCV_COLUMNS)
        if not TICKER_RE.match(ticker):
            return EquityOhlcvResult(ticker, "1d", empty, "bad_symbol", "invalid-ticker")
        now = as_utc(_now() if now is None else now)

        key = os.environ.get("LSE_API_KEY")
        if not key:
            return _with_cached(ticker, "1d", "unavailable", "missing-key")

        daily, status, reason = _request_daily(ticker, key, now, transport)
        if status == "bad_symbol":
            _known_bad_tickers.add(ticker)
        elif daily is not None:
            _known_bad_tickers.discard(ticker)
        if daily is None:
            return _with_cached(ticker, "1d", status, reason)
        daily = audited_daily(ticker, daily, now)
        if daily is None:
            return _with_cached(ticker, "1d", "unavailable", "bad-payload")

        _publish_daily(ticker, daily, now)
        return _finish(ticker, "1d", daily, now, reason)
    except Exception:
        return EquityOhlcvResult(
            symbol if isinstance(symbol, str) else "", "1d",
            pd.DataFrame(columns=OHLCV_COLUMNS), "unavailable", "network-error",
        )
