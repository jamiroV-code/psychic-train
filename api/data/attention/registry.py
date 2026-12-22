"""Source registry and the store-only reader (no network)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from api.data import cache
from api.data.attention import (coingecko_attention, exchange_volume, reddit, source_catalog, spacing, store, trends,
                                 web_evidence, wikipedia, xsearch)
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

@dataclass(frozen=True)
class StoreSpec:
    name: str
    evidence_required: bool = False
    known_lag_days: int | None = None
    probe_exempt: bool = False
    kind: str = "registry"


STORE_SPECS: tuple[StoreSpec, ...] = (
    StoreSpec("wikipedia", kind="registry"),
    StoreSpec("coingecko", kind="registry"),
    StoreSpec("trends", kind="registry"),
    StoreSpec("reddit", kind="registry"),
    StoreSpec("xsearch", kind="registry"),
    StoreSpec("hyperliquid_volume", kind="registry"),
    StoreSpec("github_dev", kind="registry"),
    StoreSpec("exchange_volume", probe_exempt=True, kind="worker"),
    StoreSpec("coinbase_volume", probe_exempt=True, kind="worker"),
    StoreSpec("kraken_volume", probe_exempt=True, kind="worker"),
    StoreSpec("defillama", probe_exempt=True, kind="worker"),
    StoreSpec("xsearch_web", probe_exempt=True, kind="pc"),
    StoreSpec("reddit_web", probe_exempt=True, kind="pc"),
    StoreSpec("reddit_stream", probe_exempt=True, kind="pc"),
    StoreSpec("reddit_live_browser", known_lag_days=1, probe_exempt=True, kind="pc"),
    StoreSpec("reddit_live_gql", known_lag_days=1, probe_exempt=True, kind="pc"),
    StoreSpec("close_1d", known_lag_days=1, probe_exempt=True, evidence_required=True, kind="label"),
    StoreSpec("perp_oi_binance", probe_exempt=True, evidence_required=True, kind="market"),
    StoreSpec("perp_oi_hyperliquid", probe_exempt=True, evidence_required=True, kind="rolling"),
    StoreSpec("perp_oi_cex", probe_exempt=True, evidence_required=True, kind="market"),
    StoreSpec("funding_binance", probe_exempt=True, evidence_required=True, kind="rolling"),
    StoreSpec("funding_hyperliquid", probe_exempt=True, evidence_required=True, kind="rolling"),
    StoreSpec("hl_volume_ctx", probe_exempt=True, evidence_required=True, kind="rolling"),
    StoreSpec("dex_activity", probe_exempt=True, evidence_required=True, kind="rolling"),
    StoreSpec("taker_ratio_binance", probe_exempt=True, evidence_required=True, kind="market"),
    StoreSpec("long_short_ratio_binance", probe_exempt=True, evidence_required=True, kind="market"),
    StoreSpec("telegram_channels", probe_exempt=True, evidence_required=True, kind="voices"),
    StoreSpec("news_gov", probe_exempt=True, evidence_required=True, kind="voices"),
    StoreSpec("dex_volume_ctx", probe_exempt=True, evidence_required=True, kind="context"),
    StoreSpec("github_dev_ev", probe_exempt=True, evidence_required=True, kind="dev"),
    StoreSpec("youtube_channels", probe_exempt=True, evidence_required=True, kind="voices"),
    StoreSpec("farcaster", probe_exempt=True, evidence_required=True, kind="voices"),
    StoreSpec("tiktok_rotated", probe_exempt=True, evidence_required=True, kind="rolling"),
    StoreSpec("reddit_monid", probe_exempt=True, evidence_required=True, kind="pc"),
)

# Weighted Discovery source -> the methods (stores) that can feed it (SPEC AC14, Annex B).
SOURCE_IMPLS = source_catalog.source_impls_default()
PC_STORES = frozenset(s.name for s in STORE_SPECS if s.kind == "pc")
WORKER_FETCHED_STORES = frozenset(s.name for s in STORE_SPECS if s.kind == "worker")
PROBE_EXEMPT = frozenset(s.name for s in STORE_SPECS if s.probe_exempt)
EVIDENCE_REQUIRED = frozenset(s.name for s in STORE_SPECS if s.evidence_required)

DEFAULT_KNOWN_LAG_DAYS = 1
KNOWN_LAG_DAYS = {s.name: s.known_lag_days for s in STORE_SPECS if s.known_lag_days is not None}


def is_evidence_required(source: str) -> bool:
    return any(s.name == source and s.evidence_required for s in STORE_SPECS)


def is_probe_exempt(source: str) -> bool:
    return any(s.name == source and s.probe_exempt for s in STORE_SPECS)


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


def clean_rows(source: str, symbol: str) -> dict[date, web_evidence.EvidenceRow]:
    """Evidence rows that are neither backfilled nor collected after known_lag_days."""
    try:
        rows = web_evidence.read_rows(source, symbol)
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    lag = known_lag_days(source)
    return {
        d: r for d, r in rows.items()
        if not r.backfilled and r.collected_at.date() <= d + timedelta(days=lag)
    }


# Owner decision 21-12-26 ("Yes, count it (calibration excludes)"): open interest from the exchanges' own daily
# archives is the venue's published number for that day, never revised, so its backfilled days count toward the
# perp_oi history gate and scoring (no look-ahead). Only these stores and methods; calibration
# (`calibration.clean_days`) and every other backfilled store keep excluding backfilled rows.
SCORING_ARCHIVE_METHODS: dict[str, frozenset[str]] = {
    "perp_oi_binance": frozenset({"binance-metrics-archive", "binance-oi-hist-1d"}),
    "perp_oi_cex": frozenset({"bybit-oi-1d", "okx-oi-1d"}),
    # A-GH-1 (owner card 21-12-26 "Yes, count GitHub"): a coin's first-run GitHub history is a rolling 28-day
    # author count rebuilt from commit timestamps, the same number a live run on that day would have produced.
    "github_dev_ev": frozenset({"github-graphql-28d"}),
}


def counts_for_scoring(source: str, row: web_evidence.EvidenceRow, lag: int) -> bool:
    """True when the evidence row counts for the history gate and scoring: known at time, or an archive row
    of a named store and method (SCORING_ARCHIVE_METHODS: exchange OI, GitHub commit history)."""
    if not row.backfilled and row.collected_at.date() <= row.date + timedelta(days=lag):
        return True
    return row.method in SCORING_ARCHIVE_METHODS.get(source, frozenset())


def strict_points(source: str, symbol: str, pts: list[tuple[date, float]]) -> tuple[list[tuple[date, float]], str | None]:
    """Strict evidence check for EVIDENCE_REQUIRED stores: missing/unreadable sidecar or missing row -> error."""
    if not pts:
        return [], None
    try:
        rows = web_evidence.read_rows(source, symbol)
    except (OSError, ValueError, KeyError, TypeError):
        return [], "unreadable evidence sidecar"
    if not rows:
        return [], "missing evidence sidecar"
    lag = known_lag_days(source)
    out: list[tuple[date, float]] = []
    for d, v in pts:
        r = rows.get(d)
        if r is None:
            return [], f"missing evidence row for {d.isoformat()}"
        if not counts_for_scoring(source, r, lag):
            continue
        out.append((d, v))
    return out, None


def read_series(source: str, symbol: str, today: date | None = None,
                probe_path: Path | None = None, *, known_at_time: bool = False,
                min_days: int | None = None) -> SourceSeries:
    """Read one series from the store. A source without a probe record is not-probed (PC stores excepted).
    `known_at_time` keeps only the points known the day after them (backfilled values excluded)."""
    if not is_probe_exempt(source) and source not in load_probe_records(probe_path):
        return SourceSeries(source, symbol, [], "not-probed", "no probe record")
    try:
        pts = store.read_points(source, symbol)
    except store.StoreReadError as exc:
        return SourceSeries(source, symbol, [], "unavailable", str(exc))
    if today is not None:
        pts = [p for p in pts if p[0] < today]
    if is_evidence_required(source):
        if not pts:
            return SourceSeries(source, symbol, [], "unavailable", "no stored data")
        pts, err = strict_points(source, symbol, pts)
        if err is not None:
            return SourceSeries(source, symbol, [], "no-evidence", err)
    elif known_at_time:
        pts = _known_at_time(source, symbol, pts)
    if not pts:
        return SourceSeries(source, symbol, [], "unavailable", "no stored data")
    gate = MIN_HISTORY_DAYS if min_days is None else int(min_days)
    if len(pts) < gate:
        cf = pts[-1][0] + timedelta(days=gate - len(pts)) if min_days is not None else None
        return SourceSeries(source, symbol, pts, "insufficient-history", f"{len(pts)} days", counts_from=cf)
    return SourceSeries(source, symbol, pts, "ok", "")


def rolling_points(
    source: str,
    symbol: str,
    today: date,
    *,
    max_gap_days: int = 3,
) -> list[tuple[date, float]]:
    """Read strict points + evidence window_end_utc, apply spacing, and return counted points of newest segment."""
    series = read_series(source, symbol, today)
    if not series.points:
        return []
    ev_rows = web_evidence.read_rows(source, symbol)
    dated: list[tuple[datetime, float]] = []
    for d, val in series.points:
        row = ev_rows.get(d)
        raw_end = row.extra.get("window_end_utc") if row is not None else None
        if not isinstance(raw_end, str) or not raw_end:
            raise ValueError(f"{source}/{symbol}/{d}: missing window_end_utc")
        dated.append((datetime.fromisoformat(raw_end), float(val)))
    spaced = spacing.counted_points(dated, max_gap_days=max_gap_days)
    return [(p.window_end.date(), p.value) for p in spacing.latest_segment(spaced)]
