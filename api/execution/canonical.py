"""One way to write a thing down, so that its digest is always the same."""
from __future__ import annotations

import hashlib
import json
from typing import Any


def text(what: Any) -> str:
    return json.dumps(what, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def sha256(what: bytes | str) -> str:
    return hashlib.sha256(what.encode("ascii") if isinstance(what, str) else what).hexdigest()


def digest(what: Any) -> str:
    return sha256(text(what))
