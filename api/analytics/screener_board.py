"""Screener board assembly — orchestrates adapters + analytics into the API
response models (items 15, 20, 21, 29a, 29h, 29j, 29k/29l).

Deliberately framework-independent (no FastAPI import) so it can be
exercised directly by tests without an HTTP client — `routers/screener.py`
is a thin FastAPI wrapper around these functions. This split isn't spelled
out as its own file in PLAN.md's Touchpoints list, but follows directly from
the Architecture Clarification's own rule ("routers/ exposes HTTP... no
router calls a provider directly"): the actual assembly logic lives here so
`routers/screener.py` has nothing left to do but bind HTTP verbs to it. It
also happens to be what makes AC-4/5/6/7/16/17/18/19/20/14/15 testable at
all in this sandbox, where FastAPI itself could not be installed (see
EXECUTE report Deviations) — but the split is motivated by the plan's own
architecture rule, not invented solely to route around that.
"""
from __future__ import annotations

import math

import pandas as pd

from api.analytics.daily_data_gap import summarize_daily_data_gap
from api.analytics.chart_health import chart_health
from api.analytics.indicators import gain as gain_mod
from api.analytics.indicators import rsi as rsi_mod
from api.analytics.indicators import sma as sma_mod
from api.data import cache, ccxt_adapter, freshness
from api.data import watchlist as watchlist_store
from api.models.screener import (
    TIMEFRAMES,
    ChartBar,
    ChartSeries,
    ChartView,
    CoinPanel,
    RsiPoint,
    RsiReading,
    ScreenerBoardResponse,
    SpaghettiLine,
    SpaghettiResponse,
    Timeframe,
    SourceInfo,
)

DEFAULT_BOARD_TIMEFRAME: Timeframe = "4h"
DEFAULT_CHART_TIMEFRAME: Timeframe = "4h"

# T37 / S6 (C5): the spaghetti window is the last N bars of each coin's own
# frame; 1w is capped at 28 weeks.
SPAGHETTI_WINDOW_BARS: dict[Timeframe, int] = {
    "15m": 200,
    "1h": 200,
    "4h": 200,
    "1d": 200,
    "1w": 28,
}
# Always drawn as references, never as coin lines.
SPAGHETTI_REFERENCES: tuple[str, ...] = ("BTC", "HYPE")


def _series_to_chart_bars(timestamps: pd.Series, values: pd.Series) -> list[ChartBar]:
    bars: list[ChartBar] = []
    for ts, val in zip(timestamps, values):
        if not _finite(val):
            continue
        ts_str = ts.isoformat() if hasattr(ts, "isoformat") else str(ts)
        bars.append(ChartBar(timestamp=ts_str, close=float(val)))
    return bars


# RFC-005: the adapter's `status` used to be computed and then thrown away
# here — this module derived `available` purely from `len(df)`, so the one
# honest signal the adapter produced never reached the response. A dead data
# source and a misconfigured symbol both arrived at the UI as "insufficient
# history". This maps status onto the response's own reason vocabulary.
_STATUS_TO_REASON = {
    "bad_symbol": "bad-symbol",
    "unavailable": "source-unavailable",
}


def _reason_for(status: str | None) -> str:
    """Why a series has no data. Adapter status wins when it reports a real
    failure; otherwise the cause really is short history.
    """
    return _STATUS_TO_REASON.get(status or "", "insufficient-history")


def _crypto_source_meta(source: str | None, *, has_bars: bool) -> tuple[str | None, SourceInfo, bool]:
    """Resolve crypto provider identity and clock metadata.

    When usable non-empty bars exist, `ccxt_adapter.OhlcvResult.source` is None
    for the primary Hyperliquid adapter and a provider string for fallback spot
    exchanges. Never read raw `df["source"]` (fixtures stamp `"e2e-fixture"`).
    """
    effective_source = (source or "hyperliquid") if has_bars else source
    if effective_source == "hyperliquid":
        kind = "perpetual"
    elif effective_source:
        kind = "spot"
    else:
        kind = "unknown"
    info = SourceInfo(
        kind=kind,
        asset_class="crypto",
        clock="continuous",
        supported_timeframes=list(TIMEFRAMES) if effective_source else None,
    )
    return effective_source, info, effective_source is not None


