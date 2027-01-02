"""Build the GET /api/onchain/growth and /chains responses (chain-growth RFC-4).

Read-only: reads the archived series via `cache.read_onchain_series` and the
chain list via `load_chains`. Never calls an adapter, never writes.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import math

import pandas as pd

from api.analytics.chart_health import chart_health_for_status
from api.analytics.onchain import growth
from api.analytics.onchain.comparison import (
    ALTERNATIVE_METHOD,
    DEFAULT_RANGE_DAYS,
    LOG_SCALE_DEFAULT,
    NORMALIZATION_METHOD,
    STATISTICAL_METHOD,
    build_comparison_series,
)
from api.data import cache, ethbeat_adapter
from api.data.chain_growth_config import ChainConfig, load_chains
from api.data.onchain_sources import SOURCES
from api.models.onchain_activity import (
    ChainGrowth,
    ChainInfo,
    ChainMetricInfo,
    Comparison,
    ComparisonSeriesModel,
    CrossCheck,
    FloorRamp,
    FloorRampEventModel,
    GrowthParams,
    GrowthPoint,
    GrowthSeries,
    OnchainChainsResponse,
    OnchainGrowthResponse,
)

METRICS = ("active_addresses", "transactions")
STALE_AFTER_DAYS = 3  # a series whose last fetch is older than this is `stale`
MAX_GAP_DAYS = 1  # daily series: any missing day breaks the line
CROSS_CHECK_WINDOW_DAYS = 90
NO_ARCHIVE_REASON = "no-archived-data"

# ETHBEAT only publishes transaction counts.
CROSS_CHECK_METRICS = frozenset({"transactions"})


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _series(df: pd.DataFrame) -> pd.Series:
    if df.empty:
        return pd.Series(dtype=float)
    return pd.Series(df["value"].to_numpy(float), index=pd.to_datetime(df["date"]))


def _last_as_of(df: pd.DataFrame) -> str | None:
    vals = df["as_of_utc"].dropna() if not df.empty else []
    return max(vals) if len(vals) else None


def is_stale(last_as_of_utc: str | None, now: datetime) -> bool:
    """Stale when the most recent fetch is more than STALE_AFTER_DAYS old."""
    if last_as_of_utc is None:
        return True
    ts = pd.Timestamp(last_as_of_utc)
    if ts.tzinfo is None:
        ts = ts.tz_localize("UTC")
    return (now - ts.to_pydatetime()) > timedelta(days=STALE_AFTER_DAYS)


def _round(v: float | None) -> float | None:
    if v is None or pd.isna(v):
        return None
    f = float(v)
    return round(f, 4) if math.isfinite(f) else None


def _points(raw: pd.Series, launch_date: str | None) -> list[GrowthPoint]:
    daily = growth.to_daily(raw)
    post = growth.post_launch(daily, launch_date)
    e7 = growth.ema(post, growth.EMA_FAST_SPAN)
    e28 = growth.ema(post, growth.EMA_SPAN)
    launch = pd.Timestamp(launch_date) if launch_date else None
    out: list[GrowthPoint] = []
    prev = None
    for d, v in raw.sort_index().items():
        pre = launch is not None and d < launch
        out.append(GrowthPoint(
            date=d.date().isoformat(),
            value=float(v),
            ema7=None if pre else _round(e7.get(d, float("nan"))),
            ema28=None if pre else _round(e28.get(d, float("nan"))),
            gap_before=prev is not None and (d - prev).days > MAX_GAP_DAYS,
            pre_launch=pre,
        ))
        prev = d
    return out


def cross_check_summary(source: str, primary: pd.Series, check: pd.Series) -> CrossCheck:
    """(primary - check) / check, in %. Display-only. A check that stopped days ago says nothing about today's values."""
    base = CrossCheck(source=source, redistributable=ethbeat_adapter.REDISTRIBUTABLE)
    j = pd.concat([primary, check], axis=1, join="inner").dropna()
    j = j[j.iloc[:, 1] > 0]
    if j.empty or primary.index.max() - j.index.max() > pd.Timedelta(days=STALE_AFTER_DAYS):
        return base
    j = j[j.index >= j.index.max() - pd.Timedelta(days=CROSS_CHECK_WINDOW_DAYS - 1)]
    div = (j.iloc[:, 0] - j.iloc[:, 1]) / j.iloc[:, 1] * 100.0
    return base.model_copy(update={
        "latest_common_date": j.index.max().date().isoformat(),
        "latest_divergence_pct": round(float(div.iloc[-1]), 4),
        "median_abs_divergence_pct_90d": round(float(div.abs().median()), 4),
    })


