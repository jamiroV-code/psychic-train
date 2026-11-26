"""Offline confirmation history behavior; all records are constructed at runtime."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from api.data.perp import confirmation_log as log, textlog


@pytest.fixture
def history(tmp_path, monkeypatch):
    path = tmp_path / "owner-history" / "history.jsonl"
    path.parent.mkdir()
    monkeypatch.setenv("SCREENER_PERP_LOG_PATH", str(path))
    return path


def event(kind="confirm", version="one", **changes):
    value = dict(event=kind, model_id="synthetic", model_name="Synthetic", model_version=version)
    if kind in {"confirm", "reject"}:
        value.update(reading="neutral", data_day="2020-01-02")
    value.update(changes)
    return value


def add(value=None, callback=lambda state: None):
    return log.append(value or event(), check_current=callback)


def encoded(record, **changes):
    record = dict(record, **changes)
    record.pop("hash", None)
    body = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    record["hash"] = hashlib.sha256(body.encode()).hexdigest()
    return json.dumps(record, ensure_ascii=False).encode()


def preserved(path, operation):
    before = path.read_bytes() if path.exists() else b""
    try:
        return operation()
    finally:
        assert (path.read_bytes() if path.exists() else b"").startswith(before)
        assert set(path.parent.iterdir()) <= {path, textlog.lock_path(path)}


def test_append_read_raw_previous_hash(history):
    first = preserved(history, add).record
    raw = encoded(first) + b"  "
    history.write_bytes(raw + b"\n")
    second = preserved(history, lambda: add(event("approve"))).record
    assert second["seq"] == 2
    assert second["prev"] == hashlib.sha256(raw).hexdigest()
    state = preserved(history, log.read)
    assert state.status == "ok" and len(state.records) == 2
    assert state.last_hash == hashlib.sha256(history.read_bytes().splitlines()[-1]).hexdigest()


@pytest.mark.parametrize("change", [{"seq": 0}, {"seq": True}, {"seq": 1}, {"prev": "f" * 64}, {"extra": "bad"}, {"hash": "f" * 64}, {"ts_utc": "2020-01-01"}])
def test_invalid_chain_fail_closed(history, change):
    add()
    prefix = history.read_bytes()
    second = add(event("approve")).record
    raw = encoded(second, **{k: v for k, v in change.items() if k != "hash"})
    if "hash" in change:
        obj = json.loads(raw)
        obj["hash"] = change["hash"]
        raw = json.dumps(obj).encode()
    history.write_bytes(prefix + raw + b"\n")
    assert preserved(history, log.read).status == "unreadable"
    with pytest.raises(log.LogUnreadableError):
        preserved(history, add)


@pytest.mark.parametrize("complete", [False, True])
def test_tail_never_revived(history, complete):
    first = add().record
    raw = encoded(first, seq=2, prev=hashlib.sha256(history.read_bytes().splitlines()[0]).hexdigest())
    with history.open("ab") as stream:
        stream.write(raw if complete else raw[:20])
    state = preserved(history, log.read)
    assert len(state.records) == 1 and state.torn_tail == 1
    preserved(history, lambda: add(event("approve")))
    assert b" !TORN\n" in history.read_bytes()
    state = preserved(history, log.read)
    assert len(state.records) == 2 and state.torn_tail == 1


@pytest.mark.parametrize("broken", [False, True])
def test_interior_fragment(history, broken):
    add()
    prefix = history.read_bytes()
    second = add(event("approve")).record
    if broken:
        second["prev"] = "f" * 64
    history.write_bytes(prefix + b"fragment !TORN\n" + encoded(second) + b"\n")
    state = preserved(history, log.read)
    assert state.status == ("unreadable" if broken else "ok")
    assert state.torn_tail == 1


def test_thread_repeat_race(history):
    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(lambda _: add(), range(20)))
    assert sum(result.appended for result in results) == 1
    assert len(log.read().records) == 1


def test_callback_inside_one_lock_before_repeat(history, monkeypatch):
    original = textlog.locked
    calls = []
    def locked(path, **kwargs):
        calls.append(kwargs)
        return original(path, **kwargs)
    monkeypatch.setattr(textlog, "locked", locked)
    add()
    def mismatch(state):
        assert textlog.lock_path(history).exists()
        assert len(state.records) == 1
        raise ValueError("suggestion changed")
    with pytest.raises(ValueError, match="suggestion changed"):
        preserved(history, lambda: add(callback=mismatch))
    assert calls == [dict(wait_seconds=2, takeover=False, torn_suffix=" !TORN")] * 2


def test_repeat_families_and_version(history):
    assert add().appended
    assert add(event("approve")).appended
    assert not preserved(history, add).appended
    assert not add(event("approve")).appended
    assert add(event("reject")).appended
    assert add().appended
    assert add(event("withdraw")).appended
    assert add(event("approve")).appended
    assert add(event("approve", "two")).appended
    assert len(log.read().records) == 7


@pytest.mark.parametrize("operation,reason", [("read", "lock-read-denied"), ("create", "lock-create-denied"), ("delete", "lock-release-denied")])
def test_lock_denials(history, monkeypatch, operation, reason):
    add()
    monkeypatch.setattr(textlog, "ACQUIRE_DENIAL_RETRY_SECONDS", 0)
    monkeypatch.setattr(textlog, "OWN_DELETE_RETRY_SECONDS", 0)
    original_open, original_unlink = textlog._open, textlog._unlink
    if operation == "read":
        textlog.lock_path(history).write_text("held", encoding="utf-8")
    def opening(path, mode):
        if path == textlog.lock_path(history) and ((operation == "read" and mode == "rb") or (operation == "create" and mode == "xb")):
            raise PermissionError("synthetic")
        return original_open(path, mode)
    def unlinking(path):
        if operation == "delete" and path == textlog.lock_path(history):
            raise PermissionError("synthetic")
        return original_unlink(path)
    monkeypatch.setattr(textlog, "_open", opening)
    monkeypatch.setattr(textlog, "_unlink", unlinking)
    with pytest.raises(log.LogLockError) as caught:
        preserved(history, log.read)
    assert caught.value.reason == reason


def test_data_read_write_denials(history, monkeypatch):
    add()
    original = textlog._open
    mode_to_deny = "rb"
    def opening(path, mode):
        if path == history and mode == mode_to_deny:
            raise PermissionError("synthetic")
        return original(path, mode)
    monkeypatch.setattr(textlog, "_open", opening)
    assert preserved(history, log.read).status == "unreadable"
    with pytest.raises(log.LogUnreadableError):
        preserved(history, add)
    mode_to_deny = "ab"
    with pytest.raises(log.LogWriteError):
        preserved(history, lambda: add(event("approve")))


def test_verify_and_call_time_path(history, tmp_path, monkeypatch, capsys):
    assert log.read().status == "empty"
    add()
    preserved(history, lambda: log.main(["--verify"]))
    assert "status=ok" in capsys.readouterr().out
    with history.open("ab") as stream:
        stream.write(b"{}\n")
    assert preserved(history, lambda: log.main(["--verify"])) == 1
    assert "manual" in capsys.readouterr().out.lower()
    other = tmp_path / "other.jsonl"
    monkeypatch.setenv("SCREENER_PERP_LOG_PATH", str(other))
    assert log.log_path() == other
    assert log.read().status == "empty"


def test_physical_lines_and_literal_replacement_character(history):
    first = add(event(model_name="Synthetic \ufffd")).record
    prefix = history.read_bytes()
    assert log.read().records[0]["model_name"] == first["model_name"]
    with history.open("ab") as stream:
        stream.write(b"\nfragment\n{}\n")
    state = preserved(history, log.read)
    assert state.status == "unreadable"
    assert state.bad_line == 4
    assert state.torn_tail == 2
    assert history.read_bytes().startswith(prefix)


def test_invalid_utf8_fragment_and_cr_raw_link(history):
    add()
    original = history.read_bytes().removesuffix(b"\n") + b"\r"
    history.write_bytes(original + b"\n")
    result = add(event("approve"))
    assert result.record["prev"] == hashlib.sha256(original).hexdigest()
    valid = history.read_bytes()
    first, second = valid.split(b"\n")[:2]
    history.write_bytes(first + b"\n\xff !TORN\n" + second + b"\n")
    state = preserved(history, log.read)
    assert state.status == "ok" and state.torn_tail == 1
    assert len(state.records) == 2


@pytest.mark.parametrize("tail", [b"first fragment\nsecond fragment\n", b"first fragment\nsecond fragment"])
def test_unlinked_trailing_fragments_are_not_silently_discarded(history, tail):
    add()
    with history.open("ab") as stream:
        stream.write(tail)
    before = history.read_bytes()
    state = log.read()
    assert state.status == "unreadable" and state.bad_line == 2
    with pytest.raises(log.LogUnreadableError):
        add(event("approve"))
    assert history.read_bytes() == before


def test_killed_confirmation_append_preserves_history_until_manual_scratch_unlock(history, tmp_path):
    add()
    marker = tmp_path / "child-ready"
    child = """