def _health_errors(status: str | None) -> list[str]:
    return [_reason_for(status)] if status in ("unavailable", "bad_symbol") else []


def _last_bar(df: pd.DataFrame | None):
    if df is None or df.empty:
        return None
    return df["timestamp"].max()


def _chart_series(
    df: pd.DataFrame,
    available: bool,
    status: str | None = None,
    *,
    timeframe: Timeframe | None = None,
    fetched_at=None,
    stale_ref_df: pd.DataFrame | None = None,
    now: pd.Timestamp | None = None,
    source: str | None = None,
) -> ChartSeries:
    """`stale_ref_df` is the series whose last bar decides `stale` (the daily
    bars for `1w`, B5); it defaults to `df` itself. `stale` is computed from
    that bar's age, never from `status` (A1)."""
    prices = [] if df is None or df.empty else _series_to_chart_bars(df["timestamp"], df["close"])
    if not prices:
        reason = _reason_for(status)
        effective_source, info, _ = _crypto_source_meta(source, has_bars=False)
        return ChartSeries(
            price=[], sma=[], available=False, reason=reason, rsi_reason=reason,
            source=effective_source,
            source_info=info,
            health=chart_health(False, errors=[reason], source=effective_source),
            fetched_at=freshness.iso_z(fetched_at), server_time=None,
        )
    sma = sma_mod.compute_sma(df) if available else None
    freshness_fields = {}
    if timeframe is not None:
        now = ccxt_adapter._now() if now is None else now
        ref_now = ccxt_adapter.reference_now(now)
        last = _last_bar(df)
        stale_ref = _last_bar(stale_ref_df) if stale_ref_df is not None else last
        freshness_fields = {
            "last_bar_ts": freshness.iso_z(last),
            "fetched_at": freshness.iso_z(fetched_at),
            "is_partial": freshness.is_partial(last, timeframe, ref_now),
            "server_time": freshness.iso_z(now),
            "stale": freshness.is_stale(stale_ref, timeframe, ref_now),
        }
    effective_source, info, known_clock = _crypto_source_meta(source, has_bars=True)
    return ChartSeries(
        price=prices,
        sma=_series_to_chart_bars(df["timestamp"], sma) if sma is not None else [],
        available=True,
        source=effective_source,
        source_info=info,
        health=chart_health(
            True,
            stale=freshness_fields.get("stale", False),
            fetched_at=fetched_at,
            errors=_health_errors(status),
            known_clock=known_clock,
            source=effective_source,
            as_of=freshness_fields.get("last_bar_ts"),
        ),
        rsi_reason=_rsi_reading(df, available, status).reason,
        **freshness_fields,
    )


def _finite(value) -> bool:
    return value is not None and not pd.isna(value) and math.isfinite(float(value))


def _rsi_reading(df: pd.DataFrame | None, available: bool, status: str | None = None) -> RsiReading:
    """T40 / S5a (C6): RSI exists iff the frame meets the chart's 60-bar rule
    and the last value is defined; a long frame with no defined value (no
    price change at all) is `flat-price`. Never 0, never NaN."""
    if not available or df is None or df.empty:
        return RsiReading(reason=_reason_for(status))
    as_of = freshness.iso_z(_last_bar(df))
    series = rsi_mod.compute_rsi(df)
    last = None if series is None or series.empty else series.iloc[-1]
    if not _finite(last):
        return RsiReading(as_of=as_of, reason="flat-price")
    return RsiReading(value=float(last), as_of=as_of)


def _rsi_series(df: pd.DataFrame) -> list[RsiPoint]:
    """The RSI line for the drill-down chart; undefined points are skipped."""
    series = rsi_mod.compute_rsi(df)
    if series is None:
        return []
    return [
        RsiPoint(timestamp=freshness.iso_z(ts), value=float(val))
        for ts, val in zip(df["timestamp"], series)
        if _finite(val)
    ]


