"""X2: the ledger only grows, a changed byte is seen, and what may happen once happens once."""
from __future__ import annotations

import sqlite3
import subprocess
import sys
import time

import pytest

from api.execution import canonical
from api.execution.ledger import AlreadyThere, Ledger, LedgerBroken
from api.execution.state import fold
from api.execution.types import New
from api.tests.execution.conftest import OTHER, T0, begin, stop
from api.tests.tooling_guards._common import REPO_ROOT


def _raw(ledger: Ledger, *statements: str) -> None:
    """As somebody with another program would: without our triggers."""
    with sqlite3.connect(ledger.path) as con:
        for (name,) in con.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'").fetchall():
            con.execute(f"DROP TRIGGER {name}")
        for s in statements:
            con.execute(s)


def test_what_goes_in_comes_out_in_order(ledger, owner):
    begin(ledger, owner)
    got = ledger.append(T0 + 5, [stop("pause", "trend_legs"), New("throttled", {"code": "feed-old"})])
    all_ = list(ledger.read())
    assert all_[1:] == got and [e.seq for e in all_] == [1, 2, 3] and got[1].prev == got[0].digest and got[1].body == {"code": "feed-old", "about": None}


def test_a_clock_that_was_put_back_does_not_turn_the_order_around(ledger):
    ledger.append(T0, [New("locked", {"code": "x"})])
    assert ledger.append(T0 - 60_000, [New("locked", {"code": "y"})])[0].t_ms == T0


@pytest.mark.parametrize("statement", ["UPDATE events SET t_ms = 1", "DELETE FROM events", "UPDATE blobs SET data = x'00'", "DELETE FROM blobs",
                                       "REPLACE INTO events SELECT * FROM events WHERE seq = 1", "INSERT INTO events SELECT 9, t_ms, kind, NULL, NULL, body, prev, 'x' FROM events"])
def test_nothing_is_changed_or_removed(ledger, statement):
    ledger.append(T0, [New("locked", {"code": "x"})], blobs=[b"inputs"])
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        ledger._con.execute(statement)
    assert len(list(ledger.read())) == 1


@pytest.mark.parametrize("statement", [
    "UPDATE events SET t_ms = t_ms + 1 WHERE seq = 2", "UPDATE events SET body = replace(body, 'feed-old', 'feed-odd') WHERE seq = 2", "DELETE FROM events WHERE seq = 2",
    "UPDATE events SET key = 'k' WHERE seq = 3", "UPDATE events SET body = '{' WHERE seq = 1", "UPDATE events SET body = replace(body, ':', ': ') WHERE seq = 2",
    "UPDATE events SET seq = 9 WHERE seq = 3", "UPDATE events SET digest = 'f' WHERE seq = 3"])
def test_one_changed_byte_is_seen(ledger, statement):
    for code in ("feed-a", "feed-old", "feed-c"):
        ledger.append(T0, [New("throttled", {"code": code})])
    _raw(ledger, statement)
    with pytest.raises(LedgerBroken):
        list(ledger.read())


def test_a_whole_new_history_has_another_last_digest(ledger, tmp_path):
    """A chain cannot show that somebody wrote all of it again. Its last digest can, and that leaves the machine every day (D16)."""
    with Ledger(tmp_path / "other.sqlite3") as other:
        a, b = (x.append(T0, [New("throttled", {"code": c})])[0].digest for x, c in ((ledger, "real"), (other, "made-up")))
        assert list(other.read()) and a != b


def test_all_or_none_and_once(ledger):
    once = stop("stop_all")
    ledger.append(T0, [once])
    with pytest.raises(AlreadyThere):
        ledger.append(T0, [New("throttled", {"code": "feed-old"}), once])
    with pytest.raises(AlreadyThere):
        ledger.append(T0, [New("file_refused", {"why": "x"}, file_sha256=OTHER), New("file_refused", {"why": "x"}, file_sha256=OTHER)])
    assert len(list(ledger.read())) == 1 and ledger.has(once.key) and not ledger.has_file(OTHER)