import os,sys,time
from pathlib import Path
from api.data.perp import confirmation_log as log, textlog
marker=Path(sys.argv[1])
def interrupted(self,line,**kwargs):
    raw=(line+"\\n").encode("utf-8")
    with self._path.open("ab") as stream:
        stream.write(raw[:len(raw)//2]); stream.flush(); os.fsync(stream.fileno())
    marker.write_text("ready")
    time.sleep(60)
textlog.Handle.append=interrupted
log.append(dict(event="approve",model_id="synthetic",model_name="Synthetic",model_version="one"),
           check_current=lambda state: None)
"""
    process = subprocess.Popen(
        [sys.executable, "-B", "-c", child, str(marker)],
        cwd=Path(__file__).resolve().parents[3],
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
    )
    try:
        deadline = time.monotonic() + 10
        while not marker.exists():
            if process.poll() is not None:
                pytest.fail(process.stderr.read())
            if time.monotonic() >= deadline:
                pytest.fail("child never reached its interrupted append")
            time.sleep(0.02)
        process.kill()
        process.wait(timeout=5)
        before = history.read_bytes()
        with pytest.raises(log.LogLockError) as caught:
            log.read()
        assert caught.value.reason == "lock-present"
        assert history.read_bytes() == before
        textlog.lock_path(history).unlink()
        assert log.read().torn_tail == 1
        assert add(event("approve")).appended
        assert history.read_bytes().startswith(before)
        state = log.read()
        assert state.status == "ok" and len(state.records) == 2 and state.torn_tail == 1
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=5)
        process.stderr.close()
        marker.unlink(missing_ok=True)


@pytest.mark.parametrize("fragment", [b"\xff", b"\xe2\x82"])
def test_invalid_utf8_unterminated_tail_keeps_valid_history_readable(history, fragment):
    add()
    with history.open("ab") as stream:
        stream.write(b'{"model_name":"' + fragment)
    before = history.read_bytes()
    state = log.read()
    assert state.status == "ok" and len(state.records) == 1 and state.torn_tail == 1
    assert log.main(["--verify"]) == 0
    assert history.read_bytes() == before
    assert add(event("approve")).appended
    state = log.read()
    assert state.status == "ok" and len(state.records) == 2 and state.torn_tail == 1
    assert history.read_bytes().startswith(before)
