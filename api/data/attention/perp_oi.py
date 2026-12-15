"""Perp open interest and context collectors for Binance USD-M and Hyperliquid (WP2/WP3)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import time

import httpx

from api.data.attention import perp_fetch, perp_symbols, source_halt, store, web_evidence

STORE_OI_BINANCE = "perp_oi_binance"
STORE_FUNDING_BINANCE = "funding_binance"
STORE_TAKER_BINANCE = "taker_ratio_binance"
STORE_LS_BINANCE = "long_short_ratio_binance"
STORE_OI_HYPERLIQUID = "perp_oi_hyperliquid"
STORE_FUNDING_HYPERLIQUID = "funding_hyperliquid"
STORE_HL_VOLUME_CTX = "hl_volume_ctx"

SEED_LIMIT = 30
DAILY_LIMIT = 2
PERP_OI_TIME_BUDGET_S = 300
_VALID_STOPPED = frozenset({"none", "http-418", "http-429", "budget"})


@dataclass(frozen=True)
class VenueResult:
    written: int
    eligible: int
    context: int
    na: int
    stopped: str = "none"
    unlisted: frozenset[str] = frozenset()
    ambiguous: frozenset[str] = frozenset()
    listed_ok: bool = False


def _gap_limit(existing: list[tuple[date, float]], today: date) -> int:
    """Compute Binance history limit: 30 when empty, else days since last stored point + 1 (clamped 2..30)."""
    if not existing:
        return SEED_LIMIT
    last_day = max(d for d, _ in existing)
    gap = (today - last_day).days
    return min(SEED_LIMIT, max(DAILY_LIMIT, gap + 1))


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
    unlisted: set[str] = set()
    ambiguous: set[str] = set()
    stopped = "none"

    for sym in uniq:
        resolved, rstatus = perp_symbols.resolve_status(sym, "binance", listed_keys)
        if resolved is None:
            if rstatus == "ambiguous":
                ambiguous.add(sym)
            else:
                unlisted.add(sym)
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
        limit = _gap_limit(existing, today)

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

    return VenueResult(
        written=written,
        eligible=eligible,
        context=context,
        na=len(unlisted),
        stopped=stopped,
        unlisted=frozenset(unlisted),
        ambiguous=frozenset(ambiguous),
        listed_ok=True,
    )


def collect_hyperliquid(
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
    """Collect Hyperliquid perp OI, funding, and volume context in a single POST."""
    yesterday = today - timedelta(days=1)
    now_iso = now.astimezone(timezone.utc).isoformat()
    uniq = _unique_symbols(symbols, universe_counts)

    try:
        ctxs = perp_fetch.fetch_hl_ctx(
            client=client,
            sleep=sleep,
            now=now,
            deadline=deadline,
            monotonic=monotonic,
            notes=notes,
        )
    except perp_fetch.SourceStopped as exc:
        return VenueResult(written=0, eligible=0, context=0, na=0, stopped=exc.reason)

    if ctxs is None:
        return VenueResult(written=0, eligible=0, context=0, na=0, stopped="none")

    names = list(ctxs.keys())
    written = 0
    eligible = 0
    context = 0
    unlisted: set[str] = set()
    ambiguous: set[str] = set()

    for sym in uniq:
        resolved, rstatus = perp_symbols.resolve_status(sym, "hyperliquid", names)
        if resolved is None:
            if rstatus == "ambiguous":
                ambiguous.add(sym)
            else:
                unlisted.add(sym)
            continue
        eligible += 1
        ctx = ctxs[resolved.native]
        usd_oi = ctx.open_interest * ctx.oracle_px
        base_oi = ctx.open_interest * resolved.scale

        written += web_evidence.commit_points(
            STORE_OI_HYPERLIQUID,
            sym,
            [
                (
                    yesterday,
                    usd_oi,
                    False,
                    "hyperliquid",
                    {"window_end_utc": now_iso, "base_oi": base_oi, "scale": resolved.scale},
                )
            ],
            now=now,
            method="hl-meta-and-ctxs",
            positive=True,
        )

        if ctx.funding is not None:
            context += web_evidence.commit_points(
                STORE_FUNDING_HYPERLIQUID,
                sym,
                [(yesterday, ctx.funding, False, "hyperliquid", {"window_end_utc": now_iso})],
                now=now,
                method="hl-meta-and-ctxs",
                signed=True,
            )

        if ctx.day_ntl_vlm is not None:
            context += web_evidence.commit_points(
                STORE_HL_VOLUME_CTX,
                sym,
                [(yesterday, ctx.day_ntl_vlm, False, "hyperliquid", {"window_end_utc": now_iso})],
                now=now,
                method="hl-meta-and-ctxs",
                positive=True,
            )

    return VenueResult(
        written=written,
        eligible=eligible,
        context=context,
        na=len(unlisted),
        stopped="none",
        unlisted=frozenset(unlisted),
        ambiguous=frozenset(ambiguous),
        listed_ok=True,
    )


def _norm_stopped(reason: str) -> str:
    return reason if reason in _VALID_STOPPED else "budget"


def run(
    symbols: Iterable[str],
    client: httpx.Client | None,
    today: date,
    sleep,
    *,
    now: datetime | None = None,
    monotonic: Callable[[], float] | None = None,
    universe_counts: Mapping[str, int] | None = None,
    budget_s: float = PERP_OI_TIME_BUDGET_S,
) -> str:
    """Run Binance and Hyperliquid perp OI collectors and return a fixed-token summary line."""
    now_dt = now or datetime(today.year, today.month, today.day, 7, 30, tzinfo=timezone.utc)
    if universe_counts is None:
        return "skipped binance=0/0 hl=0/0 context=0 na=0 ambig=0 stopped=none"
    halted, halt_reason = source_halt.is_halted("perp_oi", now=now_dt)
    if halted:
        tok = halt_reason if halt_reason in _VALID_STOPPED else "none"
        return f"skipped binance=0/0 hl=0/0 context=0 na=0 ambig=0 stopped={tok}"

    clock = monotonic or time.monotonic
    deadline = clock() + float(budget_s)
    sym_list = list(symbols)

    bn_ok = True
    try:
        bn = collect_binance(
            sym_list,
            today,
            now_dt,
            client=client,
            sleep=sleep,
            deadline=deadline,
            monotonic=clock,
            universe_counts=universe_counts,
        )
    except Exception:
        bn_ok = False
        bn = VenueResult(0, 0, 0, 0, "none")

    hl_ok = True
    try:
        # Hyperliquid is a single POST; always attempt it even if Binance hit its loop budget.
        hl = collect_hyperliquid(
            sym_list,
            today,
            now_dt,
            client=client,
            sleep=sleep,
            deadline=None,
            monotonic=clock,
            universe_counts=universe_counts,
        )
    except Exception:
        hl_ok = False
        hl = VenueResult(0, 0, 0, 0, "none")

    stopped = "none"
    if bn.stopped != "none":
        stopped = _norm_stopped(bn.stopped)
    elif hl.stopped != "none":
        stopped = _norm_stopped(hl.stopped)

    if not bn_ok and not hl_ok:
        status = "unavailable"
    elif stopped != "none" or not bn_ok or not hl_ok:
        status = "partial"
    else:
        status = "ok"

    total_ctx = bn.context + hl.context
    if bn.listed_ok and hl.listed_ok:
        total_na = len(bn.unlisted & hl.unlisted)
    elif bn.listed_ok:
        total_na = len(bn.unlisted)
    elif hl.listed_ok:
        total_na = len(hl.unlisted)
    else:
        total_na = 0
    total_ambig = len(bn.ambiguous | hl.ambiguous)
    return (
        f"{status} binance={bn.written}/{bn.eligible} hl={hl.written}/{hl.eligible} "
        f"context={total_ctx} na={total_na} ambig={total_ambig} stopped={stopped}"
    )
