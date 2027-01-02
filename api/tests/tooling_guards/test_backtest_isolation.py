"""The replay engine lives in the worker alone (Step 5 gate G1): the site never loads it, and a replay opens no network and
writes in its own folder only."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from api.scripts import made_up_store
from api.tests.analytics.backtest.test_fast_path import a_spec
from api.tests.tooling_guards._common import API_DIR, REPO_ROOT, walk_py
from api.tests.tooling_guards.test_transform_separation import imports

PURE = {"spec.py", "clock.py", "costs.py", "funding.py", "margin.py", "ledger.py", "engine.py", "direction_single.py", "report.py", "series.py"}
READS = ("api.data.catalog_store", "api.data.cache", "api.data.direction_store", "duckdb", "sqlite3")


def test_the_site_never_loads_it():
    code = "import sys, api.main; print(sorted(m for m in sys.modules if m.startswith('api.analytics.backtest')))"
    got = subprocess.run([sys.executable, "-c", code], cwd=REPO_ROOT, capture_output=True, text=True, timeout=300, env={**os.environ, "SCREENER_REFRESH_WORKER": "0"})
    # It may read a description and register it (Step 6, H13): nothing that calculates, and nothing that opens the store for a replay.
    assert got.stdout.strip().splitlines()[-1] == str(["api.analytics.backtest", "api.analytics.backtest.campaigns", "api.analytics.backtest.costs", "api.analytics.backtest.margin",
                                                       "api.analytics.backtest.spec", "api.analytics.backtest.xs_factor", "api.analytics.backtest.xs_factor.rules",
                                                       "api.analytics.backtest_desk"]), got.stderr[-500:]
    asks = [p.name for p in walk_py(API_DIR / "routers") if any(m.startswith("api.analytics.backtest.") for m in imports(p))]
    assert asks == []


def test_the_part_that_calculates_reads_nothing():
    folder = API_DIR / "analytics" / "backtest"
    for name in PURE:
        assert not [m for m in imports(folder / name) if m.startswith(READS)], name
    # The settings of the strategies stand beside their rules (plan P8), in a folder that is pure itself: `test_strategies_pure.py`.
    assert not [m for m in imports(folder / "spec.py") if m.startswith("api.") and not m.startswith(("api.models.direction", "api.analytics.strategies", "api.analytics.backtest.xs_factor.rules"))]
    for name in ("compass.py", "direction_single.py", "basket.py", "strategy_book.py", "clock.py", "spec.py"):                # what decides never sees what happened
        assert not [m for m in imports(folder / name) if m.endswith(("outcome_frame", "OutcomeFrame", ".market"))], name


WATCHED = """
import json, sys
from pathlib import Path
from api.data import experiments_queue as q
from api.scripts import research_worker as rw
job = q.enqueue(q.BACKTEST, json.loads(Path(sys.argv[1]).read_text()))
seen = []
def hook(event, args):
    if event == "open" and isinstance(args[0], (str, bytes)) and (isinstance(args[1], str) and set(args[1]) & set("wax+") or args[2] & 0b11):
        seen.append(["write", str(args[0])])
    elif event in ("os.mkdir", "os.remove", "os.rename", "shutil.rmtree"):
        seen.append(["write", str(args[1] if event == "os.rename" else args[0])])
    elif event.startswith("socket.") and event != "socket.__new__" or event in ("urllib.Request", "subprocess.Popen"):
        seen.append([event, ""])
sys.addaudithook(hook)
rw.work_once(rw.Heart("w"))
done = q.get(job)
print(json.dumps({"job": job, "status": done.status, "error": done.error_code, "label": (done.result or {}).get("label"), "bytes": len(json.dumps(done.result)), "seen": seen}))
"""


@pytest.mark.timing
def test_a_replay_in_the_worker_stays_in_its_folder(tmp_path):
    made_up_store.make(tmp_path / "data")
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps(a_spec(1, period=dict(start="2026-06-02", end="2026-06-06"), ingest_cutoff=1, instrument="ETH").model_dump(mode="json")))
    env = {**os.environ, "SCREENER_DATA_ROOT": str(tmp_path / "data"), "SCREENER_CACHE_ROOT": str(tmp_path / "data" / "cache"), "PYTHONDONTWRITEBYTECODE": "1"}
    got = subprocess.run([sys.executable, "-c", WATCHED, str(spec)], cwd=REPO_ROOT, capture_output=True, text=True, timeout=300, env=env)
    answer = json.loads(got.stdout.splitlines()[-1])
    # The made-up store has no spread before 8 June: the replay says so and leaves nothing behind.
    assert (answer["status"], answer["error"]) == ("failed", "impact-spread-gap"), got.stderr[-800:]
    spec.write_text(json.dumps(a_spec(46, period=dict(start="2026-06-10", end="2026-06-20")).model_dump(mode="json")))
    got = subprocess.run([sys.executable, "-c", WATCHED, str(spec)], cwd=REPO_ROOT, capture_output=True, text=True, timeout=300, env=env)
    answer = json.loads(got.stdout.splitlines()[-1])
    assert (answer["status"], answer["label"]) == ("done", "hypothetical"), got.stderr[-800:]
    assert answer["bytes"] < 256 * 1024
    data = tmp_path / "data"
    own = data / "research" / "backtests" / answer["job"]
    assert {p.name for p in own.iterdir()} >= {"result.json", "ledger.parquet", "fills.parquet", "decisions.parquet"}
    allowed = (own, data / "research", data / "state" / "research", data / "lake" / "tmp")
    assert [what for what, _ in answer["seen"] if what != "write"] == []
    stray = {p for _, p in answer["seen"] if p != os.devnull and not any(Path(p) == a or a in Path(p).parents for a in allowed)}
    assert stray == set()
