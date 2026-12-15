"""Stage 1 store tests: lock, take-over, whole-line appends, denied operations.

Synthetic temp files only. No network, no real cache or log paths.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from api.data.perp import securefs, textlog
from api.data.perp.textlog import AppendResult, LockHeld, append_line, locked

STALE = "2000-01-01T00:00:00+00:00"
REPO = Path(__file__).resolve().parents[3]


def _plant(data: Path, *, token: str = "old-token", started: str = STALE) -> Path:
    lock = textlog.lock_path(data)
    lock.write_text(json.dumps({"pid": 1, "started_utc": started, "token": token}) + "\n",
                    encoding="utf-8")
    return lock


def _is_lock_path(p: Path) -> bool:
    return p.name.endswith(".lock")


def test_append_then_read_back_and_lock_removed(tmp_path):
    data = tmp_path / "log.jsonl"
    with locked(data) as handle:
        assert handle.append("one")
        assert handle.append("two")
        assert handle.read_lines() == ["one", "two"]
    assert not textlog.lock_path(data).exists()
    assert not textlog.guard_path(data).exists()


def test_torn_fragment_is_skipped_reported_and_closed_before_next_append(tmp_path):
    data = tmp_path / "log.csv"
    data.write_bytes(b"one\ntwo")
    with locked(data, torn_suffix=",!TORN") as handle:
        assert handle.read_lines() == ["one"]
        assert "torn-line" in handle.problems
        assert handle.append("three")
    assert data.read_bytes() == b"one\ntwo,!TORN\nthree\n"


def test_held_lock_refuses_without_writing(tmp_path):
    data = tmp_path / "log.jsonl"
    with locked(data):
        with pytest.raises(LockHeld) as held:
            with locked(data):
                pass
        assert held.value.reason == "lock-present"
        result = append_line(data, "blocked")
    assert result == AppendResult(False, ("lock-present",))
    assert not data.exists()


def test_stale_lock_is_taken_over(tmp_path):
    data = tmp_path / "log.jsonl"
    _plant(data)
    with locked(data, takeover=True) as handle:
        assert handle.append("new")
    assert data.read_text(encoding="utf-8") == "new\n"
    assert not textlog.lock_path(data).exists()
    assert not textlog.guard_path(data).exists()


def test_stale_takeover_keeps_lock_present_for_prechecked_contender(tmp_path, monkeypatch):
    data = tmp_path / "log.jsonl"
    lock = _plant(data)
    contender_passed_guard = threading.Event()
    resume_contender = threading.Event()
    contender_read_lock = threading.Event()
    replacement_observed = threading.Event()
    outcomes: list[str] = []
    original_check_guard = textlog._check_guard
    original_read_lock = textlog._read_lock
    original_rewrite = textlog._rewrite

    def pause_after_guard_check(guard_path, reason, problems):
        original_check_guard(guard_path, reason, problems)
        if threading.current_thread().name == "prechecked-contender":
            contender_passed_guard.set()
            assert resume_contender.wait(timeout=5)

    def observe_read_lock(path):
        state = original_read_lock(path)
        if (
            path == lock
            and threading.current_thread().name == "prechecked-contender"
            and resume_contender.is_set()
        ):
            contender_read_lock.set()
        return state

    def observe_rewrite(path, body):
        assert path == lock
        assert path.exists()
        original_rewrite(path, body)
        assert path.exists()
        replacement_observed.set()
        resume_contender.set()
        assert contender_read_lock.wait(timeout=5)

    def contend():
        try:
            with locked(data, takeover=True):
                outcomes.append("won")
        except LockHeld as held:
            outcomes.append(held.reason)

    monkeypatch.setattr(textlog, "_check_guard", pause_after_guard_check)
    monkeypatch.setattr(textlog, "_read_lock", observe_read_lock)
    monkeypatch.setattr(textlog, "_rewrite", observe_rewrite)
    thread = threading.Thread(target=contend, name="prechecked-contender")
    thread.start()
    assert contender_passed_guard.wait(timeout=5)
    try:
        with locked(data, takeover=True) as handle:
            assert handle.append("winner")
            outcomes.append("won")
    finally:
        resume_contender.set()
    thread.join(timeout=5)

    assert not thread.is_alive()
    assert replacement_observed.is_set()
    assert outcomes.count("won") == 1
    assert outcomes.count("lock-present") == 1
    assert len(outcomes) == 2
    assert data.read_text(encoding="utf-8") == "winner\n"


def test_handle_refuses_write_after_lock_taken_away(tmp_path):
    data = tmp_path / "log.jsonl"
    lock = textlog.lock_path(data)
    with locked(data) as handle:
        lock.write_text(json.dumps({"pid": 2, "started_utc": "2026-01-01T00:00:00+00:00",
                                    "token": "other"}) + "\n", encoding="utf-8")
        assert handle.append("x") is False
        assert "lock-token-mismatch" in handle.problems
    assert not data.exists()
    assert "other" in lock.read_text(encoding="utf-8")


def test_touch_replacement_failure_preserves_lock(tmp_path, monkeypatch):
    data = tmp_path / "log.jsonl"
    with locked(data) as handle:
        lock = textlog.lock_path(data)
        before = lock.read_bytes()
        original = json.loads(before)

        def fail_replace(source, destination):
            assert Path(destination) == lock
            raise OSError("injected replacement failure")

        monkeypatch.setattr(textlog.os, "replace", fail_replace)

        assert handle.touch() is False
        assert lock.read_bytes() == before
        assert json.loads(lock.read_bytes()) == original
        assert handle.owns()
        assert list(tmp_path.glob(f".{lock.name}.*.tmp")) == []

def test_safe_root_touch_returns_false_for_replace_permission_denial(tmp_path, monkeypatch):
    data = tmp_path / "log.jsonl"
    with locked(data, safe_root=tmp_path) as handle:
        lock = textlog.lock_path(data)
        before = lock.read_bytes()

        def deny_replace(*_args):
            raise PermissionError("sharing violation")

        monkeypatch.setattr(securefs.os, "replace", deny_replace)
        assert handle.touch() is False
        assert lock.read_bytes() == before
        assert handle.owns()
        assert not textlog.guard_path(data).exists()
        assert list(tmp_path.glob(f".{lock.name}.*.tmp")) == []


@pytest.mark.parametrize("delete_target", ["release", "guard"])
def test_safe_root_delete_retries_transient_permission_denial(
    tmp_path, monkeypatch, delete_target,
):
    data = tmp_path / "log.jsonl"
    lock = textlog.lock_path(data)
    guard = textlog.guard_path(data)
    if delete_target == "guard":
        _plant(data)
    denied_path = lock if delete_target == "release" else guard
    real_unlink = securefs.unlink
    attempts = 0

    def deny_once(path, *, root, missing_ok=True):
        nonlocal attempts
        if Path(path) == denied_path:
            attempts += 1
            if attempts == 1:
                raise PermissionError("sharing violation")
        return real_unlink(path, root=root, missing_ok=missing_ok)

    monkeypatch.setattr(securefs, "unlink", deny_once)
    with locked(data, safe_root=tmp_path, takeover=True) as handle:
        pass

    assert attempts == 2
    assert not lock.exists()
    assert not guard.exists()
    assert handle.problems == []




def test_touch_excludes_stale_takeover_until_refresh_finishes(tmp_path, monkeypatch):
    data = tmp_path / "history"
    with locked(data) as handle:
        lock = textlog.lock_path(data)
        owner_token = json.loads(lock.read_text(encoding="utf-8"))["token"]
        lock.write_text(
            json.dumps({"pid": 1, "started_utc": STALE, "token": owner_token}) + "\n",
            encoding="utf-8",
        )
        original_rewrite = textlog._rewrite
        takeover_reasons: list[str] = []

        def interleave_takeover(path: Path, body: bytes) -> None:
            assert path == lock
            try:
                with locked(data, takeover=True):
                    pytest.fail("stale takeover entered while touch held the guard")
            except LockHeld as exc:
                takeover_reasons.append(exc.reason)
            original_rewrite(path, body)

        monkeypatch.setattr(textlog, "_rewrite", interleave_takeover)
        assert handle.touch()
        assert takeover_reasons == ["guard-present"]
        state = json.loads(lock.read_text(encoding="utf-8"))
        assert state["token"] == owner_token
        assert handle.owns()
        assert handle.append("old-owner")
        assert data.read_text(encoding="utf-8") == "old-owner\n"
        assert not textlog.guard_path(data).exists()




def test_two_takers_one_winner_over_50_rounds(tmp_path):
    data = tmp_path / "log.jsonl"
    for round_no in range(50):
        if data.exists():
            data.unlink()
        _plant(data)
        start = threading.Barrier(2)
        done = threading.Barrier(2)
        outcomes: list[str] = []
        guard = threading.Lock()

        def taker(tag: str) -> None:
            start.wait()
            try:
                with locked(data, takeover=True) as handle:
                    handle.append(tag)
                    with guard:
                        outcomes.append("won")
                    done.wait(timeout=10)
            except LockHeld as held:
                with guard:
                    outcomes.append(held.reason)
                done.wait(timeout=10)

        threads = [threading.Thread(target=taker, args=(t,)) for t in ("a", "b")]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=20)
        assert outcomes.count("won") == 1, f"round {round_no}: {outcomes}"
        assert len(data.read_text(encoding="utf-8").splitlines()) == 1


def test_contenders_never_hold_at_once_over_50_rounds(tmp_path):
    data = tmp_path / "log.jsonl"
    for _ in range(50):
        if data.exists():
            data.unlink()
        _plant(data)
        start = threading.Barrier(2)

        def holder(tag: str) -> None:
            start.wait()
            try:
                with locked(data, takeover=True) as handle:
                    handle.append(f"begin {tag}")
                    time.sleep(0.005)
                    handle.append(f"end {tag}")
            except LockHeld:
                pass

        threads = [threading.Thread(target=holder, args=(t,)) for t in ("a", "b")]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=20)
        lines = data.read_text(encoding="utf-8").splitlines() if data.exists() else []
        assert len(lines) % 2 == 0
        for begin, end in zip(lines[0::2], lines[1::2]):
            assert begin.startswith("begin ") and end == begin.replace("begin", "end", 1)


def test_left_behind_guard_blocks_takeover_and_is_not_removed(tmp_path):
    data = tmp_path / "log.jsonl"
    lock = _plant(data)
    guard = textlog.guard_path(data)
    guard.write_bytes(b"")
    before = lock.read_bytes()
    with pytest.raises(LockHeld) as held:
        with locked(data, takeover=True):
            pass
    assert held.value.reason == "guard-present"
    assert lock.read_bytes() == before
    assert guard.exists()


def test_takeover_false_never_takes_over_a_stale_lock(tmp_path):
    data = tmp_path / "log.jsonl"
    lock = _plant(data)
    before = lock.read_bytes()
    with pytest.raises(LockHeld) as held:
        with locked(data, takeover=False):
            pass
    assert held.value.reason == "lock-present"
    assert lock.read_bytes() == before


def test_acquirer_refused_on_guard_creates_no_lock_and_keeps_data(tmp_path):
    data = tmp_path / "log.jsonl"
    data.write_bytes(b"keep\n")
    textlog.guard_path(data).write_bytes(b"")
    with pytest.raises(LockHeld) as held:
        with locked(data, takeover=True):
            pass
    assert held.value.reason == "guard-present"
    assert not textlog.lock_path(data).exists()
    assert data.read_bytes() == b"keep\n"


def test_forced_order_gives_one_successful_acquire(tmp_path, monkeypatch):
    """VA-51: a taker completes between the acquirer's create and its token re-read."""
    data = tmp_path / "log.jsonl"
    fired: list[bool] = []
    taker: dict = {}

    def hook(lock_file: Path) -> None:
        if fired:
            return
        fired.append(True)
        _plant(data, token="stale")
        cm = locked(data, takeover=True)
        taker["cm"] = cm
        taker["handle"] = cm.__enter__()

    monkeypatch.setattr(textlog, "_after_create_hook", hook)
    with pytest.raises(LockHeld) as held:
        with locked(data, takeover=True):
            pass
    assert held.value.reason == "token-lost-after-create"
    assert taker["handle"].append("taker")
    taker["cm"].__exit__(None, None, None)
    assert data.read_text(encoding="utf-8") == "taker\n"


