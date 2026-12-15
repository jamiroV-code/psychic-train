"""Per-file lock and whole-line appends for the perp collector.

Implements VA-30 (lock, take-over), VA-44 (acquirer rule), VA-50..52 (pins,
denied operations). Public surface: `locked`, `Handle`, `LockHeld`,
`AppendResult`, `append_line`, `lock_path`, `guard_path`.

Every lock/guard file operation goes through the small `_read_bytes`,
`_create_excl`, `_unlink` and `_stat_exists` seams so tests can make a single
lock or guard path fail with PermissionError.
"""
from __future__ import annotations

import contextvars
import contextlib
import json
import os
import secrets
import stat
import tempfile
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from api.data.perp import securefs
_SAFE_ROOT: contextvars.ContextVar[Path | None] = contextvars.ContextVar("textlog_safe_root", default=None)
APPEND_LOCK_STALE_SECONDS = 30
OWN_DELETE_RETRY_SECONDS = 2.0
ACQUIRE_DENIAL_RETRY_SECONDS = 2.0
_POLL_SECONDS = 0.05

PROBLEM_RELEASE_DENIED = "lock-release-denied"
PROBLEM_GUARD_LEFT = "takeover-guard-left"
PROBLEM_TORN_LINE = "torn-line"
PROBLEM_READ_DENIED = "data-read-denied"
PROBLEM_WRITE_DENIED = "data-write-denied"

REFUSALS = frozenset({
    "guard-present",
    "guard-held",
    "token-lost-after-create",
    "lock-present",
    "lock-read-denied",
    "lock-create-denied",
    "lock-empty-or-unparseable",
    "lock-token-mismatch",
})


class LockHeld(Exception):
    """The lock could not be taken or kept. `reason` is from REFUSALS.

    `problems` holds problems recorded during the failed attempts (for example a
    take-over guard left behind), so a refused write still reports them.
    """

    def __init__(self, reason: str) -> None:
        if reason not in REFUSALS:
            raise ValueError(f"unknown refusal reason: {reason}")
        super().__init__(reason)
        self.reason = reason
        self.problems: tuple[str, ...] = ()


# Test seam for the VA-51 forced-order case: runs right after a lock create.
_after_create_hook: Callable[[Path], None] | None = None


class LineLimitError(Exception):
    """A caller-supplied bounded append/read budget was exceeded."""


def lock_path(path: Path) -> Path:
    return path.with_name(path.name + ".lock")


def guard_path(path: Path) -> Path:
    lock = lock_path(path)
    return lock.with_name(lock.name + ".takeover")


# --- file-operation seam ----------------------------------------------------

def _ensure_safe(path: Path) -> None:
    root = _SAFE_ROOT.get()
    if root is not None:
        securefs.ensure_path(path, root)


def _open(path: Path, mode: str):
    root = _SAFE_ROOT.get()
    return securefs.open_file(path, mode, root=root) if root is not None else open(path, mode)


def _read_bytes(p: Path) -> bytes:
    _ensure_safe(p)
    with _open(p, "rb") as stream:
        return stream.read()


