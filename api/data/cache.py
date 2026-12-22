"""DuckDB-over-Parquet cache layer.

Centralizes the DuckDB connection + Parquet path construction so no other
module hand-rolls a cache path (Component Details: `api/data/cache.py`
"centralizes the DuckDB connection + query helpers so no other module
hand-rolls a Parquet path").
"""
from __future__ import annotations

import json
import os
import stat
import tempfile
import threading
import time
from pathlib import Path
from typing import Literal

import duckdb
import pandas as pd

Timeframe = Literal["15m", "1h", "4h", "1d", "1w"]
TIMEFRAMES: tuple[Timeframe, ...] = ("15m", "1h", "4h", "1d", "1w")

# The cache root is overridable so a test run — notably the Playwright E2E,
# which needs a real API serving fixture data — can point the whole API at a
# throwaway tree instead of the developer's live market data.
#
# Read from the environment at import, which is when a uvicorn process starts
# and therefore when the E2E sets it. It remains a plain module attribute, so
# `monkeypatch.setattr(cache, "CACHE_ROOT", tmp_path)` (the `isolated_cache`
# fixture) keeps working, and every consumer reads it through a function
# (`ohlcv_path`, etc.) at call time rather than binding it as a default
# argument — the RFC-005 watchlist defect.
DEFAULT_CACHE_ROOT = Path(__file__).resolve().parent / "cache"
CACHE_ROOT = Path(os.environ["SCREENER_CACHE_ROOT"]) if os.environ.get("SCREENER_CACHE_ROOT") else DEFAULT_CACHE_ROOT
_CHECKOUT_ROOT = Path(__file__).resolve().parents[2]


def _same_path(a: Path, b: Path) -> bool:
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def _is_writable_dir_target(target: Path) -> bool:
    probe = target
    while not probe.exists():
        if probe.parent == probe:
            return False
        probe = probe.parent
    return probe.is_dir() and os.access(probe, os.W_OK | os.X_OK)


def _validate_external_root(raw_path: Path, *, label: str = "SCREENER_DATA_ROOT") -> Path:
    original = Path(raw_path).absolute()
    path = Path(os.path.abspath(original))
    if path.is_relative_to(_CHECKOUT_ROOT) or _CHECKOUT_ROOT.is_relative_to(path):
        raise ValueError(f"{label} must be outside repository checkout")
    for node in (original, *original.parents, path, *path.parents):
        try:
            info = node.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError(f"{label} path crosses a link or junction")
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError(f"{label} must be a regular directory")
    return path


def data_root() -> Path:
    """Resolve the unified external runtime data root.

    Precedence:
    1) Explicit/monkeypatched `CACHE_ROOT != DEFAULT_CACHE_ROOT` -> `CACHE_ROOT.parent`
       (so `isolated_cache` always wins over ambient `SCREENER_DATA_ROOT` env vars).
    2) `SCREENER_DATA_ROOT` env var (validated outside checkout, no symlink/junction).
    3) OS user-local default (`%LOCALAPPDATA%\\my_site\\data` on Windows;
       `/var/lib/my_site` on POSIX when writable, else `~/.local/share/my_site/data`).
    """
    if not _same_path(CACHE_ROOT, DEFAULT_CACHE_ROOT):
        return Path(os.path.abspath(CACHE_ROOT)).parent
    env_root = os.environ.get("SCREENER_DATA_ROOT")
    if env_root:
        return _validate_external_root(Path(env_root), label="SCREENER_DATA_ROOT")
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA")
        root = Path(base) if base else (Path.home() / ".local" / "share")
        return root / "my_site" / "data"
    var_lib = Path("/var/lib/my_site")
    if _is_writable_dir_target(var_lib):
        return var_lib
    return Path.home() / ".local" / "share" / "my_site" / "data"


SPLIT_ROOT_ERROR = (
    "REFUSING: SCREENER_DATA_ROOT is set but SCREENER_CACHE_ROOT is not, so stores that use cache.CACHE_ROOT "
    "would write inside the checkout while others read the data root. Set SCREENER_CACHE_ROOT="
    "the cache folder inside SCREENER_DATA_ROOT too (the deploy scripts set both)."
)


