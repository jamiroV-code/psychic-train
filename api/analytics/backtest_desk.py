"""What `/backtest` shows and asks for (Step 6 plan, PR 5). It reads the ledger and adds jobs; it calculates nothing and reads no price."""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
import json
import sqlite3

from api.analytics.backtest import campaigns
from api.analytics.backtest.spec import SpecError
from api.analytics.catalog import jobs
from api.analytics.chart_health import chart_health_for_status
from api.data import catalog_store, experiments_queue as queue, trial_ledger as ledger
from api.models.backtest import (Asked, CampaignDetail, CampaignRow, Desk, LedgerState, NewCampaign, ProveAsk, ReportRow, RunAsk, TrialDetail, TrialSeries, Try,
                                 Worker)
from api.models.screener import ChartHealth

WAITING = {"queued": "waiting", "claimed": "running"}
WORDS = {
    "research_worker_off": "The program that calculates is switched off.",
    "research_worker_offline": "The program that calculates has been silent for more than a minute.",
    "one-candidate-needed": "Name the strategy that must prove itself: one candidate, or several strategy books.",
    "one-candidate-per-strategy": "Two versions of one strategy can not both be candidates.",
    "combination-after-the-look": "A combination must be registered together with each of its parts, before anybody has looked at one of them.",
    "duplicate-spec": "The same description stands in it twice.",
    "explains-what": "A campaign that only explains must name the campaign it explains.",
    "unknown-campaign": "There is no such campaign.",
    "unknown-trial": "There is no such trial.",
    "unknown-role": "A role is candidate, registered, explains or robustness, and every try has a name.",
    "question-needed": "Write the name and the question first.",
    "stage-or-cutoff-invalid": "The stage is 1 or 2, and the load of the store is a number above zero.",
    "period-empty": "The period ends before it begins.",
    "campaign-decided": "The decision is written; this campaign is closed.",
    "still-running": "Wait until every try and the proof are ready.",
    "tries-never-run": "Some registered tries were never run. Run them, or say that they count as lost.",
    "nothing-to-repeat": "Only a try that failed, was stopped or was lost can be done again.",
    "ledger-broken": "The ledger was changed or damaged. Nothing is added until this is looked at.",
    "lake-maintenance": "The store is busy; ask again in a minute."}


class Refused(Exception):
    """`status` of HTTP, a code, and what it means in words."""

    def __init__(self, status: int, code: str, message: str | None = None) -> None:
        super().__init__(code)
        self.status, self.code, self.message = status, code, message or WORDS.get(code, code)


@contextmanager
def _ledger(missing: str) -> Iterator[sqlite3.Connection]:
    """One moment of ledger and jobs. Looking makes no database: without one there is nothing to find."""
    if not queue.db_path().exists():
        raise Refused(404, missing)
    try:
        with queue.read_ledger() as con:
            yield con
    except ledger.LedgerBroken as e:
        raise Refused(503, "ledger-broken") from e


@contextmanager
def _asking(campaign_id: str) -> Iterator[tuple[sqlite3.Connection, ledger.Campaign, list[queue.Job]]]:
    """Look and ask in one transaction, so two who ask at once do not both get a job. Gives every job of the campaign, oldest first."""
    if why := jobs.worker_problem():
        raise Refused(503, "worker-offline", WORDS[why])
    if not queue.db_path().exists():
        raise Refused(404, "unknown-campaign")
    try:
        with queue.ledger() as con:
            found = ledger.campaign(con, campaign_id)
            if found is None:
                raise Refused(404, "unknown-campaign")
            if ledger.decided(con, campaign_id):
                raise Refused(409, "campaign-decided")
            yield con, found, queue.of_campaign(con, campaign_id)
    except ledger.LedgerBroken as e:
        raise Refused(503, "ledger-broken") from e


def _health(state: str = "ok", reason: str | None = None) -> ChartHealth:
    return chart_health_for_status(state, source="trial_ledger", dataset_id="research_lake", reason=reason)


def _worker() -> Worker:
    beat, why = queue.last_beat(queue.WORKER_NAME), jobs.worker_problem()
    return Worker(ready=why is None, why_not=why, last_seen_utc=beat and beat["beat_utc"])


