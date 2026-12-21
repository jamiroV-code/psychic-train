"""Mindshare v2 over Discovery's 11 coin narratives (FR-22, AC-12, D3-8, F-6..F-8, V-08, V-10).

Store and config only; no network. Leaves `/api/narrative/mindshare` (keyword narratives) untouched.
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import date, timedelta
from pathlib import Path
from statistics import mean, median

from api.analytics.attention import discovery, narratives
from api.analytics.attention.universe import load_universe_rows
from api.analytics.chart_health import chart_health_for_status
from api.models.discovery import (
    MindshareV2Day,
    MindshareV2NarrativeRow,
    MindshareV2Response,
)

V4_CONFIG_PATH = discovery.V4_CONFIG_PATH
MIN_OK_COINS = 3
BASE_MINDSHARE_SOURCES: tuple[str, ...] = (
    "telegram_channels",
    "news_gov",
    "youtube_channels",
    "tiktok_rotated",
    "farcaster",
    "wikipedia",
)
OPTIONAL_VOICE_SOURCES: tuple[str, ...] = ("reddit", "xsearch")
_SOURCE_GATE_SYSTEM: dict[str, str] = {
    "telegram_channels": "attention_telegram_channels",
    "news_gov": "attention_news_gov",
    "youtube_channels": "attention_youtube_channels",
    "farcaster": "attention_farcaster",
    "tiktok_rotated": "attention_tiktok_rotated",
}


def mindshare_sources(v4_cfg: dict) -> tuple[str, ...]:
    """Q14: voice sources + wikipedia; reddit/xsearch only if v4 weight > 0."""
    weights = v4_cfg.get("source_weights") or {}
    out = list(BASE_MINDSHARE_SOURCES)
    for src in OPTIONAL_VOICE_SOURCES:
        if float(weights.get(src, 0.0)) > 0.0:
            out.append(src)
    return tuple(out)


def _percentile(vals: list[float], pct: float) -> float:
    s = sorted(vals)
    pos = (len(s) - 1) * pct / 100.0
    lo = int(pos)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def winsorised_mean_and_median(vals: list[float], pct: float = 95.0) -> tuple[float | None, float | None]:
    if not vals:
        return None, None
    cap = _percentile(vals, pct)
    capped = [min(v, cap) for v in vals]
    return float(mean(capped)), float(median(vals))


def fractional_shares_single_source(
    narrative_coins: Mapping[str, set[str]],
    coin_values: Mapping[str, float],
) -> dict[str, float]:
    """F-6: per coin a = A_eff / M where M = number of narratives containing the coin; shares sum to 100%."""
    membership_count: dict[str, int] = {}
    for coins in narrative_coins.values():
        for sym in coins:
            if sym in coin_values and coin_values[sym] is not None and math.isfinite(coin_values[sym]) and coin_values[sym] >= 0:
                membership_count[sym] = membership_count.get(sym, 0) + 1

    totals: dict[str, float] = {}
    for nid, coins in narrative_coins.items():
        s = 0.0
        for sym in coins:
            m = membership_count.get(sym, 0)
            if m > 0:
                s += coin_values[sym] / m
        if s > 0:
            totals[nid] = s
    grand = sum(totals.values())
    if grand <= 0:
        return {}
    return {nid: (val / grand) * 100.0 for nid, val in totals.items()}


def capital_neutral_shares_single_source(
    narrative_coins: Mapping[str, set[str]],
    coin_values: Mapping[str, float],
) -> dict[str, float]:
    """F-7: B_n = mean(ln(1 + A_eff)) over ok coins in narrative; S_n = B_n / sum(B) * 100."""
    b_vals: dict[str, float] = {}
    for nid, coins in narrative_coins.items():
        logs = [
            math.log1p(coin_values[sym])
            for sym in coins
            if sym in coin_values and coin_values[sym] is not None and math.isfinite(coin_values[sym]) and coin_values[sym] >= 0
        ]
        if logs:
            b = float(mean(logs))
            if b > 0:
                b_vals[nid] = b
    grand = sum(b_vals.values())
    if grand <= 0:
        return {}
    return {nid: (val / grand) * 100.0 for nid, val in b_vals.items()}


def combine_source_shares(per_source: list[dict[str, float]]) -> dict[str, float]:
    """Skip-missing mean across sources, then renormalise so shares sum to 100%."""
    by_nar: dict[str, list[float]] = {}
    for src_map in per_source:
        for nid, share in src_map.items():
            by_nar.setdefault(nid, []).append(share)
    means = {nid: float(mean(vals)) for nid, vals in by_nar.items() if vals}
    grand = sum(means.values())
    if grand <= 0:
        return {}
    return {nid: (val / grand) * 100.0 for nid, val in means.items()}


def matched_cohort_change_pct(
    coins_in_narrative: set[str],
    day0_values: Mapping[str, float],
    day1_values: Mapping[str, float],
) -> float | None:
    """F-8 / V-10: % change from day0 to day1 using ONLY coins with valid values on BOTH days."""
    common = [
        sym for sym in coins_in_narrative
        if sym in day0_values and sym in day1_values
        and day0_values[sym] is not None and day1_values[sym] is not None
        and math.isfinite(day0_values[sym]) and math.isfinite(day1_values[sym])
        and day0_values[sym] >= 0 and day1_values[sym] >= 0
    ]
    if not common:
        return None
    s0 = sum(day0_values[sym] for sym in common)
    s1 = sum(day1_values[sym] for sym in common)
    if s0 <= 0:
        return None
    return (s1 / s0 - 1.0) * 100.0


def compute_mindshare_v2(
    narrative_coins: Mapping[str, set[str]],
    narrative_names: Mapping[str, str],
    source_day_values: Mapping[str, Mapping[date, Mapping[str, float]]],
    days: list[date],
    *,
    as_of: str = "",
    sources_used: list[str] | None = None,
) -> MindshareV2Response:
    """Pure Mindshare v2 computation over narratives, sources, and dates."""
    sources_list = list(sources_used if sources_used is not None else source_day_values.keys())
    daily_series: list[MindshareV2Day] = []
    latest_frac: dict[str, float] = {}
    latest_cn: dict[str, float] = {}

    for d in days:
        frac_per_src: list[dict[str, float]] = []
        cn_per_src: list[dict[str, float]] = []
        for src in sources_list:
            vals = (source_day_values.get(src) or {}).get(d) or {}
            if not vals:
                continue
            f_map = fractional_shares_single_source(narrative_coins, vals)
            c_map = capital_neutral_shares_single_source(narrative_coins, vals)
            if f_map:
                frac_per_src.append(f_map)
            if c_map:
                cn_per_src.append(c_map)
        frac = combine_source_shares(frac_per_src)
        cn = combine_source_shares(cn_per_src)
        if frac or cn:
            daily_series.append(
                MindshareV2Day(
                    date=d.isoformat(),
                    fractional={k: round(v, 4) for k, v in sorted(frac.items())},
                    capital_neutral={k: round(v, 4) for k, v in sorted(cn.items())},
                )
            )
            latest_frac = frac
            latest_cn = cn

    last_day = days[-1] if days else None
    first_day = days[0] if len(days) >= 2 else None

    rows: list[MindshareV2NarrativeRow] = []
    for nid, coins in narrative_coins.items():
        ok_syms: set[str] = set()
        coin_vals_latest: list[float] = []
        matched_changes: list[float] = []
        for src in sources_list:
            dmap = source_day_values.get(src) or {}
            if last_day is not None:
                v_last = dmap.get(last_day) or {}
                for sym in coins:
                    if sym in v_last and v_last[sym] is not None and math.isfinite(v_last[sym]) and v_last[sym] >= 0:
                        ok_syms.add(sym)
                        coin_vals_latest.append(float(v_last[sym]))
                if first_day is not None:
                    v_first = dmap.get(first_day) or {}
                    chg = matched_cohort_change_pct(coins, v_first, v_last)
                    if chg is not None:
                        matched_changes.append(chg)

        w_mean, med = winsorised_mean_and_median(coin_vals_latest, 95.0)
        matched_chg = round(float(mean(matched_changes)), 4) if matched_changes else None
        coins_ok = len(ok_syms)
        rows.append(
            MindshareV2NarrativeRow(
                id=nid,
                name=narrative_names.get(nid, nid),
                fractional_share_pct=round(latest_frac[nid], 4) if nid in latest_frac else None,
                capital_neutral_share_pct=round(latest_cn[nid], 4) if nid in latest_cn else None,
                matched_cohort_change_pct=matched_chg,
                winsorised_mean=round(w_mean, 4) if w_mean is not None else None,
                median_value=round(med, 4) if med is not None else None,
                coins_ok=coins_ok,
                coins_total=len(coins),
                low_data=coins_ok < MIN_OK_COINS,
            )
        )

    rows.sort(key=lambda r: (r.fractional_share_pct is None, -(r.fractional_share_pct or 0.0), r.id))
    status = "ok" if daily_series else "no-data"
    reason = "" if daily_series else "no-mindshare-data"
    return MindshareV2Response(
        as_of=as_of or (last_day.isoformat() if last_day else ""),
        days_requested=len(days),
        status=status,
        reason=reason,
        sources_used=sources_list,
        narratives=rows,
        series=daily_series,
        chart_health=chart_health_for_status(
            status,
            source="attention_discovery_mindshare",
            as_of=as_of or (last_day.isoformat() if last_day else None),
            reason=reason or None,
            dataset_id="attention_discovery",
        ),
    )


def build_mindshare_v2(
    today: date,
    *,
    days: int = 30,
    config_path: Path | None = None,
    universe_path: Path | None = None,
    probe_path: Path | None = None,
) -> MindshareV2Response:
    """Build Mindshare v2 from stored Discovery narratives and Q14 voice + wikipedia stores (no network)."""
    v4_cfg = discovery.load_config(config_path or V4_CONFIG_PATH)
    end = today - timedelta(days=1)
    day_list = [end - timedelta(days=i) for i in range(days - 1, -1, -1)]
    as_of = end.isoformat()

    urows, reason = load_universe_rows(universe_path)
    doc = narratives.load_narratives()
    if not urows:
        return MindshareV2Response(
            as_of=as_of,
            days_requested=days,
            status="no-data",
            reason=reason or "no-universe-snapshot",
            sources_used=list(mindshare_sources(v4_cfg)),
            narratives=[],
            series=[],
            chart_health=chart_health_for_status(
                "no-data",
                source="attention_discovery_mindshare",
                as_of=as_of,
                reason=reason or "no-universe-snapshot",
                dataset_id="attention_discovery",
            ),
        )

    u = discovery.eligibility(v4_cfg, urows, today=today)
    eligible = u.eligible
    nm = narratives.memberships(eligible, discovery.min_narrative_coins(v4_cfg), doc, auto=True)
    # Include all 11 narratives from doc (visible + hidden) over eligible coins
    nar_coins: dict[str, set[str]] = {}
    nar_names: dict[str, str] = {}
    for nid, syms in nm.visible.items():
        nar_coins[nid] = set(syms)
        nar_names[nid] = nm.names[nid]
    for h in nm.hidden:
        nar_coins[h["id"]] = set(h["coins"])
        nar_names[h["id"]] = h["name"]

    srcs = mindshare_sources(v4_cfg)
    all_syms = sorted({s for cs in nar_coins.values() for s in cs})

    from api.scripts import social_gate

    def _is_enabled(src_id: str) -> bool:
        sys_id = _SOURCE_GATE_SYSTEM.get(src_id)
        if not sys_id:
            return True
        ok, _ = social_gate.source_enabled(sys_id)
        return ok

    source_day_values: dict[str, dict[date, dict[str, float]]] = {}
    for src in srcs:
        day_map: dict[date, dict[str, float]] = {}
        for sym in all_syms:
            ok_days = discovery.ok_values_by_day(
                src,
                sym,
                v4_cfg,
                day_list,
                today=today,
                window=days,
                probe_path=probe_path,
                switch_enabled=_is_enabled,
            )
            for d, val in ok_days.items():
                day_map.setdefault(d, {})[sym] = val
        if day_map:
            source_day_values[src] = day_map

    return compute_mindshare_v2(
        nar_coins,
        nar_names,
        source_day_values,
        day_list,
        as_of=as_of,
        sources_used=list(srcs),
    )