def test_two_processes_lose_no_line(tmp_path):
    data = tmp_path / "shared.jsonl"
    code = (
        "import sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "from api.data.perp import textlog\n"
        "path, tag = sys.argv[2], sys.argv[3]\n"
        "for i in range(2000):\n"
        "    r = textlog.append_line(path, f'{tag}-{i}', wait_seconds=60)\n"
        "    assert r.written, r.problems\n"
    )
    procs = [subprocess.Popen([sys.executable, "-c", code, str(REPO), str(data), tag])
             for tag in ("a", "b")]
    for proc in procs:
        assert proc.wait(timeout=1500) == 0
    lines = data.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 4000
    assert len(set(lines)) == 4000
    assert all(re.fullmatch(r"[ab]-\d+", line) for line in lines)


def test_denied_lock_read_refuses_and_leaves_lock(tmp_path, monkeypatch):
    data = tmp_path / "log.jsonl"
    lock = _plant(data)
    before = lock.read_bytes()
    real = textlog._read_bytes

    def deny(p: Path) -> bytes:
        if _is_lock_path(p):
            raise PermissionError(13, "denied", str(p))
        return real(p)

    monkeypatch.setattr(textlog, "_read_bytes", deny)
    with pytest.raises(LockHeld) as held:
        with locked(data, takeover=True):
            pass
    assert held.value.reason == "lock-read-denied"
    monkeypatch.undo()
    assert lock.read_bytes() == before
    assert not textlog.guard_path(data).exists()


