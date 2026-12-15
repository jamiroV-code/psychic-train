"""Perp open interest and context collectors for Binance USD-M and Hyperliquid (WP2/WP3)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

import httpx

from api.data.attention import perp_fetch, perp_symbols, store, web_evidence

STORE_OI_BINANCE = "perp_oi_binance"
STORE_FUNDING_BINANCE = "funding_binance"
STORE_TAKER_BINANCE = "taker_ratio_binance"
STORE_LS_BINANCE = "long_short_ratio_binance"
STORE_OI_HYPERLIQUID = "perp_oi_hyperliquid"
STORE_FUNDING_HYPERLIQUID = "funding_hyperliquid"
STORE_HL_VOLUME_CTX = "hl_volume_ctx"

SEED_LIMIT = 30
DAILY_LIMIT = 2


@dataclass(frozen=True)
class VenueResult:
    written: int
    eligible: int
    context: int
    na: int
    stopped: str = "none"


def _unique_symbols(
    symbols: Iterable[str],
    universe_counts: Mapping[str, int] | None,
) -> list[str]:
    cleaned = [str(s).strip().upper() for s in symbols if str(s).strip()]
    counts = universe_counts if universe_counts is not None else Counter(cleaned)
    out: list[str] = []
    seen: set[str] = set()
    for sym in cleaned:
        if sym in seen:
            continue
        seen.add(sym)
        if counts.get(sym, 1) > 1:
            continue
        out.append(sym)
    return out


def collect_binance(
    symbols: Iterable[str],
    today: date,
    now: datetime,
    *,
    client: httpx.Client | None = None,
    sleep=None,
    deadline: float | None = None,
    monotonic: Callable[[], float] | None = None,
    universe_counts: Mapping[str, int] | None = None,
    notes: list[str] | None = None,
) -> VenueResult:
    """Collect Binance USD-M perp OI and context stores for `symbols`."""
    yesterday = today - timedelta(days=1)
    now_iso = now.astimezone(timezone.utc).isoformat()
    uniq = _unique_symbols(symbols, universe_counts)

    try:
        premium = perp_fetch.fetch_premium_index(
            client=client,
            sleep=sleep,
            now=now,
            deadline=deadline,
            monotonic=monotonic,
            notes=notes,
        )
    except perp_fetch.SourceStopped as exc:
        return VenueResult(written=0, eligible=0, context=0, na=0, stopped=exc.reason)

    if premium is None:
        return VenueResult(written=0, eligible=0, context=0, na=0, stopped="none")

    listed_keys = list(premium.keys())
    written = 0
    eligible = 0
    context = 0
    na = 0
    stopped = "none"

    for sym in uniq:
        resolved = perp_symbols.resolve(sym, "binance", listed_keys)
        if resolved is None:
            na += 1
            continue
        eligible += 1
        usdt_sym = f"{resolved.native}USDT"

        funding_rate = premium.get(usdt_sym)
        if funding_rate is not None:
            context += web_evidence.commit_points(
                STORE_FUNDING_BINANCE,
                sym,
                [(yesterday, funding_rate, False, "binance", {"window_end_utc": now_iso})],
                now=now,
                method="binance-premium-index",
                signed=True,
            )

        existing = store.read_points(STORE_OI_BINANCE, sym)
        limit = DAILY_LIMIT if existing else SEED_LIMIT

        try:
            oi_map = perp_fetch.fetch_oi_hist(
                usdt_sym,
                limit,
                today,
                client=client,
                sleep=sleep,
                now=now,
                deadline=deadline,
                monotonic=monotonic,
                notes=notes,
            )
            if oi_map:
                oi_rows = [
                    (
                        d,
                        usd_val,
                        d < yesterday,
                        "binance",
                        {"base_oi": base_val * resolved.scale, "scale": resolved.scale},
                    )
                    for d, (usd_val, base_val) in sorted(oi_map.items())
                    if d < today
                ]
                written += web_evidence.commit_points(
                    STORE_OI_BINANCE,
                    sym,
                    oi_rows,
                    now=now,
                    method="binance-oi-hist-1d",
                    positive=True,
                )

            taker_map = perp_fetch.fetch_taker_ratio(
                usdt_sym,
                limit,
                today,
                client=client,
                sleep=sleep,
                now=now,
                deadline=deadline,
                monotonic=monotonic,
                notes=notes,
            )
            if taker_map:
                taker_rows = [
                    (d, val, d < yesterday, "binance", None)
                    for d, val in sorted(taker_map.items())
                    if d < today
                ]
                context += web_evidence.commit_points(
                    STORE_TAKER_BINANCE,
                    sym,
                    taker_rows,
                    now=now,
                    method="binance-taker-ratio-1d",
                    positive=True,
                )

            ls_map = perp_fetch.fetch_long_short_ratio(
                usdt_sym,
                limit,
                today,
                client=client,
                sleep=sleep,
                now=now,
                deadline=deadline,
                monotonic=monotonic,
                notes=notes,
            )
            if ls_map:
                ls_rows = [
                    (d, val, d < yesterday, "binance", None)
                    for d, val in sorted(ls_map.items())
                    if d < today
                ]
                context += web_evidence.commit_points(
                    STORE_LS_BINANCE,
                    sym,
                    ls_rows,
                    now=now,
                    method="binance-ls-ratio-1d",
                    positive=True,
                )
        except perp_fetch.SourceStopped as exc:
            stopped = exc.reason
            break

    return VenueResult(written=written, eligible=eligible, context=context, na=na, stopped=stopped)
