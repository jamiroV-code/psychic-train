"""Point-in-time unlock size for the Timetable v2 read model (slice spec 4.6.1; frozen 4.5, R.0 FZ-4; CR-1a-9,
CR-1a-12).

Each `supply-inputs:<day>` archive member is decoded once through the codec into a `SupplyDay`; the snapshot holds
one `SupplyArchive` (the archive's day list, shared by every coin) and one `SupplyHistory` per coin aligned to it.
Values stay in memory: nothing here writes, logs or returns a supply figure other than the size measure itself (F-3).

The size "as known on" `asof` mirrors Phase 06 `unlock_measures.load_supply` and `pct_circulating`, in their order:
1. a coin rule (source not approved, redenomination without a ratio): no value, that rule's state and reason;
2. no archive day known at `asof` (day D is known at D+1 00:00 UTC): `unavailable-input`, "no archived supply
   snapshot";
3. the day's member unreadable: `source-unavailable` with the codec's reason;
4. the coin not returned that day: `missing`, "the source did not return this coin on <day>";
5. no positive circulating supply (or no amount): `unavailable-input`, "circulating supply missing";
6. otherwise `tokens / circulating x 100`, `stale` when the value time is older than the source's limit.
Live sizes use Phase 06's live rule instead of step 2: the newest archive day on or before today's UTC date.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timezone
from types import MappingProxyType

import numpy as np

from api.analytics.pair_trading import supply
from api.analytics.pair_trading import timeline as v1
from api.analytics.pair_trading import unlock_measures as um
from api.data.pair_trading import coingecko_store

DAY_MS = 86_400_000
OK, UNREADABLE = 0, 1                                   # SupplyArchive.day_state
NO_RULE, RULE_NOT_APPROVED, RULE_REDENOM = 0, 1, 2      # SupplyHistory.coin_rule
_LOG_LO, _LOG_HI = math.log10(v1.LOWER_PCT), math.log10(v1.UPPER_PCT)


def _ms(t: datetime) -> int:
    return int(t.timestamp() * 1000)


def step_changes(events: Sequence[Mapping]) -> tuple[Mapping, ...]:
    """A schedule's `step-change` rows (the only rows `emission_segments` reads), in file order."""
    return tuple(MappingProxyType(dict(ev)) for ev in events or ()
                 if isinstance(ev, Mapping) and ev.get("kind") == "step-change" and "event_id" in ev)


def emission_segments(coin_events: Mapping[str, Sequence[Mapping]], recorded_on: Mapping[str, str], lo: str,
                      hi: str) -> list[dict]:
    """`emission_segments` (frozen 3.7, TT-43, D-C-3): per coin, in the mapping's order, one segment per
    `step-change` row that states `tokens_per_year`, from its step date to the next step-change's date, or an open
    end after the last step. The rate is the stated text, never recomputed or extrapolated. Steps without a stated
    rate bound the segment before them and draw none. Kept when the segment overlaps [lo, hi] (ISO dates,
    inclusive). `recorded_on`: the archive day of the schedule used per coin (the provenance's time)."""
    out = []
    for cid, events in coin_events.items():
        recs = []
        for ev in events:
            if ev.get("kind") != "step-change":
                continue
            rec = supply.unlock_record(cid, ev, size=None, revision=None, recorded_on=recorded_on.get(cid, ""))
            if rec is not None:
                recs.append((rec.start[:10], ev, rec))
        recs.sort(key=lambda t: t[0])
        for i, (start, ev, rec) in enumerate(recs):
            rate = ev.get("tokens_per_year")
            if not rate:
                continue
            end = recs[i + 1][0] if i + 1 < len(recs) else None
            if start > hi or (end is not None and end < lo):
                continue
            out.append({"coin_id": cid, "event_id": rec.id, "start": start, "end": end, "open_end": end is None,
                        "tokens_per_year": rate, "rate_basis": ev.get("rate_basis"), "source_id": rec.prov.source_id,
                        "prov": rec.prov.model_dump(mode="json")})
    return out


def day_ms(d: date) -> int:
    return (d - date(1970, 1, 1)).days * DAY_MS


