"""Cache-only equity assemblies consume exactly one selected ticker snapshot."""
from __future__ import annotations

import math
import pandas as pd

from api.analytics.chart_health import chart_health
from api.analytics.indicators import rsi as rsi_mod, sma as sma_mod
from api.data import equities_calendar, equities_prices, equities_store, lse_adapter
from api.data.freshness import as_utc, iso_z
from api.models.screener import TIMEFRAMES, ChartBar, ChartSeries, ChartView, CoinPanel, GainChip, RsiPoint, RsiReading, ScreenerBoardResponse, SpaghettiLine, SpaghettiResponse

EQUITY_TIMEFRAMES = TIMEFRAMES
SPAGHETTI_WINDOW_BARS = {tf: 28 if tf == "1w" else 200 for tf in TIMEFRAMES}


def _now(now=None):
    return as_utc(lse_adapter._now() if now is None else now)


def _finite(value):
    return value is not None and not pd.isna(value) and math.isfinite(float(value))


def _bars(timestamps, values):
    return [ChartBar(timestamp=iso_z(ts), close=float(value)) for ts, value in zip(timestamps, values) if _finite(value)]


def _rsi_reading(df, status=None, reason=None):
    # Preserve the established 60-bar indicator eligibility, independently of prices.
    if df is None or len(df) < sma_mod.SMA_LENGTH:
        return RsiReading(reason=reason or ("insufficient-history" if df is not None and not df.empty else "source-unavailable"))
    series = rsi_mod.compute_rsi(df)
    last = None if series is None or series.empty else series.iloc[-1]
    return RsiReading(value=float(last), as_of=iso_z(df["timestamp"].iloc[-1])) if _finite(last) else RsiReading(as_of=iso_z(df["timestamp"].iloc[-1]), reason="flat-price")


def _chart(snapshot, timeframe, include_rsi=False):
    result, fetched = snapshot.read(timeframe)
    df = result.df
    prices = _bars(df["timestamp"], df["close"]) if not df.empty else []
    reason = "unsupported-timeframe" if result.reason == "unsupported-timeframe" else "bad-symbol" if result.status == "bad_symbol" else "source-unavailable" if not prices else None
    reading = _rsi_reading(df, result.status, reason)
    facts = snapshot.facts(timeframe)
    last_bar_ts = iso_z(df["timestamp"].iloc[-1]) if not df.empty else None
    health = chart_health(
        bool(prices),
        stale=facts["stale"],
        fetched_at=fetched,
        errors=facts["errors"],
        gaps=facts["gaps"],
        known_clock=snapshot.info.clock != "unknown",
        source=snapshot.source,
        as_of=last_bar_ts,
        reason=reason,
    )
    rsi = []
    if include_rsi and reading.reason is None:
        values = rsi_mod.compute_rsi(df)
        rsi = [RsiPoint(timestamp=iso_z(ts), value=float(value)) for ts, value in zip(df["timestamp"], values) if _finite(value)]
    return ChartSeries(price=prices, sma=_bars(df["timestamp"], sma_mod.compute_sma(df)) if len(df) >= sma_mod.SMA_LENGTH else [], available=bool(prices), reason=reason,
        last_bar_ts=iso_z(df["timestamp"].iloc[-1]) if not df.empty else None, fetched_at=iso_z(fetched), server_time=iso_z(snapshot.now),
        stale=facts["stale"], is_partial=facts["is_partial"], source=snapshot.source, source_info=snapshot.info, health=health, rsi=rsi, rsi_reason=reading.reason)


def _chips(snapshot):
    chips = {}
    supported = snapshot.info.supported_timeframes
    frames = [df for tf, df in snapshot.frames.items() if not df.empty and (supported is None or tf in supported)]
    latest = max(frames, key=lambda df: df["timestamp"].iloc[-1])["close"].iloc[-1] if frames else None
    intervals = list(supported) if supported is not None else list(TIMEFRAMES)
    for tf in intervals:
        result, _ = snapshot.read(tf)
        df = result.df
        if df.empty:
            chips[tf] = GainChip(reason="unsupported-timeframe" if result.reason == "unsupported-timeframe" else "bad-symbol" if result.status == "bad_symbol" else "source-unavailable")
            continue
        newest = df.iloc[-1]
        open_, close = newest["open"], latest
        if not _finite(open_) or not _finite(close) or open_ <= 0:
            chips[tf] = GainChip(reason="insufficient-history")
            continue
        pct = float((close - open_) / open_ * 100.0)
        facts = snapshot.facts(tf)
        chips[tf] = GainChip(pct=pct if math.isfinite(pct) else None, reason=None if math.isfinite(pct) else "insufficient-history", open_ts=iso_z(newest["timestamp"]), is_partial=bool(facts["is_partial"]), stale=facts["stale"])
    return chips


