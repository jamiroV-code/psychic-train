"""GET /api/narrative/discovery: category momentum over the top-100 (S-F1). Store only."""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Query

from api.analytics.attention import discovery_history, mindshare_v2, readiness, sources
from api.analytics.attention.calibration import report as calibration_report
from api.analytics.attention.discovery import build_discovery
from api.analytics.chart_health import chart_health_for_status
from api.data import cache
from api.models.discovery import (CalibrationReportResponse, DiscoveryCategoryHistory, DiscoveryCoinHistory,
                                  DiscoveryPrice, DiscoveryPriceDay, DiscoveryReadinessResponse, DiscoveryResponse,
                                  DiscoverySourcesResponse, MindshareV2Response, OnboardingResponse)

WINDOWS = (7, 30, 90)

router = APIRouter(prefix="/api/narrative", tags=["discovery"])
attention_discovery_router = APIRouter(prefix="/api/attention/discovery", tags=["discovery"])


@router.get("/onboarding", response_model=OnboardingResponse)
def get_onboarding() -> OnboardingResponse:
    from api.analytics.attention import onboarding
    return onboarding.build()


def utc_today() -> date:
    return datetime.now(timezone.utc).date()


@router.get("/discovery", response_model=DiscoveryResponse)
def get_discovery(window: int = Query(default=30)) -> DiscoveryResponse:
    if window not in WINDOWS:
        raise HTTPException(status_code=422, detail="window must be 7, 30 or 90")
    return build_discovery(window, today=utc_today())


@router.get("/sources", response_model=DiscoverySourcesResponse)
def get_sources() -> DiscoverySourcesResponse:
    """What each Discovery input has stored today. Files and config only; no provider is called."""
    return sources.build_sources(utc_today())


@router.get("/discovery/history", response_model=DiscoveryCoinHistory | DiscoveryCategoryHistory)
def get_discovery_history(symbol: str | None = Query(default=None), category: str | None = Query(default=None),
                          window: int = Query(default=30)):
    """Point-in-time daily series for one coin (`symbol`) or one category aggregate (`category`)."""
    if window not in WINDOWS:
        raise HTTPException(status_code=422, detail="window must be 7, 30 or 90")
    if (symbol is None) == (category is None):
        raise HTTPException(status_code=422, detail="pass exactly one of symbol or category")
    try:
        if symbol is not None:
            return discovery_history.coin_history(symbol, window, today=utc_today())
        return discovery_history.category_history(category, window, today=utc_today())
    except discovery_history.UnknownSubject as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/discovery/price", response_model=DiscoveryPrice)
def get_discovery_price(symbol: str = Query(pattern=r"^[A-Za-z0-9]{1,24}$"), window: int = Query(default=30)) -> DiscoveryPrice:
    """Daily closes for the history chart's window, read from the local 1d cache (no network).

    The window matches `/discovery/history`: the `window` days ending yesterday (UTC). Bars after that day
    are never returned. Missing or non-positive closes are dropped, never filled.
    """
    if window not in WINDOWS:
        raise HTTPException(status_code=422, detail="window must be 7, 30 or 90")
    sym = symbol.upper()
    end = utc_today() - timedelta(days=1)
    start = end - timedelta(days=window - 1)
    frame = cache.read_ohlcv(sym, "1d")
    rows: list[tuple[date, float]] = []
    for ts, close in zip(frame["timestamp"], frame["close"]):
        day = ts.date()
        if day <= end and close is not None and math.isfinite(float(close)) and float(close) > 0:
            rows.append((day, float(close)))
    if not any(d >= start for d, _ in rows):
        # Coins the screener does not chart: the narrative close archive (`close_1d`, Binance Vision daily closes).
        from api.data.attention import store as att_store
        archived = sorted((d, float(c)) for d, c in att_store.read_points("close_1d", sym)
                          if d <= end and c is not None and math.isfinite(float(c)) and float(c) > 0)
        if any(d >= start for d, _ in archived):
            rows = archived
    days = [DiscoveryPriceDay(date=d.isoformat(), close=c) for d, c in rows if d >= start]
    return DiscoveryPrice(symbol=sym, window=window, status="ok" if days else "no-data",
                          last_date=rows[-1][0].isoformat() if rows else None, days=days)


@attention_discovery_router.get("/readiness", response_model=DiscoveryReadinessResponse)
def get_discovery_readiness(window: int = Query(default=30)) -> DiscoveryReadinessResponse:
    """v4 shadow readiness report per coin type (FR-8, AC-8, D3-5). Store and config only."""
    if window not in WINDOWS:
        raise HTTPException(status_code=422, detail="window must be 7, 30 or 90")
    return readiness.build_readiness(utc_today(), window=window)


@attention_discovery_router.get("/mindshare", response_model=MindshareV2Response)
def get_discovery_mindshare(days: int = Query(default=30, ge=7, le=90)) -> MindshareV2Response:
    """Mindshare v2 over Discovery's 11 coin narratives (FR-22, AC-12, D3-8). Store and config only."""
    return mindshare_v2.build_mindshare_v2(utc_today(), days=days)


@attention_discovery_router.get("/calibration", response_model=CalibrationReportResponse)
def get_discovery_calibration() -> CalibrationReportResponse:
    """Latest offline calibration read-out (D5-9, AC-15). Stored report only; never computes or applies weights."""
    doc = calibration_report.latest_report()
    if doc is None:
        return CalibrationReportResponse(
            status="no-data",
            chart_health=chart_health_for_status(
                "no-data",
                source="attention_discovery_calibration",
                reason="no-calibration-report",
                dataset_id="attention_discovery",
            ),
        )
    st = str(doc.get("status") or "diagnostics-only")
    h_status = "ok" if st in ("suggestion", "diagnostics-only", "rejected") else "unavailable"
    return CalibrationReportResponse(
        run_id=doc.get("run_id"),
        run_date=doc.get("run_date"),
        status=st,  # type: ignore[arg-type]
        canary_status=doc.get("canary_status"),
        mixed_freeze_timing=bool(doc.get("mixed_freeze_timing", False)),
        m_trials=int(doc.get("m_trials") or 0),
        date_start=doc.get("date_start"),
        date_end=doc.get("date_end"),
        horizons=doc.get("horizons") or [],
        chart_health=chart_health_for_status(
            h_status,
            source="attention_discovery_calibration",
            as_of=doc.get("run_date"),
            dataset_id="attention_discovery",
        ),
    )
