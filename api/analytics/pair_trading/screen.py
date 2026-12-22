"""Screen: percent return since one anchor for every universe coin (Phase 03 Step B; contracts REF 8.4, 8.6, 10).

Store reads only, one batched read (`bar_store.read_usd_bars_many`, Step P). `times[0]` is the anchor instant with
value 0; `times[i]` is the close of grid bar `i - 1` after the anchor, `r = close_usd / P0 - 1`. A missing bar or a
missing conversion bar is `null`; nothing is filled, carried, interpolated or set to zero. `mode=btc`:
`(1 + r_coin) / (1 + r_btc) - 1` on bars present in both series; native prices only when the coin and the BTC series
share their native quote (the conversion cancels exactly), otherwise both sides are converted.

States: drawn lines are `ok`, `stale` and `source-unavailable` (dated last good values), late-start lines included
(`own_start`); `anchor-not-covered`, `conversion-unavailable` at the anchor, `identity-unverified`,
`no-market-data-source`, `not-collected-yet` and `unavailable-input` (no usable BTC series in `mode=btc`) draw
nothing and count as unavailable. Coins outside the narrative filter count as hidden and are not listed.

Result cache (Step P3): finished responses are kept per process, keyed by endpoint, validated parameters, universe
and the newest completed bar boundary of the interval; an entry is reused only while a store token (newest partition
file of every series folder of that interval, source status files, identity and source registries, universe
snapshot) is unchanged and for at most 300 s; at most 16 entries (least recently used dropped); one lock per key so
concurrent first requests compute once.
"""
from __future__ import annotations

import dataclasses
import logging
import os
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import pandas as pd

from api.analytics.attention import narratives
from api.analytics.pair_trading import anchors
from api.analytics.pair_trading.anchors import AnchorError
from api.analytics.pair_trading.distribution import distribution
from api.data import cache
from api.data.attention import llm_onboarding_overlay as ov
from api.data.attention import universe_store
from api.data.pair_trading import bar_store, identity, sources
from api.data.pair_trading import universe as universe_data
from api.middleware import server_timing
from api.models.pair_trading.common import CARRIES_VALUE, Coverage, Provenance, Sourced
from api.models.pair_trading.screen import (AnchorOut, OwnStart, OwnStartRow, ScreenLine, ScreenListRow,
                                            ScreenResponse)

log = logging.getLogger(__name__)

BTC_SERIES = "btc-reference"
UNASSIGNED = "unassigned"
MODES = ("usd", "btc")

# --- result cache ---------------------------------------------------------------------------------------------------

CACHE_TTL_S = 300.0
VALUE_TTL_S = 3600.0         # entries whose token names every input of their figures (`cached(..., now=)`)
STALE_MAX_S = 90.0           # how long a result may stand in for a newer one that is being computed
REFRESH_GAP_S = 20.0         # least time between two background refreshes of one key (a sweep writes coin after coin)
CACHE_MAX = 16
_entries: OrderedDict = OrderedDict()
_locks: dict = {}
_guard = threading.Lock()
_refreshing: set = set()     # keys with a background refresh running
_refreshed: dict = {}       # key -> when its last background refresh started
_refresh_turn = threading.Lock()     # background refreshes compute one after the other
_serve_stale = False         # on while the API runs its warm-up (`serve_stale`)
_clock: Callable[[], float] = time.monotonic


def serve_stale(on: bool) -> None:
    """While on, a bar write answers with the last figures at once and computes the new ones in the background."""
    global _serve_stale
    _serve_stale = on


def clear_cache() -> None:
    with _guard:
        _entries.clear()
        _refreshed.clear()
        _locks.clear()


def _mtime(p) -> int:
    try:
        return p.stat().st_mtime_ns  # codeql[py/path-injection] - caller validates containment
    except OSError:
        return 0


def _safe_intervals(intervals: tuple[str, ...]) -> tuple[str, ...]:
    allowed = set(bar_store.STEP_S)
    return tuple(i for i in intervals if i in allowed)


