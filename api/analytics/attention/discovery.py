"""Discovery: category momentum over the top-100 (S-F1, AC-41; weighted signal T101). Store and config only.

Per coin and weighted source: mean of the last `recent_days` completed days vs the mean of the
`window` days before them. Each source is anchored to its own newest stored day, if within `max_source_lag_days` of the window end.
A source with no usable change drops out of the coin's covered weight (never 0). Coin change =
sum(weight * change) / covered weight, winsorized at the category's p-th percentile. A source is rising
iff its raw change >= `rising_threshold_pct`; a coin triggers iff rising weight is at least `trigger_pct` percent
of covered weight and covered weight >= `min_covered_weight`. Category score = mean of coin changes, median beside.
A coin counts in each of its categories; there is no cross-category total.

Weights v2 (T130): weights need not sum to 100; weight 0 parks a source (not read, not counted). A `source_groups`
group votes once: it is rising iff its rising members hold at least half of its available weight, and then adds that
whole weight to the rising weight (covered weight and score are unchanged). A coin can only trigger when one of
`early_sources` is itself rising. The weights in force for a day come from `weights_for_day`: an older version in
`weights_history` covers the days up to its `until`, so a past day is never rescored with newer weights.

Fallback coverage only (T204, weights v3): in a version with `fallback_coverage_only`, the CoinGecko volume fallback
filling the exchange slot still counts toward covered weight and the score, but never as a rising vote: its weight is
left out of the rising weight and it cannot pass the early-source gate. A real exchange in the slot votes as before.

Categories are the narratives of `attention_narratives.json` (U1): membership comes from that file, never from
CoinGecko categories. Eligibility (U2) is `universe_classes`: class exclusion, then tradeability, then IN; the only
volume rule is that exactly zero 24h volume means no trading market (T189), and every top-N coin that is not shown
carries a reason from a closed list.
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from statistics import mean, median
from typing import NamedTuple

from api.analytics.attention import narratives, universe_classes
from api.analytics.attention import universe as universe_mod
from api.analytics.attention.universe import load_universe_rows
from api.analytics.chart_health import chart_health_for_status
from api.data.attention import onboarding_settings, onboarding_store, scoring_settings, source_catalog, universe_store
from api.data.attention import registry
from api.models.discovery import (DiscoveryCategory, DiscoveryCoin, DiscoveryExcluded, DiscoveryExcludedCoin,
                                  DiscoveryHiddenNarrative, DiscoveryResponse, DiscoverySource, DiscoveryVenueList)

CONFIG_PATH = Path(__file__).resolve().parents[2] / "data" / "discovery.json"
V4_CONFIG_PATH = CONFIG_PATH.with_name("discovery_v4.json")
SHADOW_CONFIG_DIR = CONFIG_PATH.with_name("discovery_shadow")


SLOT = "exchange_activity"
WEIGHTED_SOURCES = source_catalog.V3_SOURCES
# Exchange member -> registry series. Binance, Coinbase and Kraken are spot volume fetched daily by the PC worker.
EXCHANGE_SERIES = {"binance": "exchange_volume", "coinbase": "coinbase_volume", "kraken": "kraken_volume",
                   "hyperliquid": "hyperliquid_volume"}
FALLBACK_SERIES = "coingecko"
WEIGHT_SUM_TOLERANCE = 0.01
GROUP_RISING_SHARE = 0.5
# Per-version keys: top-level for the current version, and in each `weights_history` entry for older ones.
VERSION_KEYS = ("source_weights", "source_groups", "early_sources", "fallback_coverage_only", "source_settings")
CONFIG_KEYS = {"source_weights", "source_groups", "early_sources", "fallback_coverage_only", "source_settings",
               "weights_version", "weights_history",
               "exchange_sub_weights", "rising_threshold_pct", "trigger_pct", "min_covered_weight",
               "min_history_days", "winsor_percentile", "recent_days", "max_source_lag_days", "universe_rules",
               "fetch_side", "source_impl", "x_discovery_mode", "x_rotation_points", "x_rotation_max_lag_days"}
# Fetch side (SPEC AC7): each weighted source is fetched by exactly one side. A `fetch_side` object, when present,
# lists every weighted source; absent, this default holds (the W8e worker's `FETCH_SIDE` mirrors it).
PC_SIDE, GITHUB_SIDE = "pc_side", "github"
DEFAULT_FETCH_SIDE = source_catalog.default_fetch_side()
# X rotation mode (Locked pacing rule 9, AC23). Absent keys keep today's window rule (configs that predate W8f);
# the shipped discovery.json selects rotation.
X_SOURCE = "xsearch"
X_MODES = ("rotation", "window")
X_DEFAULTS = {"x_discovery_mode": "window", "x_rotation_points": 3, "x_rotation_max_lag_days": 7}
# Moved or removed by U1: a stale local config fails loudly instead of being half-read.
REMOVED_KEYS = {"categories": "categories come from attention_narratives.json",
                "min_category_coins": "moved to universe_rules.min_narrative_coins"}


def _check_weights(name: str, weights, known, sum_100: bool = True) -> None:
    if not isinstance(weights, dict) or not weights:
        raise ValueError(f"discovery config: {name} must be a non-empty object")
    for k, v in weights.items():
        if k not in known:
            raise ValueError(f"discovery config: {name} has unknown key {k!r}; known: {', '.join(known)}")
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
            raise ValueError(f"discovery config: {name}[{k!r}] must be a number >= 0")
    total = sum(weights.values())
    if sum_100 and abs(total - 100.0) > WEIGHT_SUM_TOLERANCE:
        raise ValueError(f"discovery config: {name} must sum to 100 (+/- {WEIGHT_SUM_TOLERANCE}), got {total}")
    if total <= 0:
        raise ValueError(f"discovery config: {name} must give some source a weight > 0")


def _check_version(name: str, v: dict, recent: int = 7) -> None:
    """source_weights, source_groups, early_sources and fallback_coverage_only of one weights version."""
    known = source_catalog.KNOWN_SOURCES
    _check_weights(f"{name}source_weights", v.get("source_weights"), known, sum_100=False)
    groups, seen = v.get("source_groups", {}), set()
    if not isinstance(groups, dict):
        raise ValueError(f"discovery config: {name}source_groups must be an object")
    for g, members in groups.items():
        if not isinstance(members, list) or not members or any(m not in known for m in members):
            raise ValueError(f"discovery config: {name}source_groups[{g!r}] must list known source ids")
        if seen & set(members):
            raise ValueError(f"discovery config: {name}source_groups: a source is in two groups")
        seen |= set(members)
    early = v.get("early_sources", [])
    if not isinstance(early, list) or any(e not in known for e in early):
        raise ValueError(f"discovery config: {name}early_sources must list known source ids")
    if not isinstance(v.get("fallback_coverage_only", False), bool):
        raise ValueError(f"discovery config: {name}fallback_coverage_only must be true or false")
    ver_num = v.get("weights_version", 1)
    if isinstance(ver_num, int) and not isinstance(ver_num, bool) and ver_num >= 4 and "source_settings" not in v:
        raise ValueError(f"discovery config: {name}weights_version {ver_num} requires source_settings")
    if "source_settings" not in v:
        used = set(v.get("source_weights") or ()) | seen | set(early)
        later = sorted(used - set(source_catalog.V3_SOURCES))
        if later:
            raise ValueError(
                f"discovery config: {name}cannot use later source {', '.join(later)} without source_settings"
            )
    else:
        scoring_settings.validate_source_settings(v["source_settings"], version_name=name, recent=recent)
        bad_late = sorted(set(early) & set(source_catalog.LATE_SOURCES))
        if bad_late:
            raise ValueError(
                f"discovery config: {name}late source cannot be in early_sources: {', '.join(bad_late)}"
            )
        bad_early = sorted(set(early) - set(source_catalog.EARLY_ELIGIBLE))
        if bad_early:
            raise ValueError(
                f"discovery config: {name}early_sources with source_settings must be in EARLY_ELIGIBLE: "
                f"{', '.join(bad_early)}"
            )


def _check_history(cfg: dict) -> None:
    current = cfg.get("weights_version", 1)
    if isinstance(current, bool) or not isinstance(current, int) or current < 1:
        raise ValueError("discovery config: weights_version must be an integer >= 1")
    history = cfg.get("weights_history", [])
    if not isinstance(history, list):
        raise ValueError("discovery config: weights_history must be a list")
    prev_v, prev_until = 0, None
    for i, h in enumerate(history):
        name = f"weights_history[{i}]."
        if not isinstance(h, dict) or set(h) - {"weights_version", "until", *VERSION_KEYS}:
            raise ValueError(f"discovery config: {name[:-1]} has unknown keys")
        v = h.get("weights_version")
        try:
            until = date.fromisoformat(h.get("until"))
        except (TypeError, ValueError):
            raise ValueError(f"discovery config: {name}until must be an ISO date") from None
        if isinstance(v, bool) or not isinstance(v, int) or not prev_v < v < current:
            raise ValueError(f"discovery config: {name}weights_version must increase and stay below "
                             f"weights_version {current}")
        if prev_until is not None and until <= prev_until:
            raise ValueError(f"discovery config: {name}until must be after the previous entry's")
        _check_version(name, h)
        prev_v, prev_until = v, until


def weights_for_day(cfg: dict, day: date) -> dict:
    """The weights version scoring `day`: the first `weights_history` entry with day <= until, else the current."""
    for h in cfg.get("weights_history", []):
        if day <= date.fromisoformat(h["until"]):
            v = h
            break
    else:
        v = {**cfg, "weights_version": cfg.get("weights_version", 1)}
    return {"weights_version": v["weights_version"], "source_weights": v["source_weights"],
            "source_groups": v.get("source_groups", {}), "early_sources": v.get("early_sources", []),
            "fallback_coverage_only": v.get("fallback_coverage_only", False)}


def _version_for_day(cfg: dict, day: date) -> dict:
    for h in cfg.get("weights_history", []):
        if day <= date.fromisoformat(h["until"]):
            return h
    return cfg


def settings_for_day(cfg: dict, day: date) -> dict[str, scoring_settings.SourceSettings]:
    """Per-source scoring settings in force on `day` (same version selection as `weights_for_day`)."""
    return scoring_settings.settings_map(_version_for_day(cfg, day))


def has_source_settings_for_day(cfg: dict, day: date) -> bool:
    return "source_settings" in _version_for_day(cfg, day)


def store_owner_map(cfg: dict) -> dict[str, str]:
    owners: dict[str, str] = {}
    for src, stores in source_impls(cfg).items():
        for st in stores:
            owners[st] = src
    for st in EXCHANGE_SERIES.values():
        owners[st] = SLOT
    owners[FALLBACK_SERIES] = SLOT
    return owners


def fetch_sides(cfg: dict) -> dict[str, str]:
    """Weighted source -> `github` or `pc_side`: the config's `fetch_side`, else the default."""
    return dict(cfg.get("fetch_side") or DEFAULT_FETCH_SIDE)


