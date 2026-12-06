"""Venue budget ledger across real processes (Phase 02 Step A4): one ledger directory, a real lock file."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from api.data.pair_trading import budget

REPO = Path(__file__).resolve().parents[3]
CHILD = """
import json, sys, time
from pathlib import Path
from api.data.pair_trading import budget
budget.SHARES_PATH = Path(sys.argv[1])
end = time.time() + float(sys.argv[3])
out = []
while time.time() < end:
    g = budget.acquire("shared.example", 1, caller=sys.argv[4], timeout_s=0.5)
    if isinstance(g, budget.Grant):
        out.append(g.granted_at)
Path(sys.argv[2]).write_text(json.dumps(out))
"""


def _shares(tmp_path: Path) -> Path:
    p = tmp_path / "shares.json"
    p.write_text(json.dumps({"as_of": "2026-11-19", "hosts": {"shared.example": {
        "documented_limit": 100, "unit": "requests", "window_seconds": 2, "share": 20,
        "limit_ref": "test", "added_by": "02", "approval_ref": "test", "approved_on": "2026-11-19"}}}))
    return p


def test_two_processes_never_jointly_exceed_the_share(tmp_path, isolated_cache):
    shares = _shares(tmp_path)
    env = {**os.environ, "SCREENER_CACHE_ROOT": str(isolated_cache), "PYTHONPATH": str(REPO)}
    outs = [tmp_path / f"out{i}.json" for i in range(2)]
    procs = [subprocess.Popen([sys.executable, "-c", CHILD, str(shares), str(o), "5", f"child{i}"], env=env,
                              cwd=REPO) for i, o in enumerate(outs)]
    for p in procs:
        assert p.wait(timeout=60) == 0
    per = [json.loads(o.read_text()) for o in outs]
    ts = sorted(t for x in per for t in x)
    assert all(per)                                          # both processes got grants
    assert max(sum(1 for u in ts if t - 2 < u <= t) for t in ts) <= 20
    assert len(ts) >= 40                                     # about 5 s / 2 s windows x 20


def test_a_stale_lock_left_by_a_killed_process_is_recovered(tmp_path, isolated_cache, monkeypatch):
    monkeypatch.setattr(budget, "SHARES_PATH", _shares(tmp_path))
    dead = subprocess.Popen([sys.executable, "-c", "pass"])
    dead.wait()
    lock = isolated_cache / "pair_trading" / "_budget" / "shared.example.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(json.dumps({"pid": dead.pid, "at": time.time()}))
    started = time.time()
    g = budget.acquire("shared.example", 1, caller="test", timeout_s=0)
    assert isinstance(g, budget.Grant) and time.time() - started < 5
    assert not lock.exists()