def _bar_marks(intervals: tuple[str, ...]) -> list[int]:
    """The write time of the newest partition file per series folder (the collector writes there)."""
    top = cache.cache_root() / "pair_trading" / "bars"
    top_resolved = top.resolve(strict=False)
    marks: list[int] = []
    folders = [str(top)]
    for _ in range(3):                                       # coin / source / market
        folders = [e.path for f in folders for e in _scan(f) if e.is_dir()]
    safe_intervals = _safe_intervals(intervals)
    for base in {bar_store._base(i) for i in safe_intervals}:
        try:
            cache.safe_cache_path(top_resolved, base)
        except ValueError:
            continue
        for f in folders:
            candidate = Path(f).resolve(strict=False)
            if not candidate.is_relative_to(top_resolved):
                continue
            try:
                d = cache.safe_cache_path(candidate, base).resolve(strict=False)
            except ValueError:
                continue
            if not d.is_relative_to(top_resolved):
                continue
            names = [e.name for e in _scan(d) if e.name.endswith(".parquet")]
            if names:
                marks.append(_mtime(Path(d, max(names))))
    return marks


def _scan(folder: str) -> list[os.DirEntry]:
    try:
        with os.scandir(folder) as it:
            return list(it)
    except OSError:
        return []


def _registry_marks() -> list[int]:
    return [_mtime(identity.path()), _mtime(ov.approved_path(ov.PAIR_IDENTITY)), _mtime(sources.path()),
            _mtime(universe_store._path()), _mtime(narratives.NARRATIVES_PATH)]


def _status_marks() -> list[int]:
    return [_mtime(p) for p in (cache.cache_root() / "pair_trading" / "_status").glob("*.json")]


def _fold(marks: list[int]) -> tuple:
    return len(marks), sum(marks), max(marks, default=0)


def store_token(intervals: tuple[str, ...]) -> tuple:
    """Changes whenever a bar file of these intervals, a source status, a registry, the universe snapshot or the
    narratives file (the date on the two coin-list status rows) is written."""
    return _fold(_bar_marks(intervals) + _status_marks() + _registry_marks())


def _value_token(intervals: tuple[str, ...], now: datetime) -> tuple:
    """Changes whenever a figure can change: a bar file or a registry is written, or the state a source reads at `now`
    changes. A status write that only moves `last_success_at` (every feed, several times a minute) leaves it alone."""
    states = []
    for sid, row in sources.load().items():
        st = sources._read_status(sid) or {}
        since = st.get("unavailable_since")
        states.append((sid, sources._state(row, st.get("last_success_at"), since, now), since, st.get("reason")))
    return _fold(_bar_marks(intervals)), _fold(_registry_marks()), tuple(states)


def _with_current_sources(value, now: datetime):
    """`value` with its source status rows read again; every figure is kept."""
    old = value.sources
    rows = sources.status_rows(total=old[0].total if old else 0, covered={r.source_id: r.covered for r in old}, now=now)
    return value.model_copy(update={"sources": rows})


def cached(key: tuple, intervals: tuple[str, ...], compute: Callable[[], object], *, now: datetime | None = None,
           stand_in: bool = True):
    """The stored result of `key` while its token holds. With `now` the result is a response with `sources` rows: a
    status write that changes no source's state then renews those rows only, and the figures are not computed again;
    in the running API a bar write is answered from the last figures while new ones are computed (`serve_stale`), unless the
    caller cannot ask again (`stand_in=False`)."""
    if now is not None and stand_in and _serve_stale:
        old = _stale(key, intervals, now)
        if old is not None:
            value, inputs = old
            _refresh(key, intervals, compute, now, inputs)
            return value
    return _cached(key, intervals, compute, now)


