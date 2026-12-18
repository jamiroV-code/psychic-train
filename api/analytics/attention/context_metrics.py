"""Read-only Discovery context facts (FR-23) and context metrics (FR-24, F-9..F-11, V-09).

Store and config only; no network. Never mutates or feeds any score, covered_weight, rising_weight or trigger field.
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import date, timedelta
from pathlib import Path
from statistics import mean

from api.analytics.attention import discovery
from api.data.attention import registry, scoring_settings, source_catalog, store
from api.models.discovery import (
    DiscoveryCategory,
    DiscoveryCategoryMetrics,
    DiscoveryCoin,
    DiscoveryCoinContext,
    DiscoveryCoinMetrics,
    DiscoveryResponse,
)

V4_CONFIG_PATH = discovery.V4_CONFIG_PATH


def early_vs_late(early_pct: float | None, late_pct: float | None) -> float | None:
    """F-10 / V-09: ln(1 + E/100) - ln(1 + L/100); None when either side is empty or factor <= 0."""
    if early_pct is None or late_pct is None:
        return None
    ef = 1.0 + early_pct / 100.0
    lf = 1.0 + late_pct / 100.0
    if ef <= 0.0 or lf <= 0.0:
        return None
    return math.log(ef) - math.log(lf)


def excess_return_range(excess_ratio: float | None) -> str | None:
    """F-11 numeric range only (never a named bucket): <= +5%, +5% to +20%, > +20%."""
    if excess_ratio is None or not math.isfinite(excess_ratio):
        return None
    if excess_ratio <= 0.05:
        return "<= +5%"
    if excess_ratio <= 0.20:
        return "+5% to +20%"
    return "> +20%"


def prior_7d_excess_vs_btc(
    coin_closes: Mapping[date, float],
    btc_closes: Mapping[date, float],
    as_of: date,
) -> tuple[float | None, str | None]:
    """F-11: ln(close_t / close_{t-7}) - ln(btc_t / btc_{t-7}) on closed UTC daily bars."""
    d0 = as_of - timedelta(days=7)
    c1 = coin_closes.get(as_of)
    c0 = coin_closes.get(d0)
    b1 = btc_closes.get(as_of)
    b0 = btc_closes.get(d0)
    if not (c1 and c0 and b1 and b0) or min(c1, c0, b1, b0) <= 0:
        return None, None
    val = math.log(c1 / c0) - math.log(b1 / b0)
    return val, excess_return_range(val)


def participation_breadth(
    source_changes: Mapping[str, float],
    groups: Mapping[str, list[str]],
    thresholds: Mapping[str, float],
    default_threshold: float = 10.0,
    weights: Mapping[str, float] | None = None,
) -> tuple[int, int]:
    """F-9: (rising_groups, groups_with_data). Each independent source group counts once."""
    group_of = {m: g for g, members in groups.items() for m in members}
    ungrouped_with_data = 0
    ungrouped_rising = 0
    per_group: dict[str, list[float]] = {}  # group -> [total_w, rising_w]

    for src, chg in source_changes.items():
        if chg is None or not math.isfinite(chg):
            continue
        thr = float(thresholds.get(src, default_threshold))
        up = chg >= thr
        w = float((weights or {}).get(src, 1.0))
        if w <= 0:
            w = 1.0
        if src in group_of:
            tot = per_group.setdefault(group_of[src], [0.0, 0.0])
            tot[0] += w
            if up:
                tot[1] += w
        else:
            ungrouped_with_data += 1
            if up:
                ungrouped_rising += 1

    groups_with_data = ungrouped_with_data + len(per_group)
    rising_groups = ungrouped_rising + sum(
        1 for tot_w, up_w in per_group.values() if tot_w > 0 and up_w >= 0.5 * tot_w
    )
    return rising_groups, groups_with_data


def coverage_ratio(coins_ok: int, coins_in_narrative: int) -> float | None:
    """F-9: coins with state ok / coins in the narrative."""
    if coins_in_narrative <= 0:
        return None
    return coins_ok / coins_in_narrative


def _latest_point(source_name: str, symbol: str, as_of: date) -> float | None:
    pts = [p for p in store.read_points(source_name, symbol) if p[0] <= as_of]
    if not pts:
        return None
    return float(pts[-1][1])


def read_coin_context_facts(symbol: str, as_of: date) -> DiscoveryCoinContext | None:
    """FR-23: read-only per-coin context facts from P1a/P1c/P2 stores; returns None if all fields empty."""
    funding_bin = _latest_point("funding_binance", symbol, as_of)
    funding_hl = _latest_point("funding_hyperliquid", symbol, as_of)
    taker = _latest_point("taker_ratio_binance", symbol, as_of)
    ls = _latest_point("long_short_ratio_binance", symbol, as_of)

    buy_share: float | None = None
    liq_growth: float | None = None
    dex_rows = registry.clean_rows("dex_activity", symbol)
    dex_days = sorted(d for d in dex_rows if d <= as_of)
    if dex_days:
        latest_row = dex_rows[dex_days[-1]]
        buys = float(latest_row.extra.get("buys") or 0)
        sells = float(latest_row.extra.get("sells") or 0)
        if buys + sells > 0:
            buy_share = buys / (buys + sells)
        liq_now = latest_row.extra.get("liquidity_usd")
        if liq_now is not None and len(dex_days) >= 2:
            prev_row = dex_rows[dex_days[0]]
            liq_prev = prev_row.extra.get("liquidity_usd")
            if liq_prev and float(liq_prev) > 0:
                liq_growth = (float(liq_now) / float(liq_prev) - 1.0) * 100.0

    dex_share: float | None = None
    dex_vol = _latest_point("dex_volume_ctx", symbol, as_of)
    cex_vol = _latest_point("exchange_volume", symbol, as_of)
    if dex_vol is not None and cex_vol is not None and (dex_vol + cex_vol) > 0:
        dex_share = dex_vol / (dex_vol + cex_vol)

    views: float | None = None
    for vsrc in ("youtube_channels", "tiktok_rotated"):
        vrows = registry.clean_rows(vsrc, symbol)
        vdays = sorted(d for d in vrows if d <= as_of)
        if vdays:
            v = vrows[vdays[-1]].extra.get("views")
            if v is not None:
                views = (views or 0.0) + float(v)

    ctx = DiscoveryCoinContext(
        funding_binance=funding_bin,
        funding_hyperliquid=funding_hl,
        taker_ratio=taker,
        long_short_ratio=ls,
        buy_share=buy_share,
        dex_share_of_volume=dex_share,
        liquidity_growth=liq_growth,
        views=views,
    )
    if all(v is None for v in ctx.model_dump().values()):
        return None
    return ctx


def compute_early_late_from_changes(
    source_changes: Mapping[str, float],
    v4_cfg: dict,
) -> float | None:
    """Covered-weighted mean change over v4 early sources vs late sources -> F-10 log-ratio."""
    weights = v4_cfg.get("source_weights") or {}
    early_set = set(v4_cfg.get("early_sources") or ())
    late_set = set(source_catalog.LATE_SOURCES)

    e_num = e_den = l_num = l_den = 0.0
    for src, chg in source_changes.items():
        w = float(weights.get(src, 0.0))
        if w <= 0 or chg is None or not math.isfinite(chg):
            continue
        if src in early_set:
            e_num += w * chg
            e_den += w
        elif src in late_set:
            l_num += w * chg
            l_den += w
    e_mean = (e_num / e_den) if e_den > 0 else None
    l_mean = (l_num / l_den) if l_den > 0 else None
    return early_vs_late(e_mean, l_mean)


def _close_map(symbol: str) -> dict[date, float]:
    return {d: float(v) for d, v in store.read_points("close_1d", symbol) if v is not None and float(v) > 0}


def attach_context_to_discovery(
    resp: DiscoveryResponse,
    *,
    today: date,
    v4_config_path: Path | None = None,
    narrative_totals: Mapping[str, int] | None = None,
    probe_path: Path | None = None,
) -> DiscoveryResponse:
    """Return a copy of `resp` with optional `context` and `metrics` attached.

    Score invariance guarantee: never alters any coin's `change`, `raw_change`, `covered_weight`,
    `rising_weight`, `trigger`, or `sources`, nor any category's `score`, `median`, `coins_used`,
    `gaining_count`, or `ranked`.
    """
    if resp.status != "ok" or not resp.categories:
        return resp
    cfg_path = v4_config_path or V4_CONFIG_PATH
    if not cfg_path.exists():
        return resp
    v4_cfg = discovery.load_config(cfg_path)
    as_of = date.fromisoformat(resp.as_of)
    window = int(resp.window)
    recent = int(v4_cfg["recent_days"])
    max_lag = int(v4_cfg["max_source_lag_days"])
    day_settings = discovery.settings_for_day(v4_cfg, as_of)
    thresholds = {
        src: s.rising_threshold_pct
        for src, s in day_settings.items()
        if s.rising_threshold_pct is not None
    }
    default_thr = float(v4_cfg["rising_threshold_pct"])
    weights = v4_cfg["source_weights"]
    groups = v4_cfg.get("source_groups") or {}

    all_syms = sorted({c.symbol for cat in resp.categories for c in cat.coins})
    btc_closes = _close_map("BTC")

    # Gather v4 source changes per coin (read-only)
    series_needed = discovery.series_names(v4_cfg)
    owners = discovery.store_owner_map(v4_cfg)
    v4_data = {
        (src, sym): registry.read_series(
            src,
            sym,
            today,
            probe_path,
            min_days=scoring_settings.gate_points(day_settings[owners[src]].history_gate, window),
        )
        for src in series_needed
        for sym in all_syms
    }

    coin_ctx: dict[str, DiscoveryCoinContext | None] = {}
    coin_metrics: dict[str, DiscoveryCoinMetrics | None] = {}
    coin_v4_changes: dict[str, dict[str, float]] = {}

    for sym in all_syms:
        ctx = read_coin_context_facts(sym, as_of)
        coin_ctx[sym] = ctx
        found, _, _ = discovery._gather(sym, v4_cfg, v4_data, as_of, recent, window, max_lag)
        src_changes = {src: s.change for src, _, s in found if getattr(s, "state", None) != "low-breadth"}
        coin_v4_changes[sym] = src_changes

        rg, gwd = participation_breadth(src_changes, groups, thresholds, default_thr, weights)
        evl = compute_early_late_from_changes(src_changes, v4_cfg)
        exc_val, exc_rng = prior_7d_excess_vs_btc(_close_map(sym), btc_closes, as_of) if btc_closes else (None, None)

        has_any_metric = (gwd > 0) or (evl is not None) or (exc_val is not None)
        coin_metrics[sym] = (
            DiscoveryCoinMetrics(
                rising_groups=rg if gwd > 0 else None,
                groups_with_data=gwd if gwd > 0 else None,
                early_vs_late=round(evl, 6) if evl is not None else None,
                prior_7d_excess_vs_btc=round(exc_val, 6) if exc_val is not None else None,
                prior_7d_excess_range=exc_rng,  # type: ignore[arg-type]
            )
            if has_any_metric
            else None
        )

    # Check if any context fact or v4-specific data exists at all; if none, keep v3 payload untouched
    any_context = any(v is not None for v in coin_ctx.values())
    any_excess = any(m is not None and m.prior_7d_excess_vs_btc is not None for m in coin_metrics.values())
    any_v4_only = any(
        any(src not in source_catalog.V3_SOURCES for src in chgs)
        for chgs in coin_v4_changes.values()
    )
    if not (any_context or any_excess or any_v4_only):
        return resp

    new_cats: list[DiscoveryCategory] = []
    for cat in resp.categories:
        new_coins: list[DiscoveryCoin] = []
        cat_evls: list[float] = []
        cat_excs: list[float] = []
        cat_rg: list[int] = []
        cat_gwd: list[int] = []
        for c in cat.coins:
            m = coin_metrics.get(c.symbol)
            if m is not None:
                if m.early_vs_late is not None:
                    cat_evls.append(m.early_vs_late)
                if m.prior_7d_excess_vs_btc is not None:
                    cat_excs.append(m.prior_7d_excess_vs_btc)
                if m.rising_groups is not None:
                    cat_rg.append(m.rising_groups)
                if m.groups_with_data is not None:
                    cat_gwd.append(m.groups_with_data)
            new_coins.append(c.model_copy(update={"context": coin_ctx.get(c.symbol), "metrics": m}))

        total_in_nar = (narrative_totals or {}).get(cat.id, len(cat.coins))
        cov = coverage_ratio(len(cat.coins), total_in_nar)
        mean_evl = round(mean(cat_evls), 6) if cat_evls else None
        mean_exc = round(mean(cat_excs), 6) if cat_excs else None
        cat_m = DiscoveryCategoryMetrics(
            rising_groups=max(cat_rg) if cat_rg else None,
            groups_with_data=max(cat_gwd) if cat_gwd else None,
            coverage_ratio=round(cov, 6) if cov is not None else None,
            early_vs_late=mean_evl,
            prior_7d_excess_vs_btc=mean_exc,
            prior_7d_excess_range=excess_return_range(mean_exc),  # type: ignore[arg-type]
        )
        new_cats.append(cat.model_copy(update={"coins": new_coins, "metrics": cat_m}))

    return resp.model_copy(update={"categories": new_cats})
