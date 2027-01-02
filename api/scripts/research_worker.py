"""`mysite-research-worker`: heavy calculations in a process of their own, so that the site stays fast (Step 1 spec (c)).

    uv run --project api python -m api.scripts.research_worker run              (the scheduled task)
    uv run --project api python -m api.scripts.research_worker enqueue lake_probe
    uv run --project api python -m api.scripts.research_worker enqueue backtest_run --spec <file.json>
    uv run --project api python -m api.scripts.research_worker status

It takes jobs from `experiments_queue` one at a time, reads the lake READ_ONLY and writes nothing but its answer (that of a
replay lies in `research/direction/` or `research/backtests/`). It opens no other store of the site, asks nothing from the internet and downloads no extension; a guard test keeps it that way. It is off
until the owner turns `mysite_research_worker` on in `system_toggles.json`; while it is off it waits and takes no job.

Its jobs: `lake_probe` counts what the lake holds. `canary_selftest` proves on a small lake of its own that a question about
the past gets the same answer after new data came in. `diagnostic_transform` calculates one of the five diagnostics of the
catalog: numbers come in as a file, the answer goes out as a file, and it reads nothing else. `direction_replay` repeats the owner's direction rules every
four hours since 2021 and counts how the market states occurred; the rules travel in the job. `backtest_run` replays a described
strategy with costs, funding and margin; on real prices only a try of a registered campaign, and every one is counted in the ledger.
"""
from __future__ import annotations

import argparse
import io
import json
import logging
import math
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from api.data import cache, catalog_store, dataset_registry, experiments_queue as queue, trial_ledger
from api.data.attention.collector_heartbeat import code_version
from api.data.experiments_queue import WORKER_ID, WORKER_NAME

log = logging.getLogger("research_worker")

BEAT_SECONDS = 15.0
POLL_SECONDS = 5.0
SELFTEST_SECONDS = 300
TIDY_SECONDS = 3600.0


def threads() -> int:
    return max(1, (os.cpu_count() or 1) - 2)


def memory_limit() -> str:
    return (os.environ.get("SCREENER_RESEARCH_MEMORY") or "").strip() or "2GB"


def switched_on() -> bool:
    return dataset_registry.resolve_system_states()[WORKER_ID].enabled


def _tmp() -> Path:
    return catalog_store.lake_root() / "tmp" / "research-worker"


# --- the jobs ---------------------------------------------------------------------------------------------------------

def lake_probe(job: queue.Job) -> dict[str, Any]:
    """Rows, series and first and last knowledge time per class, and how long each question took."""
    out: dict[str, Any] = {}
    with catalog_store.reader(threads=threads(), memory_limit=memory_limit()) as con:
        con.execute(f"SET temp_directory = '{_tmp().as_posix()}'")
        for name, table in catalog_store.OBS_TABLES.items():
            started = time.perf_counter()
            got = con.execute(
                f"SELECT count(*) AS n, count(DISTINCT series_id) AS series, min(knowledge_ts_utc) AS first, "
                f"max(knowledge_ts_utc) AS last FROM lake.{table}").df().iloc[0]
            out[name] = {"rows": int(got["n"]), "series": int(got["series"]),
                         "first_known": None if pd.isna(got["first"]) else pd.Timestamp(got["first"]).isoformat(),
                         "last_known": None if pd.isna(got["last"]) else pd.Timestamp(got["last"]).isoformat(),
                         "ms": round((time.perf_counter() - started) * 1000, 1)}
    return out


def canary_selftest(job: queue.Job) -> dict[str, Any]:
    """In a process and a data root of its own, so that it can never touch the real lake."""
    root = Path(tempfile.mkdtemp(prefix="mysite-selftest-"))
    try:
        env = {**os.environ, "SCREENER_DATA_ROOT": str(root), "SCREENER_CACHE_ROOT": str(root / "cache")}
        run = subprocess.run([sys.executable, "-m", "api.scripts.research_worker", "selftest"], env=env,
                             cwd=Path(__file__).resolve().parents[2], capture_output=True, text=True, timeout=SELFTEST_SECONDS)
        if run.returncode != 0:
            log.error("selftest failed: %s", run.stderr[-2000:])
            raise JobError("selftest_failed")
        return json.loads(run.stdout.splitlines()[-1])
    finally:
        shutil.rmtree(root, ignore_errors=True)