def _stale(key: tuple, intervals: tuple[str, ...], now: datetime):
    """(the stored result, its registry and source-state marks) when only bars were written since and it was current less than `STALE_MAX_S` ago, else None.
    A changed source state or registry never waits: those change what a figure means."""
    with _guard:
        hit = _entries.get(key)
    if hit is None or _clock() - hit[4] >= STALE_MAX_S:
        return None
    token = _value_token(intervals, now)
    if token == hit[0] or token[1:] != hit[0][1:]:
        return None
    return _with_current_sources(hit[2], now).model_copy(update={"refreshing": True}), token[1:]


def _refresh(key: tuple, intervals: tuple[str, ...], compute: Callable[[], object], now: datetime, inputs: tuple) -> None:
    """Computes `key` on a background thread: one per key, and one computing at a time. `compute` holds the registries
    read by its request, so it is dropped when one of them, or a source state, changed while it waited."""
    with _guard:
        if key in _refreshing or _clock() - _refreshed.get(key, float("-inf")) < REFRESH_GAP_S:
            return
        _refreshing.add(key)
        _refreshed[key] = _clock()

    def run():
        try:
            with _refresh_turn:
                _cached(key, intervals, compute, now, inputs)
        except Exception:                                   # noqa: BLE001 - the next request computes it and names it
            log.warning("pair trading background refresh failed", exc_info=True)
        finally:
            with _guard:
                _refreshing.discard(key)

    try:
        threading.Thread(target=run, name="pair-trading-refresh", daemon=True).start()
    except RuntimeError:                                    # no thread to be had: the last figures are still answered
        log.warning("pair trading background refresh could not start", exc_info=True)
        with _guard:
            _refreshing.discard(key)


def _cached(key: tuple, intervals: tuple[str, ...], compute: Callable[[], object], now: datetime | None,
            inputs: tuple | None = None):
    with _guard:
        lock = _locks.setdefault(key, threading.Lock())
    with lock:
        seen = _clock()                                     # the marks below are read now: the result is current then
        status = _fold(_status_marks()) if now is not None else None
        token = store_token(intervals) if now is None else _value_token(intervals, now)
        if inputs is not None and token[1:] != inputs:
            return None                                     # a background refresh whose inputs are out of date
        ttl = CACHE_TTL_S if now is None else VALUE_TTL_S
        with _guard:
            hit = _entries.get(key)
            if hit is not None and hit[0] == token and _clock() - hit[1] < ttl:
                _entries.move_to_end(key)
                _entries[key] = (*hit[:4], seen)
                if hit[3] == status:
                    return hit[2]
            else:
                hit = None
        value, at = (compute(), _clock()) if hit is None else (_with_current_sources(hit[2], now), hit[1])
        with _guard:
            _entries[key] = (token, at, value, status, seen)
            _entries.move_to_end(key)
            while len(_entries) > CACHE_MAX:
                old, _ = _entries.popitem(last=False)
                if old != key:
                    _locks.pop(old, None)
                    _refreshed.pop(old, None)
        return value


# --- helpers ----------------------------------------------------------------------------------------------------------

def _iso(t) -> str:
    return pd.Timestamp(t).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def narrative_filter(pu: universe_data.PairUniverse, narr: list[str]) -> Callable[[str], bool]:
    """Membership test for the `narr` filter (the coin list's rule); unknown ids are refused."""
    if not narr:
        return lambda _s: True
    nm = pu.memberships
    if nm is None:
        raise AnchorError("bad", "The narrative filter cannot be applied: narratives are unavailable.")
    unknown = [n for n in narr if n != UNASSIGNED and n not in nm.visible]
    if unknown:
        raise AnchorError("bad", f"Unknown narrative id: {', '.join(unknown)}.")
    unassigned = set(nm.unassigned)
    return lambda s: any(s in unassigned if n == UNASSIGNED else s in nm.visible[n] for n in narr)


def _basis(s: bar_store.UsdBarSeries, native: bool) -> bar_store.UsdBarSeries:
    """The same series with native prices in the US-dollar columns (same-quote shortcut, REF 8.4)."""
    if not native or s.frame.empty:
        return s
    f = s.frame.copy()
    f["open_usd"], f["close_usd"] = f["open"], f["close"]
    return dataclasses.replace(s, frame=f)


