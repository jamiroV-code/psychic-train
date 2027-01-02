"""The ledger of the order program: one file, one chain, and it only grows. What is true now is worked out from it (`state.fold`) and stands nowhere else.

Every event holds the digest of the one before. A byte that changes, a row that goes or comes between breaks the chain; then `read` refuses and the
program locks itself (`ledger-unverifiable`). One process writes."""
from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
import zlib

from pydantic import ValidationError

from api.execution import canonical
from api.execution.state import BEGINNING
from api.execution.types import BODIES, Event, New

VERSION = 1
LARGEST_BLOB = 16_000_000
_COLUMNS = "seq, t_ms, kind, key, file_sha256, body, prev, digest"
_SCHEMA = (
    """CREATE TABLE events (
      seq INTEGER PRIMARY KEY, t_ms INTEGER NOT NULL, kind TEXT NOT NULL, key TEXT UNIQUE, file_sha256 TEXT UNIQUE, body TEXT NOT NULL,
      prev TEXT NOT NULL, digest TEXT NOT NULL UNIQUE)""",
    "CREATE INDEX events_by_kind ON events (kind, seq)",
    "CREATE TABLE blobs (sha256 TEXT PRIMARY KEY, data BLOB NOT NULL) WITHOUT ROWID",
    *(f"CREATE TRIGGER {table}_no_{what.lower()} BEFORE {what} ON {table} BEGIN SELECT RAISE(ABORT, 'append-only ledger'); END"
      for table in ("events", "blobs") for what in ("UPDATE", "DELETE")),
    """CREATE TRIGGER events_in_order BEFORE INSERT ON events WHEN NEW.seq <> (SELECT coalesce(max(seq), 0) + 1 FROM events)
       BEGIN SELECT RAISE(ABORT, 'append-only ledger'); END""",
)


class LedgerBroken(RuntimeError):
    """The chain does not hold, or this is not a ledger of this version. The file stays as it is."""


class AlreadyThere(ValueError):
    """What may happen once stands in the ledger already: this order, this command, this file. Nothing of this call was written."""


class Ledger:
    def __init__(self, path: Path, *, read_only: bool = False) -> None:
        self.path, self.read_only = path, read_only
        if read_only:
            self._con = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, isolation_level=None, timeout=15)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            self._con = sqlite3.connect(path, isolation_level=None, timeout=15)
        try:
            self._prepare()
        except BaseException:
            self._con.close()
            raise

    def _prepare(self) -> None:
        try:
            version = self._con.execute("PRAGMA user_version").fetchone()[0]
            if version == 0 and not self.read_only:
                with self._writing():
                    if self._con.execute("SELECT count(*) FROM sqlite_master").fetchone()[0]:
                        raise LedgerBroken("a file with tables and without a version")
                    for statement in _SCHEMA:
                        self._con.execute(statement)
                    self._con.execute(f"PRAGMA user_version = {VERSION}")
            elif version != VERSION:
                raise LedgerBroken(f"version {version}, this program knows {VERSION}")
            if not self.read_only:
                self._con.execute("PRAGMA journal_mode=WAL")
                self._con.execute("PRAGMA synchronous=FULL")         # what was written is on the disk before an order leaves
                self._con.execute("PRAGMA recursive_triggers=ON")    # else a REPLACE removes a row without a word
        except sqlite3.DatabaseError as e:
            raise LedgerBroken("this is not a ledger") from e

    def close(self) -> None:
        self._con.close()

    def __enter__(self) -> Ledger:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    @contextmanager
    def _writing(self) -> Iterator[None]:
        self._con.execute("BEGIN IMMEDIATE")
        try:
            yield
            self._con.execute("COMMIT")
        except BaseException:
            if self._con.in_transaction:
                self._con.execute("ROLLBACK")
            raise

    def append(self, t_ms: int, new: Sequence[New], blobs: Sequence[bytes] = ()) -> list[Event]:
        """All of them or none, on the disk when this returns. `blobs`: the exact inputs of a decision, which an event names by digest."""
        if type(t_ms) is not int:
            raise ValueError("the moment is not a whole number")
        rows = []
        for n in new:
            if not all(x is None or type(x) is str for x in (n.key, n.file_sha256)):
                raise ValueError("a key that is not a text")               # the store would change it, and then it is not what was written
            if n.kind not in BODIES:
                raise ValueError(f"unknown kind of event: {n.kind}")
            try:
                rows.append((n, BODIES[n.kind].model_validate(n.body).model_dump()))
            except ValidationError as e:
                raise ValueError(f"an event of kind {n.kind} that is not whole: {e.errors()[0]['msg']}") from e
        out: list[Event] = []
        with self._writing():
            last = self._con.execute("SELECT seq, t_ms, digest FROM events ORDER BY seq DESC LIMIT 1").fetchone() or (0, 0, BEGINNING)
            if t_ms < last[1]:
                t_ms = last[1]                                       # a clock that was put back does not turn the order around
            seq, prev = last[0], last[2]
            for blob in blobs:
                if len(blob) > LARGEST_BLOB:
                    raise ValueError("inputs that are too large for the ledger")
                self._con.execute("INSERT INTO blobs VALUES (?, ?) ON CONFLICT DO NOTHING", (canonical.sha256(blob), zlib.compress(blob, 6)))
            for n, body in rows:
                seq += 1
                e = Event(seq, t_ms, n.kind, n.key, n.file_sha256, body, prev, _digest(seq, t_ms, n.kind, n.key, n.file_sha256, body, prev))
                try:
                    self._con.execute(f"INSERT INTO events ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (*e[:5], canonical.text(body), prev, e.digest))
                except sqlite3.IntegrityError as error:
                    if "events.key" in str(error) or "events.file_sha256" in str(error):
                        raise AlreadyThere(n.key or n.file_sha256 or "") from error
                    raise
                out.append(e)
                prev = e.digest
        return out

    def has(self, key: str) -> bool:
        return self._con.execute("SELECT 1 FROM events WHERE key = ?", (key,)).fetchone() is not None

    def has_file(self, file_sha256: str) -> bool:
        return self._con.execute("SELECT 1 FROM events WHERE file_sha256 = ?", (file_sha256,)).fetchone() is not None

    def blob(self, sha256: str) -> bytes:
        row = self._con.execute("SELECT data FROM blobs WHERE sha256 = ?", (sha256,)).fetchone()
        try:
            data = zlib.decompressobj().decompress(row[0], LARGEST_BLOB + 1) if row else None
        except (zlib.error, TypeError) as e:
            raise LedgerBroken("inputs that cannot be read") from e
        if data is None or canonical.sha256(data) != sha256:
            raise LedgerBroken("inputs that are gone or changed")
        return data

    def read(self) -> Iterator[Event]:
        """Every event from the first on, each held against the one before it."""
        seq, prev = 0, BEGINNING
        try:
            for row in self._con.execute(f"SELECT {_COLUMNS} FROM events ORDER BY seq"):
                body = json.loads(row[5])
                e = Event(*row[:5], body, *row[6:])
                if e.seq != seq + 1 or e.prev != prev or e.digest != _digest(*e[:7]) or canonical.text(body) != row[5]:
                    raise LedgerBroken(f"event {seq + 1} is not what was written")
                seq, prev = e.seq, e.digest
                yield e
        except (sqlite3.DatabaseError, ValueError, TypeError) as error:
            raise LedgerBroken(f"event {seq + 1} cannot be read") from error


def _digest(seq: int, t_ms: int, kind: str, key: str | None, file_sha256: str | None, body: dict, prev: str) -> str:
    return canonical.digest([seq, t_ms, kind, key, file_sha256, body, prev])