def source_impls(cfg: dict) -> dict[str, tuple[str, ...]]:
    """Weighted source -> the stores it reads, in order (AC14). A source not in `source_impl` reads its own store."""
    raw = cfg.get("source_impl") or {}
    out = {}
    for s in source_catalog.KNOWN_SOURCES:
        entry = source_catalog.by_id(s)
        default = entry.stores[0] if len(entry.stores) == 1 else s
        v = raw.get(s, default)
        out[s] = (v,) if isinstance(v, str) else tuple(v)
    return out


def x_setting(cfg: dict, key: str):
    return cfg.get(key, X_DEFAULTS[key])


def _check_wiring(cfg: dict) -> None:
    """`fetch_side`, `source_impl` and the X rotation keys (W8f); every value strict, never half-read."""
    if "fetch_side" in cfg:
        fs = cfg["fetch_side"]
        if not isinstance(fs, dict) or set(fs) != set(WEIGHTED_SOURCES):
            raise ValueError("discovery config: fetch_side must name every weighted source exactly once: "
                             + ", ".join(WEIGHTED_SOURCES))
        bad = sorted(k for k, v in fs.items() if v not in (PC_SIDE, GITHUB_SIDE))
        if bad:
            raise ValueError(f"discovery config: fetch_side of {', '.join(bad)} must be github or pc_side")
    sides = fetch_sides(cfg)
    impl = cfg.get("source_impl", {})
    if not isinstance(impl, dict):
        raise ValueError("discovery config: source_impl must be an object")
    has_settings = "source_settings" in cfg
    for s, v in impl.items():
        known = registry.SOURCE_IMPLS.get(s)
        if known is None:
            if has_settings and s in source_catalog.KNOWN_SOURCES:
                entry = source_catalog.by_id(s)
                allowed = set(entry.stores) | ({"github_dev_ev"} if s == "github_dev" else set())
                order = [v] if isinstance(v, str) else v
                if (not isinstance(order, list) or not order or len(set(order)) != len(order)
                        or any(not isinstance(m, str) or m not in allowed for m in order)):
                    raise ValueError(
                        f"discovery config: source_impl[{s!r}] must be one of {', '.join(sorted(allowed))} "
                        "or a list of distinct ones"
                    )
                continue
            raise ValueError(f"discovery config: source_impl has unknown source {s!r}; known: "
                             + ", ".join(registry.SOURCE_IMPLS))
        order = [v] if isinstance(v, str) else v
        if not isinstance(order, list) or not order or len(set(order)) != len(order) or any(
                not isinstance(m, str) or m not in known for m in order):
            raise ValueError(f"discovery config: source_impl[{s!r}] must be one of {', '.join(known)} or a list of "
                             "distinct ones")
        want = PC_SIDE if sides[s] == PC_SIDE else GITHUB_SIDE
        if any((PC_SIDE if m in registry.PC_STORES else GITHUB_SIDE) != want for m in order):
            raise ValueError(f"discovery config: source_impl[{s!r}] reads a store of the other fetch side "
                             f"(fetch_side is {sides[s]})")
    if x_setting(cfg, "x_discovery_mode") not in X_MODES:
        raise ValueError("discovery config: x_discovery_mode must be rotation or window")
    for key, lo in (("x_rotation_points", 2), ("x_rotation_max_lag_days", 0)):
        v = x_setting(cfg, key)
        if isinstance(v, bool) or not isinstance(v, int) or v < lo:
            raise ValueError(f"discovery config: {key} must be an integer >= {lo}")