@dataclass(frozen=True, slots=True)
class SupplyDay:
    """One decoded archive day. `records`: coin id -> (circulating text, observed_at, fetched_at), in memory only."""
    day: date
    state: int                                          # OK | UNREADABLE
    reason: str
    records: Mapping[str, tuple[object, str | None, str | None]]


def decode_day(day: date, raw: bytes, codec=None) -> SupplyDay:
    """The day's member decoded once; the decoded document is dropped after reduction."""
    doc = coingecko_store.decode_doc(raw, codec, source_id=um.SUPPLY_SOURCE)
    if doc.state != "ok":
        return SupplyDay(day, UNREADABLE, doc.reason, MappingProxyType({}))
    recs: dict[str, tuple[object, str | None, str | None]] = {}
    for r in doc.value.get("records") or []:
        if isinstance(r, dict) and isinstance(r.get("coin_id"), str) and r["coin_id"] not in recs:
            recs[r["coin_id"]] = (r.get("circulating_supply"), r.get("observed_at"), r.get("fetched_at"))
    return SupplyDay(day, OK, "", MappingProxyType(recs))


@dataclass(frozen=True, slots=True)
class SupplyArchive:
    """The archive's days holding a `supply_inputs.json` member, sorted; arrays read-only."""
    day_iso: tuple[str, ...]
    day_start_ms: np.ndarray                            # int64, D 00:00 UTC
    day_end_ms: np.ndarray                              # int64, D+1 00:00 UTC (the frozen end-of-day rule)
    day_state: np.ndarray                               # uint8, OK | UNREADABLE
    day_reason: tuple[str, ...]
    stale_after_ms: int                                 # -1: the source states no limit


@dataclass(frozen=True, slots=True)
class SupplyHistory:
    """One coin's values aligned to `SupplyArchive.day_iso`; arrays read-only."""
    returned: np.ndarray                                # bool
    circulating: np.ndarray                             # float64, NaN when absent or not positive
    observed_ms: np.ndarray                             # int64, observed_at, else fetched_at, else the day start
    circ_text: tuple[object, ...]                       # the stated figure, for the exact Phase 06 arithmetic
    observed_text: tuple[str | None, ...]               # observed_at, else fetched_at (Phase 06's `observed`)
    fetched_text: tuple[str | None, ...]
    coin_rule: int
    rule_reason: str


def _ro(a: np.ndarray) -> np.ndarray:
    a = np.ascontiguousarray(a)
    a.flags.writeable = False
    return a


def _positive(v) -> float:
    d = um._dec(v)
    return float(d) if d is not None else math.nan


def build(days: Sequence[SupplyDay], coins: Mapping[int, str], rules: Mapping[str, tuple[int, str]],
          stale_after_seconds: int | None) -> tuple[SupplyArchive, Mapping[int, SupplyHistory]]:
    """The shared day list and one aligned history per coin code (`coins`: code -> coin id)."""
    days = sorted(days, key=lambda d: d.day)
    starts = np.array([day_ms(d.day) for d in days], dtype=np.int64)
    archive = SupplyArchive(
        day_iso=tuple(d.day.isoformat() for d in days), day_start_ms=_ro(starts), day_end_ms=_ro(starts + DAY_MS),
        day_state=_ro(np.array([d.state for d in days], dtype=np.uint8)), day_reason=tuple(d.reason for d in days),
        stale_after_ms=-1 if stale_after_seconds is None else stale_after_seconds * 1000)
    out: dict[int, SupplyHistory] = {}
    for code, cid in coins.items():
        recs = [d.records.get(cid) for d in days]
        observed = [r[1] or r[2] if r else None for r in recs]
        obs_ms = [_ms(coingecko_store.parse_time(o)) if o else int(starts[i]) for i, o in enumerate(observed)]
        rule, why = rules.get(cid, (NO_RULE, ""))
        out[code] = SupplyHistory(
            returned=_ro(np.array([r is not None for r in recs], dtype=bool)),
            circulating=_ro(np.array([_positive(r[0]) if r else math.nan for r in recs], dtype=np.float64)),
            observed_ms=_ro(np.array(obs_ms, dtype=np.int64)), circ_text=tuple(r[0] if r else None for r in recs),
            observed_text=tuple(observed), fetched_text=tuple(r[2] if r else None for r in recs),
            coin_rule=rule, rule_reason=why)
    return archive, MappingProxyType(out)