def test_transient_read_denial_on_append_recheck_does_not_drop_line(tmp_path, monkeypatch):
    data = tmp_path / "log.jsonl"
    real_read = textlog._read_bytes
    with textlog.locked(data) as handle:
        failed = {"once": False}

        def one_sharing_violation(p):
            if not failed["once"]:
                failed["once"] = True
                raise PermissionError("sharing violation")
            return real_read(p)

        monkeypatch.setattr(textlog, "_read_bytes", one_sharing_violation)
        assert handle.append("a-1") is True
        assert handle.problems == []
    assert data.read_text(encoding="utf-8") == "a-1\n"


def test_denied_lock_create_is_held(tmp_path, monkeypatch):
    data = tmp_path / "log.jsonl"
    real = textlog._create_excl

    def deny(p: Path, body: bytes) -> None:
        if _is_lock_path(p):
            raise PermissionError(13, "denied", str(p))
        real(p, body)

    monkeypatch.setattr(textlog, "_create_excl", deny)
    with pytest.raises(LockHeld) as held:
        with locked(data):
            pass
    assert held.value.reason == "lock-create-denied"
    assert not textlog.lock_path(data).exists()
    assert not textlog.guard_path(data).exists()


def test_denied_stale_lock_replacement_keeps_lock_and_cleans_guard(tmp_path, monkeypatch):
    data = tmp_path / "log.jsonl"
    lock = _plant(data)
    before = lock.read_bytes()

    def deny(path: Path, _body: bytes) -> None:
        assert path == lock
        raise PermissionError(13, "denied", str(path))

    monkeypatch.setattr(textlog, "_rewrite", deny)
    with pytest.raises(LockHeld) as held:
        with locked(data, takeover=True):
            pass
    assert held.value.reason == "lock-present"
    monkeypatch.undo()
    assert lock.read_bytes() == before
    assert not textlog.guard_path(data).exists()