def validate_config(cfg: dict) -> dict:
    for key, why in REMOVED_KEYS.items():
        if key in cfg:
            raise ValueError(f"discovery config: {key} is no longer read ({why})")
    _check_version("", cfg)
    _check_history(cfg)
    _check_weights("exchange_sub_weights", cfg.get("exchange_sub_weights"), tuple(EXCHANGE_SERIES))
    for key, lo, hi in (("rising_threshold_pct", None, None), ("trigger_pct", 0, 100),
                        ("min_covered_weight", 0, 100), ("min_history_days", 1, None)):
        v = cfg.get(key)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or (lo is not None and v < lo) or (
                hi is not None and v > hi):
            raise ValueError(f"discovery config: {key} is missing or out of range")
    rules = cfg.get("universe_rules")
    v = rules.get("min_narrative_coins") if isinstance(rules, dict) else None
    if isinstance(v, bool) or not isinstance(v, int) or v < 1:
        raise ValueError("discovery config: universe_rules.min_narrative_coins is missing or not an integer >= 1")
    _check_wiring(cfg)
    universe_classes.validate_rules(cfg)   # names the keys it retired before the generic check below
    unknown = sorted(set(cfg) - CONFIG_KEYS)
    if unknown:
        raise ValueError(f"discovery config: unknown keys {', '.join(unknown)}")
    return cfg


def min_narrative_coins(cfg: dict) -> int:
    return int(cfg["universe_rules"]["min_narrative_coins"])


def load_config(path: Path | None = None) -> dict:
    return validate_config(json.loads((path or CONFIG_PATH).read_text()))


