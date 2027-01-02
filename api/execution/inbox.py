"""The folder where the site puts a request to stop, and the owner a signed command. Read once a second, oldest first; written in the ledger, then removed.

Whoever can write here can write much, so nothing here grows without an end: so many files a second, so many bytes each, and so many useless ones a day in the
ledger. What has a good signature, and what stops, is always read."""
from __future__ import annotations

from collections.abc import Callable
import os
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from api.execution import canonical
from api.execution.commands import LARGEST, nonce_of, read
from api.execution.ledger import AlreadyThere, Ledger
from api.execution.state import State
from api.execution.types import Event, New

A_SECOND, USELESS_A_DAY, STOPS_A_DAY = 20, 200, 200
DAY = 86_400_000


class Inbox:
    def __init__(self, folder: Path, owner: Ed25519PublicKey) -> None:
        self.folder, self.owner = folder, owner
        self._read: set[str] = set()                                 # files that could not be removed
        self._day, self._useless, self._stops = -1, 0, 0

    def take(self, ledger: Ledger, state: Callable[[], State], now_ms: int, done: Callable[[list[Event]], None], *, more: Callable[[New], tuple[New, tuple[bytes, ...]]]) -> int:
        """`more`: what a good command needs beside itself (a rule set that is approved), or why it cannot be carried out. Gives the number of files."""
        if now_ms // DAY != self._day:
            self._day, self._useless, self._stops = now_ms // DAY, 0, 0
        n = 0
        for path in self._oldest():
            n += 1
            try:
                with path.open("rb") as f:
                    raw = f.read(LARGEST + 1)
            except OSError:
                continue
            sha = canonical.sha256(raw)
            if sha not in self._read and not ledger.has_file(sha):
                self._one(ledger, state(), now_ms, raw, done, more)
            try:
                path.unlink()
            except OSError:                                          # Windows, or somebody still writes: it is read, and not again
                self._read.add(sha)
        return n

    def _one(self, ledger: Ledger, state: State, now_ms: int, raw: bytes, done, more) -> None:
        nonce = nonce_of(raw)
        new, blobs = read(raw, state, now_ms=now_ms, owner=self.owner, used=nonce is not None and ledger.has(f"command:{nonce}")), ()
        if new.kind == "commanded" and new.body["refused"] is None:
            new, blobs = more(new)
        if new.kind == "file_refused":
            self._useless += 1
            if self._useless > USELESS_A_DAY:
                return
        if new.kind == "stop":
            self._stops += 1
            if self._stops > STOPS_A_DAY and new.body["what"] != "stop_all":                       # a pause that is asked 200 times a day stands already
                return
        try:
            done(ledger.append(now_ms, [new], blobs))
        except AlreadyThere:
            pass

    def _oldest(self) -> list[Path]:
        try:
            with os.scandir(self.folder) as files:
                found = [(e.stat(follow_symlinks=False).st_mtime_ns, e.name) for e in files if e.is_file(follow_symlinks=False) and e.name.endswith(".json")]
        except FileNotFoundError:
            return []
        return [self.folder / name for _, name in sorted(found)[:A_SECOND]]
