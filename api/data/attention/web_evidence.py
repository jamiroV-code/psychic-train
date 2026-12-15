"""Evidence sidecar for the PC-side web sources (SPEC Annex B) and the one call that stores a coin-day.

Rows live at `<cache>/attention/<source>/_meta/<SYMBOL>.json` (git-ignored cache root), one row per completed
UTC day, frozen with the value: the first write wins, like `store.write_series`. `commit_day` is the only way a
web value is stored: the number comes from `density.finalize` (the zero rule of AC3, never a non-finite or
negative value), the evidence row (which carries the value) is written first, and a value missing after a crash
between the two writes is restored from that row on the next call. Pure file I/O; no network.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from api.data import cache
from api.data.attention import density, store
from api.data.attention.types import SourceSeries

SOURCE_RE = re.compile(r"[a-z0-9_]{1,40}")
SYMBOL_RE = re.compile(r"[A-Z0-9_]{1,24}")


@dataclass(frozen=True)
class EvidenceRow:
    date: date
    value: float
    n: int
    span_hours: float
    capped: bool
    pagecap: bool
    spike: bool
    method: str
    collected_at: datetime
    backfilled: bool
    source: str = ""
    extra: dict = field(default_factory=dict)

    def to_json(self) -> dict:
        d = asdict(self)
        d["date"] = self.date.isoformat()
        d["collected_at"] = self.collected_at.isoformat()
        if not self.source:
            d.pop("source", None)
        if not self.extra:
            d.pop("extra", None)
        return d

    @classmethod
    def from_json(cls, d: dict) -> EvidenceRow:
        return cls(**{
            **d,
            "date": date.fromisoformat(d["date"]),
            "collected_at": datetime.fromisoformat(d["collected_at"]),
            "source": d.get("source", ""),
            "extra": dict(d.get("extra") or {}),
        })


_HEX16_RE = re.compile(r"^[0-9a-f]{16}$")
_FORBIDDEN_EXTRA_SUBSTRINGS = ("author", "user", "name", "text")
_ALLOWED_EXTRA_KEYS = frozenset({
    "window_end_utc", "counted", "voice_sketch", "provider",
    "base_oi", "scale", "buy_share", "liquidity_usd", "pools", "buys", "sells", "pools_capped",
    "voices", "top3_share", "mentions", "listed", "reached", "views", "reactions",
})


def _finite_num(v, key: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"{key} must be a finite number")
    return float(v)


def _non_neg_int(v, key: str) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        raise ValueError(f"{key} must be a non-negative integer")
    return v


def validate_extra(extra: dict | None) -> dict:
    if extra is None:
        return {}
    if not isinstance(extra, dict):
        raise ValueError("extra must be a dict")
    out: dict = {}
    for k, v in extra.items():
        if not isinstance(k, str):
            raise ValueError("extra keys must be strings")
        low = k.lower()
        if any(bad in low for bad in _FORBIDDEN_EXTRA_SUBSTRINGS):
            raise ValueError(f"forbidden extra key: {k!r}")
        if k not in _ALLOWED_EXTRA_KEYS:
            raise ValueError(f"unknown extra key: {k!r}")
        if k == "window_end_utc":
            if not isinstance(v, str):
                raise ValueError("window_end_utc must be an ISO UTC string")
            dt = datetime.fromisoformat(v)
            if dt.tzinfo is None or dt.utcoffset() != timedelta(0):
                raise ValueError("window_end_utc must be timezone-aware UTC")
            out[k] = v
        elif k == "counted":
            if not isinstance(v, bool):
                raise ValueError("counted must be a bool")
            out[k] = v
        elif k == "voice_sketch":
            if (
                not isinstance(v, list)
                or len(v) > 16
                or any(not isinstance(h, str) or not _HEX16_RE.fullmatch(h) for h in v)
                or len(set(v)) != len(v)
            ):
                raise ValueError("voice_sketch must be a list of up to 16 distinct 16-hex strings")
            out[k] = list(v)
        elif k == "provider":
            if not isinstance(v, str) or len(v) > 40:
                raise ValueError("provider must be a string up to 40 chars")
            out[k] = v
        elif k in ("base_oi", "liquidity_usd"):
            num = _finite_num(v, k)
            if num < 0:
                raise ValueError(f"{k} must be non-negative")
            out[k] = num
        elif k == "scale":
            num = _finite_num(v, k)
            if num <= 0:
                raise ValueError("scale must be positive")
            out[k] = num
        elif k == "buy_share":
            num = _finite_num(v, k)
            if num < 0 or num > 1:
                raise ValueError("buy_share must be between 0 and 1")
            out[k] = num
        elif k in ("pools", "buys", "sells", "voices", "mentions", "views", "reactions", "reached"):
            out[k] = _non_neg_int(v, k)
        elif k == "listed":
            n = _non_neg_int(v, k)
            if n < 1:
                raise ValueError("listed must be at least 1")
            out[k] = n
        elif k == "top3_share":
            num = _finite_num(v, k)
            if num < 0 or num > 1:
                raise ValueError("top3_share must be between 0 and 1")
            out[k] = num
        elif k == "pools_capped":
            if not isinstance(v, bool):
                raise ValueError("pools_capped must be a bool")
            out[k] = v
    if "reached" in out and "listed" in out and out["reached"] > out["listed"]:
        raise ValueError("reached must not exceed listed")
    return out


def evidence_path(source: str, symbol: str) -> Path:
    if not SOURCE_RE.fullmatch(source) or not SYMBOL_RE.fullmatch(symbol.upper()):
        raise ValueError("bad source or symbol")
    return cache.CACHE_ROOT / "attention" / source / "_meta" / f"{symbol.upper()}.json"


def read_rows(source: str, symbol: str) -> dict[date, EvidenceRow]:
    path = evidence_path(source, symbol)
    if not path.exists():
        return {}
    rows = (EvidenceRow.from_json(r) for r in json.loads(path.read_text(encoding="utf-8"))["rows"])
    return {r.date: r for r in rows}


def _storable_value(value, *, signed: bool = False) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return False
    return True if signed else value >= 0


def _write_value(source: str, symbol: str, day: date, value: float, now: datetime) -> bool:
    series = SourceSeries(source, symbol.upper(), [(day, float(value))])
    return store.write_series(series, today=now.astimezone(timezone.utc).date()) == 1


def commit_day(source: str, symbol: str, day: date, result: density.DayResult | None, *, canary_ok: bool,
               trailing_median: float | None, now: datetime, method: str, backfilled: bool = False,
               zero_policy: str = "trailing_median", history_ok: bool = False) -> bool:
    """Store one completed coin-day and its evidence row; return True when something new was written.

    `canary_ok` and `trailing_median` have no default, so no caller can skip the zero rule. `zero_policy` and
    `history_ok` select the zero rule (`density.finalize`, contract C3); the default is the AC3 rule. Nothing is
    written for a missing day, a rejected zero, a day not yet complete or a day already stored.
    """
    if not density.storable(day, now):
        return False
    rows = read_rows(source, symbol)
    stored = {d for d, _ in store.read_points(source, symbol)}
    if day in rows:
        # The evidence row is the frozen record; restore its value if a crash lost it.
        if day in stored or not _storable_value(rows[day].value):
            return False
        return _write_value(source, symbol, day, rows[day].value, now)
    if day in stored:
        return False
    value = density.finalize(result, canary_ok=canary_ok, trailing_median=trailing_median, zero_policy=zero_policy,
                             history_ok=history_ok)
    if result is None or not _storable_value(value):
        return False
    rows[day] = EvidenceRow(day, float(value), result.n, result.span_hours, result.capped, result.pagecap,
                            density.is_spike(float(value), trailing_median), method, now, backfilled)
    path = evidence_path(source, symbol)
    path.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_write_json({"rows": [rows[d].to_json() for d in sorted(rows)]}, path)
    return _write_value(source, symbol, day, value, now)


def commit_points(source: str, symbol: str, rows, *, now: datetime, method: str, positive: bool = False,
                  signed: bool = False) -> int:
    """Batch-commit completed coin-days and evidence rows (first write wins). Returns days written."""
    existing = read_rows(source, symbol)
    stored = {d for d, _ in store.read_points(source, symbol)}
    new_rows: dict[date, EvidenceRow] = {}
    to_write: list[tuple[date, float]] = []
    seen_days: set[date] = set()
    for day, value, backfilled, provider, extra in rows:
        if day in seen_days or not density.storable(day, now):
            continue
        seen_days.add(day)
        if day in existing:
            if (
                day not in stored
                and _storable_value(existing[day].value, signed=signed)
                and (not positive or existing[day].value > 0)
            ):
                to_write.append((day, float(existing[day].value)))
            continue
        if day in stored or not _storable_value(value, signed=signed) or (positive and float(value) <= 0):
            continue
        clean_extra = validate_extra(extra)
        prov = str(provider or "")
        val = float(value)
        new_rows[day] = EvidenceRow(
            day, val, 1, 0.0, False, False, False, method, now, bool(backfilled),
            source=prov, extra=clean_extra,
        )
        to_write.append((day, val))
    if new_rows:
        merged = {**existing, **new_rows}
        path = evidence_path(source, symbol)
        path.parent.mkdir(parents=True, exist_ok=True)
        cache._atomic_write_json({"rows": [merged[d].to_json() for d in sorted(merged)]}, path)
    if not to_write:
        return 0
    if len(to_write) == 1:
        d, v = to_write[0]
        return 1 if _write_value(source, symbol, d, v, now) else 0
    series = SourceSeries(source, symbol.upper(), to_write)
    return store.write_series(series, today=now.astimezone(timezone.utc).date())


def commit_point(source: str, symbol: str, day: date, value: float, *, now: datetime, method: str,
                 backfilled: bool = False, provider: str = "", extra: dict | None = None,
                 positive: bool = False, signed: bool = False) -> bool:
    """Store one completed non-density coin-day and its evidence row (first write wins)."""
    return commit_points(
        source, symbol, [(day, value, backfilled, provider, extra)],
        now=now, method=method, positive=positive, signed=signed,
    ) == 1