def switch_version(cfg: dict, new_version: dict, last_day: date | str) -> dict:
    """Pure config switch (FR-9, AC-9): move current version into `weights_history` with `until=last_day`,
    install `new_version` at top level, validate and return the new config without mutating `cfg`."""
    import copy

    day_str = last_day.isoformat() if isinstance(last_day, date) else date.fromisoformat(last_day).isoformat()
    out = copy.deepcopy(cfg)
    cur_ver = int(out.get("weights_version", 1))
    hist_entry: dict = {"weights_version": cur_ver, "until": day_str}
    for key in VERSION_KEYS:
        if key in out:
            hist_entry[key] = copy.deepcopy(out[key])
    history = list(out.get("weights_history") or [])
    history.append(hist_entry)
    out["weights_history"] = history

    if not isinstance(new_version, dict) or "weights_version" not in new_version:
        raise ValueError("switch_version: new_version must be an object with weights_version")
    out["weights_version"] = new_version["weights_version"]
    for key in VERSION_KEYS:
        if key in new_version:
            out[key] = copy.deepcopy(new_version[key])
        else:
            out.pop(key, None)
    return validate_config(out)


def _percentile(vals: list[float], pct: float) -> float:
    """Linear interpolation between closest ranks."""
    s = sorted(vals)
    pos = (len(s) - 1) * pct / 100.0
    lo = int(pos)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def _source_change(points: list[tuple[date, float]], end: date, recent: int, window: int,
                   max_lag: int) -> float | None:
    """Anchored to the source's own newest stored day; None when that is more than `max_lag` days before `end`."""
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
    """X rotation mode (rule 9, Q13): the newest of the latest `n` stored points dated <= `end` against the mean of
    the `n - 1` before it. None with fewer than `n` points, a newest point more than `max_lag` days before `end`,
    or a base mean <= 0. The `n` points are the history gate (no `min_history_days`)."""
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


def _series_source(label, data, series, symbol, end, recent, window, max_lag, *,
                   k: float = 0.0) -> DiscoverySource | None:
    sr = data[(series, symbol)]
    if sr.state != "ok":
        return None
    c = _source_change(sr.points, end, recent, window, max_lag) if k == 0 else scoring_settings.smoothed_change(
        sr.points, end, recent, window, max_lag, k
    )
    return None if c is None else DiscoverySource(source=label, change=c, as_of=_as_of(sr.points, end))


def pick_source_impl(src, cfg, data, symbol, end, recent, window, max_lag, *,
                     k: float = 0.0) -> tuple[str, DiscoverySource] | None:
    """The first of `src`'s `source_impl` stores that yields a change, and that change: that one store feeds the
    whole window, points of two methods are never mixed (AC14). X in rotation mode uses `_rotation_change` with
    `x_rotation_max_lag_days`; every other source keeps the window and `max_source_lag_days`."""
    rotation = src == X_SOURCE and x_setting(cfg, "x_discovery_mode") == "rotation"
    for impl in source_impls(cfg)[src]:
        sr = data.get((impl, symbol))
        if sr is None:
            continue
        if not rotation:
            s = _series_source(src, data, impl, symbol, end, recent, window, max_lag, k=k)
        elif sr.state in ("ok", "insufficient-history"):   # the 3 points replace the history gate for X
            c = _rotation_change(sr.points, end, int(x_setting(cfg, "x_rotation_points")),
                                 int(x_setting(cfg, "x_rotation_max_lag_days")))
            s = None if c is None else DiscoverySource(source=src, change=c, as_of=_as_of(sr.points, end))
        else:
            s = None
        if s is not None:
            return impl, s
    return None


def _weighted_source(src, cfg, data, symbol, end, recent, window, max_lag, *,
                     k: float = 0.0) -> DiscoverySource | None:
    picked = pick_source_impl(src, cfg, data, symbol, end, recent, window, max_lag, k=k)
    return None if picked is None else picked[1]


def _exchange_slot(symbol, sub_weights, data, end, recent, window, max_lag) -> DiscoverySource | None:
    """Sub-weighted mean of each exchange's own change over exchanges with data, rescaled; never sums volumes."""
    members = []
    for name, sw in sub_weights.items():
        m = _series_source(name, data, EXCHANGE_SERIES[name], symbol, end, recent, window, max_lag)
        if m is not None and sw > 0:
            members.append((sw, m))
    if not members:
        return None
    total = sum(sw for sw, _ in members)
    return DiscoverySource(source=SLOT, change=sum(sw * m.change for sw, m in members) / total,
                           as_of=max(m.as_of for _, m in members), members=[m for _, m in members])


def _rising_weight(found: list[tuple[str, float, DiscoverySource]], groups: dict, thr: float,
                   source_thresholds: dict[str, float] | None = None) -> float:
    """Ungrouped sources count on their own; a group counts its available weight once, if half of it is rising."""
    group_of = {m: g for g, members in groups.items() for m in members}
    rising, per_group = 0.0, {}
    for src, w, s in found:
        src_thr = source_thresholds.get(src, thr) if source_thresholds else thr
        up = _is_rising(s.change, src_thr)
        if src in group_of:
            tot = per_group.setdefault(group_of[src], [0.0, 0.0])
            tot[0] += w
            tot[1] += w if up else 0.0
        elif up:
            rising += w
    return rising + sum(tot for tot, up in per_group.values() if up >= GROUP_RISING_SHARE * tot)


def _breadth_for_day(src_store: str, symbol: str, as_of: date) -> int:
    from api.data.attention import store

    stored_days = {d for d, _ in store.read_points(src_store, symbol)}
    rows = registry.clean_rows(src_store, symbol)
    if src_store == "dex_activity":
        row = rows.get(as_of)
        if row is None or as_of not in stored_days:
            return 0
        buys = int(row.extra.get("buys") or 0)
        sells = int(row.extra.get("sells") or 0)
        return buys + sells
    sketches = {
        d: r.extra["voice_sketch"]
        for d, r in rows.items()
        if d in stored_days and r.extra.get("voice_sketch")
    }
    return scoring_settings.union_breadth(sketches, as_of)


