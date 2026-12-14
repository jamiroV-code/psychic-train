"""Frozen v3 differential oracle (base commit 755e9c96, WP3 Step 32a, AC-1, P0-1.8).

Imports only public models; imports nothing from api.analytics.attention.discovery.
"""
from __future__ import annotations

from datetime import date, timedelta
from statistics import mean

from api.models.discovery import DiscoverySource

SLOT = "exchange_activity"
WEIGHTED_SOURCES = (SLOT, "wikipedia", "trends", "reddit", "xsearch", "github_dev", "defillama")
EXCHANGE_SERIES = {
    "binance": "exchange_volume",
    "coinbase": "coinbase_volume",
    "kraken": "kraken_volume",
    "hyperliquid": "hyperliquid_volume",
}
FALLBACK_SERIES = "coingecko"
GROUP_RISING_SHARE = 0.5
PC_SIDE, GITHUB_SIDE = "pc_side", "github"
DEFAULT_FETCH_SIDE = {s: PC_SIDE if s in ("xsearch", "reddit") else GITHUB_SIDE for s in WEIGHTED_SOURCES}
X_SOURCE = "xsearch"
X_DEFAULTS = {"x_discovery_mode": "window", "x_rotation_points": 3, "x_rotation_max_lag_days": 7}


def weights_for_day(cfg: dict, day: date) -> dict:
    for h in cfg.get("weights_history", []):
        if day <= date.fromisoformat(h["until"]):
            v = h
            break
    else:
        v = {**cfg, "weights_version": cfg.get("weights_version", 1)}
    return {
        "weights_version": v["weights_version"],
        "source_weights": v["source_weights"],
        "source_groups": v.get("source_groups", {}),
        "early_sources": v.get("early_sources", []),
        "fallback_coverage_only": v.get("fallback_coverage_only", False),
    }


def source_impls(cfg: dict) -> dict[str, tuple[str, ...]]:
    raw = cfg.get("source_impl") or {}
    out = {}
    for s in WEIGHTED_SOURCES:
        v = raw.get(s, s)
        out[s] = (v,) if isinstance(v, str) else tuple(v)
    return out


def x_setting(cfg: dict, key: str):
    return cfg.get(key, X_DEFAULTS[key])