def selftest() -> dict[str, Any]:
    """Ask, add later knowledge of every kind, ask again: both answers must be the same."""
    if any(catalog_store.lake_root().glob("*")):
        raise JobError("selftest_needs_an_empty_root")
    bars, macro = "ohlcv:selftest:BTC:1h:close", "macro:fred:SELFTEST:-:value"
    start = pd.Timestamp.now("UTC").floor("h") - pd.Timedelta(hours=60)

    def store(cls: str, sid: str, events: pd.DatetimeIndex, values: list[float | None], known=None) -> None:
        flags = ["absent" if v is None else "ok" for v in values]
        rows = pd.DataFrame({"series_id": sid, "event_ts_utc": events, "value": pd.array(values, dtype="Float64"),
                             "quality_flag": flags})
        catalog_store.append_batch(cls, rows, source_version_base="selftest@1#0000000000000000",
                                   run_meta={"dataset_id": "lake_selftest"}, knowledge_ts_utc=known)

    def ask(t0: pd.Timestamp) -> pd.DataFrame:
        return pd.concat([catalog_store.as_of([bars, macro], t0), catalog_store.as_of([bars], t0, availability="exchange_close")],
                         ignore_index=True)

    hours = pd.date_range(start, periods=48, freq="1h")
    days = pd.date_range(start.floor("D") - pd.Timedelta(days=20), periods=10, freq="1D")
    store("raw_exchange", bars, hours, [100.0 + i for i in range(48)])
    store("bitemporal_alfred", macro, days, [float(i) for i in range(10)], pd.Series(days + pd.Timedelta(days=1)))
    t0 = pd.Timestamp.now("UTC")
    time.sleep(0.01)
    before = ask(t0)
    store("raw_exchange", bars, hours, [-1.0] * 48)                                                      # corrections
    later = pd.Series([pd.Timestamp.now("UTC")] * 10)
    store("bitemporal_alfred", macro, days, [None if i % 3 == 0 else -5.0 for i in range(10)], later)    # and withdrawals
    after = ask(t0)
    pd.testing.assert_frame_equal(before, after, check_exact=True)
    if len(before) != 48 * 2 + 10 or catalog_store.latest([bars])["value"].tolist() != [-1.0] * 48:
        raise JobError("selftest_compared_nothing")
    return {"rows_compared": len(before), "same": True}