def source_day_state(
    src: str,
    symbol: str,
    day: date,
    *,
    impl_store: str,
    sorted_dates: list[date],
    by_day: Mapping[date, float],
    min_days: int,
    floor: int,
    end_date: date | None = None,
    breadth=None,
    applicable=None,
    switch_enabled=None,
    require_day_point: bool = True,
) -> tuple[str, float | None]:
    """Single shared per-coin per-day state gate used by both `_gather` and `ok_values_by_day` (D5-11).

    Returns `("ok", value)` when the coin-source passes all gates on `day`, else `(state, None)`.
    """
    import bisect

    if switch_enabled is not None and not switch_enabled(src):
        return "switched-off", None
    if end_date is not None and day > end_date:
        return "ended", None
    if applicable is not None and source_catalog.by_id(src).applicability != "always":
        if not applicable(src, symbol):
            return "not-applicable", None
    val = by_day.get(day)
    if require_day_point and val is None:
        return "missing", None
    have = bisect.bisect_right(sorted_dates, day)
    if have < min_days:
        return "young", None
    if floor > 0:
        breadth_cb = breadth if breadth is not None else _breadth_for_day
        b = breadth_cb(impl_store, symbol, day)
        if b is None or b < floor:
            return "low-breadth", None
    return "ok", val


def ok_values_by_day(
    src: str,
    symbol: str,
    cfg: dict,
    days: list[date],
    *,
    today: date,
    window: int = 30,
    probe_path: Path | None = None,
    breadth=None,
    applicable=None,
    switch_enabled=None,
) -> dict[date, float]:
    """Return `{day: value}` for days in `days` where `(src, symbol)` is `ok` under `cfg` (D5-11).

    Uses `source_day_state` and `known_at_time=True` so backfilled points never count toward the history gate (B5).
    """
    import math

    if not days:
        return {}
    s_map = scoring_settings.settings_map(cfg)
    scfg = s_map.get(src, scoring_settings.DEFAULTS)
    min_days = scoring_settings.gate_points(scfg.history_gate, window)
    floor = scfg.breadth_floor
    end_date = scfg.end_date

    impls = source_impls(cfg)[src]
    chosen_store: str | None = None
    pts: list[tuple[date, float]] = []
    for st_name in impls:
        sr = registry.read_series(st_name, symbol, today, probe_path, known_at_time=True, min_days=1)
        if sr.points:
            chosen_store = st_name
            pts = sorted(sr.points, key=lambda p: p[0])
            break
    if chosen_store is None or not pts:
        return {}

    by_day = {d: float(v) for d, v in pts if v is not None and math.isfinite(float(v)) and float(v) >= 0.0}
    sorted_dates = sorted(by_day)

    out: dict[date, float] = {}
    for d in days:
        state, val = source_day_state(
            src,
            symbol,
            d,
            impl_store=chosen_store,
            sorted_dates=sorted_dates,
            by_day=by_day,
            min_days=min_days,
            floor=floor,
            end_date=end_date,
            breadth=breadth,
            applicable=applicable,
            switch_enabled=switch_enabled,
            require_day_point=True,
        )
        if state == "ok" and val is not None:
            out[d] = val
    return out


def _gather(symbol, cfg, data, end, recent, window, max_lag, frozen=None, *,
            breadth=None, applicable=None) -> tuple[list[tuple[str, float, DiscoverySource]], list[tuple[str, float]], dict]:
    wv = weights_for_day(cfg, end)
    has_settings = has_source_settings_for_day(cfg, end)
    day_settings = settings_for_day(cfg, end) if has_settings else {}
    found: list[tuple[str, float, DiscoverySource]] = []
    not_applicable: list[tuple[str, float]] = []
    for src, w in wv["source_weights"].items():
        if w <= 0:
            continue
        if has_settings and src in day_settings and day_settings[src].end_date is not None:
            if end > day_settings[src].end_date:
                continue
        if applicable is not None and source_catalog.by_id(src).applicability != "always":
            if not applicable(src, symbol):
                not_applicable.append((src, w))
                continue
        impl_store = src
        if src == SLOT:
            s = _exchange_slot(symbol, cfg["exchange_sub_weights"], data, end, recent, window, max_lag)
            if s is None:
                s = _series_source(FALLBACK_SERIES, data, FALLBACK_SERIES, symbol, end, recent, window, max_lag)
                if s is not None and wv["fallback_coverage_only"]:
                    s.coverage_only = True
        elif frozen and src in frozen:
            s = frozen[src]
        else:
            k_val = day_settings[src].smoothing_k if (has_settings and src in day_settings) else 0.0
            picked = pick_source_impl(src, cfg, data, symbol, end, recent, window, max_lag, k=k_val)
            if picked is None:
                s = None
            else:
                impl_store, s = picked
        if s is not None:
            floor = day_settings[src].breadth_floor if (has_settings and src in day_settings) else 0
            if floor > 0 and breadth is not None:
                anchor = min(end, date.fromisoformat(s.as_of)) if s.as_of else end
                sr_pts = data.get((impl_store, symbol))
                s_dates = sorted(d for d, _ in (sr_pts.points if sr_pts else ()))
                state, _ = source_day_state(
                    src,
                    symbol,
                    anchor,
                    impl_store=impl_store,
                    sorted_dates=s_dates,
                    by_day={},
                    min_days=0,
                    floor=floor,
                    end_date=day_settings[src].end_date if (has_settings and src in day_settings) else None,
                    breadth=breadth,
                    require_day_point=False,
                )
                if state == "low-breadth":
                    s = s.model_copy(update={"state": "low-breadth"})
            found.append((src, w, s))
    return found, not_applicable, wv