def _row(r: dict) -> CampaignRow:
    return CampaignRow(**{k: v for k, v in r.items() if k not in ("hypothesis", "decided")}, question=r["hypothesis"], decided=bool(r["decided"]))


def desk() -> Desk:
    worker = _worker()
    health = _health() if worker.ready else _health("unavailable", WORDS[worker.why_not])
    if not queue.db_path().exists():
        return Desk(worker=worker, ledger=LedgerState(state="empty", campaigns=0, looks=0, sign=None), campaigns=[], chart_health=health)
    with queue.read_ledger() as con:
        rows = [_row(r) for r in ledger.overview(con)]
        try:
            count = ledger.verify(con)
        except ledger.LedgerBroken:
            return Desk(worker=worker, ledger=LedgerState(state="broken", campaigns=len(rows), looks=0, sign=None), campaigns=rows,
                        chart_health=_health("unavailable", WORDS["ledger-broken"]))
        state = LedgerState(state="ok" if rows else "empty", campaigns=count["campaigns"], looks=count["looks"], sign=ledger.head(con)[:16])
    return Desk(worker=worker, ledger=state, campaigns=rows, chart_health=health)


def _digest(job: queue.Job) -> str:
    text = json.dumps(job.params["spec"], sort_keys=True, separators=(",", ":"))             # as `spec.text` writes it
    return ledger.Registered(text, "", "").sha256


def _last(asked: list[queue.Job]) -> dict[str, queue.Job]:
    """The newest job of every description."""
    return {_digest(j): j for j in asked}


def _tries(c: ledger.Campaign, trials: list[ledger.Trial], asked: list[queue.Job], decided: bool) -> list[Try]:
    """Every look, then the last job of a description when it waits or was refused before it could look, then what was never asked."""
    open_, looked = {j.job_id for j in asked if j.status in WAITING}, {t.job_id for t in trials}
    out = [Try(name=t.name, role=t.role, spec_sha256=t.spec_sha256, error_code=t.error_code, trial_id=t.trial_id or None, job_id=t.job_id, sealed=t.sealed,
               state="running" if t.job_id in open_ and not t.trial_id else t.status) for t in trials]
    known = {s.sha256: s for s in c.specs}
    for digest, job in _last(asked).items():
        if digest in known and job.job_id not in looked and job.status in (*WAITING, "failed"):
            s = known[digest]
            out.append(Try(name=s.name, role=s.role, spec_sha256=digest, state=WAITING.get(job.status, "failed"), error_code=job.error_code, job_id=job.job_id,
                           sealed=s.role == "explains" and not decided))
    there = {t.spec_sha256 for t in out}
    return out + [Try(name=s.name, role=s.role, spec_sha256=s.sha256, state="not_run", sealed=s.role == "explains" and not decided) for s in c.specs if s.sha256 not in there]


def campaign(campaign_id: str) -> CampaignDetail:
    with _ledger("unknown-campaign") as con:
        c = ledger.campaign(con, campaign_id)
        if c is None:
            raise Refused(404, "unknown-campaign")
        asked, decided = queue.of_campaign(con, campaign_id), ledger.decided(con, campaign_id)
        proofs = [j for j in asked if j.kind == queue.VALIDATION]
        return CampaignDetail(
            campaign=_row(ledger.overview(con, campaign_id)[0]), ingest_cutoff=c.ingest_cutoff, human_prior_cutoff=c.human_prior_cutoff, carried_from=c.carried_from,
            carried_looks=ledger.looks_before(con, campaign_id), tries=_tries(c, ledger.trials(con, campaign_id), [j for j in asked if j.kind == queue.BACKTEST], decided),
            proving=any(j.status in WAITING for j in proofs), proof_refused=proofs[-1].error_code if proofs else None,
            reports=[ReportRow(report_id=r.report_id, kind=r.kind, created_utc=r.created_utc, method=dict(r.method), results=dict(r.results)) for r in ledger.reports(con, campaign_id)],
            chart_health=_health())