def build_panel(ticker, timeframe, now, snapshot=None):
    snapshot = equities_prices.read_ticker(ticker, now) if snapshot is None else snapshot
    chart = _chart(snapshot, timeframe)
    result, _ = snapshot.read(timeframe)
    chips = _chips(snapshot)
    return CoinPanel(symbol=ticker, chart=chart, percent_change_by_timeframe={tf: chip.pct for tf, chip in chips.items()}, gain_by_timeframe=chips, rsi=_rsi_reading(result.df, reason=chart.reason))


def _resolve(timeframe, snapshots):
    if timeframe is not None:
        return timeframe
    supports = [snapshot.info.supported_timeframes for snapshot in snapshots]
    if any(support is not None and "4h" in support for support in supports):
        return "4h"
    if supports and all(support is not None for support in supports) and any("1d" in support for support in supports):
        return "1d"
    return "4h"


def _sessions(charts, timeframe, now):
    if timeframe not in ("15m", "1h", "4h"):
        return {}
    applicable = [chart for chart in charts if chart.source_info.cash_calendar == "XNYS"]
    if not applicable:
        return {}
    timestamps = [bar.timestamp for chart in applicable for bar in chart.price]
    start = min(timestamps) if timestamps else now
    end = max(timestamps) if timestamps else now
    return {"XNYS": equities_calendar.cash_session_coverage(start, end)}


def build_board(timeframe=None, now=None):
    now = _now(now)
    tickers = equities_store.load_tickers()
    snapshots = [equities_prices.read_ticker(ticker, now) for ticker in tickers]
    timeframe = _resolve(timeframe, snapshots)
    panels = [build_panel(ticker, timeframe, now, snapshot) for ticker, snapshot in zip(tickers, snapshots)]
    support = {tf for snapshot in snapshots for tf in (snapshot.info.supported_timeframes or [])}
    return ScreenerBoardResponse(timeframe=timeframe, coins=panels, server_time=iso_z(now), available_timeframes=[tf for tf in TIMEFRAMES if tf in support], cash_sessions=_sessions([panel.chart for panel in panels], timeframe, now))


def build_chart_view(ticker, timeframe="4h", now=None):
    ticker = ticker.strip().upper()
    now = _now(now)
    snapshot = equities_prices.read_ticker(ticker, now)
    chart = _chart(snapshot, timeframe, True)
    return ChartView(symbol=ticker, timeframe=timeframe, chart=chart, cash_sessions=_sessions([chart], timeframe, now))


def _spaghetti_line(snapshot, timeframe):
    chart = _chart(snapshot, timeframe)
    window = chart.price[-SPAGHETTI_WINDOW_BARS[timeframe]:]
    points = []
    if window and window[0].close != 0:
        start = window[0].close
        points = [ChartBar(timestamp=bar.timestamp, close=value) for bar in window if _finite(value := (bar.close - start) / start * 100.0)]
    return SpaghettiLine(symbol=snapshot.ticker, available=bool(points), reason=(chart.reason or "insufficient-history") if not points else None, points=points,
        window_start=window[0].timestamp if points else None, window_end=window[-1].timestamp if points else None, bars=len(points),
        last_bar_ts=chart.last_bar_ts, fetched_at=chart.fetched_at, server_time=chart.server_time, is_partial=chart.is_partial,
        stale=chart.stale, source=chart.source, source_info=chart.source_info, health=chart.health if points else chart_health(False, errors=[chart.reason or "insufficient-history"]))


def build_spaghetti(timeframe="4h", now=None):
    now = _now(now)
    snapshots = [equities_prices.read_ticker(ticker, now) for ticker in equities_store.load_tickers()]
    lines = [_spaghetti_line(snapshot, timeframe) for snapshot in snapshots]
    # Coverage shares the same captured snapshots, never a second provider selection.
    charts = [_chart(snapshot, timeframe) for snapshot in snapshots]
    return SpaghettiResponse(timeframe=timeframe, window_cap_bars=SPAGHETTI_WINDOW_BARS[timeframe], server_time=iso_z(now), series=lines, references=[], cash_sessions=_sessions(charts, timeframe, now))