@dataclass(frozen=True)
class AggregateView:
    rising_threshold_pct: float
    source_thresholds: Mapping[str, float]
    trigger_pct: float
    min_covered_weight: float


class Aggregate(NamedTuple):
    change: float
    covered: float
    rising: float
    trigger: bool
    sources: list[DiscoverySource]
    weights_version: int
    applicable_weight: float
    not_applicable: list[str]


def aggregate_view(cfg: dict, day: date) -> AggregateView:
    src_thrs = (
        {src: s.rising_threshold_pct for src, s in settings_for_day(cfg, day).items() if s.rising_threshold_pct is not None}
        if has_source_settings_for_day(cfg, day) else {}
    )
    return AggregateView(
        rising_threshold_pct=float(cfg["rising_threshold_pct"]),
        source_thresholds=src_thrs,
        trigger_pct=float(cfg["trigger_pct"]),
        min_covered_weight=float(cfg["min_covered_weight"]),
    )


def _aggregate(found: list[tuple[str, float, DiscoverySource]], not_applicable: list[tuple[str, float]],
               wv: dict, cfg_view: AggregateView) -> Aggregate | None:
    counted = [(src, w, s) for src, w, s in found if getattr(s, "state", None) != "low-breadth"]
    if not counted:
        return None
    covered = sum(w for _, w, _ in counted)
    if covered <= 0:
        return None
    thr = cfg_view.rising_threshold_pct
    src_thrs = cfg_view.source_thresholds
    voters = [f for f in counted if not f[2].coverage_only]
    rising = _rising_weight(voters, wv["source_groups"], thr, src_thrs)
    early = wv["early_sources"]
    early_ok = not early or any(
        src in early and _is_rising(s.change, src_thrs.get(src, thr) if src_thrs else thr)
        for src, _, s in voters
    )
    trigger = (
        early_ok
        and rising * 100.0 >= cfg_view.trigger_pct * covered
        and covered >= cfg_view.min_covered_weight
    )
    not_app_names = [src for src, _ in not_applicable]
    applicable_weight = sum(w for w in wv["source_weights"].values() if w > 0) - sum(w for _, w in not_applicable)
    return Aggregate(
        sum(w * s.change for _, w, s in counted) / covered,
        covered,
        rising,
        trigger,
        [s for _, _, s in found],
        wv["weights_version"],
        applicable_weight,
        not_app_names,
    )


def _coin_full(symbol, cfg, data, end, recent, window, max_lag, frozen=None, *,
               breadth=None, applicable=None) -> Aggregate | None:
    found, not_applicable, wv = _gather(symbol, cfg, data, end, recent, window, max_lag, frozen,
                                          breadth=breadth, applicable=applicable)
    return _aggregate(found, not_applicable, wv, aggregate_view(cfg, end))


CELL_VOICE_FLOOR_SOURCES = ("telegram_channels", "farcaster")


def cell_config(cfg: dict, *, k: float, rising_pct: float, trigger_pct: float, b_min: int) -> dict:
    """A calibration grid cell as a config (P5 B-1): the v4 config with the cell's settings in place of the v4 ones.

    `smoothing_k = k` for sources that smooth (v4 k > 0), `breadth_floor = b_min` for the Telegram and Farcaster voice
    floors (the 3-voice and DEX floors stay), `rising_threshold_pct = rising_pct` for every source, `trigger_pct` as given.
    """
    import copy

    out = copy.deepcopy(cfg)
    # The cell applies on every scored day: without this, days covered by an older `weights_history` version (no
    # `source_settings` before 2026-12-16) would ignore the cell's `k` and `b_min`.
    out.pop("weights_history", None)
    out["rising_threshold_pct"] = float(rising_pct)
    out["trigger_pct"] = float(trigger_pct)
    for src, raw in (out.get("source_settings") or {}).items():
        raw["rising_threshold_pct"] = float(rising_pct)
        if float(raw.get("smoothing_k", 0) or 0) > 0:
            raw["smoothing_k"] = float(k)
        if src in CELL_VOICE_FLOOR_SOURCES and int(raw.get("breadth_floor", 0) or 0) > 0:
            raw["breadth_floor"] = int(b_min)
    return out


def cell_feature(symbol, cell_cfg, data, end, recent, window, max_lag, *, breadth=None, applicable=None) -> float:
    """The calibration cell feature of one coin-day, scored by the same engine as `build_discovery` (P5 B-1):
    `rising_weight / covered_weight` (0 when nothing is covered) plus 1.0 when the coin triggers under the cell."""
    agg = _coin_full(symbol, cell_cfg, data, end, recent, window, max_lag, breadth=breadth, applicable=applicable)
    if agg is None or agg.covered <= 0:
        return 0.0
    return float(agg.rising / agg.covered) + (1.0 if agg.trigger else 0.0)


def _coin(symbol, cfg, data, end, recent, window, max_lag, frozen=None, *,
          breadth=None, applicable=None) -> tuple[float, float, float, bool, list, int] | None:
    """(raw change %, covered weight, rising weight, trigger, sources, weights version) or None when no source
    is usable. `end` is the scored day and picks the weights version. `frozen` (history only, T175): source ->
    DiscoverySource already recorded for `end`, used instead of recomputing that source from `data`."""
    agg = _coin_full(symbol, cfg, data, end, recent, window, max_lag, frozen,
                     breadth=breadth, applicable=applicable)
    return None if agg is None else tuple(agg[:6])