def _scale(size: np.ndarray) -> np.ndarray:
    """Phase 07 `draw_scale`, vectorised: NaN where the size is absent or not positive."""
    with np.errstate(divide="ignore", invalid="ignore"):
        s = (np.log10(size) - _LOG_LO) / (_LOG_HI - _LOG_LO)
    s = np.clip(s, 0.0, 1.0)
    s[~(size > 0)] = np.nan
    return s


def _day_index(archive: SupplyArchive, at_ms: int, live: bool) -> int:
    """Live: the newest day on or before `at`'s UTC date. As known on: the newest day whose end is at or before."""
    if live:
        return int(np.searchsorted(archive.day_start_ms, at_ms - at_ms % DAY_MS, "right")) - 1
    return int(np.searchsorted(archive.day_end_ms, at_ms, "right")) - 1


def sizes(archive: SupplyArchive, supply: Mapping[int, SupplyHistory], coin: np.ndarray, tokens: np.ndarray,
          at_ms: int, *, live: bool) -> tuple[np.ndarray, np.ndarray]:
    """(size_pct, scale) per row, NaN where Phase 06 gives no value; vectorised per coin present."""
    size = np.full(len(coin), np.nan)
    if len(coin) == 0:
        return size, size.copy()
    k = _day_index(archive, at_ms, live)
    if k >= 0 and archive.day_state[k] == OK:
        for c in np.unique(coin):
            h = supply.get(int(c))
            if h is None or h.coin_rule != NO_RULE or not h.returned[k]:
                continue
            m = coin == c
            size[m] = tokens[m] / h.circulating[k] * 100.0
    size[~(size > 0)] = np.nan                          # Phase 06 takes no amount that is not positive
    return size, _scale(size)


def _missing(state: str, reason: str) -> dict:
    return {"value": None, "state": state, "reason": reason, "prov": None, "unavailable_since": None}


def sourced(archive: SupplyArchive, h: SupplyHistory | None, tokens: str | None, at_ms: int, *, live: bool) -> dict:
    """The unlock's `record.size` as Phase 06 builds it (`Sourced[float]` JSON, exact Decimal arithmetic): at
    `at_ms` = now when live, else the request's `asof`."""
    if h is not None and h.coin_rule != NO_RULE:
        return _missing("unavailable-input", h.rule_reason)
    k = _day_index(archive, at_ms, live)
    if k < 0:
        return _missing("unavailable-input", um.NO_SNAPSHOT)
    day = archive.day_iso[k]
    if archive.day_state[k] != OK:
        return _missing("source-unavailable", archive.day_reason[k])
    if h is None or not h.returned[k]:
        return _missing("missing", f"{um.NOT_RETURNED} on {day}")
    base, t = um._dec(h.circ_text[k]), um._dec(tokens)
    if base is None or t is None:
        return _missing("unavailable-input", um.NO_CIRC)
    state, reason = "ok", ""
    if archive.stale_after_ms >= 0 and at_ms - int(h.observed_ms[k]) > archive.stale_after_ms:
        state, reason = "stale", f"supply snapshot of {day}"
    prov = {"source_id": um.SUPPLY_SOURCE, "source_label": um.SUPPLY_LABEL, "venue": None,
            "observed_at": h.observed_text[k] or f"{day}T00:00:00Z", "fetched_at": h.fetched_text[k],
            "unit": "percent", "quote": None, "fx_source_id": None, "fx_observed_at": None}
    return {"value": float(t / base * 100), "state": state, "reason": reason, "prov": prov,
            "unavailable_since": None}


def draw_scale(size: dict) -> float | None:
    """Phase 07 `draw_scale` on a `sourced()` dict."""
    v = size["value"]
    if v is None or size["state"] not in ("ok", "stale") or v <= 0:
        return None
    return min(1.0, max(0.0, (math.log10(v) - _LOG_LO) / (_LOG_HI - _LOG_LO)))


def now_ms(now: datetime) -> int:
    return _ms(now.astimezone(timezone.utc))
