"""Dedicated XYZ native candles and coherent versioned ticker publication.

The manifest is the commit point. Immutable frame names make interrupted writes
unreferenced, never a falsely current mixture. Legacy roots are never consulted.
"""
from __future__ import annotations

import json
import os
import logging
import re
import tempfile
import threading
from uuid import uuid4

import ccxt
import pandas as pd

from api.data import cache, lse_adapter
from api.data.equities_store import TICKER_RE
from api.data.reliability import audit
from api.data.freshness import as_utc, iso_z
from api.models.screener import TIMEFRAMES, SourceInfo
from api.data.equities_instruments import source_info

CACHE_DIR = GENERATION = "equities_hl_continuous_v2"
SOURCE = "hyperliquid"
FETCH_LIMIT = 500
_SECONDS = {"15m": 900, "1h": 3600, "4h": 14400, "1d": 86400, "1w": 604800}
_client = None
_client_lock = threading.Lock()
_locks_lock = threading.Lock()
_locks = {}
_transport_lock = threading.Lock()
logger = logging.getLogger(__name__)
_OWNED_FRAME = re.compile(r"^(?:15m|1h|4h|1d|1w)-[0-9a-f]{32}\.parquet$")


def ticker_lock(ticker):
    with _locks_lock:
        return _locks.setdefault(ticker, threading.RLock())


def _exchange():
    global _client
    with _client_lock:
        if _client is None:
            client = ccxt.hyperliquid({"enableRateLimit": True, "options": {"fetchMarkets": {"hip3": {"dexes": ["xyz"]}}}})
            try:
                client.timeout = 15000
            except Exception:
                pass
            client.load_markets()
            _client = client
        return _client


def market_for(ticker, exchange):
    for market in exchange.markets.values():
        info = market.get("info") or {}
        base = info.get("baseName") or market.get("baseName")
        if base == f"xyz:{ticker}" and market.get("active") is True and market.get("swap") is True:
            return market
    return None


def _root(ticker):
    return cache.safe_cache_path(cache.CACHE_ROOT, CACHE_DIR, ticker)


def _capture(ticker, include_frames=True):
    root = _root(ticker)
    try:
        meta = json.loads((root / "ticker.json").read_text(encoding="utf-8"))
        if meta["generation"] != GENERATION or meta["schema"] != 2:
            raise ValueError("unknown-generation")
        support = meta.get("supported_timeframes")
        if support is not None and (not isinstance(support, list) or any(tf not in TIMEFRAMES for tf in support)):
            raise ValueError("invalid-capabilities")
        if not isinstance(meta.get("intervals"), dict) or any(not isinstance(value, dict) for value in meta["intervals"].values()):
            raise ValueError("invalid-interval-metadata")
        if meta.get("market_id") is not None and not isinstance(meta["market_id"], str):
            raise ValueError("invalid-market-id")
        instrument = SourceInfo.model_validate(meta["instrument"])
        if instrument.kind != "perpetual" or instrument.clock != "continuous" or instrument.market_id != meta.get("market_id") or instrument.supported_timeframes != support or instrument.cache_generation != GENERATION:
            raise ValueError("inconsistent-instrument-metadata")
        for outcome in meta["intervals"].values():
            for key in ("last_success", "last_attempt"):
                if outcome.get(key) is not None and as_utc(outcome[key]) is None:
                    raise ValueError("invalid-acquisition-time")
    except Exception:
        return {}, {}
    if not include_frames:
        return meta, {}
    frames = {}
    for tf, outcome in meta.get("intervals", {}).items():
        identity = outcome.get("frame")
        try:
            if tf not in TIMEFRAMES or not identity or identity != os.path.basename(identity):
                continue
            df = pd.read_parquet(root / identity)
            if df.attrs.get("frame_identity") != identity or df.attrs.get("generation") != GENERATION or df.attrs.get("market_id") != meta.get("market_id"):
                continue
            df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
            if df["timestamp"].isna().any():
                raise ValueError("invalid-candle-time")
            for column in ("open", "high", "low", "close", "volume"):
                values = pd.to_numeric(df[column], errors="raise")
                if values.isna().any() or values.isin([float("inf"), -float("inf")]).any():
                    raise ValueError("invalid-candle-value")
                df[column] = values
            frames[tf] = df[cache.OHLCV_COLUMNS]
        except Exception:
            continue
    return meta, frames


def capture(ticker):
    """Capture one immutable logical ticker revision, without constructing an SDK."""
    with ticker_lock(ticker):
        return _capture(ticker)


def _publish(ticker, meta):
    root = _root(ticker)
    root.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=root, prefix=".ticker.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(meta, stream)
            stream.flush()
            os.fsync(stream.fileno())
        cache._replace_atomic(tmp, root / "ticker.json")
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def refresh_ticker(ticker, exchange=None, now=None):
    # Serialize acquisitions, not readers: a refresh must not republish a retired
    # frame captured by an earlier overlapping refresh.
    with ticker_lock(("refresh", ticker.strip().upper())):
        return _refresh_ticker(ticker, exchange, now)


class _AuditRefused(Exception):
    """The audit refused the whole batch (Step R): the interval keeps its stored frame."""

    def __init__(self, note):
        super().__init__(note)
        self.note = note


