"""Write-Audit-Publish audit before every write of provider data (spec b1, plan P1 to P14).

`audit_batch(dataset_id, df, ctx)` judges one batch and returns which rows the caller may write. It never raises: a
fault inside the audit gives `pass` with reason `audit-internal-error` (open on audit bugs, never on data).

Inside a supervisor run (`audit_run`, opened once in `freshness_supervisor._call_handler`) the verdicts are kept per
sub-source and counted; the run writes its counters in one transaction when it closes. Outside a run (page reads,
scripts) the checks work the same and the verdict goes to the log. Recording, the quarantine payload and closing the
run never raise (P12).
"""
from __future__ import annotations

import logging
import threading
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Iterator, Literal, Mapping

import numpy as np
import pandas as pd

from api.data.reliability import checks, classes, contracts

logger = logging.getLogger(__name__)

Verdict = Literal["pass", "shadow_fail", "refused_rows", "quarantine"]

# P1: `contract` and `soft-403` refuse; the others are counted and written until each moves to `enforce` in its own PR.
CHECK_MODES: dict[str, Literal["shadow", "enforce"]] = {
    "contract": "enforce",
    "soft-403": "enforce",
    "unit-shift": "shadow",
    "jump": "shadow",
    "shrunk": "shadow",
}

FUTURE_ALLOWANCE = pd.Timedelta(seconds=120)
# A batch is refused whole above both limits (P2).
MAX_BAD_ROWS = 3
MAX_BAD_SHARE = 0.05
PAYLOAD_SAMPLE_BYTES = 64 * 1024

_QUARANTINE_REASON = {"contract": "malformed-payload", "soft-403": "soft-403"}
_STATUS_RANK = {"current": 0, "warning": 1, "unavailable": 2}


@dataclass(frozen=True, kw_only=True)
class AuditContext:
    provider: str
    subsource_id: str
    now_utc: Any
    history: pd.DataFrame | None = None
    timeframe: str | None = None
    time_column: str = "timestamp"
    series_classes: Mapping[str, str] | None = None
    payload_head: str | None = None
    closed_only: bool = False
    full_history: bool = False
    # Optional: keys that a well-formed body always contains (spec b3, soft-403 "missing declared anchor keys").
    anchor_keys: tuple[str, ...] = ()


@dataclass(frozen=True)
class AuditVerdict:
    verdict: Verdict
    reasons: tuple[str, ...]
    accepted: pd.DataFrame
    refused_rows: int = 0
    # P8: the newest stored-or-accepted bar of a market that never closes is too old.
    stuck: bool = False
    last_bar_utc: pd.Timestamp | None = None

    @property
    def check(self) -> str | None:
        """The check that refused the batch or its rows (`contract`, `soft-403`, `unit-shift`)."""
        if self.verdict in ("quarantine", "refused_rows") and self.reasons:
            return self.reasons[0]
        return None

    @property
    def note(self) -> str | None:
        check = self.check
        return f"audit:{check}" if check else None


# ------------------------------------------------------------------ helpers


def _as_utc_index(values: pd.Series | pd.Index) -> pd.DatetimeIndex:
    """Times may be UTC, naive or ISO dates; all are read as UTC. Unparsable values become NaT."""
    dtype = getattr(values, "dtype", None)
    if isinstance(dtype, pd.DatetimeTZDtype):
        return pd.DatetimeIndex(values).tz_convert("UTC")
    if dtype is not None and pd.api.types.is_datetime64_dtype(dtype):
        return pd.DatetimeIndex(values).tz_localize("UTC")
    return pd.DatetimeIndex(pd.to_datetime(pd.Series(np.asarray(values, dtype=object)), utc=True, errors="coerce"))


def _ns(times: pd.DatetimeIndex) -> np.ndarray:
    return times.as_unit("ns").asi8