@pytest.mark.parametrize("new", [New("buy", {}), New("locked", {}), New("locked", {"code": "x", "more": 1}), New("locked", {"code": 5}), New("throttled", {"code": "A B"}),
                                 New("stop", {"what": "arm", "strategy": None, "request_id": "x", "reason": ""})])
def test_only_what_has_a_form_is_written(ledger, new):
    with pytest.raises(ValueError):
        ledger.append(T0, [New("locked", {"code": "first"}), new])
    assert not list(ledger.read())


def test_inputs_are_kept_once_and_looked_at_again(ledger):
    data = canonical.text({"prices": list(range(1000))}).encode()
    ledger.append(T0, [New("locked", {"code": "x"})], blobs=[data, data])
    ledger.append(T0, [New("locked", {"code": "y"})], blobs=[data])
    assert ledger.blob(canonical.sha256(data)) == data
    with pytest.raises(LedgerBroken):
        ledger.blob(OTHER)
    _raw(ledger, "UPDATE blobs SET data = x'789c030000000001'")
    with pytest.raises(LedgerBroken):
        ledger.blob(canonical.sha256(data))


def test_another_version_or_another_file_is_left_alone(tmp_path):
    for name, statements in (("newer", ["PRAGMA user_version = 2"]), ("tables", ["CREATE TABLE t (x)"])):
        path = tmp_path / name
        with sqlite3.connect(path) as con:
            for s in statements:
                con.execute(s)
        before = path.read_bytes()
        with pytest.raises(LedgerBroken):
            Ledger(path)
        assert path.read_bytes() == before
    (tmp_path / "text").write_bytes(b"this is no database at all, only words" * 40)
    with pytest.raises(LedgerBroken):
        Ledger(tmp_path / "text")


def test_reading_alone_writes_nothing(ledger):
    ledger.append(T0, [New("locked", {"code": "x"})])
    with Ledger(ledger.path, read_only=True) as look:
        assert len(list(look.read())) == 1
        with pytest.raises(sqlite3.OperationalError):
            look.append(T0, [New("locked", {"code": "y"})])


DIES = """
import os, sys
from pathlib import Path
from api.execution.ledger import Ledger
from api.execution.types import New
ledger = Ledger(Path(sys.argv[1]))
ledger.append(1, [New("throttled", {"code": "first"})])
if sys.argv[2] == "before":
    real = ledger._con
    class Dying:
        def __getattr__(self, name): return getattr(real, name)
        def execute(self, sql, *a):
            if sql == "COMMIT": os._exit(9)
            return real.execute(sql, *a)
    ledger._con = Dying()
ledger.append(2, [New("throttled", {"code": "second"}), New("throttled", {"code": "third"})])
os._exit(9)
"""


@pytest.mark.parametrize(("when", "there"), [("before", 1), ("after", 3)])
def test_a_program_that_dies_leaves_all_of_it_or_nothing(tmp_path, when, there):
    path = tmp_path / "l.sqlite3"
    done = subprocess.run([sys.executable, "-c", DIES, str(path), when], cwd=REPO_ROOT, capture_output=True, text=True, timeout=120)
    assert done.returncode == 9, done.stderr
    with Ledger(path) as ledger:
        assert len(list(ledger.read())) == there
        ledger.append(3, [New("eased", {"code": "first"})])
        assert fold(ledger.read()).seq == there + 1


@pytest.mark.timing
def test_a_hundred_thousand_events(ledger):
    for k in range(20):
        ledger.append(T0 + k, [New("throttled" if i % 2 else "eased", {"code": f"feed-{i % 50}"}) for i in range(5_000)])
    events = list(ledger.read())
    t = time.perf_counter()
    state = fold(events)
    assert time.perf_counter() - t < 2.0 and state.seq == 100_000


@pytest.mark.parametrize(("t_ms", "new"), [(1000.0, {}), (True, {}), (1000, {"key": 123}), (1000, {"file_sha256": 123})])
def test_what_the_store_would_change_is_not_written(ledger, t_ms, new):
    with pytest.raises(ValueError):
        ledger.append(t_ms, [New("file_refused", {"why": "x"}, **new)])
    assert list(ledger.read()) == []