def test_denied_create_retries_only_denial_for_two_seconds_with_fake_clock(tmp_path, monkeypatch):
    data = tmp_path / "retry.jsonl"
    clock = [0.0]
    sleeps = []
    monkeypatch.setattr(textlog.time, "monotonic", lambda: clock[0])
    def sleep(seconds):
        sleeps.append(seconds)
        clock[0] += seconds
    monkeypatch.setattr(textlog.time, "sleep", sleep)
    calls = []
    def denied(p, body):
        calls.append(p)
        raise PermissionError(13, "denied", str(p))
    monkeypatch.setattr(textlog, "_create_excl", denied)
    with pytest.raises(LockHeld) as held:
        with locked(data):
            pass
    assert held.value.reason == "lock-create-denied"
    assert len(calls) > 1 and clock[0] <= 2.05


def test_empty_lock_file_is_held_and_untouched(tmp_path):
    data = tmp_path / "log.jsonl"
    lock = textlog.lock_path(data)
    lock.write_bytes(b"")
    with pytest.raises(LockHeld) as held:
        with locked(data, takeover=True):
            pass
    assert held.value.reason == "lock-empty-or-unparseable"
    assert lock.read_bytes() == b""


def test_denied_token_reread_refuses_append_and_keeps_data(tmp_path, monkeypatch):
    data = tmp_path / "log.jsonl"
    real = textlog._read_bytes
    with locked(data) as handle:
        def deny(p: Path) -> bytes:
            if _is_lock_path(p):
                raise PermissionError(13, "denied", str(p))
            return real(p)

        monkeypatch.setattr(textlog, "_read_bytes", deny)
        assert handle.append("x") is False
        monkeypatch.undo()
    assert "lock-read-denied" in handle.problems
    assert not data.exists()