def _empty(window, as_of, cats_asof, status, reason, usize=0, esize=0, cats=None, **extra) -> DiscoveryResponse:
    return DiscoveryResponse(window=window, as_of=as_of, categories_as_of=cats_asof, status=status,
                             reason=reason, universe_size=usize, eligible_size=esize, categories=cats or [],
                             chart_health=chart_health_for_status(
                                 status,
                                 source="attention_discovery",
                                 as_of=as_of,
                                 reason=reason or None,
                                 dataset_id="attention_discovery",
                             ),
                             **extra)


def series_names(cfg: dict) -> set[str]:
    """Stores read for scoring: the `source_impl` stores of every source weighted > 0 in the current or any older
    weights version, plus the exchange members and the fallback."""
    versions = [cfg, *cfg.get("weights_history", [])]
    weighted = {s for v in versions for s, w in v["source_weights"].items() if w > 0 and s != SLOT}
    impls = source_impls(cfg)
    return {m for s in weighted for m in impls[s]} | set(EXCHANGE_SERIES.values()) | {FALLBACK_SERIES}


def _onboarding_view(use_ledger: bool, owner_rules: dict | None = None) -> tuple[dict | None, str, int, int, int]:
    """(ledger with effective classes merged, mode, probation days, exit band rank, probation rank). A refused settings
    file, or a missing or corrupt ledger, is no ledger: today's behaviour."""
    if not use_ledger:
        return None, "shadow", 14, universe_mod.TOP_N, 105
    settings, _ = onboarding_settings.safe_load()
    if settings is None:
        return None, "shadow", 14, universe_mod.TOP_N, 105
    led, _ = onboarding_store.read_ledger()
    if led:
        from api.data.attention import coin_class
        ov_cls = coin_class.overlay_classes()
        if settings.confirmed_classes or ov_cls:
            coins_out = {}
            for cid, e in led["coins"].items():
                sym = e.get("symbol", "")
                eff, src = coin_class.effective_class(
                    sym, e.get("class", "unknown"), e.get("class_source", "auto"),
                    owner_rules or {}, settings, ov_cls,
                )
                coins_out[cid] = {**e, "class": eff, "class_source": src} if (eff, src) != (
                    e.get("class"), e.get("class_source")
                ) else e
            led = {**led, "coins": coins_out}
    return led, settings.mode, settings.probation_days, settings.exit_band_rank, settings.probation_rank


def _band_rows(rows: list[dict], led: dict, band: int) -> list[dict]:
    """Snapshot rows at rank 101..band whose ledger state is `member` and that are not in `rows` (O2: a member in
    the exit band stays scored under enforce; the percentile reference stays the top 100)."""
    snap = universe_store.read_latest() or {}
    have = {str(r.get("symbol", "")).upper() for r in rows}
    out = []
    for r in snap.get("coins") or []:
        rank = r.get("rank") if isinstance(r, dict) else None
        if (isinstance(rank, int) and not isinstance(rank, bool) and universe_mod.TOP_N < rank <= band
                and r.get("symbol") and str(r["symbol"]).upper() not in have
                and (led["coins"].get(r.get("id")) or {}).get("state") == "member"):
            out.append({**r, "symbol": str(r["symbol"]).upper()})
    return out


def eligibility(cfg: dict, rows: list[dict], venues=None, today: date | None = None, *,
                use_ledger: bool = True) -> universe_classes.Universe:
    """Class exclusion -> tradeability -> IN over the universe rows; `.eligible` is the IN set in universe order.
    `venues` None reads the stored venue lists as of `today`. T223: loads the onboarding settings and ledger itself;
    under `enforce` the ledger states gate coins and members in the exit band join the rows. `use_ledger=False`
    (point-in-time history) keeps the pre-onboarding meaning."""
    from api.data.attention import coin_class
    rules = cfg["universe_rules"]
    led, mode, probation, band, probation_rank = _onboarding_view(use_ledger, rules)
    if led and mode == "enforce":
        rows = [*rows, *_band_rows(rows, led, band)]
    ov_excl = (
        {s: v for s, (v, k) in coin_class.overlay_classes().items()
         if k == "excluded" and v in universe_classes.CLASS_REASON}
        if use_ledger else {}
    )
    return universe_classes.build(rows, rules, venues, today, ledger=led, mode=mode,
                                  probation_days=probation, probation_rank=probation_rank, overlay_excluded=ov_excl)


def eligible_discovery_symbols(*, config_path: Path | None = None, universe_path: Path | None = None) -> list[str]:
    """The coins that pass into Discovery today (`eligibility` over the shipped config and universe snapshot)."""
    rows, _ = load_universe_rows(universe_path)
    return eligibility(load_config(config_path), rows).eligible if rows else []


