"""Files that come from outside: a command with the owner's signature, or a request to stop, which needs none. Everything else does nothing, and is
written down. This module can check a signature and cannot make one."""
from __future__ import annotations

import base64
import binascii
import json
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from pydantic import ValidationError

from api.execution import canonical
from api.execution.state import State, refusal
from api.execution.types import Command, New, Stop

LIVES_MS, EARLY_MS = 300_000, 30_000                                 # a command counts five minutes; a clock may be half a minute off
LARGEST = 4_096
SIGNED_AS = b"mysite-exec/command/v1\n"                              # so that a signature for something else is never a command


def fingerprint(key: Ed25519PublicKey) -> str:
    return canonical.sha256(key.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw))


def public_key(pem: bytes) -> Ed25519PublicKey:
    key = serialization.load_pem_public_key(pem)
    if not isinstance(key, Ed25519PublicKey):
        raise ValueError("the owner's key is an Ed25519 key")
    return key


def signed_bytes(command: Command) -> bytes:
    return SIGNED_AS + canonical.text(command.model_dump()).encode("ascii")


def _once(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    if len({k for k, _ in pairs}) != len(pairs):
        raise ValueError("a name twice")
    return dict(pairs)


def read(raw: bytes, state: State, *, now_ms: int, owner: Ed25519PublicKey, used: bool = False) -> New:
    """The event that this file becomes. `used`: a command with this nonce stands in the ledger already (the ledger knows)."""
    sha = canonical.sha256(raw)

    def nothing(why: str) -> New:
        return New("file_refused", {"why": why}, file_sha256=sha)

    if len(raw) > LARGEST:
        return nothing("file-too-large")
    try:
        got = json.loads(raw, object_pairs_hook=_once)
    except (ValueError, RecursionError):
        return nothing("not-readable")
    if not isinstance(got, dict):
        return nothing("not-readable")
    if set(got) == {"stop"}:
        try:
            stop = Stop.model_validate(got["stop"])
        except ValidationError:
            return nothing("not-a-stop-request")
        if stop.what == "stop_all" and stop.strategy is not None:
            return nothing("not-a-stop-request")
        return New("stop", stop.model_dump(), key=f"stop:{stop.request_id}", file_sha256=sha)
    if set(got) != {"command", "signature"}:
        return nothing("not-signed")
    try:
        command = Command.model_validate(got["command"])
    except ValidationError:
        return nothing("unknown-command")
    try:
        owner.verify(base64.b64decode(got["signature"], validate=True), signed_bytes(command))
    except (InvalidSignature, binascii.Error, TypeError, ValueError):
        return nothing("bad-signature")
    if used:
        return nothing("used-before")
    too_old = not -EARLY_MS <= now_ms - command.issued_ms <= LIVES_MS
    why = "too-late" if too_old else refusal(state, command)
    return New("commanded", {"command": command.model_dump(), "refused": why}, key=f"command:{command.nonce}", file_sha256=sha)


def nonce_of(raw: bytes) -> str | None:
    """Only to ask the ledger whether it was used; nothing is believed here."""
    if len(raw) > LARGEST:
        return None
    try:
        return str(json.loads(raw)["command"]["nonce"])
    except (ValueError, KeyError, TypeError, RecursionError):
        return None