def _refresh_ticker(ticker, exchange=None, now=None):
    ticker = ticker.strip().upper()
    if not TICKER_RE.fullmatch(ticker):
        return {"status": "bad_symbol", "reason": "invalid-ticker", "intervals": {}}
    now = as_utc(lse_adapter._now() if now is None else now)
    old_meta, old_frames = capture(ticker)
    outcomes, staged = {}, {}
    created = set()
    try:
        ex = exchange if exchange is not None else _exchange()
        market = market_for(ticker, ex)
        if market is None:
            raise LookupError("unknown-ticker")
        support = [tf for tf in TIMEFRAMES if tf in (ex.timeframes or {})]
        for tf in support:
            previous = old_frames.get(tf) if old_meta.get("market_id") == market["id"] else None
            since = int((previous["timestamp"].iloc[-1] if previous is not None and not previous.empty else now - pd.Timedelta(seconds=_SECONDS[tf] * FETCH_LIMIT)).timestamp() * 1000)
            try:
                with _transport_lock:
                    raw = ex.fetch_ohlcv(market["symbol"], tf, since=since, limit=FETCH_LIMIT)
                df = pd.DataFrame(raw, columns=["timestamp", "open", "high", "low", "close", "volume"])
                df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
                for col in ("open", "high", "low", "close", "volume"):
                    df[col] = pd.to_numeric(df[col], errors="raise")
                # Step R (R1): audited before the `dropna` below, which then finds nothing left to drop.
                verdict = audit.audit_batch(
                    "equities_bars",
                    df,
                    audit.AuditContext(
                        provider=SOURCE,
                        subsource_id=f"{ticker}/{SOURCE}/{tf}",
                        now_utc=now,
                        history=previous,
                        timeframe=tf,
                    ),
                )
                if verdict.verdict == "quarantine":
                    raise _AuditRefused(verdict.note)
                audit_error = verdict.note if verdict.verdict == "refused_rows" and verdict.stuck else None
                df = verdict.accepted
                df = df.replace([float("inf"), -float("inf")], float("nan")).dropna()
                df = df[df["timestamp"] <= now]
                if df.empty:
                    raise ValueError("no-data")
                df["source"] = SOURCE
                if previous is not None and not previous.empty:
                    df = pd.concat([previous, df], ignore_index=True)
                df = df.drop_duplicates("timestamp", keep="last").sort_values("timestamp").reset_index(drop=True)
                identity = f"{tf}-{uuid4().hex}.parquet"
                df.attrs = {"frame_identity": identity, "generation": GENERATION, "market_id": market["id"], "source": SOURCE}
                root = _root(ticker)
                root.mkdir(parents=True, exist_ok=True)
                created.add(identity)
                cache._atomic_to_parquet(df, root / identity)
                staged[tf] = dict(frame=identity, last_success=iso_z(now), last_attempt=iso_z(now), error=audit_error)
                # P14: rows refused and the newest bar left too old: the interval counts as failed.
                outcomes[tf] = "unavailable" if audit_error else "ok"
            except _AuditRefused as refused:
                outcomes[tf] = "unavailable"
                retained = old_meta.get("intervals", {}).get(tf, {}) if old_meta.get("market_id") == market["id"] else {}
                staged[tf] = dict(retained, last_attempt=iso_z(now), error=refused.note)
            except Exception:
                outcomes[tf] = "unavailable"
                retained = old_meta.get("intervals", {}).get(tf, {}) if old_meta.get("market_id") == market["id"] else {}
                staged[tf] = dict(retained, last_attempt=iso_z(now), error="acquisition-failed")
        facts = dict(market_id=market["id"], supported_timeframes=support, listing_error=None)
    except Exception as exc:
        facts = dict(market_id=old_meta.get("market_id"), supported_timeframes=(old_meta.get("supported_timeframes") if old_frames else []) if isinstance(exc, LookupError) else old_meta.get("supported_timeframes"), listing_error="unknown-ticker" if isinstance(exc, LookupError) else "discovery-failed")
        staged = {tf: dict(value, last_attempt=iso_z(now), error=facts["listing_error"]) for tf, value in old_meta.get("intervals", {}).items()}
    cleanup_errors = []
    with ticker_lock(ticker):
        current, current_frames = _capture(ticker)
        intervals = dict(current.get("intervals", {})) if current.get("market_id") == facts["market_id"] else {}
        intervals.update(staged)
        instrument = source_info(ticker, SOURCE, market_id=facts["market_id"], supported_timeframes=facts["supported_timeframes"], cache_generation=GENERATION).model_dump()
        published = False
        try:
            _publish(ticker, dict(schema=2, generation=GENERATION, ticker=ticker, source=SOURCE, instrument=instrument, **facts, intervals=intervals))
            published = True
        finally:
            # Only names created here or proven by a successfully loaded current
            # generation frame are candidates. Never scan the directory.
            authoritative, _ = _capture(ticker, include_frames=False)
            referenced = {value.get("frame") for value in authoritative.get("intervals", {}).values()}
            # If authority cannot be read after a failed publish, retain files:
            # absence of readable metadata is not proof of unreachability.
            candidates = set(created) if authoritative or not (_root(ticker) / "ticker.json").exists() else set()
            if published and authoritative:
                candidates.update(current["intervals"][tf]["frame"] for tf in current_frames)
            for identity in candidates - referenced:
                if not _OWNED_FRAME.fullmatch(identity):
                    continue
                try:
                    (_root(ticker) / identity).unlink(missing_ok=True)
                except OSError as exc:
                    cleanup_errors.append(identity)
                    logger.warning("native snapshot cleanup failed for %s/%s: %s", ticker, identity, type(exc).__name__)
    return dict(status="ok" if any(v == "ok" for v in outcomes.values()) else "unavailable", intervals=outcomes, reason=facts.get("listing_error"), cleanup_errors=cleanup_errors)