def _excluded(u: universe_classes.Universe, nm: narratives.Memberships, shown: set[str]) -> dict:
    """Every universe coin not shown, with one reason; first match wins, so the counts are disjoint."""
    hidden_only = {s for h in nm.hidden for s in h["coins"]} - set().union(set(), *nm.visible.values())
    unassigned = set(nm.unassigned)
    coins = []
    for r in u.rows:
        s = r["symbol"]
        if s in shown:
            continue
        if s in u.out:
            reason, detail = u.out[s]
        elif s in unassigned:
            reason, detail = "unassigned", "in no narrative"
        elif s in hidden_only:
            reason, detail = "hidden-narrative", "only in hidden narratives"
        else:
            reason, detail = "no-source-data", "no source has usable data"
        coins.append(DiscoveryExcludedCoin(symbol=s, reason=reason, detail=detail))
    counts = {k: sum(c.reason == k for c in coins) for k in universe_classes.REASONS}
    legacy = DiscoveryExcluded(
        exclusion_list=sum(counts[k] for k in ("stablecoin", "wrapped-staked", "commodity-backed", "no-market",
                                               "not-tradeable-config", "not-tradeable",
                                               *universe_classes.LEDGER_REASONS)),
        below_volume_floor=0, no_category=counts["unassigned"] + counts["hidden-narrative"],
        no_source_data=counts["no-source-data"])
    return {"excluded_coins": coins, "excluded_counts": counts, "excluded": legacy}


def build_discovery(window: int, *, today: date, probe_path: Path | None = None,
                    weights_path: Path | None = None, universe_path: Path | None = None,
                    config_path: Path | None = None, known_at_time: bool = False) -> DiscoveryResponse:
    """`known_at_time` (AC5 backtests): score only points known the day after them, backfilled values excluded."""
    cfg = load_config(config_path)
    doc = narratives.load_narratives()
    end = today - timedelta(days=1)
    as_of = end.isoformat()
    wver = weights_for_day(cfg, end)["weights_version"]
    urows, reason = load_universe_rows(universe_path)
    if not urows:
        return _empty(window, as_of, doc["as_of"], "no-data", reason, narratives_status=doc["status"],
                      weights_version=wver)
    u = eligibility(cfg, urows, today=today)
    eligible = u.eligible
    min_coins = min_narrative_coins(cfg)
    nm = narratives.memberships(eligible, min_coins, doc, auto=True)
    cats_asof = nm.as_of
    flags = {"narratives_status": nm.status, "unassigned": nm.unassigned, "weights_version": wver,
             "hidden_narratives": [DiscoveryHiddenNarrative(**h) for h in nm.hidden],
             "venue_lists": [DiscoveryVenueList(venue=v.venue, status=v.state, as_of=v.as_of)
                             for v in u.venues.values()],
             "tradeability_data_suspect": u.data_suspect}

    series = series_names(cfg)
    if has_source_settings_for_day(cfg, end):
        day_settings = settings_for_day(cfg, end)
        owners = store_owner_map(cfg)
        data = {
            (src, sym): registry.read_series(
                src, sym, today, probe_path, known_at_time=True,
                min_days=scoring_settings.gate_points(day_settings[owners[src]].history_gate, window),
            )
            for src in series for sym in eligible
        }
    else:
        data = {(src, sym): registry.read_series(src, sym, today, probe_path, known_at_time=known_at_time)
                for src in series for sym in eligible}
    recent, max_lag = int(cfg["recent_days"]), int(cfg["max_source_lag_days"])
    breadth_cb = _breadth_for_day if has_source_settings_for_day(cfg, end) else None
    coins = {s: _coin_full(s, cfg, data, end, recent, window, max_lag, breadth=breadth_cb) for s in eligible}
    if not any(coins.values()):
        return _empty(window, as_of, cats_asof, "no-data", "no-attention-data", len(u.rows), len(eligible), **flags,
                      **_excluded(u, nm, set()))

    out = []
    for nid, in_narrative in nm.visible.items():
        used = [(s, coins[s]) for s in eligible if s in in_narrative and coins[s]]
        raws = [c.change for _, c in used]
        cap = _percentile(raws, float(cfg["winsor_percentile"])) if raws else None
        rows = [DiscoveryCoin(symbol=s, change=min(c.change, cap), raw_change=c.change, covered_weight=c.covered,
                              rising_weight=c.rising, trigger=c.trigger, sources=c.sources,
                              primary=nm.primary.get(s) == nid,
                              volume_24h=u.volume[s], thin_volume=u.thin[s], tradeability=u.tradeability[s],
                              listed_on=u.listed_on.get(s, []),
                              not_applicable=c.not_applicable,
                              applicable_weight=(c.applicable_weight if c.not_applicable else None))
                for s, c in used]
        rows.sort(key=lambda r: r.change, reverse=True)
        changes = [r.change for r in rows]
        out.append(DiscoveryCategory(
            id=nid, name=nm.names[nid], score=mean(changes) if changes else None,
            median=median(changes) if changes else None, coins_used=len(rows),
            gaining_count=sum(r.trigger for r in rows), ranked=len(rows) >= min_coins, coins=rows))
    out.sort(key=lambda c: (not c.ranked, c.score is None, -(c.score or 0.0)))
    shown = {r.symbol for c in out for r in c.coins}
    resp = _empty(window, as_of, cats_asof, "ok", "", len(u.rows), len(eligible), out, shown_size=len(shown),
                  tradeability_unknown=sum(u.tradeability[s] == "unverified" for s in shown),
                  **_excluded(u, nm, shown),
                  min_category_coins=min_coins, rising_threshold_pct=float(cfg["rising_threshold_pct"]),
                  min_covered_weight=float(cfg["min_covered_weight"]), **flags)
    if config_path is None:
        from api.analytics.attention import context_metrics
        nar_totals = {nid: len(syms) for nid, syms in nm.visible.items()}
        resp = context_metrics.attach_context_to_discovery(
            resp, today=today, narrative_totals=nar_totals, probe_path=probe_path,
        )
    return resp