def _like(times: pd.Series, template: pd.Series) -> pd.Series:
    """`times` in the dtype of `template`'s time column, so put-back rows concatenate cleanly."""
    parsed = pd.to_datetime(times, utc=True, errors="coerce")
    tz = getattr(template.dtype, "tz", None)
    if tz is None:
        if pd.api.types.is_datetime64_any_dtype(template.dtype):
            return parsed.dt.tz_convert("UTC").dt.tz_localize(None)
        return times
    return parsed.dt.tz_convert(tz)


def _empty_like(df: pd.DataFrame) -> pd.DataFrame:
    return df.iloc[0:0]


def _history_times(ctx: AuditContext) -> pd.DatetimeIndex:
    h = ctx.history
    if h is None or h.empty or ctx.time_column not in h.columns:
        return pd.DatetimeIndex([], tz="UTC")
    return _as_utc_index(h[ctx.time_column])


def _subsource_state(verdict: AuditVerdict, has_history: bool) -> dict[str, Any]:
    last = verdict.last_bar_utc
    row: dict[str, Any] = {
        "status": "current",
        "reason": None,
        "last_bar_utc": last.strftime("%Y-%m-%dT%H:%M:%SZ") if last is not None else None,
        "audited": True,
    }
    if verdict.verdict == "quarantine":
        row["status"] = "warning" if has_history else "unavailable"
        row["reason"] = verdict.note
    elif verdict.verdict == "refused_rows":
        row["status"] = "warning"
        row["reason"] = verdict.note
    elif verdict.stuck:
        row["status"] = "warning"
        row["reason"] = "stuck"
    return row


def _worse(a: dict[str, Any] | None, b: dict[str, Any]) -> dict[str, Any]:
    if a is None:
        return dict(b)
    ra, rb = _STATUS_RANK.get(a["status"], 2), _STATUS_RANK.get(b["status"], 2)
    out = dict(a if ra > rb or (ra == rb and a.get("reason") and not b.get("reason")) else b)
    out["audited"] = bool(a.get("audited") or b.get("audited"))
    bars = [x for x in (a.get("last_bar_utc"), b.get("last_bar_utc")) if x]
    out["last_bar_utc"] = max(bars) if bars else None
    return out


def instrument_of(subsource_id: str) -> str:
    """P6: the part of the sub-source id before the first `/`."""
    return subsource_id.split("/", 1)[0]


def planned_id(subsource_id: str, planned: set[str] | frozenset[str]) -> str:
    """The planned row an audited sub-source belongs to: a fallback provider's `X@gate/1h` counts for `X/1h`; a
    detailed id such as `AAPL/hyperliquid/1h` counts for the planned ticker `AAPL`."""
    inst, sep, rest = subsource_id.partition("/")
    base = inst.split("@", 1)[0]
    candidate = base + sep + rest
    if candidate in planned or not planned:
        return candidate
    if base in planned:
        return base
    return candidate


def merge_subsources(
    handler_rows: list[dict[str, Any]] | None,
    audit_rows: Mapping[str, dict[str, Any]],
    known_ids: tuple[str, ...] | None = None,
) -> list[dict[str, Any]] | None:
    """Merge the run's audited sub-sources into the handler's rows, keeping the worse state of each."""
    if handler_rows is None and not audit_rows:
        return None
    merged: dict[str, dict[str, Any]] = {}
    for row in handler_rows or []:
        sid = str(row["subsource_id"])
        merged[sid] = _worse(merged.get(sid), {"audited": False, **row, "subsource_id": sid})
    planned = set(merged) | set(known_ids or ())
    for sid, row in audit_rows.items():
        target = planned_id(sid, planned)
        prev = merged.get(target)
        audited = {**row, "subsource_id": target}
        if prev is not None and not prev.get("audited") and str(row.get("reason") or "").startswith("audit:"):
            # The audit knows why the handler failed and whether bars are stored: its status and reason win, so
            # the `audit:` reason survives later runs from the cache (A12).
            merged[target] = dict(audited, audited=True, last_bar_utc=_worse(prev, audited)["last_bar_utc"])
        else:
            merged[target] = _worse(prev, audited)
    return [merged[k] for k in sorted(merged)]


