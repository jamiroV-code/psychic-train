"""The daily check (D16): the decision of yesterday is made once more, from the inputs that stand in the ledger. It opens the ledger for reading only, asks nobody
anything, and writes one file: `checked-<day>.json`, or `replay_mismatch.json` when something is not the same. The order program looks for it before it opens.

    python -m api.execution.check_day --ledger <file> --reports <folder>"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from api.execution import canonical, view
from api.execution.decide import decide
from api.execution.inputs import Inputs
from api.execution.ledger import Ledger, LedgerBroken

MISMATCH = "replay_mismatch.json"


def outputs(inputs: Inputs) -> bytes:
    """What stands in the ledger beside a decision."""
    return canonical.text(decide(inputs).body()).encode("ascii")


def check(ledger: Ledger) -> dict:
    """The newest decision again. `same` is False too when its orders are not the ones that were sent."""
    made = None
    sent: dict[str, dict] = {}
    for e in ledger.read():
        if e.kind == "made":
            made, sent = e, {}
        elif e.kind == "sent" and e.body["purpose"] != "close":
            sent[e.body["id"]] = e.body
    if made is None:
        return {"day_ms": None, "same": True, "why": "nothing-decided"}
    try:
        again = outputs(Inputs.model_validate_json(ledger.blob(made.body["inputs"])))
    except (ValueError, KeyError) as e:
        return {"day_ms": made.body["day_ms"], "same": False, "why": f"cannot-decide-again: {type(e).__name__}"}
    wanted = {o["id"]: o for o in json.loads(again)["orders"]}
    if canonical.sha256(again) != made.body["outputs"]:
        why = "another-decision"
    elif strange := [i for i, b in sent.items() if i not in wanted or any(b[k] != wanted[i][k] for k in ("strategy", "coin", "market", "buy", "size", "limit"))]:
        why = f"an-order-that-was-not-decided: {strange[0]}"
    else:
        return {"day_ms": made.body["day_ms"], "same": True, "why": None}
    return {"day_ms": made.body["day_ms"], "same": False, "why": why}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--reports", type=Path, required=True)
    a = parser.parse_args(argv)
    try:
        with Ledger(a.ledger, read_only=True) as ledger:
            found = check(ledger)
    except LedgerBroken as e:
        found = {"day_ms": None, "same": False, "why": f"ledger-broken: {e}"}
    found["digest"] = canonical.digest(found)
    view.put(a.reports / (f"checked-{found['day_ms']}.json" if found["same"] else MISMATCH), found)
    print(found["why"] or "the same")
    return 0 if found["same"] else 1


if __name__ == "__main__":
    sys.exit(main())
