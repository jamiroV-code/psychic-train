"""Source registry and the store-only reader (no network)."""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from api.data import cache
from api.data.attention import (coingecko_attention, exchange_volume, reddit, store, trends, web_evidence,
                                 wikipedia, xsearch)
from api.data.attention.types import MIN_HISTORY_DAYS, SourceSeries

FETCHERS = {
    "wikipedia": wikipedia.fetch_series,
    "coingecko": coingecko_attention.fetch_series,
    "exchange_volume": exchange_volume.fetch_binance_series,
    "hyperliquid_volume": exchange_volume.fetch_hyperliquid_series,
    "trends": trends.fetch_series,
    "reddit": reddit.fetch_series,
    "xsearch": xsearch.fetch_series,
}

# Fetchers with no weight on purpose: same volume group as exchange_volume, so it adds no independent signal.
EXCLUDED_SOURCES = {"hyperliquid_volume": "same volume group as exchange_volume"}

# Weighted Discovery source -> the methods (stores) that can feed it (SPEC AC14, Annex B). The first is the
# official-API store fetched on GitHub; the others are written by the PC worker. Each is its own series; a window
# reads one method only (`reddit_stream.pick_impl`), so the Reddit live methods are never mixed with the feeds.
SOURCE_IMPLS = {"xsearch": ("xsearch", "xsearch_web"),
                "reddit": ("reddit", "reddit_web", "reddit_stream", "reddit_live_browser", "reddit_live_gql")}
# Stores written by the in-API PC worker on the owner's host (W8c, W8c2, W8d, W8e, finish plan RC-1). They have no
# separate probe step: a stored file is itself the evidence that the worker ran there, so the probe-record gate
# does not apply.
PC_STORES = frozenset({"xsearch_web", "reddit_web", "reddit_stream", "reddit_live_browser", "reddit_live_gql"})

# Spot exchange volume (Binance, Coinbase, Kraken) and DefiLlama fees, fetched daily by the PC worker
# `spot_volume_refresh`: same reasoning, a stored file is the evidence. Unlike PC_STORES these are plain registry
# series (fetch side `github`).
WORKER_FETCHED_STORES = frozenset({"exchange_volume", "coinbase_volume", "kraken_volume", "defillama"})
PROBE_EXEMPT = PC_STORES | WORKER_FETCHED_STORES

# Known-lag per method (finish plan contract C4): a point counts as known at collection time only when its evidence
# row was collected no later than this many days after its day. Every source, the live methods included, uses 1;
# the history consumer (`discovery_history`) reads the same map through `known_lag_days`.
DEFAULT_KNOWN_LAG_DAYS = 1
KNOWN_LAG_DAYS = {"reddit_live_browser": 1, "reddit_live_gql": 1}


def known_lag_days(source: str) -> int:
    return KNOWN_LAG_DAYS.get(source, DEFAULT_KNOWN_LAG_DAYS)


# The live probe records sit under the data root and are written on the owner PC (record_probe.py). The tracked repo
# file is only the seed, read while the data-root file does not exist yet; nothing writes it anymore.
SEED_PROBE_RECORDS_PATH = Path(__file__).with_name("probe_records.json")
PROBE_RECORDS_PATH: Path | None = None  # explicit override (tests); None = the data-root file


def probe_records_path() -> Path:
    """Where probe records are written: the override, else `<data root>/attention/probe_records.json`."""
    if PROBE_RECORDS_PATH is not None:
        return PROBE_RECORDS_PATH
    return cache.data_root() / "attention" / "probe_records.json"


def load_probe_records(path: Path | None = None) -> dict:
    if path is None:
        path = probe_records_path()
        if PROBE_RECORDS_PATH is None and not path.exists():
            path = SEED_PROBE_RECORDS_PATH
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _known_at_time(source: str, symbol: str, pts: list[tuple[date, float]]) -> list[tuple[date, float]]:
    """Drop points not known on the day after them (SPEC AC5, Annex B): an evidence row flagged `backfilled`, or
    one collected later than the method's known-lag (`known_lag_days`, 1) after D. Points without an evidence row
    (sources with no sidecar) are kept."""
    try:
        rows = web_evidence.read_rows(source, symbol)
    except (OSError, ValueError, KeyError, TypeError):
        return pts
    lag = known_lag_days(source)
    out = []
    for d, v in pts:
        r = rows.get(d)
        if r is not None and (r.backfilled or r.collected_at.date() > d + timedelta(days=lag)):
            continue
        out.append((d, v))
    return out


def read_series(source: str, symbol: str, today: date | None = None,
                probe_path: Path | None = None, *, known_at_time: bool = False) -> SourceSeries:
    """Read one series from the store. A source without a probe record is not-probed (PC stores excepted).
    `known_at_time` keeps only the points known the day after them (backfilled values excluded)."""
    if source not in PROBE_EXEMPT and source not in load_probe_records(probe_path):
        return SourceSeries(source, symbol, [], "not-probed", "no probe record")
    try:
        pts = store.read_points(source, symbol)
    except store.StoreReadError as exc:
        return SourceSeries(source, symbol, [], "unavailable", str(exc))
    if today is not None:
        pts = [p for p in pts if p[0] < today]
    if known_at_time:
        pts = _known_at_time(source, symbol, pts)
    if not pts:
        return SourceSeries(source, symbol, [], "unavailable", "no stored data")
    if len(pts) < MIN_HISTORY_DAYS:
        return SourceSeries(source, symbol, pts, "insufficient-history", f"{len(pts)} days")
    return SourceSeries(source, symbol, pts, "ok", "")