# ------------------------------------------------------------------ run scope


@dataclass
class RunScope:
    store: Any
    dataset_id: str
    now_utc: datetime
    run_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    _lock: threading.Lock = field(default_factory=threading.Lock)
    _counts: dict[tuple[str, str, str, str], list[Any]] = field(default_factory=dict)
    _subsources: dict[str, dict[str, Any]] = field(default_factory=dict)
    _payload_keys: set[tuple[str, str, str]] = field(default_factory=set)
    # provider -> instrument -> [judged, hit, subsource ids]
    _shifts: dict[str, dict[str, list[Any]]] = field(default_factory=dict)

    def count(self, subsource_id: str, check_id: str, verdict: str, hits: int, at: pd.Timestamp) -> None:
        if hits <= 0:
            return
        day = at.strftime("%Y-%m-%d")
        stamp = at.strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._lock:
            key = (subsource_id, day, check_id, verdict)
            entry = self._counts.get(key)
            if entry is None:
                self._counts[key] = [hits, stamp, stamp]
            else:
                entry[0] += hits
                entry[1] = min(entry[1], stamp)
                entry[2] = max(entry[2], stamp)

    def observe(self, subsource_id: str, state: dict[str, Any]) -> None:
        with self._lock:
            self._subsources[subsource_id] = _worse(self._subsources.get(subsource_id), state)

    def observe_shift(self, provider: str, subsource_id: str, judged: bool, hit: bool) -> None:
        if not judged:
            return
        with self._lock:
            inst = self._shifts.setdefault(provider, {}).setdefault(instrument_of(subsource_id), [False, False, set()])
            inst[0] = True
            inst[1] = inst[1] or hit
            if hit:
                inst[2].add(subsource_id)

    def subsource_rows(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            return {k: dict(v) for k, v in self._subsources.items()}

    def maybe_quarantine(self, ctx: AuditContext, check_id: str, payload: bytes, at: pd.Timestamp) -> None:
        """P13: the first refusal per sub-source, check and day keeps one bounded payload; repeats only count."""
        from api.data import staging_quarantine

        day = at.strftime("%Y-%m-%d")
        key = (ctx.subsource_id, check_id, day)
        with self._lock:
            if key in self._payload_keys:
                return
            self._payload_keys.add(key)
        try:
            if self.store.audit_result_exists(
                dataset_id=self.dataset_id, subsource_id=ctx.subsource_id, day_utc=day, check_id=check_id,
                verdict="payload",
            ):
                return
            staging_quarantine.quarantine_payload(
                self.store,
                dataset_id=self.dataset_id,
                provider=ctx.provider,
                reason=_QUARANTINE_REASON[check_id],
                payload_bytes=payload[:PAYLOAD_SAMPLE_BYTES],
                now_utc=at.to_pydatetime(),
            )
            self.count(ctx.subsource_id, check_id, "payload", 1, at)
        except Exception:
            logger.exception("audit quarantine payload failed for %s %s", self.dataset_id, ctx.subsource_id)

    def _finalize_shifts(self, at: pd.Timestamp) -> None:
        """P6: decided at the end of the run. At least 3 judged instruments of one provider, all shifted: provider
        wide; otherwise one ticker (L3; recorded as `escalate` once `unit-shift` is enforced)."""
        mode = CHECK_MODES.get("unit-shift", "shadow")
        for provider, instruments in self._shifts.items():
            judged = [i for i, v in instruments.items() if v[0]]
            shifted = [i for i in judged if instruments[i][1]]
            if not shifted:
                continue
            provider_wide = len(judged) >= 3 and len(shifted) == len(judged)
            check_id = "unit-shift-provider" if provider_wide else "unit-shift-ticker"
            if mode == "shadow":
                word = "shadow_fail"
            else:
                word = "quarantine" if provider_wide else "escalate"
            for inst in shifted:
                for sid in sorted(instruments[inst][2]):
                    self.count(sid, check_id, word, 1, at)

    def close(self) -> None:
        try:
            at = pd.Timestamp.now(tz="UTC")
            self._finalize_shifts(at)
            with self._lock:
                rows = [
                    {
                        "dataset_id": self.dataset_id,
                        "subsource_id": sid,
                        "day_utc": day,
                        "check_id": check_id,
                        "verdict": verdict,
                        "hits": entry[0],
                        "first_utc": entry[1],
                        "last_utc": entry[2],
                        "last_run_id": self.run_id,
                    }
                    for (sid, day, check_id, verdict), entry in self._counts.items()
                ]
            if rows and self.store is not None:
                self.store.add_audit_counts(rows)
        except Exception:
            logger.exception("audit run close failed for %s", self.dataset_id)


_RUN: ContextVar[RunScope | None] = ContextVar("reliability_audit_run", default=None)


@contextmanager
def audit_run(store: Any, dataset_id: str, now_utc: datetime) -> Iterator[RunScope]:
    """Open the run scope; the counters are written once when it closes (never raises)."""
    scope = RunScope(store=store, dataset_id=dataset_id, now_utc=now_utc)
    token = _RUN.set(scope)
    try:
        yield scope
    finally:
        _RUN.reset(token)
        scope.close()


def current_run() -> RunScope | None:
    return _RUN.get()


# ------------------------------------------------------------------ the audit


def _quarantine(df: pd.DataFrame, check: str, last_bar: pd.Timestamp | None) -> AuditVerdict:
    return AuditVerdict("quarantine", (check,), _empty_like(df), refused_rows=len(df), last_bar_utc=last_bar)


def _audit(dataset_id: str, df: pd.DataFrame, ctx: AuditContext) -> tuple[AuditVerdict, list[tuple[str, str, int]], dict[str, Any]]:
    now = pd.Timestamp(ctx.now_utc)
    now = now.tz_localize("UTC") if now.tzinfo is None else now.tz_convert("UTC")
    events: list[tuple[str, str, int]] = []
    extra: dict[str, Any] = {}
    hist_times = _history_times(ctx)
    stored_last = hist_times.max() if len(hist_times) and not pd.isna(hist_times.max()) else None

    if checks.soft_403(ctx.payload_head, ctx.anchor_keys):
        if CHECK_MODES["soft-403"] == "enforce":
            events.append(("soft-403", "quarantine", 1))
            frame = df if df is not None else pd.DataFrame()
            return _quarantine(frame, "soft-403", stored_last), events, extra
        events.append(("soft-403", "shadow_fail", 1))

    if df is None or df.empty:
        return AuditVerdict("pass", (), df, last_bar_utc=stored_last), events, extra

    contract = contracts.contract_for(dataset_id, ctx.subsource_id, df.columns)
    if ctx.time_column not in df.columns or contract.missing_columns(df):
        events.append(("contract", "quarantine", 1))
        return _quarantine(df, "contract", stored_last), events, extra

    times = _as_utc_index(df[ctx.time_column])
    time_ok = ~np.asarray(pd.isna(times))
    good = contract.mask(df) & time_ok
    with np.errstate(invalid="ignore"):
        future = time_ok & np.asarray(times > now + FUTURE_ALLOWANCE)
    good &= ~future
    n = len(df)
    bad = int((~good).sum())
    enforce_contract = CHECK_MODES["contract"] == "enforce"

    if bad and enforce_contract:
        whole = bad == n or (bad > MAX_BAD_ROWS and bad > MAX_BAD_SHARE * n)
        if not whole and (ctx.timeframe is None or ctx.full_history):
            # P2: the newest value of a series by date or of a feed that overwrites its file must be well-formed.
            # A row dated after now does not count as the newest.
            dated = time_ok & np.asarray(times <= now)
            if dated.any():
                newest = times[dated].max()
                at_newest = np.asarray(times == newest)
                whole = not bool((good & at_newest).any())
        if whole:
            events.append(("contract", "quarantine", 1))
            return _quarantine(df, "contract", stored_last), events, extra
    elif bad:
        events.append(("contract", "shadow_fail", bad))
        good = np.ones(n, dtype=bool) & time_ok

    if bad and enforce_contract:
        accepted = df[good]
        good_times = set(times[good])
        refused_times = {t for t in times[~good & time_ok] if t not in good_times and t <= now + FUTURE_ALLOWANCE}
        h = ctx.history
        if refused_times and h is not None and not h.empty and len(hist_times):
            put_back = h[np.isin(hist_times, list(refused_times))]
            if not put_back.empty:
                put_back = put_back[[c for c in df.columns if c in put_back.columns]].copy()
                put_back[ctx.time_column] = _like(put_back[ctx.time_column], df[ctx.time_column])
                accepted = pd.concat([accepted, put_back], ignore_index=True)
                order = _as_utc_index(accepted[ctx.time_column]).argsort(kind="stable")
                accepted = accepted.iloc[order].reset_index(drop=True)
        events.append(("contract", "refused", bad))
    else:
        accepted = df

    if ctx.closed_only and ctx.timeframe is not None:
        step = pd.Timedelta(seconds=checks.freshness.TIMEFRAME_SECONDS.get(ctx.timeframe, 0))
        acc_times = _as_utc_index(accepted[ctx.time_column])
        accepted = accepted[np.asarray(acc_times + step <= now)]

    # Class-scoped checks run on the well-formed new rows against the STORED series.
    new = df if bool(good.all()) else df[good]
    new_times = times if bool(good.all()) else times[good]
    shadow_hit = False
    if ctx.series_classes is not None:
        series_cls = dict(ctx.series_classes)
    else:
        # A one-value feed names its series by the sub-source id (FRED's WALCL); bar frames map their columns.
        series_cls = classes.columns_for(dataset_id, ctx.subsource_id) or classes.columns_for(dataset_id)
    h = ctx.history
    shift_cols = [c for c, cls in series_cls.items() if cls in classes.UNIT_SHIFT_CLASSES and c in new.columns]
    if "close" in shift_cols:
        # Bars: a unit shift moves open, high, low and close together; the close is enough.
        shift_cols = ["close"]
    shift_judged = shift_hit = False
    if shift_cols and h is not None and not h.empty and len(hist_times) and len(new):
        overlap_only = ctx.subsource_id in checks.OVERLAP_ONLY_SERIES
        h_times = _ns(hist_times)
        n_times = _ns(new_times)
        for col in shift_cols:
            if col not in h.columns:
                continue
            res = checks.unit_shift(
                h_times,
                contracts._num(h, col),
                n_times,
                contracts._num(new, col),
                overlap_only=overlap_only,
            )
            shift_judged = shift_judged or res.judged
            shift_hit = shift_hit or res.hit
    extra["shift"] = (shift_judged, shift_hit)
    if shift_hit and CHECK_MODES["unit-shift"] == "enforce":
        return _quarantine(df, "unit-shift", stored_last), events, extra
    shift_reason = ("unit-shift",) if shift_hit else ()

    if ctx.timeframe == "1h" and series_cls.get("close") == "price_level" and len(new):
        has_closes = h is not None and not h.empty and "close" in h.columns and len(hist_times) == len(h)
        h_closes = contracts._num(h, "close") if has_closes else np.array([], dtype="float64")
        h_ns = _ns(hist_times) if has_closes else np.array([], dtype="int64")
        valid = ~np.isnat(h_ns.view("M8[ns]")) if len(h_ns) else np.array([], dtype=bool)
        hits = checks.jump_hits(h_ns[valid], h_closes[valid], _ns(new_times), contracts._num(new, "close"), now.value)
        if hits:
            events.append(("jump", "unverified-extreme", hits))
            shadow_hit = True

    if ctx.full_history and h is not None and checks.shrunk(len(h), len(df)):
        events.append(("shrunk", "shadow_fail", 1))
        shadow_hit = True

    last_candidates = [t for t in (stored_last, new_times.max() if len(new_times) else None) if t is not None and not pd.isna(t)]
    last_bar = max(last_candidates) if last_candidates else None
    stuck = bool(
        ctx.timeframe is not None and not ctx.full_history and last_bar is not None
        and checks.too_old(last_bar, ctx.timeframe, now)
    )

    if bad and enforce_contract:
        return AuditVerdict("refused_rows", ("contract",), accepted, refused_rows=bad, stuck=stuck, last_bar_utc=last_bar), events, extra
    reasons = tuple(sorted({e[0] for e in events} | set(shift_reason)))
    verdict: Verdict = "shadow_fail" if (shadow_hit or reasons) else "pass"
    return AuditVerdict(verdict, reasons, accepted, stuck=stuck, last_bar_utc=last_bar), events, extra


def _payload_bytes(df: pd.DataFrame | None, ctx: AuditContext, verdict: AuditVerdict) -> bytes:
    if ctx.payload_head:
        return ctx.payload_head.encode("utf-8", errors="replace")
    if df is None or df.empty:
        return b""
    if verdict.verdict == "refused_rows":
        accepted_idx = set(verdict.accepted.index) if verdict.accepted is not df else set(df.index)
        sample = df[~df.index.isin(accepted_idx)] if len(accepted_idx) < len(df) else df
    else:
        sample = df
    return sample.head(200).to_csv(index=False).encode("utf-8", errors="replace")


def _record(
    run: RunScope | None,
    dataset_id: str,
    df: pd.DataFrame | None,
    ctx: AuditContext,
    verdict: AuditVerdict,
    events: list[tuple[str, str, int]],
    extra: dict[str, Any],
) -> None:
    try:
        if run is None:
            if verdict.verdict != "pass":
                logger.info(
                    "audit %s %s: %s %s (%d rows refused)",
                    dataset_id, ctx.subsource_id, verdict.verdict, ",".join(verdict.reasons), verdict.refused_rows,
                )
            return
        at = pd.Timestamp.now(tz="UTC")
        run.count(ctx.subsource_id, "batch", verdict.verdict, 1, at)
        for check_id, word, hits in events:
            run.count(ctx.subsource_id, check_id, word, hits, at)
        judged, hit = extra.get("shift", (False, False))
        run.observe_shift(ctx.provider, ctx.subsource_id, judged, hit)
        has_history = ctx.history is not None and not ctx.history.empty
        run.observe(ctx.subsource_id, _subsource_state(verdict, has_history))
        check = verdict.check
        if check in _QUARANTINE_REASON:
            run.maybe_quarantine(ctx, check, _payload_bytes(df, ctx, verdict), at)
    except Exception:
        logger.exception("audit recording failed for %s %s", dataset_id, ctx.subsource_id)


def audit_batch(dataset_id: str, df: pd.DataFrame, ctx: AuditContext) -> AuditVerdict:
    """Judge one batch before it is written. Callers write and return `verdict.accepted`; when nothing is refused it
    is the input frame itself. Never raises."""
    run = _RUN.get()
    try:
        verdict, events, extra = _audit(dataset_id, df, ctx)
    except Exception:
        logger.exception("audit_batch internal error for %s %s", dataset_id, getattr(ctx, "subsource_id", "?"))
        verdict = AuditVerdict("pass", ("audit-internal-error",), df)
        events, extra = [("audit-internal-error", "pass", 1)], {}
    _record(run, dataset_id, df, ctx, verdict, events, extra)
    return verdict
