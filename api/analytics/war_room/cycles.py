"""Read-only war-room configuration, cycle comparison curves, and reported-day flow sums (Step F, F-3 PR 2).

Reads only stored data (catalog index, lake/cache files, `api/data/btc_cycles.json`, and read-only user markers).
Never fetches from any outside provider, never writes files, and never stitches two price exchanges together.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import json
import math
from pathlib import Path
from typing import Any

import pandas as pd

import api.data as api_data
from api.analytics.catalog import reads, registry, sources
from api.analytics.chart_health import chart_health_for_status
from api.data import bitview_adapter, catalog_store, chart_markers, etf_flows_adapter, treasury_bills_adapter
from api.data.supervisor_store import iso_z
from api.models.war_room import (
    ContextSeriesOption,
    CycleCurve,
    CycleDefinition,
    CyclePoint,
    CyclesMeta,
    FlowSeriesName,
    FlowSumPoint,
    PriceSourceInfo,
    ReadOnlyMarker,
    WarRoomConfigResponse,
    WarRoomCyclesResponse,
    WarRoomFlowsResponse,
)

WAR_ROOM_QUESTION = "What did Bitcoin look like at this point in earlier cycles?"
BITVIEW_BADGE = bitview_adapter.STH_BADGE
PROVISIONAL_BADGE = "Provisional: newest days have missing issuers"
KRAKEN_DISPLAY_FROM = "2015-01-01"
FALLBACK_BTC_1D_GROUPS = ("ohlcv:hyperliquid-perp:BTC:1d",)
BTC_INSTRUMENTS = frozenset({"BTC", "BTCUSD", "BTCUSDT"})
CYCLES_FILE = Path(api_data.__file__).resolve().parent / "btc_cycles.json"
FLOW_WINDOWS: dict[FlowSeriesName, tuple[int, ...]] = {"etf_flows": (5, 14), "treasury_bills": (5, 14, 20, 65)}
MAX_REPORTED_DAY_GAP = 5  # allows weekends (3d) and US holiday stretches (4-5d); flags longer outages
_EXCHANGE_LABELS = {
    "kraken-spot-history": "Kraken Spot",
    "hyperliquid-perp": "Hyperliquid Perp",
    "binance-spot": "Binance Spot",
    "binance-usdm": "Binance USD-M",
    "binance-usdm-hourly": "Binance USD-M",
}


@dataclass(frozen=True)
class ReportedRow:
    day: date
    value: float | None
    issuers_reported_count: int | None = None
    is_provisional: bool | None = None
    quality_flag: str | None = None


def _ms_to_iso_date(ms: int | None) -> str | None:
    return None if ms is None else datetime.fromtimestamp(ms / 1000, tz=timezone.utc).date().isoformat()


def _date_to_ms(day: date) -> int:
    return int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp() * 1000)


def load_cycles_config(path: Path | None = None) -> CyclesMeta:
    """Load read-only cycle boundaries from `api/data/btc_cycles.json`."""
    raw = json.loads((path or CYCLES_FILE).read_text(encoding="utf-8"))
    cycles = [
        CycleDefinition(anchor_date=c.get("anchor_date") or c["start_date"], **{k: v for k, v in c.items() if k != "anchor_date"})
        for c in raw["cycles"]
    ]
    return CyclesMeta(heading=raw["heading"], cycles=cycles)


def _has_complete_group(have: registry.Index, group: str) -> bool:
    close = have.entries.get(f"{group}:close")
    return close is not None and close.meta["ohlc_group"] == group and close.meta["first_event_ms"] is not None


def resolve_btc_price_source(have: registry.Index) -> PriceSourceInfo:
    """Pick one single BTC daily OHLC source: Kraken first, else one named fallback; never merge two exchanges."""
    kraken_1d = sources.KRAKEN_BTC_1D_GROUP
    chosen: str | None = kraken_1d if _has_complete_group(have, kraken_1d) else None
    is_fallback = chosen is None
    if chosen is None:
        chosen = next((g for g in FALLBACK_BTC_1D_GROUPS if _has_complete_group(have, g)), None)
    if chosen is None:
        for sid, entry in have.entries.items():
            if not sid.endswith(":1d:close") or entry.meta["ohlc_group"] is None or entry.meta["first_event_ms"] is None:
                continue
            parts = registry.parse_series_id(sid)
            if parts and parts["family"] == "ohlcv" and parts["instrument"] in BTC_INSTRUMENTS:
                chosen = entry.meta["ohlc_group"]
                break

    if chosen is None:
        return PriceSourceInfo(
            available=False,
            unavailable_reason="No Bitcoin daily price series stored yet; turn on lake_kraken_history or refresh screener_ohlcv.",
            chart_health=chart_health_for_status(
                "unavailable", source="lake_kraken_history", reason="No Bitcoin daily price series stored yet", dataset_id="lake_kraken_history"
            ),
        )

    meta = have.entries[f"{chosen}:close"].meta
    parts = registry.parse_series_id(f"{chosen}:close") or {}
    source_id, instrument = parts.get("source_id", ""), parts.get("instrument", "BTC")
    exchange = _EXCHANGE_LABELS.get(source_id, source_id.replace("-", " ").title())
    candidate_1w = sources.KRAKEN_BTC_1W_GROUP if not is_fallback else f"{parts.get('family', 'ohlcv')}:{source_id}:{instrument}:1w"
    first_date = _ms_to_iso_date(meta["first_event_ms"])
    ds = meta["dataset_id"]
    note = (
        f"Single-source fallback ({exchange}) while lake_kraken_history is off or empty; never merged with another exchange."
        if is_fallback else "Kraken BTC/USD daily spot history (stored from 2013-10-06 for warm-up, shown from 2015-01-01)."
    )
    return PriceSourceInfo(
        available=True, exchange=exchange, source_id=source_id, instrument=instrument, dataset_id=ds,
        source_kind=meta["source_kind"], ohlc_group_1d=chosen,
        ohlc_group_1w=candidate_1w if _has_complete_group(have, candidate_1w) else None,
        display_from_date=first_date if is_fallback else KRAKEN_DISPLAY_FROM,
        first_date=first_date, last_date=_ms_to_iso_date(meta["last_event_ms"]),
        is_fallback=is_fallback, note=note, chart_health=registry.health([ds])[ds],
    )


def _etf_provisional_summary(df: pd.DataFrame) -> tuple[int, int | None, bool | None]:
    if df.empty:
        return 0, None, None
    prov_count = int(df["is_provisional"].fillna(False).astype(bool).sum())
    last = df.iloc[-1]
    return (
        prov_count,
        None if pd.isna(last["issuers_reported_count"]) else int(last["issuers_reported_count"]),
        None if pd.isna(last["is_provisional"]) else bool(last["is_provisional"]),
    )


def _flow_label(series: FlowSeriesName, window: int) -> str:
    if series == "etf_flows":
        return f"Spot-BTC ETF net flows ({window} reported days sum)"
    suffix = {20: ", ~4 weeks", 65: ", ~13 weeks"}.get(window, "")
    return f"US Treasury bills net issuance ({window} reported days sum{suffix})"


def _build_context_menu(have: registry.Index, etf_df: pd.DataFrame) -> list[ContextSeriesOption]:
    prov_count, latest_issuers, latest_prov = _etf_provisional_summary(etf_df)
    etf_badge = PROVISIONAL_BADGE if prov_count > 0 else None
    tbill_note = "Backfill history before first live capture has unknown arrival time."

    specs: list[dict[str, Any]] = [
        {"id": "mvrv", "label": "MVRV", "data_source": "catalog", "series_id": "htf:justowling:BTC:1d:mvrv",
         "companion_transform": "expanding_share_below", "dataset_id": "htf_evidence", "unit": "multiple",
         "mutable_warning": True, "badge": BITVIEW_BADGE, "link_path": "/bitcoin-context",
         "unavailable_reason": "Unavailable — Bitcoin Context generation not stored yet"},
        {"id": "mvrv_z", "label": "MVRV Z (causal expanding)", "data_source": "catalog",
         "series_id": "htf:justowling:BTC:1d:mvrv_z", "dataset_id": "htf_evidence", "unit": "standard deviations",
         "mutable_warning": True, "badge": BITVIEW_BADGE, "link_path": "/bitcoin-context",
         "unavailable_reason": "Unavailable — needs at least 365 days of MVRV and realized cap"},
        {"id": "sth_realized_price", "label": "Short-term holder realized price", "data_source": "catalog",
         "series_id": "htf:bitview:BTC:1d:sth_realized_price", "dataset_id": "htf_evidence", "unit": "USD",
         "mutable_warning": True, "badge": BITVIEW_BADGE, "link_path": "/bitcoin-context",
         "unavailable_reason": "Unavailable — Bitview short-term holder sidecar not stored yet"},
        {"id": "sth_sopr_24h", "label": "Short-term holder SOPR 24h", "data_source": "catalog",
         "series_id": "htf:bitview:BTC:1d:sth_sopr_24h", "dataset_id": "htf_evidence", "unit": "ratio",
         "mutable_warning": True, "badge": BITVIEW_BADGE, "link_path": "/bitcoin-context",
         "unavailable_reason": "Unavailable — Bitview short-term holder sidecar not stored yet"},
        {"id": "stablecoin_supply", "label": "Stablecoin supply (DefiLlama)", "data_source": "catalog",
         "series_id": "stablecoins:defillama:all:1d:circulating_usd", "dataset_id": "defillama_stablecoins", "unit": "USD",
         "note": "DefiLlama aggregate USD-pegged supply; double-counted coins are not filtered out yet.",
         "link_path": "/regime", "unavailable_reason": "Unavailable — DefiLlama stablecoin cache is empty"},
        {"id": "etf_flows_5d", "label": _flow_label("etf_flows", 5), "data_source": "war_room_flows",
         "series_id": "flows:farside:btc_spot:1d:net_flow_usd_m", "flow_series": "etf_flows", "window_reported_days": 5,
         "dataset_id": "liqtide", "unit": "USD millions", "badge": etf_badge, "link_path": "/regime",
         "unavailable_reason": "Unavailable — Farside ETF flows cache is empty"},
        {"id": "etf_flows_14d", "label": _flow_label("etf_flows", 14), "data_source": "war_room_flows",
         "series_id": "flows:farside:btc_spot:1d:net_flow_usd_m", "flow_series": "etf_flows", "window_reported_days": 14,
         "dataset_id": "liqtide", "unit": "USD millions", "badge": etf_badge, "link_path": "/regime",
         "unavailable_reason": "Unavailable — Farside ETF flows cache is empty"},
        {"id": "net_liquidity", "label": "FRED Net Liquidity", "data_source": "catalog",
         "series_id": "regime:justowling:net_liquidity:1d:value", "dataset_id": "fred_liquidity", "unit": "USD",
         "link_path": "/regime", "unavailable_reason": "Unavailable — FRED liquidity series not cached yet"},
        {"id": "broad_dollar", "label": "FRED Broad Dollar (DTWEXBGS)", "data_source": "catalog",
         "series_id": "macro:fred:DTWEXBGS:-:value", "dataset_id": "fred_liquidity", "unit": "index",
         "link_path": "/regime", "unavailable_reason": "Unavailable — FRED DTWEXBGS not cached yet"},
        {"id": "baa10y", "label": "FRED Baa Corporate Spread (BAA10Y)", "data_source": "catalog",
         "series_id": "macro:fred:BAA10Y:-:value", "dataset_id": "lake_fred_alfred", "unit": "percent",
         "link_path": "/regime", "unavailable_reason": "Unavailable — turn on lake_fred_alfred (needs free FRED key)"},
        {"id": "vix_3m", "label": "FRED VIX / 3M VIX (VIXCLS / VXVCLS)", "data_source": "catalog",
         "series_id": "macro:fred:VIXCLS:-:value", "companion_series_id": "macro:fred:VXVCLS:-:value",
         "dataset_id": "lake_fred_alfred", "unit": "index", "link_path": "/regime",
         "unavailable_reason": "Unavailable — turn on lake_fred_alfred (needs free FRED key)"},
        {"id": "treasury_bills_4w", "label": _flow_label("treasury_bills", 20), "data_source": "war_room_flows",
         "series_id": treasury_bills_adapter.SERIES_ID, "flow_series": "treasury_bills", "window_reported_days": 20,
         "dataset_id": "lake_treasury_bills", "unit": "USD millions", "note": tbill_note,
         "unavailable_reason": "Unavailable — turn on lake_treasury_bills"},
        {"id": "treasury_bills_13w", "label": _flow_label("treasury_bills", 65), "data_source": "war_room_flows",
         "series_id": treasury_bills_adapter.SERIES_ID, "flow_series": "treasury_bills", "window_reported_days": 65,
         "dataset_id": "lake_treasury_bills", "unit": "USD millions", "note": tbill_note,
         "unavailable_reason": "Unavailable — turn on lake_treasury_bills"},
        {"id": "option_skew_iv", "label": "Option skew and volatility", "data_source": "unavailable",
         "series_id": None, "dataset_id": "direction_option_marks", "unit": "percent",
         "unavailable_reason": "Option archive summary not wired yet; too short for a comparison between cycles"},
        {"id": "open_interest_coin", "label": "BTC Open Interest (coins, Binance USD-M)", "data_source": "catalog",
         "series_id": "perp:binance-usdm-metrics:BTCUSDT:1h:open_interest_coin", "dataset_id": "lake_xv_binance_hourly",
         "unit": "coins", "note": "Raw open interest in coins; circulating-supply ratio is not wired yet.",
         "unavailable_reason": "Unavailable — turn on lake_xv_binance_hourly"},
    ]

    health_by_ds = registry.health(sorted({s["dataset_id"] for s in specs}))
    out: list[ContextSeriesOption] = []
    for s in specs:
        is_etf = s.get("flow_series") == "etf_flows"
        if s["data_source"] == "unavailable":
            avail = False
        elif is_etf:
            avail = not etf_df.empty
        else:
            comp = s.get("companion_series_id")
            avail = (s["series_id"] in have.entries) and (comp is None or comp in have.entries)
        extra = (
            {"provisional_days_count": prov_count, "latest_issuers_reported_count": latest_issuers, "latest_is_provisional": latest_prov}
            if is_etf else {}
        )
        out.append(ContextSeriesOption(
            **{k: v for k, v in s.items() if k != "unavailable_reason"},
            available=avail,
            unavailable_reason=None if avail else s["unavailable_reason"],
            chart_health=health_by_ds[s["dataset_id"]],
            **extra,
        ))
    return out


def build_config() -> WarRoomConfigResponse:
    """Assemble `/api/war-room/config` from stored catalog index, cycle boundaries, and read-only user markers."""
    have = registry.index()
    problems = dict(have.problems)
    price_source = resolve_btc_price_source(have)
    markers: list[ReadOnlyMarker] = []
    try:
        markers = [ReadOnlyMarker(id=m.id, timestamp=m.timestamp, label=m.label) for m in chart_markers.read_chart_markers().markers]
    except chart_markers.MarkerError as exc:
        problems["user_markers"] = exc.code

    return WarRoomConfigResponse(
        generated_at=iso_z(datetime.now(timezone.utc)), question=WAR_ROOM_QUESTION, price_source=price_source,
        cycles_meta=load_cycles_config(), context_series=_build_context_menu(have, etf_flows_adapter.read_cached()),
        user_markers=markers, problems=problems, chart_health=price_source.chart_health,
    )


def _read_daily_closes(price_source: PriceSourceInfo) -> dict[date, float]:
    """Read daily closing prices from the single resolved BTC source only (never mixes two exchanges)."""
    if not price_source.available or not price_source.ohlc_group_1d or not price_source.first_date or not price_source.last_date:
        return {}
    close_id = f"{price_source.ohlc_group_1d}:close"
    from_ms = _date_to_ms(date.fromisoformat(price_source.first_date))
    to_ms = _date_to_ms(date.fromisoformat(price_source.last_date)) + 86_400_000 - 1
    if price_source.source_kind == "lake":
        rows = reads.from_lake([close_id], from_ms, to_ms, as_of_ms=None, ingest_cutoff=None, availability="observed").get(close_id)
    else:
        raw = reads.from_files([close_id], from_ms, to_ms).get(close_id)
        rows = None if isinstance(raw, Exception) else raw
    if rows is None or not len(rows.t_ms):
        return {}
    return {
        datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).date(): float(val)
        for ms, val in zip(rows.t_ms.tolist(), rows.value.tolist())
        if math.isfinite(val) and val > 0
    }


def build_cycles() -> WarRoomCyclesResponse:
    """Compute normalized cycle curves (`day_offset`, `multiple = close / start_close`) in Python; gaps stay null."""
    price_source = resolve_btc_price_source(registry.index())
    meta = load_cycles_config()
    closes = _read_daily_closes(price_source) if price_source.available else {}
    last_day = max(closes) if closes else None

    curves: list[CycleCurve] = []
    for c in meta.cycles:
        head = c.model_dump(exclude={"note"})
        anchor, start = date.fromisoformat(c.anchor_date), date.fromisoformat(c.start_date)
        start_close = closes.get(anchor)
        if not closes or start_close is None or last_day is None:
            reason = price_source.unavailable_reason if not price_source.available else f"Price series has no bar on {c.anchor_date}"
            curves.append(CycleCurve(**head, available=False, unavailable_reason=reason))
            continue
        end_limit = min(date.fromisoformat(c.end_date), last_day) if c.end_date else last_day
        if end_limit < start:
            curves.append(CycleCurve(**head, available=False, unavailable_reason="No price bars inside cycle window", start_close=start_close))
            continue
        points: list[CyclePoint] = []
        observed = gaps = 0
        day = start
        while day <= end_limit:
            val = closes.get(day)
            if val is None:
                gaps += 1
                points.append(CyclePoint(date=day.isoformat(), day_offset=(day - anchor).days, close=None, multiple=None))
            else:
                observed += 1
                points.append(CyclePoint(date=day.isoformat(), day_offset=(day - anchor).days, close=val, multiple=val / start_close))
            day += timedelta(days=1)
        curves.append(CycleCurve(
            **head, available=observed > 0, unavailable_reason=None if observed > 0 else "No price bars inside cycle window",
            start_close=start_close, observed_days=observed, gap_count=gaps, points=points,
        ))

    return WarRoomCyclesResponse(
        generated_at=iso_z(datetime.now(timezone.utc)), heading=meta.heading,
        price_source=price_source, cycles=curves, chart_health=price_source.chart_health,
    )


def compute_reported_day_sums(
    rows: list[ReportedRow], window: int, *, max_gap_days: int = MAX_REPORTED_DAY_GAP, track_provisional: bool = False
) -> list[FlowSumPoint]:
    """Rolling sum over `window` reported days (weekends/holidays absent by design).

    A missing value inside the window OR an unexpected calendar gap (> `max_gap_days`) between consecutive
    reported days marks `gap=True`, makes `sum_value=None`, and reports fewer than `window` reported days.
    """
    ordered = sorted(rows, key=lambda r: r.day)
    out: list[FlowSumPoint] = []
    for i, cur in enumerate(ordered):
        seg = ordered[max(0, i - window + 1) : i + 1]
        has_null = any(r.value is None or not math.isfinite(r.value) for r in seg)
        last_gap_idx = max((k for k in range(1, len(seg)) if (seg[k].day - seg[k - 1].day).days > max_gap_days), default=-1)
        has_long_gap = last_gap_idx >= 0
        gap = has_null or has_long_gap
        tail = seg[last_gap_idx:] if has_long_gap else seg
        valid_count = sum(1 for r in tail if r.value is not None and math.isfinite(r.value))
        complete = len(seg) == window and not gap
        sum_val = float(sum(r.value for r in seg if r.value is not None)) if complete else None
        reported_days = window if complete else min(valid_count, window - 1) if gap else valid_count
        daily = None if (cur.value is None or not math.isfinite(cur.value)) else float(cur.value)
        out.append(FlowSumPoint(
            date=cur.day.isoformat(), timestamp_ms=_date_to_ms(cur.day), daily_value=daily, sum_value=sum_val,
            reported_days=reported_days, gap=gap, issuers_reported_count=cur.issuers_reported_count,
            is_provisional=cur.is_provisional,
            window_has_provisional=any(r.is_provisional is True for r in seg) if track_provisional else None,
            quality_flag=cur.quality_flag,
        ))
    return out


def build_flows(series: FlowSeriesName, window: int) -> WarRoomFlowsResponse:
    """Compute reported-day flow sums for Farside spot-BTC ETFs or US Treasury bills."""
    now_iso, label = iso_z(datetime.now(timezone.utc)), _flow_label(series, window)
    if series == "etf_flows":
        dataset_id, series_id, unit = "liqtide", "flows:farside:btc_spot:1d:net_flow_usd_m", "USD millions"
        df, health = etf_flows_adapter.read_cached(), registry.health([dataset_id])[dataset_id]
        if df.empty:
            return WarRoomFlowsResponse(
                generated_at=now_iso, series=series, series_id=series_id, dataset_id=dataset_id, label=label, unit=unit,
                window_reported_days=window, available=False, unavailable_reason="No spot-BTC ETF flow rows cached yet", chart_health=health,
            )
        rows = [
            ReportedRow(
                day=pd.Timestamp(r.date).date(),
                value=None if pd.isna(r.net_flow_usd_m) else float(r.net_flow_usd_m),
                issuers_reported_count=None if pd.isna(r.issuers_reported_count) else int(r.issuers_reported_count),
                is_provisional=None if pd.isna(r.is_provisional) else bool(r.is_provisional),
            )
            for r in df.itertuples(index=False)
        ]
        prov_count, _, _ = _etf_provisional_summary(df)
        return WarRoomFlowsResponse(
            generated_at=now_iso, series=series, series_id=series_id, dataset_id=dataset_id, label=label, unit=unit,
            window_reported_days=window, available=True, badge=PROVISIONAL_BADGE if prov_count > 0 else None,
            provisional_days_count=prov_count, points=compute_reported_day_sums(rows, window, track_provisional=True), chart_health=health,
        )

    dataset_id, series_id, unit = treasury_bills_adapter.DATASET_ID, treasury_bills_adapter.SERIES_ID, treasury_bills_adapter.UNIT
    health, df = registry.health([dataset_id])[dataset_id], pd.DataFrame()
    if (catalog_store.lake_root() / "catalog.sqlite3").is_file():
        try:
            df = catalog_store.latest([series_id])
        except (ValueError, catalog_store.LakeUnavailable, catalog_store.LakeBusy):
            df = pd.DataFrame()
    if df.empty:
        return WarRoomFlowsResponse(
            generated_at=now_iso, series=series, series_id=series_id, dataset_id=dataset_id, label=label, unit=unit,
            window_reported_days=window, available=False, unavailable_reason="Unavailable — turn on lake_treasury_bills", chart_health=health,
        )
    rows = [
        ReportedRow(
            day=pd.Timestamp(r.event_ts_utc).tz_convert("UTC").date(),
            value=None if (pd.isna(r.value) or str(r.quality_flag) in ("missing", "absent")) else float(r.value),
            quality_flag=str(r.quality_flag),
        )
        for r in df.itertuples(index=False)
    ]
    has_backfill = any(r.quality_flag == "backfill" for r in rows)
    return WarRoomFlowsResponse(
        generated_at=now_iso, series=series, series_id=series_id, dataset_id=dataset_id, label=label, unit=unit,
        window_reported_days=window, available=True,
        note="Backfill history before first live capture has unknown arrival time." if has_backfill else None,
        has_backfill=has_backfill, points=compute_reported_day_sums(rows, window, track_provisional=False), chart_health=health,
    )