def build_coin_panel(
    symbol: str,
    timeframe: Timeframe = DEFAULT_BOARD_TIMEFRAME,
    now: pd.Timestamp | None = None,
) -> CoinPanel:
    """Assembles one coin's panel: `timeframe` selects which series populate
    `chart`; the gain chips cover every timeframe.
    """
    dfs_by_tf: dict[Timeframe, pd.DataFrame] = {}
    statuses_by_tf: dict[Timeframe, str] = {}
    fetched_by_tf = {}
    source_by_tf = {}
    for tf in ("1d", "1w", *(t for t in TIMEFRAMES if t not in ("1d", "1w"))):
        result = ccxt_adapter.fetch_ohlcv(symbol, tf)
        dfs_by_tf[tf] = result.df
        statuses_by_tf[tf] = result.status
        fetched_by_tf[tf] = result.fetched_at
        source_by_tf[tf] = result.source
    now = ccxt_adapter._now() if now is None else now
    # T34 / S2: current-candle chips (open to latest), judged against the
    # same skew-corrected reference time as the chart's freshness fields.
    chips_by_tf = gain_mod.compute_gain_chips(dfs_by_tf, statuses_by_tf, ccxt_adapter.reference_now(now))

    display_df = dfs_by_tf[timeframe]
    display_available = len(display_df) >= sma_mod.SMA_LENGTH
    # RFC-005: carry the adapter's reported data status for the displayed timeframe.
    display_status = statuses_by_tf.get(timeframe)

    return CoinPanel(
        symbol=symbol,
        daily_data_gap=summarize_daily_data_gap(dfs_by_tf["1d"]),
        chart=_chart_series(
            display_df, display_available, display_status,
            timeframe=timeframe,
            fetched_at=fetched_by_tf.get(timeframe),
            # 1w staleness is judged on its daily bar (B5).
            stale_ref_df=dfs_by_tf["1d"] if timeframe == "1w" else None,
            now=now,
            source=source_by_tf.get(timeframe),
        ),
        percent_change_by_timeframe={tf: chip.pct for tf, chip in chips_by_tf.items()},
        gain_by_timeframe=chips_by_tf,
        rsi=_rsi_reading(display_df, display_available, display_status),
    )


def build_screener_board(timeframe: Timeframe = DEFAULT_BOARD_TIMEFRAME) -> ScreenerBoardResponse:
    coins = watchlist_store.read_watchlist()
    now = ccxt_adapter._now()
    panels = [build_coin_panel(symbol, timeframe, now=now) for symbol in coins]
    skew = ccxt_adapter.last_clock_skew()
    return ScreenerBoardResponse(
        timeframe=timeframe,
        coins=panels,
        available_timeframes=list(TIMEFRAMES),
        server_time=freshness.iso_z(now),
        clock_skew_seconds=skew,
        clock_skew_warning=ccxt_adapter.clock_skew_warning(skew),
    )


def build_chart_view(symbol: str, timeframe: Timeframe = DEFAULT_CHART_TIMEFRAME) -> ChartView:
    """The drill-down chart at its own switchable interval (Amendment 2,
    AC-18); 1w staleness is judged on its daily bar (B5).
    """
    display = ccxt_adapter.fetch_ohlcv(symbol, timeframe)
    daily_ref = ccxt_adapter.fetch_ohlcv(symbol, "1d").df if timeframe == "1w" else None
    display_available = len(display.df) >= sma_mod.SMA_LENGTH
    chart = _chart_series(
        display.df, display_available, display.status,
        timeframe=timeframe, fetched_at=display.fetched_at, stale_ref_df=daily_ref, source=display.source,
    )
    if display_available:
        chart.rsi = _rsi_series(display.df)

    daily = display.df if timeframe == "1d" else daily_ref if timeframe == "1w" else cache.read_ohlcv(symbol, "1d")
    return ChartView(
        symbol=symbol, timeframe=timeframe, chart=chart,
        daily_data_gap=summarize_daily_data_gap(daily),
    )


