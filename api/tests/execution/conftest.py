from __future__ import annotations

import base64
from typing import NamedTuple
import uuid

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import pytest

from api.execution import canonical
from api.execution.commands import fingerprint, signed_bytes
from api.execution.ledger import Ledger
from api.execution.state import State, fold
from api.execution.types import Command, New

T0 = 1_800_000_000_000
RULES, OTHER = "a" * 64, "b" * 64


class Owner(NamedTuple):
    key: Ed25519PrivateKey

    def command(self, state: State, cmd: str, *, at: int = T0, **fields) -> Command:
        return Command(**({"cmd": cmd, "nonce": str(uuid.uuid4()), "issued_ms": at, "head": state.head} | fields))

    def file(self, command: Command) -> bytes:
        return canonical.text({"command": command.model_dump(), "signature": base64.b64encode(self.key.sign(signed_bytes(command))).decode()}).encode()


@pytest.fixture
def owner() -> Owner:
    return Owner(Ed25519PrivateKey.generate())


@pytest.fixture
def ledger(tmp_path):
    with Ledger(tmp_path / "state" / "exec_ledger.sqlite3") as it:
        yield it


def stop(what: str, strategy: str | None = None) -> New:
    request = str(uuid.uuid4())
    return New("stop", {"what": what, "strategy": strategy, "request_id": request, "reason": "test"}, key=f"stop:{request}")


def begin(ledger: Ledger, owner: Owner) -> State:
    ledger.append(T0, [New("started", {"commit": "abc", "owner": fingerprint(owner.key.public_key())})])
    return fold(ledger.read())