def test_denied_own_delete_is_bounded_and_reported(tmp_path, monkeypatch):
    data = tmp_path / "log.jsonl"

    def deny(p: Path) -> None:
        if _is_lock_path(p):
            raise PermissionError(13, "denied", str(p))
        p.unlink()

    start = time.monotonic()
    with locked(data) as handle:
        monkeypatch.setattr(textlog, "_unlink", deny)
    elapsed = time.monotonic() - start
    monkeypatch.undo()
    assert "lock-release-denied" in handle.problems
    assert 1.5 <= elapsed < 10
    textlog.lock_path(data).unlink()


def test_refused_takeover_keeps_the_guard_left_problem(tmp_path, monkeypatch):
    """A left-behind take-over guard is reported even when the write is refused."""
    import datetime as dt

    data = tmp_path / "log.jsonl"
    old = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=1)).isoformat()
    textlog.lock_path(data).write_text(
        json.dumps({"pid": 1, "started_utc": old, "token": "stale"}), encoding="utf-8")
    real_delete_own = textlog._delete_own

    def keep_guard(p):
        if p.name.endswith(".takeover"):
            return False
        return real_delete_own(p)

    monkeypatch.setattr(textlog, "_delete_own", keep_guard)
    result = append_line(data, "line")
    assert result.written is False
    assert "takeover-guard-left" in result.problems
    assert "guard-held" in result.problems
    assert not data.exists() or data.read_text(encoding="utf-8") == ""

def test_lock_refresh_interruption_preserves_live_lock_and_cleans_temp(tmp_path, monkeypatch):
    data = tmp_path / "history"
    with locked(data, safe_root=tmp_path) as handle:
        lock = textlog.lock_path(data)
        before = lock.read_bytes()

        def interrupt(_fd):
            raise KeyboardInterrupt

        monkeypatch.setattr(textlog.os, "fsync", interrupt)
        with pytest.raises(KeyboardInterrupt):
            textlog._rewrite(lock, b"replacement\n")
        assert lock.read_bytes() == before
        assert handle.owns()
        assert list(tmp_path.glob(f".{lock.name}.*.tmp")) == []


def test_bounded_line_reader_consumes_only_one_byte_past_source_cap(tmp_path, monkeypatch):
    data = tmp_path / "bounded.csv"
    data.write_bytes(b"x" * 100)
    consumed = 0
    with locked(data, safe_root=tmp_path) as handle:
        original_open = textlog._open

        class CountingFile:
            def __init__(self, path, mode):
                self.context = original_open(path, mode)
                self.stream = None

            def __enter__(self):
                self.stream = self.context.__enter__()
                return self

            def __exit__(self, exc_type, exc, tb):
                return self.context.__exit__(exc_type, exc, tb)

            def readline(self, limit):
                nonlocal consumed
                raw = self.stream.readline(limit)
                consumed += len(raw)
                return raw

        with monkeypatch.context() as patch:
            patch.setattr(textlog, "_open", lambda path, mode="rb": CountingFile(path, mode))
            with pytest.raises(textlog.LineLimitError):
                handle.read_lines(
                    max_record_bytes=16_384, max_source_bytes=3,
                    max_source_rows=10, max_field_bytes=4_096,
                )
    assert consumed == 4