def _unavailable(chain: ChainConfig, reason: str, source: str | None = None) -> ChainGrowth:
    return ChainGrowth(
        id=chain.id, label=chain.label, launch_date=chain.launch_date,
        limited_history=chain.limited_history, status="unavailable", unavailable_reason=reason,
        chart_health=chart_health_for_status(
            "unavailable",
            source=source,
            reason=reason,
            dataset_id=SOURCES[source].dataset_id if source else "onchain_growth",
        ),
    )


def build_growth_response(
    metric: str,
    start: date | None = None,
    now: datetime | None = None,
    chains: list[ChainConfig] | None = None,
) -> OnchainGrowthResponse:
    now = now or _utcnow()
    chains = [c for c in (load_chains() if chains is None else chains) if c.enabled]

    entries: list[tuple[ChainConfig, pd.Series | None, ChainGrowth]] = []
    grid: set[str] = set()
    for chain in chains:
        src = chain.metric(metric)
        if src is None or src.source not in SOURCES:
            reason = (src.unavailable_reason if src else None) or "source-unavailable"
            entries.append((chain, None, _unavailable(chain, reason)))
            continue
        df = cache.read_onchain_series(src.source, chain.id, metric)
        raw = _series(df).dropna()
        if raw.empty:
            entries.append((chain, None, _unavailable(chain, NO_ARCHIVE_REASON, src.source)))
            continue
        provider = SOURCES[src.source]
        grid.update(d.date().isoformat() for d in raw.index)
        post = growth.post_launch(growth.to_daily(raw), chain.launch_date)
        fr = growth.detect_floor_ramp(post)
        last_as_of = _last_as_of(df)
        cc = None
        if chain.cross_check is not None and metric in CROSS_CHECK_METRICS:
            cdf = cache.read_onchain_series(chain.cross_check.source, chain.id, metric)
            cc = cross_check_summary(chain.cross_check.source, raw, _series(cdf).dropna())
        obs_post = post.dropna()
        e28_post = growth.ema(post, growth.EMA_SPAN)
        spike_bounds = growth.compute_spike_bounds(post, e28_post)
        chain_status = "stale" if is_stale(last_as_of, now) else "ok"
        chain_last_day = raw.index.max().date().isoformat() if not raw.empty else None
        item = ChainGrowth(
            id=chain.id, label=chain.label, launch_date=chain.launch_date,
            limited_history=chain.limited_history,
            status=chain_status,
            history_start_date=obs_post.index[0].date().isoformat() if not obs_post.empty else None,
            series=GrowthSeries(
                source=src.source, method=provider.methods[metric],
                definition_note=provider.notes.get(metric),
                attribution=provider.attribution,
                redistributable=provider.redistributable,
                max_gap_days=MAX_GAP_DAYS, last_as_of_utc=last_as_of,
                y_cap=_round(spike_bounds.y_cap),
                peak_value=_round(spike_bounds.peak_value),
                peak_date=spike_bounds.peak_date.isoformat() if spike_bounds.peak_date else None,
                spike_dates=[d.isoformat() for d in spike_bounds.spike_dates],
                points=_points(raw, chain.launch_date),
            ),
            floor_ramp=FloorRamp(
                state=fr.state,
                events=[FloorRampEventModel(floor_date=e.floor_date.isoformat(), ramp_date=e.ramp_date.isoformat()) for e in fr.events],
                min_history_days=growth.MIN_HISTORY_DAYS,
                history_days=fr.history_days,
                gate_met_on=fr.gate_met_on.isoformat() if fr.gate_met_on else None,
            ),
            cross_check=cc,
            chart_health=chart_health_for_status(
                chain_status,
                source=src.source,
                as_of=chain_last_day,
                fetched_at=last_as_of,
                reason="stale-data" if chain_status == "stale" else None,
                dataset_id=provider.dataset_id,
            ),
        )
        entries.append((chain, post, item))

    grid_dates = sorted(grid)
    if start is None:
        start = (date.fromisoformat(grid_dates[-1]) if grid_dates else now.date()) - timedelta(days=DEFAULT_RANGE_DAYS)
    comp = []
    for chain, post, _ in entries:
        if post is None:
            continue
        cs = build_comparison_series(chain.id, post, start, grid_dates)
        comp.append(ComparisonSeriesModel(
            chain_id=cs.chain_id,
            rebase_date=cs.rebase_date.isoformat() if cs.rebase_date else None,
            rebased_late=cs.rebased_late,
            index_values=[_round(v) for v in cs.index_values],
            pct_above_low_values=[_round(v) for v in cs.pct_above_low_values],
            rolling_z_values=[_round(v) for v in cs.rolling_z_values],
        ))

    generated_utc = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    chain_items = [item for _, _, item in entries]
    on_page = {item.series.source for item in chain_items if item.series is not None}
    if not chain_items or all(c.status == "unavailable" for c in chain_items):
        agg_status = "unavailable"
    elif any(c.status != "ok" for c in chain_items):
        agg_status = "warning"
    else:
        agg_status = "ok"
    return OnchainGrowthResponse(
        generated_utc=generated_utc,
        metric=metric,
        grid_dates=grid_dates,
        attributions=[s.attribution for name, s in SOURCES.items() if name in on_page],
        params=GrowthParams(
            ema_span=growth.EMA_SPAN, ema_fast_span=growth.EMA_FAST_SPAN,
            window_days=growth.WINDOW_DAYS, recovery_pct=growth.RECOVERY_PCT,
            sustain_days=growth.SUSTAIN_DAYS, spacing_days=growth.SPACING_DAYS,
            floor_state_pct=growth.FLOOR_STATE_PCT, min_history_days=growth.MIN_HISTORY_DAYS,
            stale_after_days=STALE_AFTER_DAYS,
        ),
        chains=chain_items,
        comparison=Comparison(
            normalization_method=NORMALIZATION_METHOD, alternative_method=ALTERNATIVE_METHOD,
            statistical_method=STATISTICAL_METHOD,
            start_date=start.isoformat(), log_scale_default=LOG_SCALE_DEFAULT, series=comp,
        ),
        chart_health=chart_health_for_status(
            agg_status,
            source=", ".join(name for name in SOURCES if name in on_page) or None,
            as_of=grid_dates[-1] if grid_dates else None,
            fetched_at=generated_utc,
            dataset_id="onchain_growth",
        ),
    )


def build_chains_response(chains: list[ChainConfig] | None = None) -> OnchainChainsResponse:
    chains = load_chains() if chains is None else chains
    return OnchainChainsResponse(chains=[
        ChainInfo(
            id=c.id, label=c.label, enabled=c.enabled, launch_date=c.launch_date,
            limited_history=c.limited_history,
            metrics=[ChainMetricInfo(metric=name, source=m.source, unavailable_reason=m.unavailable_reason) for name, m in c.metrics],
            cross_check_source=c.cross_check.source if c.cross_check else None,
        )
        for c in chains
    ])
