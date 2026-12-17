"""Per-source scoring settings, validation, and history-gate arithmetic (P0-1.1..1.4, FR-1, FR-7).

Pure module: stdlib, dataclasses, and source_catalog only.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from statistics import mean

from api.data.attention import source_catalog

SKETCH_K = 16
SETTING_KEYS = frozenset({"smoothing_k", "rising_threshold_pct", "breadth_floor", "history_gate", "end_date"})
WINDOWS = (7, 30, 90)


@dataclass(frozen=True)
class SourceSettings:
    smoothing_k: float = 0.0
    rising_threshold_pct: float | None = None
    breadth_floor: int = 0
    history_gate: str = "fixed:90"
    end_date: date | None = None


DEFAULTS = SourceSettings()


def parse_gate(rule: str) -> tuple[str, int]:
    if not isinstance(rule, str) or ":" not in rule:
        raise ValueError(f"history_gate must be 'fixed:N' or 'window_plus:E', got {rule!r}")
    kind, raw = rule.split(":", 1)
    if kind not in ("fixed", "window_plus") or not raw.isdecimal():
        raise ValueError(f"history_gate must be 'fixed:N' or 'window_plus:E', got {rule!r}")
    n = int(raw)
    if n < 0 or n > 365:
        raise ValueError(f"history_gate value out of range: {rule!r}")
    return kind, n


def scoring_minimum(window: int, recent: int = 7) -> int:
    return int(recent) + max(int(window) // 2, 1)


def gate_points(rule: str, window: int) -> int:
    kind, n = parse_gate(rule)
    if kind == "fixed":
        return n
    return min(n + int(window), 90)


def validate_source_settings(block, *, version_name: str = "", recent: int = 7) -> None:
    if not isinstance(block, dict):
        raise ValueError(f"discovery config: {version_name}source_settings must be an object")
    for src, raw in block.items():
        if src not in source_catalog.KNOWN_SOURCES:
            raise ValueError(f"discovery config: {version_name}source_settings has unknown source {src!r}")
        if not isinstance(raw, dict):
            raise ValueError(f"discovery config: {version_name}source_settings[{src!r}] must be an object")
        unknown = sorted(set(raw) - SETTING_KEYS)
        if unknown:
            raise ValueError(
                f"discovery config: {version_name}source_settings[{src!r}] has unknown key {', '.join(unknown)}"
            )
        if "smoothing_k" in raw:
            k = raw["smoothing_k"]
            if isinstance(k, bool) or not isinstance(k, (int, float)) or k < 0 or k > 50:
                raise ValueError(f"discovery config: {version_name}source_settings[{src!r}].smoothing_k out of range")
            if src == "exchange_activity" and k != 0:
                raise ValueError(
                    f"discovery config: {version_name}source_settings['exchange_activity'].smoothing_k must be 0"
                )
        if "rising_threshold_pct" in raw and raw["rising_threshold_pct"] is not None:
            thr = raw["rising_threshold_pct"]
            if isinstance(thr, bool) or not isinstance(thr, (int, float)) or thr < 1 or thr > 200:
                raise ValueError(
                    f"discovery config: {version_name}source_settings[{src!r}].rising_threshold_pct out of range"
                )
        if "breadth_floor" in raw:
            bf = raw["breadth_floor"]
            if isinstance(bf, bool) or not isinstance(bf, int) or bf < 0 or bf > 100:
                raise ValueError(f"discovery config: {version_name}source_settings[{src!r}].breadth_floor out of range")
            if bf > 0:
                bk = source_catalog.by_id(src).breadth_kind
                if bk is None:
                    raise ValueError(
                        f"discovery config: {version_name}source_settings[{src!r}].breadth_floor requires a breadth_kind"
                    )
                if bk == "voices" and bf > 16:
                    raise ValueError(
                        f"discovery config: {version_name}source_settings[{src!r}].breadth_floor exceeds 16 (X-8)"
                    )
        if "end_date" in raw and raw["end_date"] is not None:
            ed = raw["end_date"]
            try:
                if not isinstance(ed, str):
                    raise ValueError("not str")
                date.fromisoformat(ed)
            except ValueError:
                raise ValueError(
                    f"discovery config: {version_name}source_settings[{src!r}].end_date must be an ISO date"
                ) from None
        if "history_gate" in raw:
            rule = raw["history_gate"]
            parse_gate(rule)
            for w in WINDOWS:
                gp = gate_points(rule, w)
                sm = scoring_minimum(w, recent)
                if gp < sm:
                    raise ValueError(
                        f"discovery config: {version_name}source_settings[{src!r}].history_gate {gp} "
                        f"is below scoring minimum {sm} for window {w}"
                    )


def settings_for(cfg_or_version: dict, src: str) -> SourceSettings:
    raw = ((cfg_or_version.get("source_settings") or {}).get(src)) or {}
    if not raw:
        return DEFAULTS
    return SourceSettings(
        smoothing_k=float(raw.get("smoothing_k", DEFAULTS.smoothing_k)),
        rising_threshold_pct=(
            float(raw["rising_threshold_pct"])
            if raw.get("rising_threshold_pct") is not None else DEFAULTS.rising_threshold_pct
        ),
        breadth_floor=int(raw.get("breadth_floor", DEFAULTS.breadth_floor)),
        history_gate=str(raw.get("history_gate", DEFAULTS.history_gate)),
        end_date=(
            date.fromisoformat(raw["end_date"])
            if raw.get("end_date") is not None else DEFAULTS.end_date
        ),
    )


def settings_map(cfg_or_version: dict) -> dict[str, SourceSettings]:
    return {src: settings_for(cfg_or_version, src) for src in source_catalog.KNOWN_SOURCES}


def day_sketch(hashes) -> list[str]:
    return sorted({str(h) for h in hashes if h})[:SKETCH_K]


def union_breadth(sketches_by_day: dict[date, list[str]], as_of: date, days: int = 7) -> int:
    start = as_of - timedelta(days=days - 1)
    seen: set[str] = set()
    for d, sk in sketches_by_day.items():
        if start <= d <= as_of and sk:
            seen.update(sk)
    return len(seen)


def smoothed_change(points: list[tuple[date, float]], end: date, recent: int, window: int,
                    max_lag: int, k: float = 0.0) -> float | None:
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
    if k == 0.0:
        if base_mean <= 0:
            return None
        return (mean(now) / base_mean - 1.0) * 100.0
    if base_mean + k <= 0:
        return None
    return ((mean(now) + k) / (base_mean + k) - 1.0) * 100.0
