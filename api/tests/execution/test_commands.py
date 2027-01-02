"""X3: what comes from outside. A signature is needed for everything but stopping."""
from __future__ import annotations

import base64
import json
import os
import uuid

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import pytest

from api.execution import canonical, owner_cli
from api.execution.commands import LARGEST, fingerprint, nonce_of, public_key, read
from api.execution.ledger import AlreadyThere
from api.execution.state import State, fold
from api.tests.execution.conftest import RULES, T0, Owner, begin

READY = State(rules=((RULES, 1),), head="d" * 64)


def reading(raw, owner, state=READY, now=T0, used=False):
    return read(raw, state, now_ms=now, owner=owner.key.public_key(), used=used)


def test_a_good_command_is_carried_out_once(ledger, owner):
    state = begin(ledger, owner)
    raw = owner.file(owner.command(state, "approve_rules", target=RULES))
    new = reading(raw, owner, state)
    assert new.kind == "commanded" and new.body["refused"] is None
    ledger.append(T0, [new])
    with pytest.raises(AlreadyThere):                                # the same file, when removing it failed
        ledger.append(T0, [new])
    state = fold(ledger.read())
    assert state.rules == ((RULES, T0),)
    again = raw + b" "                                               # the same command in another file
    assert ledger.has(f"command:{nonce_of(again)}") and reading(again, owner, state, used=True).body == {"why": "used-before"}


@pytest.mark.parametrize(("later", "why"), [(0, None), (300_000, None), (300_001, "too-late"), (-30_000, None), (-30_001, "too-late")])
def test_a_command_counts_five_minutes(owner, later, why):
    raw = owner.file(owner.command(READY, "arm", target=RULES, mode="dry_run"))
    assert reading(raw, owner, now=T0 + later).body["refused"] == why


def test_a_signature_of_somebody_else_or_for_something_else(owner):
    c = owner.command(READY, "arm", target=RULES, mode="dry_run")
    good = json.loads(owner.file(c))
    plain = base64.b64encode(owner.key.sign(canonical.text(c.model_dump()).encode())).decode()      # signed without saying what for
    for bad in (json.loads(Owner(Ed25519PrivateKey.generate()).file(c)), good | {"signature": plain}, good | {"signature": "!"}, good | {"signature": None}, good | {"signature": ""},
                good | {"command": good["command"] | {"mode": None}}, good | {"command": good["command"] | {"target": "c" * 64}}):
        new = reading(json.dumps(bad).encode(), owner)
        assert new.body == {"why": "bad-signature"} and new.key is None                            # so nobody can use up a nonce of the owner


@pytest.mark.parametrize("raw", [
    b"", b"{", b"[]", b"5", b'"arm"', b"\xff\xfe", b"[" * 3000, b'{"stop":{}}', b'{"stop":{"what":"arm"}}', b'{"command":{"cmd":"arm"}}', b'{"cmd":"arm"}', b"{}",
    b'{"command":{"cmd":"buy"},"signature":"x"}', b" " * (LARGEST + 1), b'{"stop":1,"stop":2}', b'{"stop":{"what":"pause"},"command":{}}',
])
def test_anything_else_does_nothing(owner, raw):
    new = reading(raw, owner)
    assert new.kind == "file_refused" and new.key is None and new.file_sha256 == canonical.sha256(raw)


@pytest.mark.parametrize(("what", "strategy", "good"), [
    ("pause", None, True), ("pause", "trend_legs", True), ("close_and_pause", "trend_legs", True), ("close_and_pause", None, True), ("stop_all", None, True),
    ("stop_all", "trend_legs", False), ("resume_strategy", None, False), ("arm", None, False), ("pause", "../x", False)])
def test_without_a_signature_only_stopping(owner, what, strategy, good):
    ask = {"what": what, "strategy": strategy, "request_id": str(uuid.uuid4()), "reason": "x"}
    assert reading(json.dumps({"stop": ask}).encode(), owner).kind == ("stop" if good else "file_refused")
    for more in ({"signature": "x"}, {"limits": {}}):
        assert reading(json.dumps({"stop": ask} | more).encode(), owner).kind == "file_refused"
        assert reading(json.dumps({"stop": ask | more}).encode(), owner).kind == "file_refused"


# ---------------------------------------------------------------- the owner's tool

def test_the_key_of_the_owner(tmp_path, capsys, monkeypatch):
    home, word = tmp_path / "usb", "a long enough word"
    print_ = owner_cli.keygen(home, word)
    pem = (home / "owner.pem").read_bytes()
    assert b"ENCRYPTED" in pem and word.encode() not in pem and print_ == fingerprint(public_key((home / "owner.pub.pem").read_bytes()))
    if os.name == "posix":
        assert (home / "owner.pem").stat().st_mode & 0o077 == 0
    with pytest.raises(SystemExit, match="exists already"):
        owner_cli.keygen(home, word)
    monkeypatch.setattr(owner_cli.getpass, "getpass", lambda _: word)
    monkeypatch.setattr(owner_cli.time, "time_ns", lambda: T0 * 1_000_000)
    assert owner_cli.main(["sign", "arm", "--key", str(home / "owner.pem"), "--head", READY.head, "--target", RULES, "--mode", "dry_run", "--out", str(tmp_path)]) == 0
    [file] = tmp_path.glob("command-*.json")
    got = read(file.read_bytes(), READY, now_ms=T0, owner=public_key((home / "owner.pub.pem").read_bytes()))
    assert got.body["refused"] is None and "Switch the order program on (dry_run)" in capsys.readouterr().out
    assert owner_cli.main(["show", str(file)]) == 0 and RULES in capsys.readouterr().out
    monkeypatch.setattr(owner_cli.getpass, "getpass", lambda _: "not the same word")
    with pytest.raises(SystemExit, match="NOT DONE"):
        owner_cli.main(["sign", "disarm", "--key", str(home / "owner.pem"), "--head", READY.head, "--out", str(tmp_path)])


def test_a_key_never_stands_with_the_site(tmp_path, monkeypatch):
    monkeypatch.setenv("SCREENER_DATA_ROOT", str(tmp_path / "data"))
    for folder in (tmp_path / "data" / "state", owner_cli.REPO / "api"):
        with pytest.raises(SystemExit, match="may not stand"):
            owner_cli.keygen(folder, "a long enough word")
    with pytest.raises(SystemExit, match="characters"):
        owner_cli.keygen(tmp_path / "usb", "short")
    assert not (tmp_path / "usb").exists()


def test_every_command_has_its_words():
    from typing import get_args

    from api.execution.types import Cmd
    assert set(owner_cli.WORDS) == set(get_args(Cmd))
