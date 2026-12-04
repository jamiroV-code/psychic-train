"""Perp history store (RFC-002 Stage 1): raw funding events and closed-day rows.

Both files are append-only CSV without a header (AD-4). Every write goes through a
held `textlog.locked()` handle (VA-50) opened with `torn_suffix=",!TORN"` (VA-30),
and the lock is held across read, check and append.

    events/<venue>/<SYMBOL>/funding/<YYYY>.csv   funding_time_utc,rate,source_premium,collected_at_utc,origin
    daily/<venue>/<SYMBOL>/<series>.csv          date,value,as_of_utc,origin,n_obs

Row rules:
* A row is valid only with the exact column count, no `!TORN` field and parseable fields. Anything else is a bad line: counted, never a value (VA-30, VA-46, VA-57).
* An unterminated final fragment is never parsed; the next append closes it as `<fragment>,!TORN` on its own line.
* Identical `(time, rate, source_premium)` rows collapse; collection metadata is not source identity. Different source values at one time are all kept and reported as a conflict.
* `funding_time_utc` keeps the exchange instant as received (milliseconds included); the day an event belongs to is decided by the reader (`api.analytics.perp.reduce`).
* A daily row is written only when the day was already closed at collection time (`as_of_utc >= D+1 00:00 UTC`, VA-F3).
* `origin` is set at write time from the collection delay (VA-33).
"""
from __future__ import annotations
from decimal import Decimal

import datetime as dt
import math
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from api.data.perp import securefs, textlog
from api.data.perp.paths import daily_path, events_dir, events_path, perp_root

UTC = dt.timezone.utc
TORN_SUFFIX = ",!TORN"
_TORN_FIELD = "!TORN"
EVENT_COLUMNS = ("funding_time_utc", "rate", "source_premium", "collected_at_utc", "origin")
DAILY_COLUMNS = ("date", "value", "as_of_utc", "origin", "n_obs")
ORIGIN_BACKFILL = "backfill"
ORIGIN_FORWARD = "forward"
ORIGINS = (ORIGIN_BACKFILL, ORIGIN_FORWARD)
# Product classification cutoff (decision 17), not a measured publication lag.
FORWARD_MAX_LAG_HOURS = 48

MAX_CSV_FIELD_BYTES = 4_096
MAX_CSV_RECORD_BYTES = 16_384
MAX_SOURCE_ROWS = 1_000_000
MAX_SERIES_SOURCE_BYTES = 256 * 1024 * 1024


class StoreIntegrityError(Exception):
    """A bounded local store could not be read as a complete trusted series."""


@dataclass
class _CsvBudget:
    source_bytes: int = 0
    source_rows: int = 0


def _validate_csv_record(raw: bytes) -> str:
    if len(raw) > MAX_CSV_RECORD_BYTES:
        raise StoreIntegrityError("csv-record-limit")
    content = raw.removesuffix(b"\n").removesuffix(b"\r")
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise StoreIntegrityError("csv-encoding") from exc
    if any(len(field.encode("utf-8")) > MAX_CSV_FIELD_BYTES for field in text.split(",")):
        raise StoreIntegrityError("csv-field-limit")
    return text

PROBLEM_MALFORMED_EVENT = "malformed-event-row"
PROBLEM_MALFORMED_DAILY = "malformed-daily-row"
PROBLEM_EVENT_CONFLICT = "conflicting-event-rows"
PROBLEM_DAILY_CONFLICT = "conflicting-daily-rows"
PROBLEM_RUN_LOCK_LOST = "run-lock-token-lost"
PROBLEM_PATH_FAILED = "store-path-failed"
PROBLEM_BAD_VALUE = "bad-value-refused"
PROBLEM_SOURCE_CAP = "store-source-cap-exceeded"