def _spaghetti_line(symbol: str, timeframe: Timeframe, ref_now: pd.Timestamp) -> SpaghettiLine:
    """One coin over the last `SPAGHETTI_WINDOW_BARS[timeframe]` bars of its
    own frame, as percent change from the window's first close. Raw prices
    can draw before indicator eligibility; missing or invalid prices cannot.
    """
    result = ccxt_adapter.fetch_ohlcv(symbol, timeframe)
    df = result.df
    if df is None or df.empty:
        reason = _reason_for(result.status)
        effective_source, info, _ = _crypto_source_meta(result.source, has_bars=False)
        return SpaghettiLine(symbol=symbol, available=False, reason=reason, points=[], source=effective_source, source_info=info, health=chart_health(False, errors=[reason]), fetched_at=freshness.iso_z(result.fetched_at), server_time=freshness.iso_z(ref_now))

    df = df.sort_values("timestamp")
    window = df.tail(SPAGHETTI_WINDOW_BARS[timeframe])
    start_close = window["close"].iloc[0]
    if not _finite(start_close) or start_close == 0:
        effective_source, info, _ = _crypto_source_meta(result.source, has_bars=False)
        return SpaghettiLine(symbol=symbol, available=False, reason="insufficient-history", points=[], source=effective_source, source_info=info, health=chart_health(False, errors=["invalid-rebase-price"]), fetched_at=freshness.iso_z(result.fetched_at), server_time=freshness.iso_z(ref_now))

    pct = (window["close"] - start_close) / start_close * 100.0
    points = [
        ChartBar(timestamp=freshness.iso_z(ts), close=float(v))
        for ts, v in zip(window["timestamp"], pct)
        if _finite(v)
    ]
    last = _last_bar(df)
    # 1w staleness is judged on its daily bar (B5), as on the board.
    stale_ref = _last_bar(ccxt_adapter.fetch_ohlcv(symbol, "1d").df) if timeframe == "1w" else last
    has_points = bool(points)
    is_stale = freshness.is_stale(stale_ref, timeframe, ref_now)
    effective_source, info, known_clock = _crypto_source_meta(result.source, has_bars=has_points)
    return SpaghettiLine(
        symbol=symbol,
        available=has_points,
        reason=None if has_points else "insufficient-history",
        points=points,
        window_start=freshness.iso_z(window["timestamp"].iloc[0]),
        window_end=freshness.iso_z(window["timestamp"].iloc[-1]),
        bars=len(points),
        last_bar_ts=freshness.iso_z(last),
        stale=is_stale,
        source=effective_source,
        source_info=info,
        health=chart_health(
            has_points,
            stale=is_stale,
            fetched_at=result.fetched_at,
            errors=_health_errors(result.status) if has_points else ["insufficient-history"],
            known_clock=known_clock,
        ),
        fetched_at=freshness.iso_z(result.fetched_at),
        is_partial=freshness.is_partial(last, timeframe, ref_now),
        server_time=freshness.iso_z(ref_now),
    )


def build_spaghetti(timeframe: Timeframe = DEFAULT_BOARD_TIMEFRAME) -> SpaghettiResponse:
    """T37 / S6 (C5): every watchlist coin as percent change from its own
    window start, so every available line starts at 0. BTC and HYPE are
    always references, never coin lines. No ranking: the order is the
    watchlist's.
    """
    now = ccxt_adapter._now()
    ref_now = ccxt_adapter.reference_now(now)
    references = {s.upper() for s in SPAGHETTI_REFERENCES}
    coins = [s for s in watchlist_store.read_watchlist() if s.upper() not in references]
    return SpaghettiResponse(
        timeframe=timeframe,
        window_cap_bars=SPAGHETTI_WINDOW_BARS[timeframe],
        server_time=freshness.iso_z(now),
        series=[_spaghetti_line(s, timeframe, ref_now) for s in coins],
        references=[_spaghetti_line(s, timeframe, ref_now) for s in SPAGHETTI_REFERENCES],
    )