def split_roots() -> bool:
    """True when a hand-run would split its writes: SCREENER_DATA_ROOT is set, SCREENER_CACHE_ROOT is not, and
    `CACHE_ROOT` (read at import, used by most stores) is still the checkout default (21-12-26: an OI backfill
    read the venue list from the data root and wrote three hours of archive into the checkout cache)."""
    return (bool((os.environ.get("SCREENER_DATA_ROOT") or "").strip())
            and not (os.environ.get("SCREENER_CACHE_ROOT") or "").strip()
            and _same_path(CACHE_ROOT, DEFAULT_CACHE_ROOT))


def require_single_root() -> None:
    """Exit with SPLIT_ROOT_ERROR on stderr (exit code 1) when `split_roots()`; hand-run writer scripts call this
    first, also for --dry-run, so the misconfiguration surfaces before any real run."""
    if split_roots():
        raise SystemExit(SPLIT_ROOT_ERROR)


def cache_root() -> Path:
    """Resolve the active cache directory at call time."""
    if not _same_path(CACHE_ROOT, DEFAULT_CACHE_ROOT):
        return CACHE_ROOT
    env_cache = os.environ.get("SCREENER_CACHE_ROOT")
    if env_cache:
        return Path(env_cache)
    if os.environ.get("SCREENER_DATA_ROOT"):
        return data_root() / "cache"
    return CACHE_ROOT


def safe_cache_path(root: Path, *parts: str | Path) -> Path:
    """Build a cache path only from single components contained by `root`."""
    base = root.resolve(strict=False)
    components: list[str] = []
    for part in parts:
        text = os.fspath(part)
        if (not text or text in (".", "..") or "\x00" in text
                or "/" in text or "\\" in text or Path(text).is_absolute()):
            raise ValueError("unsafe cache path component")
        components.append(text)
    target = base.joinpath(*components)
    if not target.resolve(strict=False).is_relative_to(base):
        raise ValueError("cache path outside root")
    return target

OHLCV_COLUMNS = ["timestamp", "open", "high", "low", "close", "volume", "source"]

# --------------------------------------------------------------------------
# Every read goes through `_connect()`, never a bare DuckDB connection.
#
# Why (ADR-6, 19-09-26): `_raw_to_df` builds timestamps in UTC, but DuckDB
# converts a TIMESTAMP WITH TIME ZONE to the *session* timezone on read, and
# that defaults to the machine's local zone. On a Europe/Brussels machine every
# cached series came back as `datetime64[us, Europe/Brussels]`: daily bars read
# as 01:00 or 02:00 instead of 00:00, and `resample("W-MON")` anchored on
# Brussels midnight — 22:00 UTC in summer, 23:00 UTC in winter. Weekly bars
# were labelled Monday locally and Sunday in UTC, and the anchor shifted by an
# hour across each DST transition (one week a year is then 167 or 169 hours).
#
# The consequence was worse than the offset itself: the meaning of the cached
# data depended on the timezone of whoever ran the code. Two machines reading
# the same Parquet files got different weeks. Pinning the session to UTC makes
# the read boundary timezone-independent.
#
# This was found only after ADR-5's 13 golden-value tests were green: they call
# `_derive_weekly_from_daily` directly on UTC fixtures and never cross the
# Parquet/DuckDB boundary where the conversion happens. See
# `api/tests/data/test_cache_timezone.py`, which does cross it.
# --------------------------------------------------------------------------
# Reuse the in-memory connection per worker thread without sharing it across
# concurrent threads; each query still resolves its Parquet path.
_CONNECTIONS = threading.local()


def _connect():
    """Return the calling thread's in-memory DuckDB connection, pinned to UTC."""
    conn = getattr(_CONNECTIONS, "connection", None)
    if conn is None:
        conn = duckdb.connect()
        conn.execute("SET TimeZone='UTC'")
        # Files here are rewritten in place (temp file + rename). DuckDB 1.5's external file cache can serve the
        # bytes of an earlier version of such a file under load (TProtocolException: Invalid data, or stale rows).
        conn.execute("SET enable_external_file_cache=false")
        _CONNECTIONS.connection = conn
    return conn


def _as_utc(df: pd.DataFrame, column: str = "timestamp") -> pd.DataFrame:
    """Re-assert the UTC contract in pandas as well as in DuckDB.

    `_connect()` should already have handled it. Doing it again means a future
    DuckDB that ignores or renames the setting degrades to a no-op here rather
    than to silently local timestamps.
    """
    if column in df.columns and len(df):
        df[column] = pd.to_datetime(df[column], utc=True)
    return df


