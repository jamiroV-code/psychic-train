"""The owner's own tool: make the key, sign a command, read a command back. It runs where the owner is, and the order program never loads it.

    python -m api.execution.owner_cli keygen --out E:/my-key
    python -m api.execution.owner_cli sign arm --key E:/my-key/owner.pem --head <digest> --target <digest> --mode dry_run --out <folder>
    python -m api.execution.owner_cli show <file>"""
from __future__ import annotations

import argparse
import base64
import getpass
import json
import os
from pathlib import Path
import sys
import time
import uuid

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pydantic import ValidationError

from api.execution import canonical
from api.execution.commands import fingerprint, signed_bytes
from api.execution.types import Command

REPO = Path(__file__).resolve().parents[2]
SHORTEST = 12
WORDS = {
    "approve_rules": "Approve the rule set {target}. What gives more room counts after 24 hours, what gives less at once.",
    "arm": "Switch the order program on ({mode}), under the rule set {target}.",
    "disarm": "Switch the order program off. Open positions keep their stops at the exchange.",
    "reset": "Open the program again after the lock {target}. It stays switched off until you arm it.",
    "start_strategy": "Let the strategy {strategy} trade by itself from now on.",
    "resume_strategy": "Let {strategy} go on after a pause.",
    "ack_replay_mismatch": "I have looked at the difference {target} of the daily check.",
}


class Wrong(SystemExit):
    def __init__(self, why: str) -> None:
        super().__init__(f"NOT DONE: {why}")


def _new(path: Path, data: bytes) -> None:
    """Only for the owner, and never over a file that is there."""
    try:
        handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as e:
        raise Wrong(f"{path} exists already") from e
    with os.fdopen(handle, "wb") as f:
        f.write(data)


def _far_away(folder: Path) -> None:
    roots = [REPO, *(Path(v) for name in ("SCREENER_DATA_ROOT", "SCREENER_CACHE_ROOT") if (v := os.environ.get(name)))]
    if any(folder.resolve().is_relative_to(root.resolve()) for root in roots):
        raise Wrong("the key may not stand with the code or the data of the site")


def keygen(folder: Path, passphrase: str) -> str:
    _far_away(folder)
    if len(passphrase) < SHORTEST:
        raise Wrong(f"the passphrase has at least {SHORTEST} characters")
    folder.mkdir(parents=True, exist_ok=True)
    key = Ed25519PrivateKey.generate()
    _new(folder / "owner.pem", key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                 serialization.BestAvailableEncryption(passphrase.encode("utf-8"))))
    _new(folder / "owner.pub.pem", key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    return fingerprint(key.public_key())


def sign(command: Command, key_file: Path, passphrase: str) -> bytes:
    try:
        key = serialization.load_pem_private_key(key_file.read_bytes(), passphrase.encode("utf-8"))
    except (ValueError, TypeError) as e:
        raise Wrong("the passphrase or the key file is not right") from e
    if not isinstance(key, Ed25519PrivateKey):
        raise Wrong("this is not a key of this tool")
    signature = base64.b64encode(key.sign(signed_bytes(command))).decode("ascii")
    return canonical.text({"command": command.model_dump(), "signature": signature}).encode("ascii")


def in_words(command: Command) -> str:
    fields = {k: v if v is not None else "every strategy" if k == "strategy" else "?" for k, v in command.model_dump().items()}
    return WORDS[command.cmd].format(**fields)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="do", required=True)
    make = sub.add_parser("keygen")
    make.add_argument("--out", type=Path, required=True)
    put = sub.add_parser("sign")
    put.add_argument("cmd", choices=list(WORDS))
    put.add_argument("--key", type=Path, required=True)
    put.add_argument("--head", required=True)
    put.add_argument("--out", type=Path, required=True)
    for name in ("target", "strategy", "mode"):
        put.add_argument(f"--{name}")
    look = sub.add_parser("show")
    look.add_argument("file", type=Path)
    a = parser.parse_args(argv)
    if a.do == "keygen":
        first = getpass.getpass("A new passphrase: ")
        if first != getpass.getpass("The same again: "):
            raise Wrong("the two are not the same")
        print(f"Ready. Keep {a.out / 'owner.pem'} to yourself; {a.out / 'owner.pub.pem'} goes to the server.\nFingerprint: {keygen(a.out, first)}")
        return 0
    try:
        if a.do == "show":
            print(in_words(Command.model_validate(json.loads(a.file.read_bytes())["command"])))
            return 0
        command = Command(cmd=a.cmd, nonce=str(uuid.uuid4()), issued_ms=time.time_ns() // 1_000_000, head=a.head, target=a.target, strategy=a.strategy, mode=a.mode)
    except (ValidationError, ValueError, KeyError, TypeError) as e:
        raise Wrong("this is not a command") from e
    print(in_words(command))
    file = a.out / f"command-{command.nonce}.json"
    _new(file, sign(command, a.key, getpass.getpass("Passphrase, to sign this: ")))
    print(f"Signed: {file}. It counts for five minutes.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