def _closes(s: bar_store.UsdBarSeries) -> pd.Series:
    if s.frame.empty:
        return pd.Series(dtype="float64")
    return pd.Series(s.frame["close_usd"].to_numpy(dtype="float64"), index=pd.DatetimeIndex(s.frame["ts_open"]))


def _open_at(s: bar_store.UsdBarSeries, t) -> float | None:
    if s.frame.empty:
        return None
    hit = s.frame.loc[s.frame["ts_open"] == t, "open_usd"]
    return float(hit.iloc[0]) if len(hit) and pd.notna(hit.iloc[0]) else None


# --- build -------------------------------------------------------------------------------------------------------------

def build_screen(anchor: str | None, tf: str | None, mode: str | None, narr: list[str], now: datetime, *,
                 universe: universe_data.PairUniverse | None = None) -> ScreenResponse:
    """Raises `AnchorError` (kinds `bad`, `retention`, `span`, `zero`) for a refused request."""
    mode = "usd" if mode is None else mode
    if mode not in MODES:
        raise AnchorError("bad", f"Mode {mode!r} is not usd or btc.")
    resolved = anchors.resolve_anchor(anchor, tf, now)
    pu = universe if universe is not None else universe_data.load(pd.Timestamp(now).date())
    shown = narrative_filter(pu, narr)                      # a bad value first, then retention, span, zero span
    n = anchors.check(resolved, now)
    key = ("screen", resolved.requested, resolved.instant, resolved.tf, mode, tuple(sorted(narr)),
           anchors.newest_close(resolved.tf, now), tuple((c.symbol, c.coin_id) for c in pu.coins),
           str(cache.cache_root()), identity.registry_stamp(), str(sources.path()))
    return cached(key, (resolved.tf,), lambda: _compute(resolved, n, mode, pu, shown, now), now=now)


def _compute(resolved: anchors.AnchorResolved, n: int, mode: str, pu: universe_data.PairUniverse,
             shown: Callable[[str], bool], now: datetime) -> ScreenResponse:
    step = pd.Timedelta(seconds=bar_store.STEP_S[resolved.tf])
    a = resolved.instant
    end = a + n * step
    times = [_iso(a + i * step) for i in range(n + 1)]
    visible = [c for c in pu.coins if shown(c.symbol)]
    ids = list(dict.fromkeys([c.coin_id for c in visible if c.coin_id] + [BTC_SERIES]))
    with server_timing.phase("read"):                       # PT-UI-2b1 D-P2b-7: a miss only
        read = bar_store.read_usd_bars_many(ids, resolved.tf, a, end, now=now)
    rows = sources.load()
    btc = read[BTC_SERIES]
    btc_key = (btc.source_id, btc.market.market) if btc.market is not None else None

    lines: list[ScreenLine] = []
    same: list[ScreenListRow] = []
    late: list[OwnStartRow] = []
    by_state: dict[str, int] = {}
    covered: dict[str, int] = {}
    changes: list[float] = []                                # D-P2b-2: ok, not BTC, not own-start
    for c in visible:
        s = read.get(c.coin_id) if c.coin_id else None
        line = _line(c, s, resolved, mode, btc, btc_key, n, step)
        lines.append(line)
        if line.state in CARRIES_VALUE:
            covered[line.source_id] = covered.get(line.source_id, 0) + 1
            row = _list_row(line, times, rows)
            if line.own_start is not None:
                late.append(OwnStartRow(**row.model_dump(), own_start_date=line.own_start.date))
            else:
                same.append(row)
                if line.state == "ok" and not line.is_btc_reference:
                    changes.append(row.change.value)
        else:
            by_state[line.state] = by_state.get(line.state, 0) + 1
    drawn = len(same) + len(late)
    total = len(pu.coins)
    cov = Coverage(shown=drawn, hidden=total - len(visible), unavailable=len(visible) - drawn, total=total)
    assert cov.shown + cov.hidden + cov.unavailable == cov.total
    return ScreenResponse(
        generated_at=_iso(now), sources=sources.status_rows(total=total, covered=covered, now=now, rows=rows),
        anchor_resolved=AnchorOut(instant=_iso(a), kind=resolved.kind, requested=resolved.requested,
                                  rounded=resolved.rounded, tf=resolved.tf),
        tf=resolved.tf, mode=mode, times=times, lines=lines, list_=same, own_start_list=late, coverage=cov,
        unavailable_by_state=by_state, universe_as_of=pu.as_of, distribution={"change": distribution(changes)})