def _replace_atomic(tmp: str | Path, path: Path) -> None:
    """Atomically replace `path` with `tmp`; on Windows retry briefly while a concurrent reader closes its handle."""
    if os.name != "nt":
        os.replace(tmp, path)  # codeql[py/path-injection] - path is constrained by cache helper callers
        return
    for attempt in range(12):
        try:
            os.replace(tmp, path)  # codeql[py/path-injection] - path is constrained by cache helper callers
            return
        except PermissionError:
            if attempt == 11:
                raise
            time.sleep(0.01 * (attempt + 1))


def _atomic_to_parquet(df: pd.DataFrame, path: Path, *, schema=None) -> None:
    """Write `df` as parquet to `path` all-or-nothing (index dropped).

    The frame goes to a uniquely named temp file in the same directory
    (`.{name}.<random>.tmp`, so no `*.parquet` glob ever matches it), is
    flushed and fsynced, and only then renamed over the target with
    `os.replace` — an atomic rename on the same filesystem. An interrupted
    write therefore leaves the previous file intact. On any exception the
    temp file is removed and the error re-raised.

    The new file copies the existing target's permission bits, or gets 0o644
    for a first write (mkstemp itself creates 0o600).
    """
    fd, tmp = tempfile.mkstemp(  # codeql[py/path-injection] - path is constrained by cache helper callers
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "wb") as fh:
            kw = {"schema": schema} if schema is not None else {}
            df.to_parquet(fh, index=False, **kw)
            fh.flush()
            os.fsync(fh.fileno())
        try:
            mode = os.stat(path).st_mode & 0o7777  # codeql[py/path-injection] - path is constrained by cache helper callers
        except FileNotFoundError:
            mode = 0o644
        os.chmod(tmp, mode)  # codeql[py/path-injection] - tmp is created in the destination directory
        _replace_atomic(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def parquet_bytes(table) -> bytes:
    """A pyarrow table as Parquet bytes in memory (Timetable v2 Slice 6, frozen 5.6): fixed compression and options
    so the same table gives the same bytes under the pinned pyarrow; nothing is written to the store."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    sink = pa.BufferOutputStream()
    pq.write_table(table, sink, compression="zstd", compression_level=3, use_dictionary=False,
                   write_statistics=False, version="2.6", data_page_version="1.0", store_schema=False)
    return sink.getvalue().to_pybytes()


def bootstrap_cache_dirs() -> None:
    """Create the cache/ directory tree if it doesn't exist yet."""
    root = cache_root()
    for sub in ("ohlcv", "liquidity", "liqtide", "legs", "narrative", "pairs", "perp"):
        (root / sub).mkdir(parents=True, exist_ok=True)


def ohlcv_path(symbol: str, timeframe: Timeframe) -> Path:
    return safe_cache_path(cache_root(), "ohlcv", symbol.upper(), f"{timeframe}.parquet")


def read_ohlcv(symbol: str, timeframe: Timeframe) -> pd.DataFrame:
    """Read cached OHLCV bars for one (symbol, timeframe). Empty df if no cache yet."""
    path = ohlcv_path(symbol, timeframe)
    if not path.exists():
        return pd.DataFrame(columns=OHLCV_COLUMNS)
    df = _connect().execute(
        "SELECT * FROM read_parquet(?) ORDER BY timestamp", [path.as_posix()]
    ).df()
    return _as_utc(df)


def ohlcv_meta_path(symbol: str, timeframe: Timeframe) -> Path:
    """`fetched_at` sidecar for one (symbol, timeframe) (T32 / S1, B1)."""
    return safe_cache_path(cache_root(), "ohlcv", symbol.upper(), f"{timeframe}.meta.json")


def _atomic_write_bytes(data: bytes, path: Path) -> None:
    """Same all-or-nothing discipline as `_atomic_to_parquet`, for a small
    file whose bytes are already built: unique temp in the same directory,
    fsync, `os.replace`, temp removed on any exception. Written 0o644."""
    fd, tmp = tempfile.mkstemp(  # codeql[py/path-injection] - path is constrained by cache helper callers
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, 0o644)  # codeql[py/path-injection] - tmp is created in the destination directory
        _replace_atomic(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _atomic_write_json(obj: dict, path: Path) -> None:
    """Compact JSON through `_atomic_write_bytes`."""
    _atomic_write_bytes(json.dumps(obj, separators=(",", ":")).encode("utf-8"), path)


def write_ohlcv(
    symbol: str,
    timeframe: Timeframe,
    df: pd.DataFrame,
    *,
    retain_bars: int | None = None,
    fetched_at: pd.Timestamp | None = None,
) -> None:
    """Write (overwrite) the full cached OHLCV series for one (symbol, timeframe).

    `retain_bars` keeps only the newest N bars after sort/dedupe (B2; the
    adapter passes it for 15m/1h/4h). The parquet is written first, then the
    `fetched_at` sidecar (default: now), so a crash between the two leaves
    the sidecar OLDER than the data: an extra refetch, never a missed one.
    """
    path = ohlcv_path(symbol, timeframe)
    path.parent.mkdir(parents=True, exist_ok=True)
    out = df.sort_values("timestamp").drop_duplicates(subset="timestamp", keep="last")
    if retain_bars is not None:
        out = out.tail(retain_bars)
    out = out[OHLCV_COLUMNS]
    _atomic_to_parquet(out, path)
    stamp = pd.Timestamp.now(tz="UTC") if fetched_at is None else pd.Timestamp(fetched_at)
    stamp = stamp.tz_localize("UTC") if stamp.tzinfo is None else stamp.tz_convert("UTC")
    _atomic_write_json(
        {"fetched_at": stamp.strftime("%Y-%m-%dT%H:%M:%S.%fZ").replace(".000000Z", "Z"), "schema": 1},
        ohlcv_meta_path(symbol, timeframe),
    )


def read_fetched_at(symbol: str, timeframe: Timeframe) -> pd.Timestamp | None:
    """When this (symbol, timeframe) was last fetched: the sidecar, else the
    parquet's mtime (caches written before the sidecar existed; no migration),
    else None (nothing cached)."""
    try:
        meta = json.loads(ohlcv_meta_path(symbol, timeframe).read_text(encoding="utf-8"))
        return pd.Timestamp(meta["fetched_at"]).tz_convert("UTC")
    except (OSError, ValueError, KeyError, TypeError):
        pass
    try:
        mtime = os.stat(ohlcv_path(symbol, timeframe)).st_mtime
    except OSError:
        return None
    return pd.Timestamp(mtime, unit="s", tz="UTC")


def ohlcv_bar_count(symbol: str, timeframe: Timeframe) -> int:
    path = ohlcv_path(symbol, timeframe)
    if not path.exists():
        return 0
    result = _connect().sql(
        f"SELECT COUNT(*) AS n FROM read_parquet('{path.as_posix()}')"
    ).df()
    return int(result["n"].iloc[0])


def ohlcv_last_refresh(symbol: str, timeframe: Timeframe) -> pd.Timestamp | None:
    path = ohlcv_path(symbol, timeframe)
    if not path.exists():
        return None
    result = _connect().sql(
        f"SELECT MAX(timestamp) AS last_ts FROM read_parquet('{path.as_posix()}')"
    ).df()
    val = result["last_ts"].iloc[0]
    if pd.isna(val):
        return None
    # Always tz-aware UTC — callers compare it against `pd.Timestamp.now(tz="UTC")`.
    stamp = pd.Timestamp(val)
    return stamp.tz_localize("UTC") if stamp.tzinfo is None else stamp.tz_convert("UTC")



def ohlcv_footer_stats(symbol: str, timeframe: Timeframe) -> tuple[int, pd.Timestamp | None]:
    """(bar count, last bar timestamp UTC) read from the Parquet footer — no data scan.

    Pair-screener RFC-003 (Stage 0 decision D-5): the staleness check runs on
    every request, and `ohlcv_bar_count` + `ohlcv_last_refresh` open two DuckDB
    connections per coin (~2.6 s for 18 coins). The footer answers both from
    metadata in a few ms. Same results as those two helpers; `(0, None)` when
    no cache file exists. A file whose `timestamp` column carries no min/max
    statistics falls back to the two existing helpers (slow but correct).
    """
    import pyarrow.parquet as pq

    path = ohlcv_path(symbol, timeframe)
    if not path.exists():
        return 0, None
    md = pq.ParquetFile(path).metadata
    if md.num_rows == 0:
        return 0, None
    names = md.schema.names
    col = names.index("timestamp") if "timestamp" in names else None
    last = None
    for i in range(md.num_row_groups):
        stats = md.row_group(i).column(col).statistics if col is not None else None
        if stats is None or not stats.has_min_max:
            return ohlcv_bar_count(symbol, timeframe), ohlcv_last_refresh(symbol, timeframe)
        last = stats.max if last is None else max(last, stats.max)
    stamp = pd.Timestamp(last)
    stamp = stamp.tz_localize("UTC") if stamp.tzinfo is None else stamp.tz_convert("UTC")
    return int(md.num_rows), stamp


def ohlcv_footer_stats_many(
    symbols: list[str], timeframe: Timeframe
) -> dict[str, tuple[int, pd.Timestamp | None]]:
    """`ohlcv_footer_stats` for several symbols, keyed by the symbol as given."""
    return {s: ohlcv_footer_stats(s, timeframe) for s in symbols}


# --- Pair screener (cointegration-screener RFC-003) -----------------------
#
# Precomputed results written only by `api/scripts/compute_pairs.py`, read
# only by `api/routers/pairs.py`. Built from CACHE_ROOT at call time.

def pairs_results_path() -> Path:
    return cache_root() / "pairs" / "results.parquet"


def pairs_provenance_path() -> Path:
    return cache_root() / "pairs" / "provenance.json"


def pairs_spreads_dir() -> Path:
    return cache_root() / "pairs" / "spreads"


def pairs_spread_path(symbol_a: str, symbol_b: str) -> Path:
    return pairs_spreads_dir() / f"{symbol_a.upper()}_{symbol_b.upper()}.parquet"

# --- RFC-002: LiqTide append-only archive (Standing Rule 8) ---------------
#
# One immutable file per date, never overwritten once written — LiqTide's
# own history is not otherwise recoverable if the (self-described beta)
# endpoint changes or disappears. Contrast `write_ohlcv` above, which
# overwrites the whole series every refresh: OHLCV bars are re-fetchable
# from the exchange forever, a LiqTide day's payload is not.


def liqtide_payload_path(date: str) -> Path:
    return cache_root() / "liqtide" / f"{date}.parquet"


def write_liqtide_payload(date: str, row_df: pd.DataFrame) -> None:
    path = liqtide_payload_path(date)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        _atomic_to_parquet(row_df, path)


def read_liqtide_history() -> pd.DataFrame:
    """Read every archived daily LiqTide payload, sorted by date. Empty
    (columnless) df if nothing has been archived yet.
    """
    liqtide_dir = cache_root() / "liqtide"
    if not liqtide_dir.exists() or not any(liqtide_dir.glob("*.parquet")):
        return pd.DataFrame()
    # union_by_name: rows archived before 24-09-26 lack the additive
    # `tide_value`/`tide_label` columns (RFC-001, regime dashboard). Without
    # it DuckDB rejects the schema mismatch; with it, old rows read those
    # columns as NULL — absent, never a fabricated value.
    return _connect().sql(
        f"SELECT * FROM read_parquet('{(liqtide_dir / '*.parquet').as_posix()}', union_by_name=true) ORDER BY date"
    ).df()


# --- Regime dashboard RFC-001: raw LiqTide payload archive + history backfill
#
# The parquet row above keeps only the flattened fields the composites read.
# The upstream JSON also carries the six signed component impulses, their
# weights, the 0-100 `value`, the label, `signals` and thinned history series
# — none recoverable after the day passes. Each fresh payload is therefore
# also kept verbatim, append-only, one file per `generated_utc` date.
#
# Both live in SUBFOLDERS of `liqtide/` on purpose: `read_liqtide_history`
# globs `liqtide/*.parquet`, so a backfill parquet placed next to the daily
# rows would be unioned into them as if it were a day's payload. The
# `.gitignore` carve-out (`!api/data/cache/liqtide/`) tracks both subfolders.


def liqtide_raw_path(date: str) -> Path:
    return cache_root() / "liqtide" / "raw" / f"{date}.json"


def write_liqtide_raw(date: str, raw: dict) -> bool:
    """Write one day's upstream JSON verbatim. Append-only: returns False and
    writes nothing when that date is already archived."""
    path = liqtide_raw_path(date)
    if path.exists():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    _atomic_write_bytes(json.dumps(raw, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), path)
    return True


def read_liqtide_raw(date: str) -> dict | None:
    path = liqtide_raw_path(date)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def list_liqtide_raw_dates() -> list[str]:
    raw_dir = cache_root() / "liqtide" / "raw"
    if not raw_dir.exists():
        return []
    return sorted(p.stem for p in raw_dir.glob("*.json"))


def liqtide_backfill_path(date: str) -> Path:
    return cache_root() / "liqtide" / "backfill" / f"{date}.parquet"


def write_liqtide_backfill(date: str, df: pd.DataFrame) -> None:
    """Long-format history (`series_key, date, value`) extracted from one raw
    payload. Re-running for the same source date rewrites the same content."""
    path = liqtide_backfill_path(date)
    path.parent.mkdir(parents=True, exist_ok=True)
    _atomic_to_parquet(df, path)


# --- RFC-002: macro-liquidity input series (FRED, DefiLlama) --------------
#
# Full overwrite-per-refresh cache, one file per series id — these
# providers are themselves the durable primary archive (decades of FRED
# history; DefiLlama's own aggregate series back to 2017), not a derived
# composite that could disappear, so (unlike LiqTide above) there is
# nothing to lose by overwriting on every successful refresh.


def liquidity_series_path(series_id: str) -> Path:
    return cache_root() / "liquidity" / f"{series_id}.parquet"


def read_liquidity_series(series_id: str) -> pd.DataFrame:
    path = liquidity_series_path(series_id)
    if not path.exists():
        return pd.DataFrame(columns=["date", "value"])
    return _connect().sql(
        f"SELECT * FROM read_parquet('{path.as_posix()}') ORDER BY date"
    ).df()


def write_liquidity_series(series_id: str, df: pd.DataFrame) -> None:
    path = liquidity_series_path(series_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    out = df.sort_values("date").drop_duplicates(subset="date", keep="last")
    _atomic_to_parquet(out[["date", "value"]], path)


def liquidity_series_age_seconds(series_id: str) -> float | None:
    """Seconds since this series' cache file was last written, or None if it
    has never been cached. FRED/DefiLlama publish at most daily, so
    `fred_adapter`/`defillama_adapter` use this to skip a live re-fetch
    (which re-downloads each series' FULL history, not just the tail) when
    the cache is still within their TTL (Standing Rule 4: "cache by
    default... only fetch the tail" — re-fetching everything on every
    request is exactly what that rule exists to prevent).
    """
    path = liquidity_series_path(series_id)
    if not path.exists():
        return None
    return time.time() - path.stat().st_mtime


# --- RFC-003: narrative proxy series (pytrends/reddit/coingecko) ----------
#
# One file per (source, category_id) pair, full overwrite-per-refresh (like
# the RFC-002 liquidity-series cache above, deduplicated on date) — these
# are today's-snapshot proxy reads accumulated day by day into a durable
# local history, not a once-per-day irrecoverable archive like LiqTide, so
# there is nothing to lose by overwriting the combined series on every
# write. Schema matches Database/Storage Schema's `cache/narrative/{source}/
# {category}.parquet`: `date, raw_value, normalized_value, source_status`.

NARRATIVE_COLUMNS = ["date", "raw_value", "normalized_value", "source_status"]


def narrative_series_path(source: str, category_id: str) -> Path:
    return cache_root() / "narrative" / source / f"{category_id}.parquet"


def read_narrative_series(source: str, category_id: str) -> pd.DataFrame:
    path = narrative_series_path(source, category_id)
    if not path.exists():
        return pd.DataFrame(columns=NARRATIVE_COLUMNS)
    return _connect().sql(
        f"SELECT * FROM read_parquet('{path.as_posix()}') ORDER BY date"
    ).df()


def write_narrative_point(source: str, category_id: str, date: str, raw_value: float, source_status: str = "fresh") -> None:
    """Write (dedup-on-date) today's raw proxy value for (source,
    category_id). A same-day re-fetch replaces, never double-counts.
    """
    path = narrative_series_path(source, category_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = read_narrative_series(source, category_id)
    new_row = pd.DataFrame([{
        "date": date, "raw_value": raw_value, "normalized_value": None, "source_status": source_status,
    }])
    combined = pd.concat([existing, new_row], ignore_index=True) if not existing.empty else new_row
    combined = combined.sort_values("date").drop_duplicates(subset="date", keep="last")
    _atomic_to_parquet(combined[NARRATIVE_COLUMNS], path)


# --- RFC-003: CoinGecko trending snapshot (item 49) ------------------------
#
# Trending is a live "right now" snapshot, not a per-day archive the way
# LiqTide is — cached under one fixed key, overwritten on every successful
# fetch. Per-category counts derived from this snapshot are what actually
# feed the narrative cache above (via write_narrative_point), not this
# snapshot file itself.


def trending_snapshot_path() -> Path:
    return cache_root() / "narrative" / "coingecko_trending.parquet"


def write_trending_snapshot(date: str, symbols: list[str]) -> None:
    path = trending_snapshot_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    _atomic_to_parquet(pd.DataFrame([{"date": date, "symbols": ",".join(symbols)}]), path)


def read_trending_snapshot() -> tuple[str, list[str]] | None:
    path = trending_snapshot_path()
    if not path.exists():
        return None
    df = _connect().sql(f"SELECT * FROM read_parquet('{path.as_posix()}')").df()
    if df.empty:
        return None
    row = df.iloc[0]
    symbols = row["symbols"].split(",") if row["symbols"] else []
    return row["date"], symbols


# --- Narrative dashboard RFC-2: exchange (Hyperliquid) attention -----------
#
# Two stores, both append-only / forward-written (ADR-6, decision D2):
#   cache/narrative/exchange/markets/{YYYY-MM-DD}.json  daily active-perp list
#   cache/narrative/exchange/{category_id}.parquet      daily per-category row
# Neither is ever overwritten for a date that already exists — a second run
# on the same UTC day is a no-op, so the first observation of a day stands.
# Display-only: nothing here feeds trigger.compute_trigger or /categories.

EXCHANGE_SERIES_COLUMNS = [
    "date",
    "volume_share",
    "volume_status",
    "volume_reason",
    "new_listing_count",
    "listing_status",
    "listing_reason",
    "baseline_date",
]


def exchange_market_snapshot_path(date: str) -> Path:
    return cache_root() / "narrative" / "exchange" / "markets" / f"{date}.json"


def write_exchange_market_snapshot(date: str, names: list[str]) -> bool:
    """Archive one UTC day's active-perp name list. Append-only: returns False
    and writes nothing when that date already exists."""
    path = exchange_market_snapshot_path(date)
    if path.exists():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    _atomic_write_bytes(json.dumps(sorted(set(names)), ensure_ascii=False).encode("utf-8"), path)
    return True


def read_exchange_market_snapshot(date: str) -> list[str] | None:
    path = exchange_market_snapshot_path(date)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def list_exchange_market_snapshot_dates() -> list[str]:
    snap_dir = cache_root() / "narrative" / "exchange" / "markets"
    if not snap_dir.exists():
        return []
    return sorted(p.stem for p in snap_dir.glob("*.json"))


def exchange_series_path(category_id: str) -> Path:
    return cache_root() / "narrative" / "exchange" / f"{category_id}.parquet"


def read_exchange_series(category_id: str) -> pd.DataFrame:
    path = exchange_series_path(category_id)
    if not path.exists():
        return pd.DataFrame(columns=EXCHANGE_SERIES_COLUMNS)
    return _connect().sql(
        f"SELECT * FROM read_parquet('{path.as_posix()}') ORDER BY date"
    ).df()


def write_exchange_point(category_id: str, row: dict) -> bool:
    """Append one day's exchange-attention row for `category_id`.

    Forward-written and append-only: returns False (writes nothing) if the
    row's date is already present. Missing values are stored as nulls, never
    zero-filled.
    """
    date = row["date"]
    existing = read_exchange_series(category_id)
    if not existing.empty and (existing["date"].astype(str) == date).any():
        return False
    path = exchange_series_path(category_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    new_row = pd.DataFrame([{col: row.get(col) for col in EXCHANGE_SERIES_COLUMNS}])
    new_row = new_row.astype({
        "date": "string", "volume_share": "float64", "volume_status": "string",
        "volume_reason": "string", "new_listing_count": "Int64", "listing_status": "string",
        "listing_reason": "string", "baseline_date": "string",
    })
    if existing.empty:
        combined = new_row
    else:
        existing = existing.astype(new_row.dtypes.to_dict())
        combined = pd.concat([existing, new_row], ignore_index=True)
    combined = combined.sort_values("date", kind="stable")
    _atomic_to_parquet(combined[EXCHANGE_SERIES_COLUMNS], path)
    return True


# --------------------------------------------------------------------------
# On-chain growth archive (chain-growth RFC-3). One Parquet file per
# (source, chain_id, metric). Providers return full history each night, so a
# write is a merge with a revision window, not a single-point append:
#   - new dates are inserted;
#   - dates inside the window whose value changed are replaced, marked
#     revised=True, and the old value kept in previous_value;
#   - older dates are never overwritten (a change there is counted as drift);
#   - nothing is ever deleted;
#   - the file is rewritten only when something was inserted or revised, so
#     no-change nights produce no git diff.
# --------------------------------------------------------------------------
ONCHAIN_COLUMNS = ["date", "value", "first_seen_utc", "as_of_utc", "revised", "previous_value"]
ONCHAIN_REVISION_WINDOW_DAYS = 14
_ONCHAIN_DTYPES = {
    "date": "string", "value": "float64", "first_seen_utc": "string",
    "as_of_utc": "string", "revised": "bool", "previous_value": "float64",
}


class OnchainMergeResult:
    __slots__ = ("inserted", "revised", "unchanged", "out_of_window_drift", "dropped_future", "wrote_file", "rows")

    def __init__(self) -> None:
        self.inserted = 0
        self.revised = 0
        self.unchanged = 0
        self.out_of_window_drift = 0
        self.dropped_future = 0
        self.wrote_file = False
        self.rows = 0

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return (f"OnchainMergeResult(inserted={self.inserted}, revised={self.revised}, "
                f"unchanged={self.unchanged}, drift={self.out_of_window_drift}, "
                f"dropped_future={self.dropped_future}, wrote_file={self.wrote_file}, rows={self.rows})")


def onchain_series_path(source: str, chain_id: str, metric: str) -> Path:
    return safe_cache_path(cache_root(), "onchain", source, chain_id, f"{metric}.parquet")


def _empty_onchain_frame() -> pd.DataFrame:
    return pd.DataFrame({c: pd.Series(dtype=t) for c, t in _ONCHAIN_DTYPES.items()})[ONCHAIN_COLUMNS]


def read_onchain_series(source: str, chain_id: str, metric: str) -> pd.DataFrame:
    """Stored series sorted by date; an empty frame with ONCHAIN_COLUMNS if absent."""
    path = onchain_series_path(source, chain_id, metric)
    if not path.exists():
        return _empty_onchain_frame()
    df = _connect().execute(
        "SELECT * FROM read_parquet(?) ORDER BY date", [path.as_posix()]
    ).df()
    return df[ONCHAIN_COLUMNS].astype(_ONCHAIN_DTYPES).reset_index(drop=True)


def _values_differ(old: float, new: float) -> bool:
    return abs(old - new) > 1e-9 * max(1.0, abs(old))


def merge_onchain_series(
    source: str,
    chain_id: str,
    metric: str,
    points: list[tuple[str, float]],
    *,
    today: str,
    now_utc: str,
    window_days: int = ONCHAIN_REVISION_WINDOW_DAYS,
) -> OnchainMergeResult:
    """Merge a provider's full series into the stored archive (rules above).

    `today` is the UTC date (YYYY-MM-DD); dates after it are dropped. The
    window covers `today - window_days` .. `today` inclusive.
    """
    from datetime import date as _date, timedelta as _timedelta

    result = OnchainMergeResult()
    today_d = _date.fromisoformat(today)
    window_start = (today_d - _timedelta(days=max(0, int(window_days)))).isoformat()

    incoming: dict[str, float] = {}
    for d, v in points:
        d = str(d)
        if _date.fromisoformat(d) > today_d:
            result.dropped_future += 1
            continue
        incoming[d] = float(v)  # duplicate dates: last one wins

    existing = read_onchain_series(source, chain_id, metric)
    stored = {row.date: row for row in existing.itertuples(index=False)}
    rows = [dict(zip(ONCHAIN_COLUMNS, r)) for r in existing.itertuples(index=False)]
    index = {r["date"]: i for i, r in enumerate(rows)}

    for d in sorted(incoming):
        v = incoming[d]
        if d not in stored:
            rows.append({"date": d, "value": v, "first_seen_utc": now_utc, "as_of_utc": now_utc,
                         "revised": False, "previous_value": float("nan")})
            result.inserted += 1
            continue
        old = float(stored[d].value)
        if not _values_differ(old, v):
            result.unchanged += 1
        elif d >= window_start:
            r = rows[index[d]]
            r.update(value=v, previous_value=old, revised=True, as_of_utc=now_utc)
            result.revised += 1
        else:
            result.out_of_window_drift += 1

    result.rows = len(rows)
    if result.inserted or result.revised:
        path = onchain_series_path(source, chain_id, metric)
        path.parent.mkdir(parents=True, exist_ok=True)
        df = pd.DataFrame(rows, columns=ONCHAIN_COLUMNS).astype(_ONCHAIN_DTYPES)
        df = df.sort_values("date", kind="stable").reset_index(drop=True)
        _atomic_to_parquet(df, path)
        result.wrote_file = True
    return result
