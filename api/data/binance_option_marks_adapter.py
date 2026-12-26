"""Step V V-0a: store Binance BTC and ETH option marks every 4 hours (spec section (c), H-V-SKEW).

Binance serves option marks as present values only, so a slot that nobody stores is lost for good. Each slot
(00:10, 04:10, ... UTC) makes one `GET /eapi/v1/mark` and one `GET /eapi/v1/exchangeInfo` (public, no key, weight 6)
and writes them once to `<data_root>/archive/direction_option_marks/<YYYY>/<YYYY-MM-DD>/<HH>.jsonl.gz` through the
MF-1a writer. Kept: BTCUSDT and ETHUSDT contracts that expire 0 to 100 days after the slot, every mark field.

- A failed try is tried again at :25 and :40 of the slot's hour; after that, or on HTTP 429/418, the slot is lost:
  recorded in `state/binance_option_marks/slots.json` (7 days) and reported with `action_required`, so it alerts.
- HTTP 451 or a demand for a key or payment writes `state/binance_option_marks/stopped.json`: no request is made
  until the owner deletes it. A source that asks for a key or money is a stop, never a workaround.
- Terms (owner 25-12-26): private research only, not a live order input. Only this module, the registry and the
  supervisor adapter name the dataset (scope guard in the tests).
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx

from api.data import cache, hl_archive
from api.data.hl_archive import ArchiveWriter, Response
from api.data.pair_trading import sources

logger = logging.getLogger(__name__)

DATASET = "direction_option_marks"
SOURCE_ID = "binance-option-marks"
SCHEMA = "binance_option_marks_v1"
BASE_URL = "https://eapi.binance.com"
MARK_PATH = "/eapi/v1/mark"
INFO_PATH = "/eapi/v1/exchangeInfo"
PERIOD = timedelta(hours=4)
OFFSET = timedelta(minutes=10)
WINDOW = timedelta(minutes=50)
RETRY_AT = (timedelta(minutes=15), timedelta(minutes=30))  # :25 and :40 of the slot's hour
MAX_DAYS = 100
UNDERLYINGS = ("BTCUSDT", "ETHUSDT")
SYMBOL_FIELDS = ("symbol", "expiryDate", "side", "strikePrice", "underlying", "unit")
KEEP = timedelta(days=7)
KEY_CODES = frozenset({-1002, -1022, -2014, -2015})
TIMEOUT_SECONDS = 20.0
MAX_RESPONSE_BYTES = 16 * 1024 * 1024
EXPIRY_HOUR_UTC = 8  # BTC and ETH options expire at 08:00 UTC (exchangeInfo, 25-12-26)

_UTC = timezone.utc
_DAY_MS = 86_400_000


@dataclass
class Outcome:
    status: str = "current"  # current | warning | unavailable
    reason: str | None = None
    updated: bool = False
    last_bar_utc: str | None = None
    expiry_utc: datetime | None = None
    next_attempt_utc: datetime | None = None
    action_required: str | None = None
    permanent_gaps: list[str] = field(default_factory=list)
    requests: int = 0
    records: int = 0
    used_weight: str | None = None


class _Failed(Exception):
    """One request failed. `kind` is a retryable cause, or `rate_limited`, `ip_banned`, `region_blocked`,
    `key_or_payment_required`."""

    def __init__(self, kind: str, retry_after: float | None = None) -> None:
        super().__init__(kind)
        self.kind = kind
        self.retry_after = retry_after


_LOSE_NOW = {"rate_limited", "ip_banned"}
_STOP = {"region_blocked", "key_or_payment_required"}


def iso(value: datetime) -> str:
    return value.astimezone(_UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=_UTC)


def slot_of(now: datetime) -> datetime:
    """The newest slot at or before `now`."""
    now = now.astimezone(_UTC)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight + ((now - midnight - OFFSET) // PERIOD) * PERIOD + OFFSET


def state_dir() -> Path:
    return cache.data_root() / "state" / "binance_option_marks"


def ledger_path() -> Path:
    return state_dir() / "slots.json"


def stop_path() -> Path:
    return state_dir() / "stopped.json"


def slot_file(slot: datetime) -> Path:
    return (hl_archive.archive_root() / DATASET / slot.strftime("%Y") / slot.strftime("%Y-%m-%d")
            / f"{slot.strftime('%H')}.jsonl.gz")


def _read_json(path: Path) -> dict | None:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        logger.warning("binance_option_marks: unreadable %s; treated as empty", path)
        return None
    return doc if isinstance(doc, dict) else None


@dataclass
class _Ledger:
    newest_handled: datetime | None
    lost: dict[str, str]
    banned_until: datetime | None = None

    @classmethod
    def load(cls) -> "_Ledger":
        doc = _read_json(ledger_path()) or {}
        newest = doc.get("newest_handled_utc")
        raw = doc.get("lost")
        lost = raw if isinstance(raw, dict) else {}
        banned = doc.get("banned_until_utc")
        return cls(_parse(newest) if isinstance(newest, str) else None,
                   {str(k): str(v) for k, v in lost.items()},
                   _parse(banned) if isinstance(banned, str) else None)

    def save(self, now: datetime) -> None:
        cutoff = iso(now - KEEP)
        self.lost = {k: v for k, v in self.lost.items() if k >= cutoff}
        path = ledger_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        cache._atomic_write_json({"schema": SCHEMA, "newest_handled_utc": iso(self.newest_handled)
                                  if self.newest_handled else None, "lost": dict(sorted(self.lost.items())),
                                  "banned_until_utc": iso(self.banned_until) if self.banned_until else None}, path)

    def gaps(self, now: datetime) -> list[str]:
        cutoff = iso(now - KEEP)
        return sorted(k for k in self.lost if k >= cutoff)


def _lost_message(slot: datetime, reason: str) -> str:
    return (f"Option-price slot {slot.strftime('%d %b %H:%M')} UTC lost ({reason}); it cannot be fetched later. "
            "Nothing to do unless it repeats.")


def _stop_message(reason: str) -> str:
    cause = ("Binance blocks option data for this region (HTTP 451)" if reason == "region_blocked"
             else "Binance asks for a key or payment for option data")
    return f"{cause}. Capture stopped; delete state/binance_option_marks/stopped.json to resume."


def _get(client: httpx.Client, path: str, out: Outcome) -> Any:
    out.requests += 1
    try:
        with client.stream("GET", BASE_URL + path) as resp:
            out.used_weight = resp.headers.get("x-mbx-used-weight-1m") or out.used_weight
            body = bytearray()
            for chunk in resp.iter_bytes():
                body.extend(chunk)
                if len(body) > MAX_RESPONSE_BYTES:
                    raise _Failed("body_too_large")
            status = resp.status_code
            retry_after = resp.headers.get("Retry-After")
    except httpx.HTTPError as exc:
        raise _Failed("transport") from exc
    if status == 429:
        raise _Failed("rate_limited")
    if status == 418:
        try:
            wait = float(retry_after) if retry_after else None
        except ValueError:
            wait = None
        raise _Failed("ip_banned", wait)
    if status == 451:
        raise _Failed("region_blocked")
    try:
        doc = json.loads(bytes(body))
    except ValueError:
        if status == 401:
            raise _Failed("key_or_payment_required")
        raise _Failed("bad_json" if status == 200 else f"http-{status}")
    if status == 401 or (isinstance(doc, dict) and doc.get("code") in KEY_CODES):
        raise _Failed("key_or_payment_required")
    if status != 200:
        raise _Failed(f"http-{status}")
    return doc


def _expiry_from_name(symbol: str) -> tuple[str, int] | None:
    """`BTC-261227-100000-C` -> (`BTCUSDT`, expiry ms at 08:00 UTC)."""
    parts = symbol.split("-")
    if len(parts) != 4:
        return None
    try:
        day = datetime.strptime(parts[1], "%y%m%d").replace(hour=EXPIRY_HOUR_UTC, tzinfo=_UTC)
    except ValueError:
        return None
    return f"{parts[0]}USDT", int(day.timestamp() * 1000)


def _kept(underlying: str, expiry_ms: int, slot_ms: int) -> bool:
    return underlying in UNDERLYINGS and 0 <= expiry_ms - slot_ms <= MAX_DAYS * _DAY_MS


def _capture(client: httpx.Client, slot: datetime, out: Outcome) -> tuple[str, str | None, _Failed | None]:
    """Fetch, filter and write one slot; returns its status, reason and the `exchangeInfo` failure if any (the slot is
    written either way; the caller still obeys a stop or a ban from that call). Raises `_Failed` only when the mark
    call fails."""
    mark = _get(client, MARK_PATH, out)
    request: dict[str, Any] = {"path": MARK_PATH, "slot_utc": iso(slot), "filtered": True, "max_days": MAX_DAYS,
                               "underlyings": list(UNDERLYINGS)}
    writer = ArchiveWriter(DATASET, slot, schema=SCHEMA)
    received = hl_archive.iso_now(datetime.now(_UTC))
    if not (isinstance(mark, list) and all(isinstance(r, dict) and isinstance(r.get("symbol"), str) for r in mark)):
        request["filtered"] = False
        writer.add(Response(request=request, received_at_utc=received, body=mark))
        writer.flush()
        out.records = writer.records_written
        return "warning", "shape_drift", None
    info_rows: dict[str, dict] = {}
    info_failure: _Failed | None = None
    try:
        info = _get(client, INFO_PATH, out)
        rows = info.get("optionSymbols") if isinstance(info, dict) else None
        if not isinstance(rows, list):
            raise _Failed("shape_drift")
        info_rows = {r["symbol"]: r for r in rows if isinstance(r, dict) and isinstance(r.get("symbol"), str)}
    except _Failed as exc:
        logger.warning("binance_option_marks: exchangeInfo failed (%s); expiry taken from symbol names", exc.kind)
        request["expiry_from"] = "symbol"
        info_failure = exc
    slot_ms = int(slot.timestamp() * 1000)
    kept: list[str] = []
    for row in mark:
        sym = row["symbol"]
        meta = info_rows.get(sym)
        if meta is not None and isinstance(meta.get("expiryDate"), int):
            ok = _kept(str(meta.get("underlying")), meta["expiryDate"], slot_ms)
        else:
            parsed = _expiry_from_name(sym)
            ok = parsed is not None and _kept(parsed[0], parsed[1], slot_ms)
        if ok:
            kept.append(sym)
    keep = set(kept)
    writer.add(Response(request=request, received_at_utc=received, body=[r for r in mark if r["symbol"] in keep]))
    if info_rows:
        writer.add(Response(
            request={"path": INFO_PATH, "slot_utc": iso(slot), "fields": list(SYMBOL_FIELDS)},
            received_at_utc=hl_archive.iso_now(datetime.now(_UTC)),
            body=[{k: info_rows[s].get(k) for k in SYMBOL_FIELDS} for s in kept if s in info_rows]))
    writer.flush()
    out.records = writer.records_written
    if info_rows:
        return "current", None, None
    reason = "expiry_from_symbol"
    if info_failure is not None and (info_failure.kind in _LOSE_NOW or info_failure.kind in _STOP):
        reason = f"expiry_from_symbol:{info_failure.kind}"
    return "warning", reason, info_failure


def _lose(ledger: _Ledger, slot: datetime, reason: str, out: Outcome) -> None:
    ledger.lost[iso(slot)] = reason
    ledger.newest_handled = slot
    out.status, out.reason = "unavailable", reason
    out.action_required = _lost_message(slot, reason)


def run(now: datetime | None = None, *, transport: httpx.BaseTransport | None = None) -> Outcome:
    now = (now or datetime.now(_UTC)).astimezone(_UTC)
    out = Outcome()
    slot = slot_of(now)
    in_window = now < slot + WINDOW
    nxt = hl_archive.next_slot(now, PERIOD, OFFSET)
    out.expiry_utc = nxt
    ledger = _Ledger.load()
    stop = _read_json(stop_path())
    lost_reason = str(stop.get("reason") or "stopped") if stop is not None else "not_run"

    # Slots whose window has passed since the newest handled one: captured if their file exists, else lost.
    last_closed = slot - PERIOD if in_window else slot
    missed: list[datetime] = []
    if ledger.newest_handled is None:
        ledger.newest_handled = last_closed
    else:
        t = max(ledger.newest_handled + PERIOD, slot_of(now - KEEP) + PERIOD)
        while t <= last_closed:
            if not slot_file(t).exists() and iso(t) not in ledger.lost:
                banned = ledger.banned_until is not None and t < ledger.banned_until
                ledger.lost[iso(t)] = "slot_lost:ip_banned" if banned else lost_reason
                missed.append(t)
            t += PERIOD
        ledger.newest_handled = max(ledger.newest_handled, last_closed)
        if missed:
            out.status, out.reason = "unavailable", lost_reason
            out.action_required = _lost_message(missed[-1], "not_run") if len(missed) == 1 else (
                f"{len(missed)} option-price slots lost while nothing ran (newest {missed[-1].strftime('%d %b %H:%M')}"
                " UTC); they cannot be fetched later. Nothing to do unless it repeats.")

    try:
        if stop is not None:
            if in_window and not slot_file(slot).exists():  # this slot is lost to the stop too
                ledger.lost.setdefault(iso(slot), lost_reason)
                ledger.newest_handled = slot
            out.status, out.reason = "unavailable", lost_reason
            out.action_required = _stop_message(lost_reason)
            out.next_attempt_utc = nxt
            return out
        if not sources.permits(SOURCE_ID, "collect"):
            out.status, out.reason, out.action_required = "unavailable", "not_approved", None
            out.next_attempt_utc = nxt
            return out
        if not in_window:
            newest_lost = ledger.lost.get(iso(last_closed))
            if out.status == "unavailable":
                out.next_attempt_utc = nxt
            elif newest_lost is not None:
                out.status, out.reason = "unavailable", newest_lost
                out.action_required = _lost_message(last_closed, newest_lost)
                out.next_attempt_utc = nxt
            elif slot_file(last_closed).exists():
                out.last_bar_utc = iso(last_closed)
            else:
                out.reason = "waiting_for_slot"
            return out
        if slot_file(slot).exists():
            if not missed:
                out.status, out.reason, out.action_required = "current", None, None
            out.last_bar_utc = iso(slot)
            out.next_attempt_utc = nxt if missed else None
            return out
        if ledger.banned_until is not None and now < ledger.banned_until:  # a 418 ban holds, also for a manual Retry
            ledger.lost.setdefault(iso(slot), "slot_lost:ip_banned")
            ledger.newest_handled = slot
            out.status, out.reason = "unavailable", ledger.lost[iso(slot)]
            out.action_required = _lost_message(slot, out.reason)
            out.next_attempt_utc = max(nxt, ledger.banned_until)
            return out
        if iso(slot) in ledger.lost:  # lost earlier in this window (429/418): wait for the next slot
            out.status, out.reason = "unavailable", ledger.lost[iso(slot)]
            out.action_required = _lost_message(slot, out.reason)
            out.next_attempt_utc = nxt
            return out

        client = sources.gated_client(SOURCE_ID, "collect", lambda: httpx.Client(
            timeout=TIMEOUT_SECONDS, transport=transport, follow_redirects=False))
        if client is None:  # registry changed between the check and the build
            out.status, out.reason, out.action_required = "unavailable", "not_approved", None
            out.next_attempt_utc = nxt
            return out
        with client:
            try:
                status, reason, info_failure = _capture(client, slot, out)
            except _Failed as exc:
                _handle_failure(exc, ledger, slot, now, nxt, out)
                return out
        ledger.newest_handled = slot
        out.updated = True
        out.last_bar_utc = iso(slot)
        if info_failure is not None and info_failure.kind in _STOP:  # slot kept; the stop still holds (R1-1)
            _write_stop(info_failure.kind, now)
            out.status, out.reason = "unavailable", info_failure.kind
            out.action_required = _stop_message(info_failure.kind)
            out.next_attempt_utc = nxt
            return out
        wait = nxt
        if info_failure is not None and info_failure.retry_after:  # 418 on exchangeInfo: never call before it ends
            wait = max(nxt, now + timedelta(seconds=info_failure.retry_after))
            out.expiry_utc = wait
            ledger.banned_until = now + timedelta(seconds=info_failure.retry_after)
        if missed:  # this slot is stored, but earlier ones were lost: keep the alert (P6) until the next slot
            out.next_attempt_utc = wait
        else:
            out.status, out.reason, out.action_required = status, reason, None
            if wait != nxt:
                out.next_attempt_utc = wait
        return out
    finally:
        ledger.save(now)
        out.permanent_gaps = ledger.gaps(now)


def _write_stop(reason: str, now: datetime) -> None:
    path = stop_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_write_json({"schema": SCHEMA, "reason": reason, "since_utc": iso(now)}, path)


def _handle_failure(exc: _Failed, ledger: _Ledger, slot: datetime, now: datetime, nxt: datetime,
                    out: Outcome) -> None:
    if exc.kind in _STOP:
        _write_stop(exc.kind, now)
        ledger.lost[iso(slot)] = exc.kind
        ledger.newest_handled = slot
        out.status, out.reason = "unavailable", exc.kind
        out.action_required = _stop_message(exc.kind)
        out.next_attempt_utc = nxt
        return
    if exc.kind in _LOSE_NOW:
        _lose(ledger, slot, f"slot_lost:{exc.kind}", out)
        out.next_attempt_utc = nxt
        if exc.retry_after:
            ledger.banned_until = now + timedelta(seconds=exc.retry_after)
            out.next_attempt_utc = max(nxt, ledger.banned_until)
        return
    for offset in RETRY_AT:
        if now < slot + offset:
            out.status, out.reason, out.action_required = "warning", f"slot_retry:{exc.kind}", None
            out.next_attempt_utc = slot + offset
            return
    _lose(ledger, slot, f"slot_lost:{exc.kind}", out)
    out.next_attempt_utc = nxt


def modules_naming_dataset(api_root: Path) -> list[str]:
    """Modules under `api_root` (its `tests/` excluded) whose text names this dataset (terms clause 6.1 guard)."""
    found = []
    for path in sorted(api_root.rglob("*.py")):
        rel = path.relative_to(api_root).as_posix()
        if rel.startswith("tests/") or "/.venv/" in f"/{rel}":
            continue
        if DATASET in path.read_text(encoding="utf-8", errors="ignore"):
            found.append(rel)
    return found