def _create_excl(p: Path, data: bytes) -> None:
    _ensure_safe(p)
    with _open(p, "xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def _unlink(p: Path) -> None:
    root = _SAFE_ROOT.get()
    if root is None:
        p.unlink()
    else:
        securefs.unlink(p, root=root)


def _stat_exists(p: Path) -> bool:
    _ensure_safe(p)
    try:
        p.stat()
    except FileNotFoundError:
        return False
    return True


def _rewrite(p: Path, data: bytes) -> None:
    root = _SAFE_ROOT.get()
    _ensure_safe(p)
    if root is not None:
        securefs.atomic_write_bytes(p, data, root=root)
        return
    try:
        mode = stat.S_IMODE(p.stat().st_mode)
    except FileNotFoundError:
        mode = None
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=f".{p.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            if mode is not None:
                os.chmod(tmp, mode)
            os.fsync(f.fileno())
        from api.data import cache
        cache._replace_atomic(tmp, p)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise

# --- lock state -------------------------------------------------------------

@dataclass(frozen=True)
class _LockState:
    state: str  # ok | missing | denied | unparseable
    token: str | None
    started: float | None  # epoch seconds, from started_utc or file mtime


def _epoch(iso: str) -> float:
    return datetime.fromisoformat(iso).timestamp()


def _file_started(lock: Path) -> float | None:
    try:
        return lock.stat().st_mtime
    except OSError:
        return None


def _read_lock(lock: Path) -> _LockState:
    """Read the lock. A transient OS error is retried within the denial bound."""
    deadline = time.monotonic() + ACQUIRE_DENIAL_RETRY_SECONDS
    while True:
        try:
            raw = _read_bytes(lock)
            break
        except FileNotFoundError:
            return _LockState("missing", None, None)
        except OSError:
            if time.monotonic() >= deadline:
                return _LockState("denied", None, None)
            time.sleep(_POLL_SECONDS)
    try:
        body = json.loads(raw.decode("utf-8"))
        token = body["token"]
        started = _epoch(body["started_utc"])
        if not isinstance(token, str) or not token:
            raise ValueError("empty token")
        return _LockState("ok", token, started)
    except (ValueError, KeyError, TypeError):
        return _LockState("unparseable", None, _file_started(lock))


def _is_stale(started: float | None, seconds: float = APPEND_LOCK_STALE_SECONDS) -> bool:
    return started is not None and time.time() - started > seconds


_HELD_FOR = {
    "ok": "lock-present",
    "unparseable": "lock-empty-or-unparseable",
    "denied": "lock-read-denied",
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _lock_body(token: str) -> bytes:
    body = json.dumps(
        {"pid": os.getpid(), "started_utc": _now_iso(), "token": token},
        separators=(",", ":"),
    ) + "\n"
    return body.encode("utf-8")


def _create_lock(lock: Path) -> str:
    token = secrets.token_hex(16)
    try:
        _create_excl(lock, _lock_body(token))
    except FileExistsError:
        raise LockHeld("lock-present") from None
    except OSError:
        raise LockHeld("lock-create-denied") from None
    if _after_create_hook is not None:
        _after_create_hook(lock)
    return token


def _flag_guard(problems: list[str]) -> None:
    """VA-53: a guard on disk blocks every acquirer; report it once per run."""
    if PROBLEM_GUARD_LEFT not in problems:
        problems.append(PROBLEM_GUARD_LEFT)


def _check_guard(guard: Path, reason: str, problems: list[str]) -> None:
    try:
        exists = _stat_exists(guard)
    except OSError:
        raise LockHeld("guard-held") from None
    if exists:
        _flag_guard(problems)
        raise LockHeld(reason)


def _delete_own(path: Path) -> bool:
    """Delete a file this process created, retrying within the 2 s bound."""
    deadline = time.monotonic() + OWN_DELETE_RETRY_SECONDS
    while True:
        try:
            _unlink(path)
            return True
        except FileNotFoundError:
            return True
        except OSError:
            if time.monotonic() >= deadline:
                return False
            time.sleep(_POLL_SECONDS)


def _release_own(lock: Path, token: str, problems: list[str]) -> None:
    """Delete the lock only while it still carries our token."""
    deadline = time.monotonic() + OWN_DELETE_RETRY_SECONDS
    while True:
        now = _read_lock(lock)
        if now.state == "missing" or (now.state == "ok" and now.token != token):
            return
        if now.state == "ok":
            try:
                _unlink(lock)
                return
            except FileNotFoundError:
                return
            except OSError:
                pass
        if time.monotonic() >= deadline:
            problems.append(PROBLEM_RELEASE_DENIED)
            return
        time.sleep(_POLL_SECONDS)


def _confirm_token(lock: Path, token: str) -> None:
    now = _read_lock(lock)
    if now.state != "ok" or now.token != token:
        raise LockHeld("token-lost-after-create")


def _take_over(
    lock: Path, guard: Path, seen: _LockState, problems: list[str], stale_seconds: float
) -> str:
    """VA-30 take-over of a stale lock, guarded by our own guard file."""
    try:
        _create_excl(guard, b"")
    except FileExistsError:
        _flag_guard(problems)
        raise LockHeld("guard-present") from None
    except OSError:
        raise LockHeld("guard-held") from None
    succeeded = False
    token: str | None = None
    try:
        now = _read_lock(lock)
        if now.state == "denied":
            raise LockHeld("lock-read-denied")
        if now.state == "missing":
            raise LockHeld("lock-present")
        if now.token != seen.token:
            raise LockHeld("lock-token-mismatch")
        if not _is_stale(now.started, stale_seconds):
            raise LockHeld(_HELD_FOR[now.state])
        token = secrets.token_hex(16)
        try:
            _rewrite(lock, _lock_body(token))
        except OSError:
            raise LockHeld("lock-present") from None
        if _after_create_hook is not None:
            _after_create_hook(lock)
        _confirm_token(lock, token)
        succeeded = True
        return token
    finally:
        if not _delete_own(guard):
            problems.append(PROBLEM_GUARD_LEFT)
            if succeeded and token is not None:
                _release_own(lock, token, problems)
                raise LockHeld("guard-held")


def _confirm(lock: Path, guard: Path, token: str, problems: list[str]) -> None:
    """VA-51 pin: check no guard first, then re-read our own token."""
    try:
        guard_there = _stat_exists(guard)
    except OSError:
        guard_there = True
    if guard_there:
        _flag_guard(problems)
        _release_own(lock, token, problems)
        raise LockHeld("guard-held")
    now = _read_lock(lock)
    if now.state != "ok" or now.token != token:
        raise LockHeld("token-lost-after-create")


def _acquire_once(
    path: Path, takeover: bool, problems: list[str], stale_seconds: float
) -> str:
    lock, guard = lock_path(path), guard_path(path)
    _check_guard(guard, "guard-present", problems)
    state = _read_lock(lock)
    if state.state == "missing":
        token = _create_lock(lock)
        _confirm(lock, guard, token, problems)
        return token
    elif not takeover or state.state == "denied" or not _is_stale(state.started, stale_seconds):
        raise LockHeld(_HELD_FOR[state.state])
    else:
        token = _take_over(lock, guard, state, problems, stale_seconds)
        _confirm_token(lock, token)
        return token


# --- public API -------------------------------------------------------------

class Handle:
    """Write handle held by `locked()`. Writes only while the lock is ours."""

    def __init__(self, path: Path, token: str, torn_suffix: str, problems: list[str]) -> None:
        self._path = path
        self._lock = lock_path(path)
        self._token = token
        self._torn_suffix = torn_suffix
        self.problems = problems
        self._read_source_bytes: int | None = None
        self._read_source_rows: int | None = None
        self._read_torn_bytes = 0

    def read_lines(
        self,
        *,
        max_record_bytes: int | None = None,
        max_source_bytes: int | None = None,
        max_source_rows: int | None = None,
        max_field_bytes: int | None = None,
        preserve_empty: bool = False,
        decode_errors: str = "replace",
    ) -> list[str]:
        """Read complete lines; log callers may preserve physical lines and undecodable bytes."""
        if max_record_bytes is None:
            try:
                with _open(self._path, "rb") as stream:
                    raw = stream.read()
            except FileNotFoundError:
                self._read_source_bytes = self._read_source_rows = 0
                return []
            except OSError:
                self.problems.append(PROBLEM_READ_DENIED)
                return []
            complete, separator, tail = raw.decode("utf-8", errors=decode_errors).rpartition("\n")
            self._read_source_bytes = len(raw)
            self._read_source_rows = raw.count(b"\n") + bool(tail)
            self._read_torn_bytes = len(raw) - raw.rfind(b"\n") - 1
            if tail:
                self.problems.append(PROBLEM_TORN_LINE)
            if preserve_empty:
                return complete.split("\n") if separator else []
            return [line for line in complete.split("\n") if line]
        if preserve_empty or decode_errors != "replace":
            raise ValueError("lossless line options require an unbounded read")
        if max_source_bytes is None or max_source_rows is None:
            raise ValueError("bounded reads require byte and row budgets")
        lines: list[str] = []
        source_bytes = source_rows = 0
        torn_bytes = 0
        try:
            with _open(self._path, "rb") as stream:
                while True:
                    read_limit = min(
                        max_record_bytes + 1,
                        max_source_bytes - source_bytes + 1,
                    )
                    raw = stream.readline(read_limit)
                    if not raw:
                        break
                    source_bytes += len(raw)
                    source_rows += 1
                    if source_bytes > max_source_bytes or source_rows > max_source_rows:
                        raise LineLimitError("CSV source cap")
                    if len(raw) > max_record_bytes:
                        raise LineLimitError("CSV record cap")
                    if not raw.endswith(b"\n"):
                        torn_bytes = len(raw)
                        self.problems.append(PROBLEM_TORN_LINE)
                        break
                    content = raw.removesuffix(b"\n").removesuffix(b"\r")
                    try:
                        line = content.decode("utf-8")
                    except UnicodeDecodeError as exc:
                        raise LineLimitError("CSV encoding") from exc
                    if max_field_bytes is not None and any(
                        len(field.encode("utf-8")) > max_field_bytes for field in line.split(",")
                    ):
                        raise LineLimitError("CSV field cap")
                    lines.append(line)
        except FileNotFoundError:
            source_bytes = source_rows = torn_bytes = 0
        except LineLimitError:
            raise
        except OSError:
            self.problems.append(PROBLEM_READ_DENIED)
            return []
        self._read_source_bytes = source_bytes
        self._read_source_rows = source_rows
        self._read_torn_bytes = torn_bytes
        return lines

    def _token_problem(self) -> str | None:
        now = _read_lock(self._lock)
        if now.state == "ok" and now.token == self._token:
            return None
        if now.state == "denied":
            return "lock-read-denied"
        if now.state == "unparseable":
            return "lock-empty-or-unparseable"
        return "lock-token-mismatch"

    def owns(self) -> bool:
        """True while the lock still carries our token. Records no problem."""
        return self._token_problem() is None

    def touch(self) -> bool:
        """Refresh the lock's `started_utc` while excluding stale take-over.

        The take-over guard serializes this token check and rewrite with stale
        take-over. A denied guard or rewrite leaves the lock untouched.
        """
        guard = guard_path(self._path)
        try:
            _create_excl(guard, b"")
        except OSError:
            return False
        try:
            if self._token_problem() is not None:
                return False
            body = json.dumps(
                {"pid": os.getpid(), "started_utc": _now_iso(), "token": self._token},
                separators=(",", ":"),
            ) + "\n"
            try:
                _rewrite(self._lock, body.encode("utf-8"))
            except OSError:
                return False
            return True
        finally:
            if not _delete_own(guard):
                _flag_guard(self.problems)

    def append(
        self,
        line: str,
        *,
        max_record_bytes: int | None = None,
        max_source_bytes: int | None = None,
        max_source_rows: int | None = None,
        max_field_bytes: int | None = None,
    ) -> bool:
        """Append one line, optionally under a caller-owned bounded local-store budget."""
        if "\n" in line:
            raise ValueError("a line may not contain a newline")
        problem = self._token_problem()
        if problem is not None:
            self.problems.append(problem)
            return False
        prefix = (self._torn_suffix + "\n") if _ends_mid_line(self._path) else ""
        try:
            encoded = (prefix + line + "\n").encode("utf-8")
        except UnicodeEncodeError as exc:
            raise LineLimitError("CSV encoding") from exc
        if max_record_bytes is not None:
            if max_source_bytes is None or max_source_rows is None:
                raise ValueError("bounded appends require byte and row budgets")
            if len(line.encode("utf-8")) + 1 > max_record_bytes:
                raise LineLimitError("CSV record cap")
            if self._read_source_bytes is None or self._read_source_rows is None:
                raise ValueError("bounded append requires a bounded read first")
            if self._read_source_bytes + len(encoded) > max_source_bytes:
                raise LineLimitError("CSV source cap")
            if self._read_source_rows + 1 > max_source_rows:
                raise LineLimitError("CSV row cap")
            if self._read_torn_bytes + len(self._torn_suffix.encode("utf-8")) + 1 > max_record_bytes:
                raise LineLimitError("CSV torn record cap")
            if max_field_bytes is not None and any(
                len(field.encode("utf-8")) > max_field_bytes for field in line.split(",")
            ):
                raise LineLimitError("CSV field cap")
        try:
            with _open(self._path, "ab") as f:
                f.write(encoded)
                f.flush()
                os.fsync(f.fileno())
        except OSError:
            self.problems.append(PROBLEM_WRITE_DENIED)
            return False
        if self._read_source_bytes is not None:
            self._read_source_bytes += len(encoded)
        if self._read_source_rows is not None:
            self._read_source_rows += 1
        self._read_torn_bytes = 0
        return True


def _ends_mid_line(path: Path) -> bool:
    _ensure_safe(path)
    try:
        size = path.stat().st_size
    except FileNotFoundError:
        return False
    if size == 0:
        return False
    with _open(path, "rb") as f:
        f.seek(-1, os.SEEK_END)
        return f.read(1) != b"\n"


@contextlib.contextmanager
def locked(
    path: Path | str,
    *,
    wait_seconds: float = 0.0,
    takeover: bool = True,
    torn_suffix: str = "",
    stale_seconds: float = APPEND_LOCK_STALE_SECONDS,
    safe_root: Path | str | None = None,
) -> Iterator[Handle]:
    """Hold the per-file lock for the body. Raises `LockHeld` if it cannot be taken."""
    path = Path(path)
    safe_token = _SAFE_ROOT.set(Path(safe_root)) if safe_root is not None else None
    try:
        if safe_root is not None:
            _ensure_safe(path)
            _ensure_safe(lock_path(path))
            _ensure_safe(guard_path(path))
        problems: list[str] = []
        denial_deadline = time.monotonic() + ACQUIRE_DENIAL_RETRY_SECONDS
        wait_deadline = time.monotonic() + wait_seconds
        while True:
            try:
                token = _acquire_once(path, takeover, problems, stale_seconds)
                break
            except LockHeld as held:
                denial_only = held.reason in {"lock-read-denied", "lock-create-denied"}
                deadline = denial_deadline if denial_only else wait_deadline
                if time.monotonic() >= deadline:
                    held.problems = tuple(problems)
                    raise
                time.sleep(min(_POLL_SECONDS, max(0.0, deadline - time.monotonic())))
        handle = Handle(path, token, torn_suffix, problems)
        try:
            yield handle
        finally:
            _release_own(lock_path(path), token, problems)
    finally:
        if safe_token is not None:
            _SAFE_ROOT.reset(safe_token)


@dataclass(frozen=True)
class AppendResult:
    written: bool
    problems: tuple[str, ...]


def append_line(
    path: Path | str,
    line: str,
    *,
    wait_seconds: float = 0.0,
    takeover: bool = True,
    torn_suffix: str = "",
    safe_root: Path | str | None = None,
) -> AppendResult:
    """Lock, append one whole line, release. A refused lock is reported, never raised."""
    try:
        with locked(path, wait_seconds=wait_seconds, takeover=takeover,
                    torn_suffix=torn_suffix, safe_root=safe_root) as handle:
            written = handle.append(line)
    except LockHeld as held:
        return AppendResult(False, held.problems + (held.reason,))
    return AppendResult(written, tuple(handle.problems))