def _line(c, s: bar_store.UsdBarSeries | None, resolved, mode, btc, btc_key, n, step) -> ScreenLine:
    empty = [None] * (n + 1)
    base = dict(coin_id=c.coin_id, symbol=c.symbol, values=empty)
    if s is None:
        return ScreenLine(**base, state="no-market-data-source", reason="no CoinGecko id for this coin")
    meta = dict(quote=s.market.quote if s.market else None, source_id=s.source_id,
                market=s.market.market if s.market else None,
                fx_source_id=s.prov.fx_source_id if s.prov else None,
                first_bar=_iso(s.first_bar) if s.first_bar is not None else None,
                observed_at=s.prov.observed_at if s.prov else None,
                is_btc_reference=btc_key is not None and s.market is not None
                and (s.source_id, s.market.market) == btc_key)
    if s.market is None or s.state not in CARRIES_VALUE:
        return ScreenLine(**base, **meta, state=s.state, reason=s.reason)
    native = mode == "btc" and btc.market is not None and btc.market.quote == s.market.quote
    view = _basis(s, native)
    b = anchors.baseline(view, resolved, s.market)
    if b.state in ("anchor-not-covered", "conversion-unavailable"):
        why = ("no bar at the anchor; first collected bar " + meta["first_bar"] if b.state == "anchor-not-covered"
               and meta["first_bar"] else "no conversion bar at the anchor" if b.state == "conversion-unavailable"
               else "no bar at the anchor")
        return ScreenLine(**base, **meta, state=b.state, reason=why)
    closes = _closes(view)
    p0b = None
    if mode == "btc":
        bview = _basis(btc, native)
        p0b = _open_at(bview, b.at) if btc.market is not None and btc.state in CARRIES_VALUE else None
        if p0b is None:
            return ScreenLine(**base, **meta, state="unavailable-input",
                              reason=f"BTC series ({BTC_SERIES}) has no usable bar at "
                                     f"{_iso(b.at)} ({btc.state})")
        bcloses = _closes(bview)
    values: list[float | None] = [None] * (n + 1)
    start_i = int((b.at - resolved.instant) / step)
    values[start_i] = 0.0
    for t, close in closes.items():
        i = int((t - resolved.instant) / step) + 1
        if i <= start_i or i > n or pd.isna(close):
            continue
        r = close / b.p0
        if mode == "btc":
            bc = bcloses.get(t)
            if bc is None or pd.isna(bc):
                continue
            r = r / (bc / p0b)
        values[i] = float(r - 1)
    own = OwnStart(date=b.own_start_date, first_bar=_iso(b.at)) if b.state == "own_start" else None
    return ScreenLine(**{**base, "values": values}, **meta, state=s.state, reason=s.reason, own_start=own,
                      unavailable_since=s.unavailable_since)


def _list_row(line: ScreenLine, times: list[str], rows) -> ScreenListRow:
    k = max(i for i, v in enumerate(line.values) if v is not None)
    label = rows[line.source_id].label if line.source_id in rows else line.source_id
    prov = Provenance(source_id=line.source_id, source_label=label, venue=label, observed_at=times[k],
                      fetched_at=None, unit="fraction since anchor", quote=line.quote,
                      fx_source_id=line.fx_source_id)
    return ScreenListRow(coin_id=line.coin_id, symbol=line.symbol, at=times[k],
                         change=Sourced[float](value=line.values[k], state=line.state, prov=prov,
                                               unavailable_since=line.unavailable_since))