def _source_change(points: list[tuple[date, float]], end: date, recent: int, window: int,
                   max_lag: int) -> float | None:
    if not points:
        return None
    last = max(d for d, _ in points)
    if (end - last).days > max_lag:
        return None
    end = min(end, last)
    cut = end - timedelta(days=recent)
    now = [v for d, v in points if cut < d <= end]
    base = [v for d, v in points if cut - timedelta(days=window) < d <= cut]
    if len(now) < recent or len(base) < max(window // 2, 1):
        return None
    base_mean = mean(base)
    if base_mean <= 0:
        return None
    return (mean(now) / base_mean - 1.0) * 100.0


def _rotation_change(points: list[tuple[date, float]], end: date, n: int, max_lag: int) -> float | None:
    pts = sorted(p for p in points if p[0] <= end)[-n:]
    if len(pts) < n or (end - pts[-1][0]).days > max_lag:
        return None
    base_mean = mean(v for _, v in pts[:-1])
    if base_mean <= 0:
        return None
    return (pts[-1][1] / base_mean - 1.0) * 100.0


def _is_rising(change: float, threshold_pct: float) -> bool:
    return change >= threshold_pct


def _as_of(points: list[tuple[date, float]], end: date) -> str:
    return min(end, max(d for d, _ in points)).isoformat()


def _series_source(label, data, series, symbol, end, recent, window, max_lag) -> DiscoverySource | None:
    sr = data[(series, symbol)]
    if sr.state != "ok":
        return None
    c = _source_change(sr.points, end, recent, window, max_lag)
    return None if c is None else DiscoverySource(source=label, change=c, as_of=_as_of(sr.points, end))


def pick_source_impl(src, cfg, data, symbol, end, recent, window, max_lag) -> tuple[str, DiscoverySource] | None:
    rotation = src == X_SOURCE and x_setting(cfg, "x_discovery_mode") == "rotation"
    for impl in source_impls(cfg)[src]:
        sr = data.get((impl, symbol))
        if sr is None:
            continue
        if not rotation:
            s = _series_source(src, data, impl, symbol, end, recent, window, max_lag)
        elif sr.state in ("ok", "insufficient-history"):
            c = _rotation_change(
                sr.points, end, int(x_setting(cfg, "x_rotation_points")),
                int(x_setting(cfg, "x_rotation_max_lag_days")),
            )
            s = None if c is None else DiscoverySource(source=src, change=c, as_of=_as_of(sr.points, end))
        else:
            s = None
        if s is not None:
            return impl, s
    return None


def _weighted_source(src, cfg, data, symbol, end, recent, window, max_lag) -> DiscoverySource | None:
    picked = pick_source_impl(src, cfg, data, symbol, end, recent, window, max_lag)
    return None if picked is None else picked[1]


def _exchange_slot(symbol, sub_weights, data, end, recent, window, max_lag) -> DiscoverySource | None:
    members = []
    for name, sw in sub_weights.items():
        m = _series_source(name, data, EXCHANGE_SERIES[name], symbol, end, recent, window, max_lag)
        if m is not None and sw > 0:
            members.append((sw, m))
    if not members:
        return None
    total = sum(sw for sw, _ in members)
    return DiscoverySource(
        source=SLOT,
        change=sum(sw * m.change for sw, m in members) / total,
        as_of=max(m.as_of for _, m in members),
        members=[m for _, m in members],
    )


def _rising_weight(found: list[tuple[str, float, DiscoverySource]], groups: dict, thr: float) -> float:
    group_of = {m: g for g, members in groups.items() for m in members}
    rising, per_group = 0.0, {}
    for src, w, s in found:
        up = _is_rising(s.change, thr)
        if src in group_of:
            tot = per_group.setdefault(group_of[src], [0.0, 0.0])
            tot[0] += w
            tot[1] += w if up else 0.0
        elif up:
            rising += w
    return rising + sum(tot for tot, up in per_group.values() if up >= GROUP_RISING_SHARE * tot)


def _coin(symbol, cfg, data, end, recent, window, max_lag, frozen=None
          ) -> tuple[float, float, float, bool, list, int] | None:
    wv = weights_for_day(cfg, end)
    found = []
    for src, w in wv["source_weights"].items():
        if w <= 0:
            continue
        if src == SLOT:
            s = _exchange_slot(symbol, cfg["exchange_sub_weights"], data, end, recent, window, max_lag)
            if s is None:
                s = _series_source(FALLBACK_SERIES, data, FALLBACK_SERIES, symbol, end, recent, window, max_lag)
                if s is not None and wv["fallback_coverage_only"]:
                    s.coverage_only = True
        elif frozen and src in frozen:
            s = frozen[src]
        else:
            s = _weighted_source(src, cfg, data, symbol, end, recent, window, max_lag)
        if s is not None:
            found.append((src, w, s))
    if not found:
        return None
    covered = sum(w for _, w, _ in found)
    thr = float(cfg["rising_threshold_pct"])
    voters = [f for f in found if not f[2].coverage_only]
    rising = _rising_weight(voters, wv["source_groups"], thr)
    early = wv["early_sources"]
    early_ok = not early or any(src in early and _is_rising(s.change, thr) for src, _, s in voters)
    trigger = (
        early_ok
        and rising * 100.0 >= float(cfg["trigger_pct"]) * covered
        and covered >= float(cfg["min_covered_weight"])
    )
    return (
        sum(w * s.change for _, w, s in found) / covered,
        covered,
        rising,
        trigger,
        [s for _, _, s in found],
        wv["weights_version"],
    )