def diagnostic_transform(job: queue.Job) -> bytes:
    """Its libraries take 350 MB and up to a minute, so they load with the first of these jobs; the heart goes on meanwhile."""
    if "numba" not in sys.modules:                       # it reads this once, and refuses another number later
        os.environ.setdefault("NUMBA_NUM_THREADS", str(threads()))
    import numpy as np
    import pyarrow as pa

    from api.analytics.transforms.base import Frame, TransformError
    from api.analytics.transforms.registry import TRANSFORMS

    asked = job.params
    spec = TRANSFORMS.get(asked["op"])
    if spec is None or spec.op_class != "diagnostic" or spec.version != asked["version"]:
        raise JobError("made_for_another_version")
    try:
        table = pa.ipc.open_file(pa.BufferReader(queue.read_file(job.job_id, "in"))).read_all()
    except queue.FileDamaged as e:
        raise JobError("input_damaged") from e
    t = table["t_ms"].to_numpy()
    frames = {role: Frame(t, asked["step_ms"], {"value": table[role].to_numpy().astype("float64")}) for role in spec.input_roles}
    try:
        got = spec.run(frames, spec.params_model.model_validate(asked["params"]), asked["from_ms"])
    except TransformError as e:
        raise JobError(e.code) from e

    def plain(v: Any) -> Any:
        if isinstance(v, np.ndarray):
            return plain(v.tolist())
        if isinstance(v, dict):
            return {k: plain(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [plain(x) for x in v]
        return None if isinstance(v, float) and not np.isfinite(v) else v

    out = io.BytesIO()
    answer = pa.Table.from_pylist([plain(got.static)])
    with pa.ipc.new_file(out, answer.schema) as writer:
        writer.write_table(answer)
    return out.getvalue()


def direction_replay(job: queue.Job) -> dict[str, Any]:
    from api.analytics import direction_replay as replay

    try:
        return replay.run(job.params)
    except replay.NoBars as e:
        raise JobError("no_hourly_prices") from e


def backtest_run(job: queue.Job) -> dict[str, Any]:
    """Its files stand in `research/backtests/<job>/`; the short answer is what `result.json` says there. With a campaign it may look at real
    prices: first the look is in the ledger, then something is read, then the trial is in the ledger, and only then there is an answer."""
    from api.analytics.backtest import engine, run, spec

    campaign_id, asked = job.params.get("campaign_id"), job.params
    try:
        if campaign_id is None:
            folder = cache.data_root() / "research" / "backtests" / job.job_id
            shutil.rmtree(folder, ignore_errors=True)    # what an earlier attempt of this job left behind
            return run.run(spec.parse(json.dumps(asked)), folder, between=_stopper(job))
        return _counted(job, campaign_id, spec.parse(json.dumps(asked["spec"])))
    except (spec.SpecError, engine.DataGap) as e:
        log.warning("replay %s refused: %s", job.job_id, e)
        raise JobError(e.code) from e
    except trial_ledger.Refused as e:
        raise JobError(str(e)) from e
    except trial_ledger.LedgerBroken as e:
        log.error("the ledger is broken: %s", e)
        raise JobError("ledger-broken") from e


def _stopper(job: queue.Job) -> Callable[[], None]:
    def between() -> None:
        if queue.asked_to_stop(job.job_id):
            raise JobError(queue.STOPPED)
    return between


def _counted(job: queue.Job, campaign_id: str, asked: Any) -> dict[str, Any]:
    from api.analytics.backtest import campaigns, run, spec

    campaigns.may_be_tried(asked)
    with queue.read_ledger() as con:
        campaign = trial_ledger.campaign(con, campaign_id)
    sealed = campaign is not None and campaign.role(spec.digest(asked)) == "explains"
    folder = cache.data_root() / "research" / ("sealed" if sealed else "backtests") / job.job_id
    with queue.looking(job, campaign_id, spec.digest(asked)) as token:
        def record(result: dict[str, Any], series: dict[str, trial_ledger.Days]) -> None:
            result["trial_id"] = queue.completed(job, token, run_digest=result["run_digest"], code_commit=result["commit"], series=series,
                                                 numbers={k: v for k, v in result.items() if k != "spec"})

        result = run.run(asked, folder, token=token, between=_stopper(job), record=record)
    return {"trial_id": result["trial_id"], "sealed": True} if sealed else result


def validation_run(job: queue.Job) -> dict[str, Any]:
    """The proof of a campaign of stage 1, from its rows in the ledger alone. Its decision is written in the ledger before it can be read, once: it
    opens what was sealed and closes the campaign. When there is no answer, a note says why, and nothing opens."""
    from api.analytics.backtest import grades

    campaign_id = job.params["campaign_id"]
    try:
        with queue.read_ledger() as con:
            trial_ledger.verify(con)
            campaign = trial_ledger.campaign(con, campaign_id)
            tried = trial_ledger.trials(con, campaign_id, names=grades.series_of(), for_the_proof=True)
            looked = {t.spec_sha256 for t in tried}
            if not job.params.get("also_unrun") and any(s.sha256 not in looked for s in campaign.specs if s.role in grades.COUNTED):
                raise JobError("tries-never-run")        # the decision is for ever: closing them must be asked aloud
            carried, head = trial_ledger.looks_before(con, campaign_id), trial_ledger.head(con)
        kind = "decision"
        try:
            found = grades.grade_1(campaign, tried, carried=carried).as_dict()
        except grades.NotApplicable as e:
            kind, found = "note", {"no_answer": str(e)}
        with queue.ledger() as con:
            if trial_ledger.head(con) != head:
                raise JobError("ledger-moved")           # a try was added meanwhile: ask again
            trial_ledger.report(con, now=queue.stamp(), campaign_id=campaign_id, kind=kind, method={"code": code_version(), "draws": grades.DRAWS}, results=found)
        return found
    except trial_ledger.Refused as e:
        raise JobError(str(e)) from e
    except trial_ledger.LedgerBroken as e:
        log.error("the ledger is broken: %s", e)
        raise JobError("ledger-broken") from e


class JobError(RuntimeError):
    """The job failed; the text is the error code."""


HANDLERS: dict[str, Callable[[queue.Job], Any]] = {"lake_probe": lake_probe, "canary_selftest": canary_selftest,
                                                  queue.DIAGNOSTIC: diagnostic_transform, queue.REPLAY: direction_replay,
                                                  queue.BACKTEST: backtest_run, queue.VALIDATION: validation_run}


# --- the loop ---------------------------------------------------------------------------------------------------------

class Heart(threading.Thread):
    """Beats and keeps the lease of the running job, in a thread of its own: a long job must not look like a dead worker."""

    def __init__(self, owner: str, every: float = BEAT_SECONDS) -> None:
        super().__init__(name="heart", daemon=True)
        self.owner, self.every = owner, every
        self.job_id: str | None = None
        self._stop_now = threading.Event()
        self._since, self._version = datetime.now(timezone.utc), code_version()

    def beat(self) -> None:
        queue.beat(WORKER_NAME, pid=os.getpid(), started=self._since, code_version=self._version)
        job_id = self.job_id
        if job_id and not queue.renew(job_id, self.owner) and self.job_id == job_id:
            log.warning("lease of job %s is lost; its answer will not be stored", job_id)

    def run(self) -> None:
        while not self._stop_now.wait(self.every):
            try:
                self.beat()
            except Exception as e:  # the next beat tries again; the lease lasts much longer than one beat
                log.warning("heartbeat failed: %s", type(e).__name__)

    def stop(self) -> None:
        self._stop_now.set()
        self.join(timeout=5)


def work_once(heart: Heart) -> bool:
    """Take one job and do it. False when there was none."""
    job = queue.claim(heart.owner)
    if job is None:
        return False
    heart.job_id = job.job_id
    result, error = None, None
    try:
        result = HANDLERS[job.kind](job)
    except JobError as e:
        error = str(e)
    except (catalog_store.LakeUnavailable, catalog_store.LakeBusy) as e:
        error = str(e).split(":")[0]
    except Exception as e:
        log.exception("job %s (%s) failed", job.job_id, job.kind)
        error = type(e).__name__
    finally:
        heart.job_id = None
    data = result if isinstance(result, bytes) else None
    stored = queue.finish(job.job_id, heart.owner, result=None if data else result, data=data, error_code=error)
    log.info("job %s (%s): %s", job.job_id, job.kind, (error or "done") if stored else "lease lost")
    return True


def run(*, stop: threading.Event | None = None, poll: float = POLL_SECONDS, beat: float = BEAT_SECONDS) -> None:
    stop = stop or threading.Event()
    shutil.rmtree(_tmp(), ignore_errors=True)
    heart = Heart(f"{WORKER_NAME}-{os.getpid()}-{time.time_ns()}", beat)
    tidied = -math.inf
    with queue.kept_open():
        with queue.read_ledger() as con:
            try:
                log.info("ledger: %s", trial_ledger.verify(con))
            except trial_ledger.LedgerBroken as e:       # everything that does not look at real prices goes on
                log.error("the ledger is broken, no try is taken: %s", e)
        heart.beat()
        heart.start()
        try:
            while not stop.is_set():
                on = switched_on()
                if on and time.monotonic() - tidied >= TIDY_SECONDS:
                    queue.tidy()
                    tidied = time.monotonic()
                if not (on and work_once(heart)):
                    stop.wait(poll)
        finally:
            heart.stop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("run", help="take jobs until stopped")
    add = commands.add_parser("enqueue", help="add one job")
    add.add_argument("kind", choices=[k for k in queue.KINDS if k not in (queue.DIAGNOSTIC, queue.REPLAY)])
    add.add_argument("--spec", type=Path, help="the description of a replay, as JSON; only for backtest_run")
    add.add_argument("--campaign", help="the campaign in which this try is registered; needed for real prices")
    add.add_argument("--also-unrun", action="store_true", help="validation_run: decide although registered tries were never run; each counts as a lost one")
    commands.add_parser("register", help="write a campaign in the ledger, from a JSON file; prints its name").add_argument("file", type=Path)
    commands.add_parser("ledger", help="walk the whole ledger; prints its rows and its sign")
    commands.add_parser("status", help="heartbeat and number of jobs per state")
    commands.add_parser("selftest", help="what canary_selftest runs; needs an empty data root")
    args = parser.parse_args(argv)
    cache.require_single_root()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.command == "run":
        try:
            run()
        except KeyboardInterrupt:
            pass
    elif args.command == "enqueue":
        if (args.kind == queue.BACKTEST) != (args.spec is not None) or args.kind == queue.VALIDATION and not args.campaign:
            parser.error("--spec belongs to backtest_run, and validation_run needs --campaign")
        if args.kind == queue.VALIDATION:
            print(queue.enqueue(args.kind, {"campaign_id": args.campaign, "also_unrun": args.also_unrun}))
        elif args.spec is None:
            print(queue.enqueue(args.kind))
        else:
            from api.analytics.backtest import spec

            try:
                asked = spec.parse(args.spec.read_bytes())
            except spec.SpecError as e:
                parser.error(str(e))
            params = asked.model_dump(mode="json")
            print(queue.enqueue(args.kind, {"campaign_id": args.campaign, "spec": params} if args.campaign else params, ingest_cutoff=asked.ingest_cutoff))
    elif args.command == "register":
        from api.analytics.backtest import campaigns, spec

        try:
            asked = campaigns.read(args.file.read_bytes())
            with queue.ledger() as con:
                print(trial_ledger.register(con, now=queue.stamp(), **asked))
        except (spec.SpecError, trial_ledger.Refused) as e:
            parser.error(str(e))
    elif args.command == "ledger":
        with queue.read_ledger() as con:
            print(json.dumps({"rows": trial_ledger.verify(con), "head": trial_ledger.head(con)}))
    elif args.command == "status":
        print(json.dumps({"switched_on": switched_on(), "heartbeat": queue.last_beat(WORKER_NAME), "jobs": queue.counts()}))
    else:
        print(json.dumps(selftest()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