_NUMBER = re.compile(r"[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_YEAR_FILE = re.compile(r"([0-9]{4})\.csv")


# --- small parsers ------------------------------------------------------------

def as_utc(when: dt.datetime) -> dt.datetime:
    """An aware instant in UTC. A naive datetime is refused, never guessed."""
    if when.tzinfo is None:
        raise ValueError("naive datetime")
    return when.astimezone(UTC)


def format_utc(when: dt.datetime) -> str:
    """ISO-8601 with a trailing `Z`; sub-second digits only when present."""
    when = as_utc(when)
    text = when.strftime("%Y-%m-%dT%H:%M:%S")
    if when.microsecond:
        text += f".{when.microsecond:06d}".rstrip("0")
    return text + "Z"


def parse_utc(text: str) -> dt.datetime:
    """Parse an ISO-8601 instant with `Z` or an explicit offset into UTC."""
    raw = text[:-1] + "+00:00" if text.endswith("Z") else text
    return as_utc(dt.datetime.fromisoformat(raw))


def parse_number(text: str) -> float:
    """A bounded finite ASCII decimal value exactly as a source/CSV field may hold."""
    if (
        not isinstance(text, str)
        or not text.isascii()
        or len(text.encode("utf-8")) > 128
        or _NUMBER.fullmatch(text) is None
    ):
        raise ValueError("not a number")
    decimal = Decimal(text)
    exponent = decimal.as_tuple().exponent
    if not decimal.is_finite() or not -100 <= exponent <= 100:
        raise ValueError("not a bounded decimal")
    if decimal and not -100 <= decimal.copy_abs().adjusted() <= 100:
        raise ValueError("decimal magnitude outside bounds")
    value = float(decimal)
    if not math.isfinite(value):
        raise ValueError("not finite")
    return value


def parse_day(text: str) -> dt.date:
    if _DATE.fullmatch(text) is None:
        raise ValueError("not a date")
    return dt.date.fromisoformat(text)


def day_close(day: dt.date) -> dt.datetime:
    """D+1 00:00 UTC: the instant a closed-day value describes."""
    return dt.datetime.combine(day + dt.timedelta(days=1), dt.time(0), tzinfo=UTC)


def origin_for(instant: dt.datetime, collected_at: dt.datetime) -> str:
    """`forward` when collected at most 48 hours after the described instant (VA-33)."""
    lag = as_utc(collected_at) - as_utc(instant)
    return ORIGIN_FORWARD if lag <= dt.timedelta(hours=FORWARD_MAX_LAG_HOURS) else ORIGIN_BACKFILL


def _number_text(value: str | float | int) -> str:
    if isinstance(value, bool):
        raise ValueError("boolean is not a number")
    if isinstance(value, str):
        text = value
    elif isinstance(value, int):
        text = str(value)
    elif isinstance(value, float):
        text = repr(value)
    else:
        raise ValueError("unsupported number type")
    parse_number(text)
    return text


def _source_number(value: str | None) -> Decimal | None:
    """Compare source decimals exactly without changing their stored text."""
    if value is None:
        return None
    parse_number(value)
    return Decimal(value)


def _event_key(when: dt.datetime, rate: str, source_premium: str | None) -> tuple:
    return when, _source_number(rate), _source_number(source_premium)


def _complete_lines(path, budget: _CsvBudget | None = None) -> tuple[list[str], bool, bool]:
    """Read complete physical records with per-record and per-series budgets."""
    budget = budget or _CsvBudget()
    lines: list[str] = []
    torn = False
    try:
        with securefs.open_file(path, "rb", root=perp_root()) as stream:
            while True:
                read_limit = min(
                    MAX_CSV_RECORD_BYTES + 1,
                    MAX_SERIES_SOURCE_BYTES - budget.source_bytes + 1,
                )
                raw = stream.readline(read_limit)
                if not raw:
                    break
                budget.source_bytes += len(raw)
                budget.source_rows += 1
                if budget.source_bytes > MAX_SERIES_SOURCE_BYTES:
                    raise StoreIntegrityError("csv-series-byte-limit")
                if budget.source_rows > MAX_SOURCE_ROWS:
                    raise StoreIntegrityError("csv-row-limit")
                if len(raw) > MAX_CSV_RECORD_BYTES:
                    raise StoreIntegrityError("csv-record-limit")
                if not raw.endswith(b"\n"):
                    torn = True
                    break
                lines.append(_validate_csv_record(raw))
    except FileNotFoundError:
        return [], False, False
    except StoreIntegrityError:
        raise
    except securefs.PathIntegrityError as exc:
        raise StoreIntegrityError("csv-path") from exc
    except OSError:
        return [], False, True
    return lines, torn, False


# --- funding events -----------------------------------------------------------

@dataclass(frozen=True)
class FundingEvent:
    time: dt.datetime  # the exchange instant as received, UTC
    rate: str  # the rate text as received
    collected_at: dt.datetime
    origin: str
    source_premium: str | None = None  # nullable raw Hyperliquid event premium

    @property
    def value(self) -> float:
        return float(self.rate)


@dataclass
class EventsRead:
    """Distinct events in time order. Rows that disagree at one instant are all kept."""

    events: list[FundingEvent] = field(default_factory=list)
    duplicates: int = 0
    conflict_times: tuple[dt.datetime, ...] = ()
    bad_lines: int = 0
    torn_lines: int = 0
    torn_tail: bool = False
    problems: list[str] = field(default_factory=list)
    source_bytes: int = 0
    source_rows: int = 0
    torn_years: set[int] = field(default_factory=set)


def _parse_event(line: str) -> FundingEvent | None:
    # Text files created with Windows newline translation carry CRLF; the
    # final carriage return belongs to the record terminator, not the origin.
    line = line.removesuffix("\r")
    parts = line.split(",")
    if len(parts) != len(EVENT_COLUMNS) or _TORN_FIELD in parts:
        return None
    try:
        when = parse_utc(parts[0])
        parse_number(parts[1])
        premium = parts[2] or None
        _source_number(premium)
        collected = parse_utc(parts[3])
    except ValueError:
        return None
    if parts[4] not in ORIGINS:
        return None
    return FundingEvent(when, parts[1], collected, parts[4], premium)

def _is_torn(line: str) -> bool:
    return line.removesuffix("\r").split(",")[-1] == _TORN_FIELD


def _add_once(problems: list[str], problem: str) -> None:
    if problem not in problems:
        problems.append(problem)


def _collate_events(lines: Iterable[str], into: EventsRead, seen: dict) -> None:
    for line in lines:
        event = _parse_event(line)
        if event is None:
            into.bad_lines += 1
            if _is_torn(line):
                into.torn_lines += 1
            else:
                _add_once(into.problems, PROBLEM_MALFORMED_EVENT)
            continue
        key = _event_key(event.time, event.rate, event.source_premium)
        if key in seen:
            into.duplicates += 1
            continue
        seen[key] = event


def _finish_events(into: EventsRead, seen: dict) -> EventsRead:
    into.events = sorted(seen.values(), key=lambda e: (e.time, _source_number(e.rate), _source_number(e.source_premium) or Decimal(0)))
    rates_at: dict[dt.datetime, int] = {}
    for event in into.events:
        rates_at[event.time] = rates_at.get(event.time, 0) + 1
    into.conflict_times = tuple(sorted(t for t, n in rates_at.items() if n > 1))
    if into.conflict_times:
        _add_once(into.problems, PROBLEM_EVENT_CONFLICT)
    return into


def _event_years(venue: str, symbol: str) -> list[int]:
    folder = events_dir(venue, symbol)
    years: list[int] = []
    try:
        for entry in securefs.iterdir(folder, root=perp_root()):
            match = _YEAR_FILE.fullmatch(entry.name)
            if match is None:
                continue
            year = int(match.group(1))
            if not 2000 <= year <= 2200:
                raise StoreIntegrityError("event-year-range")
            years.append(year)
    except FileNotFoundError:
        return []
    except StoreIntegrityError:
        raise
    except securefs.PathIntegrityError as exc:
        raise StoreIntegrityError("event-path") from exc
    except OSError as exc:
        raise StoreIntegrityError("event-enumeration") from exc
    return sorted(years)


def read_events(venue: str, symbol: str) -> EventsRead:
    """Every stored funding event of one venue and symbol. Never repairs source files."""
    out = EventsRead()
    seen: dict = {}
    budget = _CsvBudget()
    for year in _event_years(venue, symbol):
        lines, torn_tail, denied = _complete_lines(events_path(venue, symbol, year), budget)
        out.torn_tail = out.torn_tail or torn_tail
        if torn_tail:
            out.torn_years.add(year)
            out.bad_lines += 1
            out.torn_lines += 1
            _add_once(out.problems, textlog.PROBLEM_TORN_LINE)
        if denied:
            raise StoreIntegrityError("event-read")
        _collate_events(lines, out, seen)
    out.source_bytes = budget.source_bytes
    out.source_rows = budget.source_rows
    return _finish_events(out, seen)


@dataclass
class AppendOutcome:
    written: int = 0
    duplicates: int = 0  # identical rows already stored: collapsed, not written
    refused: int = 0  # rows the writer will not store (forming day, future event, bad value)
    torn_tails: int = 0  # unterminated fragments found; the append closed each as a bad line
    failed: bool = False  # a lock refusal or a denied write stopped the append
    problems: list[str] = field(default_factory=list)

    def _absorb(self, handle_problems: Iterable[str]) -> None:
        for problem in handle_problems:
            if problem == textlog.PROBLEM_TORN_LINE:
                self.torn_tails += 1
            else:
                _add_once(self.problems, problem)


def _append_events_unlocked(
    venue: str,
    symbol: str,
    rows: Iterable[tuple[dt.datetime, str] | tuple[dt.datetime, str, str | None]],
    collected_at: dt.datetime,
    guard: Callable[[], bool] | None = None,
) -> AppendOutcome:
    """Append one series' events while its caller holds the series-wide lock.

    Missing premium is encoded as an empty field. Equal source-value pairs collapse;
    collection time and origin never turn a duplicate into a conflict.
    """
    out = AppendOutcome()
    collected_at = as_utc(collected_at)
    by_year: dict[int, list[tuple[dt.datetime, str, str | None]]] = {}
    for raw in rows:
        try:
            row = tuple(raw)
            if len(row) == 2:
                when, rate = row
                premium = None
            elif len(row) == 3:
                when, rate, premium = row
            else:
                raise ValueError("bad event row")
            when = as_utc(when)
            rate = _number_text(rate)
            premium = None if premium in (None, "") else _number_text(premium)
        except (ValueError, TypeError, AttributeError):
            out.refused += 1
            _add_once(out.problems, PROBLEM_BAD_VALUE)
            continue
        if when > collected_at:
            out.refused += 1
            continue
        by_year.setdefault(when.year, []).append((when, rate, premium))
    if by_year:
        try:
            existing = read_events(venue, symbol)
        except StoreIntegrityError:
            out.failed = True
            _add_once(out.problems, PROBLEM_PATH_FAILED)
            return out
        if PROBLEM_MALFORMED_EVENT in existing.problems:
            out.failed = True
            _add_once(out.problems, PROBLEM_PATH_FAILED)
            return out
        known = {_event_key(event.time, event.rate, event.source_premium) for event in existing.events}
        source_bytes, source_rows = existing.source_bytes, existing.source_rows
        recovery_bytes = 0
        recovered_years: set[int] = set()
        for year in sorted(by_year):
            for when, rate, premium in sorted(by_year[year], key=lambda row: row[0]):
                key = _event_key(when, rate, premium)
                if key in known:
                    continue
                line = ",".join((format_utc(when), rate, premium or "",
                                 format_utc(collected_at), origin_for(when, collected_at)))
                encoded = line.encode("utf-8") + b"\n"
                marker_bytes = 0
                if year in existing.torn_years and year not in recovered_years:
                    marker_bytes = len((TORN_SUFFIX + "\n").encode("utf-8"))
                    recovered_years.add(year)
                if (
                    len(encoded) > MAX_CSV_RECORD_BYTES
                    or source_rows + 1 > MAX_SOURCE_ROWS
                    or (
                        source_bytes
                        + recovery_bytes
                        + marker_bytes
                        + len(encoded)
                        > MAX_SERIES_SOURCE_BYTES
                    )
                    or any(
                        len(field.encode("utf-8")) > MAX_CSV_FIELD_BYTES
                        for field in line.split(",")
                    )
                ):
                    out.failed = True
                    _add_once(out.problems, PROBLEM_SOURCE_CAP)
                    return out
                source_bytes += len(encoded)
                recovery_bytes += marker_bytes
                source_rows += 1
                known.add(key)
    for year in sorted(by_year):
        if guard is not None and not guard():
            out.failed = True
            _add_once(out.problems, PROBLEM_RUN_LOCK_LOST)
            return out
        path = events_path(venue, symbol, year)
        try:
            securefs.mkdirs(path.parent, root=perp_root())
        except (OSError, securefs.PathIntegrityError):
            out.failed = True
            _add_once(out.problems, PROBLEM_PATH_FAILED)
            return out
        try:
            with textlog.locked(path, wait_seconds=0.0, takeover=True,
                                torn_suffix=TORN_SUFFIX, safe_root=perp_root()) as handle:
                stored = EventsRead()
                seen: dict = {}
                lines = handle.read_lines(
                    max_record_bytes=MAX_CSV_RECORD_BYTES,
                    max_source_bytes=MAX_SERIES_SOURCE_BYTES,
                    max_source_rows=MAX_SOURCE_ROWS,
                    max_field_bytes=MAX_CSV_FIELD_BYTES,
                )
                if textlog.PROBLEM_READ_DENIED in handle.problems:
                    out.failed = True
                else:
                    _collate_events(lines, stored, seen)
                    if PROBLEM_MALFORMED_EVENT in stored.problems:
                        raise StoreIntegrityError("event-integrity")
                    for when, rate, premium in sorted(by_year[year], key=lambda r: r[0]):
                        key = _event_key(when, rate, premium)
                        if key in seen:
                            out.duplicates += 1
                            continue
                        if guard is not None and not guard():
                            out.failed = True
                            _add_once(out.problems, PROBLEM_RUN_LOCK_LOST)
                            break
                        line = ",".join((format_utc(when), rate, premium or "",
                                         format_utc(collected_at), origin_for(when, collected_at)))
                        if not handle.append(
                            line, max_record_bytes=MAX_CSV_RECORD_BYTES,
                            max_source_bytes=MAX_SERIES_SOURCE_BYTES,
                            max_source_rows=MAX_SOURCE_ROWS,
                            max_field_bytes=MAX_CSV_FIELD_BYTES,
                        ):
                            out.failed = True
                            break
                        seen[key] = True
                        out.written += 1
                out._absorb(handle.problems)
        except (StoreIntegrityError, securefs.PathIntegrityError):
            out.failed = True
            _add_once(out.problems, PROBLEM_PATH_FAILED)
        except textlog.LineLimitError:
            out.failed = True
            _add_once(out.problems, PROBLEM_SOURCE_CAP)
        except textlog.LockHeld as held:
            out.failed = True
            out._absorb((held.reason, *held.problems))
        if out.failed:
            return out
    return out


def append_events(
    venue: str,
    symbol: str,
    rows: Iterable[tuple[dt.datetime, str] | tuple[dt.datetime, str, str | None]],
    collected_at: dt.datetime,
    guard: Callable[[], bool] | None = None,
) -> AppendOutcome:
    """Serialize cross-year preflight and append so aggregate caps cover actual writes."""
    result = AppendOutcome()
    series_lock = events_dir(venue, symbol) / ".funding-series"
    try:
        securefs.mkdirs(series_lock.parent, root=perp_root())
        with textlog.locked(
            series_lock, wait_seconds=0.0, takeover=True, stale_seconds=1800,
            torn_suffix=TORN_SUFFIX, safe_root=perp_root(),
        ):
            return _append_events_unlocked(venue, symbol, rows, collected_at, guard)
    except textlog.LockHeld as held:
        result.failed = True
        result._absorb((held.reason, *held.problems))
    except (OSError, securefs.PathIntegrityError):
        result.failed = True
        _add_once(result.problems, PROBLEM_PATH_FAILED)
    return result


# --- closed-day rows ------------------------------------------------------------

@dataclass(frozen=True)
class DailyRow:
    date: dt.date
    value: str  # the value text as stored (full precision)
    as_of: dt.datetime
    origin: str
    n_obs: int

    @property
    def number(self) -> float:
        return float(self.value)


@dataclass
class DailyRead:
    """`rows` keeps the first row per date; conflicts are coverage metadata."""

    rows: dict[dt.date, DailyRow] = field(default_factory=dict)
    conflicts: frozenset[dt.date] = frozenset()
    raw_dates: list[dt.date] = field(default_factory=list)
    raw_as_of: list[dt.datetime] = field(default_factory=list)
    duplicates: int = 0  # later identical rows: ignored
    differing: int = 0  # later rows whose value differs from the stored one
    invalid_rows: int = 0  # parseable rows for a day that was not closed (or is not yet)
    bad_lines: int = 0
    torn_lines: int = 0
    torn_tail: bool = False
    problems: list[str] = field(default_factory=list)
    source_bytes: int = 0
    source_rows: int = 0


def _parse_daily(line: str) -> DailyRow | None:
    line = line.removesuffix("\r")
    parts = line.split(",")
    if len(parts) != len(DAILY_COLUMNS) or _TORN_FIELD in parts:
        return None
    try:
        day = parse_day(parts[0])
        parse_number(parts[1])
        as_of = parse_utc(parts[2])
    except ValueError:
        return None
    if parts[3] not in ORIGINS or not parts[4].isascii() or not parts[4].isdigit():
        return None
    n_obs = int(parts[4])
    if n_obs <= 0:
        return None
    return DailyRow(day, parts[1], as_of, parts[3], n_obs)


def _collate_daily(
    lines: Iterable[str], now: dt.datetime | None, *, include_raw_metadata: bool = False,
) -> DailyRead:
    out = DailyRead()
    first: dict[dt.date, DailyRow] = {}
    conflicts: set[dt.date] = set()
    today = None if now is None else as_utc(now).date()
    for line in lines:
        row = _parse_daily(line)
        if row is None:
            out.bad_lines += 1
            if _is_torn(line):
                out.torn_lines += 1
            else:
                _add_once(out.problems, PROBLEM_MALFORMED_DAILY)
            continue
        if include_raw_metadata:
            out.raw_dates.append(row.date)
            out.raw_as_of.append(row.as_of)
        if row.as_of > day_close(row.date) or (today is not None and row.date >= today):
            out.invalid_rows += 1  # forming or future day: never a value (VA-F3)
            continue
        stored = first.get(row.date)
        if stored is None:
            first[row.date] = row
        elif Decimal(stored.value) == Decimal(row.value):
            out.duplicates += 1
        else:
            conflicts.add(row.date)
            out.differing += 1
    out.conflicts = frozenset(conflicts)
    out.rows = first
    if conflicts:
        _add_once(out.problems, PROBLEM_DAILY_CONFLICT)
    return out


def read_daily(
    venue: str, symbol: str, series_id: str, now: dt.datetime | None = None, *,
    include_raw_metadata: bool = False,
) -> DailyRead:
    """Read one series; raw per-row date metadata is retained only when requested."""
    budget = _CsvBudget()
    lines, torn_tail, denied = _complete_lines(daily_path(venue, symbol, series_id), budget)
    if denied:
        raise StoreIntegrityError("daily-read")
    out = _collate_daily(lines, now, include_raw_metadata=include_raw_metadata)
    out.source_bytes = budget.source_bytes
    out.source_rows = budget.source_rows
    out.torn_tail = torn_tail
    if torn_tail:
        out.bad_lines += 1
        out.torn_lines += 1
        _add_once(out.problems, textlog.PROBLEM_TORN_LINE)
    return out


def last_date(venue: str, symbol: str, series_id: str, now: dt.datetime) -> dt.date | None:
    """Newest stored day that is valid, closed and not in the future. None when empty."""
    rows = read_daily(venue, symbol, series_id, now).rows
    return max(rows) if rows else None


def append_daily(
    venue: str,
    symbol: str,
    series_id: str,
    rows: Iterable[tuple[dt.date, str | float, int] | tuple[dt.date, str | float, dt.datetime, int]],
    collected_at: dt.datetime,
    guard: Callable[[], bool] | None = None,
) -> AppendOutcome:
    """Append `(date, value, n_obs[, as_of_utc])` rows under the file's lock.

    A three-field row describes the close at D+1 00:00 UTC. Source rows with a
    retained timestamp provide it explicitly as the fourth field.
    """
    out = AppendOutcome()
    collected_at = as_utc(collected_at)
    wanted: list[tuple[dt.date, str, dt.datetime, int]] = []
    for raw in rows:
        try:
            row = tuple(raw)
            if len(row) == 3:
                day, value, n_obs = row
                as_of = day_close(day)
            elif len(row) == 4:
                day, value, as_of, n_obs = row
                as_of = as_utc(as_of)
            else:
                raise ValueError("bad daily row")
            text = _number_text(value)
            if not isinstance(day, dt.date) or isinstance(day, dt.datetime):
                raise ValueError("bad date")
            if isinstance(n_obs, bool) or not isinstance(n_obs, int):
                raise ValueError("n_obs must be an integer")
            n_obs = int(n_obs)
        except (ValueError, TypeError, AttributeError):
            out.refused += 1
            _add_once(out.problems, PROBLEM_BAD_VALUE)
            continue
        if n_obs <= 0 or as_of > day_close(day) or as_of > collected_at:
            out.refused += 1
            continue
        if collected_at < day_close(day):
            out.refused += 1
            continue
        wanted.append((day, text, as_of, n_obs))
    if not wanted:
        return out
    if guard is not None and not guard():
        out.failed = True
        _add_once(out.problems, PROBLEM_RUN_LOCK_LOST)
        return out
    path = daily_path(venue, symbol, series_id)
    try:
        securefs.mkdirs(path.parent, root=perp_root())
    except (OSError, securefs.PathIntegrityError):
        out.failed = True
        _add_once(out.problems, PROBLEM_PATH_FAILED)
        return out
    try:
        with textlog.locked(path, wait_seconds=0.0, takeover=True,
                            torn_suffix=TORN_SUFFIX, safe_root=perp_root()) as handle:
            lines = handle.read_lines(
                max_record_bytes=MAX_CSV_RECORD_BYTES,
                max_source_bytes=MAX_SERIES_SOURCE_BYTES,
                max_source_rows=MAX_SOURCE_ROWS,
                max_field_bytes=MAX_CSV_FIELD_BYTES,
            )
            if textlog.PROBLEM_READ_DENIED in handle.problems:
                out.failed = True
            else:
                stored = _collate_daily(lines, None)
                if PROBLEM_MALFORMED_DAILY in stored.problems or stored.invalid_rows:
                    raise StoreIntegrityError("daily-integrity")
                values: dict[dt.date, Decimal] = {day: Decimal(row.value) for day, row in stored.rows.items()}
                conflicts = set(stored.conflicts)
                pending: list[str] = []
                source_bytes = handle._read_source_bytes
                source_rows = handle._read_source_rows
                torn_bytes = handle._read_torn_bytes
                if source_bytes is None or source_rows is None:
                    raise StoreIntegrityError("daily-budget")
                has_conflict = False
                for day, text, as_of, n_obs in sorted(wanted, key=lambda r: r[0]):
                    number = Decimal(text)
                    if day in conflicts or values.get(day) == number:
                        out.duplicates += 1
                        continue
                    line = ",".join((day.isoformat(), text, format_utc(as_of),
                                     origin_for(day_close(day), collected_at), str(n_obs)))
                    encoded_size = len(line.encode("utf-8")) + 1
                    torn_marker_size = len(TORN_SUFFIX.encode("utf-8")) + 1 if torn_bytes else 0
                    if (
                        encoded_size > MAX_CSV_RECORD_BYTES
                        or source_rows + 1 > MAX_SOURCE_ROWS
                        or source_bytes + encoded_size + torn_marker_size > MAX_SERIES_SOURCE_BYTES
                        or torn_bytes + torn_marker_size > MAX_CSV_RECORD_BYTES
                        or any(len(field.encode("utf-8")) > MAX_CSV_FIELD_BYTES for field in line.split(","))
                    ):
                        out.failed = True
                        _add_once(out.problems, PROBLEM_SOURCE_CAP)
                        break
                    if day in values:
                        conflicts.add(day)
                        has_conflict = True
                    values.setdefault(day, number)
                    pending.append(line)
                    source_bytes += encoded_size + torn_marker_size
                    source_rows += 1
                    torn_bytes = 0
                if not out.failed:
                    if has_conflict:
                        _add_once(out.problems, PROBLEM_DAILY_CONFLICT)
                    for line in pending:
                        if guard is not None and not guard():
                            out.failed = True
                            _add_once(out.problems, PROBLEM_RUN_LOCK_LOST)
                            break
                        if not handle.append(
                            line, max_record_bytes=MAX_CSV_RECORD_BYTES,
                            max_source_bytes=MAX_SERIES_SOURCE_BYTES,
                            max_source_rows=MAX_SOURCE_ROWS,
                            max_field_bytes=MAX_CSV_FIELD_BYTES,
                        ):
                            out.failed = True
                            break
                        out.written += 1
            out._absorb(handle.problems)
    except (StoreIntegrityError, securefs.PathIntegrityError):
        out.failed = True
        _add_once(out.problems, PROBLEM_PATH_FAILED)
    except textlog.LineLimitError:
        out.failed = True
        _add_once(out.problems, PROBLEM_SOURCE_CAP)
    except textlog.LockHeld as held:
        out.failed = True
        out._absorb((held.reason, *held.problems))
    return out
