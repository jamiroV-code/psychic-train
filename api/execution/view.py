"""What others may see: a page with everything (for the owner alone), and a heartbeat without sizes. Each is written whole and then put in its place."""
from __future__ import annotations

from collections.abc import Mapping
import os
from pathlib import Path
from typing import Any

from api.execution import canonical
from api.execution.core import Mind
from api.execution.firewall import Now, shocks
from api.execution.limits import Done
from api.execution.world import Account, Price


def put(path: Path, what: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    half = path.with_suffix(".new")
    half.write_text(canonical.text(what), encoding="ascii")
    half.replace(path)


def heartbeat(m: Mind, now_ms: int) -> dict[str, Any]:
    s = m.state
    return {"now_ms": now_ms, "status": s.status, "mode": s.mode, "lock_code": s.lock_code, "over": s.over, "paused": dict(s.paused), "throttles": sorted(s.throttles), "decided_ms": s.decided_ms,
            "head": s.head, "pid": os.getpid()}


def page(m: Mind, now_ms: int, account: Account, prices: Mapping[str, Price], told: list[dict[str, Any]]) -> dict[str, Any]:
    marks = {n: p.mark for n, p in prices.items()}
    shock = shocks(Now(now_ms, m.rules, m.state, account, prices, Done()), {})
    stops = {(s["coin"], s["emergency"]): s["trigger"] for s in m.held.stops.values() if s["there"]}
    results = m.held.results(marks)
    return heartbeat(m, now_ms) | {
        "account_usd": account.perps_usd, "spot_usd": account.spot_usd, "braking": m.brakes.braking, "fall": m.brakes.fall, "shocks": shock.parts,
        "positions": [{"strategy": s, "coin": c, "size": str(n), "entry": m.held.entry[s, c], "mark": marks.get(c), "stop": stops.get((c, False)), "emergency": stops.get((c, True)),
                       "result": float(n) * (marks[c] - m.held.entry[s, c]) if c in marks else None} for (s, c), n in sorted(m.held.size.items()) if n],
        "spot": [{"coin": c, "amount": x.amount, "kept": x.kept, "mark": marks.get(f"{c}-spot")} for c, x in sorted(m.held.spot.items()) if x.amount],
        "strategies": {n: {"result": results.get(n, 0.0), "started": n in m.state.started, "paused": m.state.paused.get(n)} for n in m.rules.strategies}, "told": told[-50:]}