def trial(trial_id: str, names: list[str]) -> TrialDetail:
    with _ledger("unknown-trial") as con:
        campaign_id = ledger.campaign_of(con, trial_id)
        if campaign_id is None:
            raise Refused(404, "unknown-trial")
        [found] = ledger.trials(con, campaign_id, names=names, only=trial_id)
        text = next(s.text for s in ledger.campaign(con, campaign_id).specs if s.sha256 == found.spec_sha256)
    series = {n: TrialSeries(first_day=d.first.isoformat(), start=d.start_micro / 1e6, daily=[m / 1e6 for m in d.micro]) for n, d in (found.series or {}).items()}
    return TrialDetail(trial_id=trial_id, campaign_id=campaign_id, name=found.name, role=found.role, state=found.status, error_code=found.error_code, sealed=found.sealed,
                       runs=list(found.runs), numbers=None if found.numbers is None else dict(found.numbers), spec=json.loads(text), series=series, chart_health=_health())


# ---------------------------------------------------------------- what may be asked

def register(raw: bytes) -> NewCampaign:
    try:
        asked = campaigns.read(raw)
        with catalog_store.reader() as con:
            newest = con.execute("SELECT coalesce(max(run_seq), 0) FROM lake.ingest_runs").fetchone()[0]
        if asked["ingest_cutoff"] > newest:
            raise Refused(400, "ingest-cutoff-ahead", f"The newest load of the store is {newest}.")
        with queue.ledger() as con:
            return NewCampaign(campaign_id=ledger.register(con, now=queue.stamp(), **asked))
    except SpecError as e:
        raise Refused(400, e.code, str(e).removeprefix(f"{e.code}: ")) from e
    except ledger.Refused as e:
        raise Refused(400, str(e)) from e
    except ledger.LedgerBroken as e:
        raise Refused(503, "ledger-broken") from e
    except (catalog_store.LakeBusy, catalog_store.LakeUnavailable) as e:
        raise Refused(503, "lake-maintenance") from e


def run(campaign_id: str, ask: RunAsk) -> Asked:
    """Every registered try that nobody has looked at yet. One that failed costs another look, so it is done again only when it is named."""
    with _asking(campaign_id) as (con, c, asked_before):
        waiting = [j for j in asked_before if j.status in WAITING]
        if any(j.kind == queue.VALIDATION for j in waiting):
            raise Refused(409, "still-running")
        trials, asked = ledger.trials(con, campaign_id), {_digest(j) for j in waiting}
        refused = {d for d, j in _last([j for j in asked_before if j.kind == queue.BACKTEST]).items() if j.status == "failed"}
        looked, done = {t.spec_sha256 for t in trials}, {t.spec_sha256 for t in trials if t.status == "completed"}
        if not set(ask.again) <= (looked | refused) - done - asked:
            raise Refused(409, "nothing-to-repeat")
        return Asked(jobs=[queue.add(con, queue.BACKTEST, {"campaign_id": campaign_id, "spec": json.loads(s.text)}, c.ingest_cutoff)
                           for s in c.specs if s.sha256 not in asked and (s.sha256 not in looked or s.sha256 in ask.again)])


def prove(campaign_id: str, ask: ProveAsk) -> Asked:
    with _asking(campaign_id) as (con, c, asked_before):
        if any(j.status in WAITING for j in asked_before):
            raise Refused(409, "still-running")
        looked = {t.spec_sha256 for t in ledger.trials(con, campaign_id)}
        if not ask.also_unrun and any(s.sha256 not in looked for s in c.specs if s.role != "robustness"):
            raise Refused(409, "tries-never-run")
        return Asked(jobs=[queue.add(con, queue.VALIDATION, {"campaign_id": campaign_id, "also_unrun": ask.also_unrun})])


def cancel(job_id: str) -> Asked:
    job = queue.get(job_id)
    if job is None or job.kind not in (queue.BACKTEST, queue.VALIDATION):
        raise Refused(404, "unknown-job", "There is no such job.")
    if not queue.cancel(job_id):
        raise Refused(409, "job-has-ended", "This job has ended already.")
    return Asked(jobs=[job_id])
