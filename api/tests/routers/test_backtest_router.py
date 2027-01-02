"""`/api/backtest` (Step 6 plan, PR 5): it shows what the ledger holds, asks for work once, and gives no number that is sealed."""
from __future__ import annotations

import ast
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import re
import sqlite3
import time

from fastapi.testclient import TestClient
import pytest

from api.analytics import backtest_desk
from api.data import catalog_store as cs, experiments_queue as queue, trial_ledger as ledger
from api.main import app
from api.models import backtest as models
from api.routers import backtest as router
from api.tests.analytics.backtest.test_real_prices_locked import a_spec
from api.tests.data.test_catalog_store import CLOSE, put, rows

NOW = "2027-01-02T03:00:00.000000Z"
JSON = {"content-type": "application/json"}


@pytest.fixture
def client(isolated_cache, monkeypatch):
    """A store with one load, a worker that is on and was seen just now, and nothing in the ledger."""
    put(rows(CLOSE, [1.0]))
    monkeypatch.setattr(backtest_desk.jobs, "worker_problem", lambda: None)
    return TestClient(app)


def file(*tries, **change) -> dict:
    return dict(name="Mine", hypothesis="Does it hold?", stage=1, human_prior_cutoff=None, carried_from=None,
                tries=[dict(name=n, role=role, spec=spec.model_dump(mode="json")) for n, role, spec in tries]) | change


BTC, ETH = a_spec(1), a_spec(1, instrument="ETH")


def made(client, *tries, **change) -> str:
    got = client.post("/api/backtest/campaigns", json=file(*(tries or [("btc", "candidate", BTC), ("why", "explains", ETH)]), **change))
    assert got.status_code == 200, got.text
    return got.json()["campaign_id"]


def ready(campaign: str, *, number=0.125) -> None:
    """What a worker would do with every job that waits, without a replay."""
    while (job := queue.claim("w")) is not None:
        digest = backtest_desk._digest(job)
        with queue.looking(job, campaign, digest) as token:
            queue.completed(job, token, run_digest="r", code_commit="c", numbers={"change": number}, series={"taker-1x": ledger.Days(date(2026, 6, 10), 10_000_000, (1_500_000, -500_000))})
        queue.finish(job.job_id, "w", result={"change": number})


def code(answer) -> tuple[int, str]:
    return answer.status_code, answer.json()["detail"]["code"]


def test_from_an_empty_desk_to_a_decision(client):
    empty = client.get("/api/backtest").json()
    assert (empty["ledger"]["state"], empty["campaigns"], empty["worker"]["ready"], empty["chart_health"]["state"]) == ("empty", [], True, "current")
    campaign = made(client)
    assert client.get("/api/backtest").json()["campaigns"][0] | {"created_utc": ""} == dict(
        campaign_id=campaign, name="Mine", question="Does it hold?", stage=1, created_utc="", period_start="2026-06-10", period_end="2026-06-24", tries=2, looked=0, decided=False)
    jobs = client.post(f"/api/backtest/campaigns/{campaign}/run", json={}).json()["jobs"]
    assert len(jobs) == 2 and client.post(f"/api/backtest/campaigns/{campaign}/run", json={}).json()["jobs"] == []       # asked once
    assert [t["state"] for t in client.get(f"/api/backtest/campaigns/{campaign}").json()["tries"]] == ["waiting", "waiting"]
    assert code(client.post(f"/api/backtest/campaigns/{campaign}/prove", json={})) == (409, "still-running")
    ready(campaign)
    got = client.get(f"/api/backtest/campaigns/{campaign}").json()
    assert [(t["state"], t["sealed"]) for t in got["tries"]] == [("completed", False), ("completed", True)] and not got["proving"]
    assert client.post(f"/api/backtest/campaigns/{campaign}/run", json={}).json()["jobs"] == []                           # seen already
    assert len(client.post(f"/api/backtest/campaigns/{campaign}/prove", json={}).json()["jobs"]) == 1
    assert client.get(f"/api/backtest/campaigns/{campaign}").json()["proving"]
    with queue.ledger() as con:
        ledger.report(con, now=NOW, campaign_id=campaign, kind="decision", method={}, results={"grades": []})
    got = client.get(f"/api/backtest/campaigns/{campaign}").json()
    assert got["campaign"]["decided"] and [r["kind"] for r in got["reports"]] == ["decision"] and not any(t["sealed"] for t in got["tries"])
    for ask in ("run", "prove"):
        assert code(client.post(f"/api/backtest/campaigns/{campaign}/{ask}", json={})) == (409, "campaign-decided")


def states(client, campaign) -> dict:
    return {t["name"]: (t["state"], t["error_code"]) for t in client.get(f"/api/backtest/campaigns/{campaign}").json()["tries"]}


def test_two_who_ask_at_once_get_one_job(client):
    campaign = made(client)
    with ThreadPoolExecutor(6) as pool:
        got = list(pool.map(lambda _: client.post(f"/api/backtest/campaigns/{campaign}/run", json={}).json()["jobs"], range(6)))
    assert sorted(map(len, got)) == [0, 0, 0, 0, 0, 2]
    ready(campaign)
    with ThreadPoolExecutor(6) as pool:
        got = [a.status_code for a in pool.map(lambda _: client.post(f"/api/backtest/campaigns/{campaign}/prove", json={}), range(6))]
    assert sorted(got) == [200, 409, 409, 409, 409, 409]
    assert code(client.post(f"/api/backtest/campaigns/{campaign}/run", json={})) == (409, "still-running")      # the proof waits: nothing new beside it


def test_closing_tries_that_never_ran_is_asked_aloud(client):
    campaign = made(client)
    assert code(client.post(f"/api/backtest/campaigns/{campaign}/prove", json={})) == (409, "tries-never-run")
    [job] = client.post(f"/api/backtest/campaigns/{campaign}/prove", json={"also_unrun": True}).json()["jobs"]
    assert queue.get(job).params == {"campaign_id": campaign, "also_unrun": True}


def test_what_was_refused_before_it_could_look_is_told_and_may_be_asked_again(client):
    campaign = made(client, ("btc", "candidate", BTC))
    client.post(f"/api/backtest/campaigns/{campaign}/run", json={})
    queue.finish(queue.claim("w").job_id, "w", error_code="ledger-broken")
    assert states(client, campaign) == {"btc": ("failed", "ledger-broken")}
    assert client.get(f"/api/backtest/campaigns/{campaign}").json()["tries"][0]["trial_id"] is None
    digest = backtest_desk.ledger.Registered(backtest_desk.campaigns.specs.text(BTC), "", "").sha256
    assert len(client.post(f"/api/backtest/campaigns/{campaign}/run", json={"again": [digest]}).json()["jobs"]) == 1      # named or not: nobody looked
    assert states(client, campaign) == {"btc": ("waiting", None)}
    ready(campaign)
    client.post(f"/api/backtest/campaigns/{campaign}/prove", json={})
    queue.finish(queue.claim("w").job_id, "w", error_code="ledger-moved")
    got = client.get(f"/api/backtest/campaigns/{campaign}").json()
    assert (got["proving"], got["proof_refused"], got["reports"]) == (False, "ledger-moved", [])


def test_a_lost_look_and_the_one_that_takes_its_place(client):
    campaign = made(client, ("btc", "candidate", BTC))
    client.post(f"/api/backtest/campaigns/{campaign}/run", json={})
    job = queue.claim("w")
    with queue.looking(job, campaign, backtest_desk._digest(job)):
        assert states(client, campaign) == {"btc": ("running", None)}
        queue.finish(job.job_id, "w", error_code="funding-gap")
    digest = backtest_desk._digest(job)
    assert client.post(f"/api/backtest/campaigns/{campaign}/run", json={}).json()["jobs"] == []
    for wrong in (["nothing"], [digest, "nothing"]):
        assert code(client.post(f"/api/backtest/campaigns/{campaign}/run", json={"again": wrong})) == (409, "nothing-to-repeat")
    assert len(client.post(f"/api/backtest/campaigns/{campaign}/run", json={"again": [digest]}).json()["jobs"]) == 1
    queue.finish(queue.claim("w").job_id, "w", error_code="lake_busy")                       # refused before it could look: told, and free
    assert [(t["state"], t["error_code"], bool(t["trial_id"])) for t in client.get(f"/api/backtest/campaigns/{campaign}").json()["tries"]] == [
        ("failed", "funding-gap", True), ("failed", "lake_busy", False)]
    assert len(client.post(f"/api/backtest/campaigns/{campaign}/run", json={"again": [digest]}).json()["jobs"]) == 1
    now = queue.claim("w")
    assert [(t["state"], t["job_id"]) for t in client.get(f"/api/backtest/campaigns/{campaign}").json()["tries"]] == [("failed", job.job_id), ("running", now.job_id)]


def test_a_sealed_trial_gives_no_number(client):
    campaign = made(client)
    client.post(f"/api/backtest/campaigns/{campaign}/run", json={})
    ready(campaign, number=0.987654)
    open_, shut = client.get(f"/api/backtest/campaigns/{campaign}").json()["tries"]
    got = client.get(f"/api/backtest/trials/{open_['trial_id']}?series=taker-1x&series=nothing").json()
    assert got["numbers"] == {"change": 0.987654} and got["series"] == {"taker-1x": {"first_day": "2026-06-10", "start": 10.0, "daily": [1.5, -0.5]}}
    assert got["spec"]["instrument"] == "BTC" and not got["sealed"]
    answer = client.get(f"/api/backtest/trials/{shut['trial_id']}?series=taker-1x")
    assert answer.json()["sealed"] and answer.json()["numbers"] is None and answer.json()["series"] == {}
    assert answer.json()["runs"] == [] and answer.json()["state"] == "completed"
    everything = answer.text + client.get(f"/api/backtest/campaigns/{campaign}").text + client.get("/api/backtest").text
    assert "987654" not in everything
    with queue.ledger() as con:
        ledger.report(con, now=NOW, campaign_id=campaign, kind="decision", method={}, results={})
    opened = client.get(f"/api/backtest/trials/{shut['trial_id']}?series=taker-1x").json()
    assert opened["numbers"] == {"change": 0.987654} and opened["series"] and opened["runs"] == ["taker-1x"] and not opened["sealed"]


def test_a_sealed_one_is_sealed_from_the_beginning(client):
    campaign = made(client)
    assert [t["sealed"] for t in client.get(f"/api/backtest/campaigns/{campaign}").json()["tries"]] == [False, True]
    client.post(f"/api/backtest/campaigns/{campaign}/run", json={})
    assert sorted(t["sealed"] for t in client.get(f"/api/backtest/campaigns/{campaign}").json()["tries"]) == [False, True]


def test_stopping_a_job(client):
    campaign = made(client)
    first, second = client.post(f"/api/backtest/campaigns/{campaign}/run", json={}).json()["jobs"]
    assert client.post(f"/api/backtest/jobs/{first}/cancel", json={}).status_code == 200
    assert code(client.post(f"/api/backtest/jobs/{first}/cancel", json={})) == (409, "job-has-ended")
    other = queue.enqueue("lake_probe")
    for job in (other, "nothing"):
        assert code(client.post(f"/api/backtest/jobs/{job}/cancel", json={})) == (404, "unknown-job")
    assert queue.claim("w").job_id in (second, other)


@pytest.mark.parametrize("change, answer", [
    (dict(hypothesis=""), (400, "campaign-invalid")), (dict(tries=[]), (400, "campaign-invalid")), (dict(extra=1), (400, "campaign-invalid")),
    (dict(carried_from="nobody"), (400, "unknown-campaign")),
    (dict(tries=[dict(name="n", role="candidate", spec=a_spec(1, decision_time="00:00:10").model_dump(mode="json"))]), (400, "clock-before-availability"))])
def test_a_campaign_that_is_not_right_is_refused(client, change, answer):
    assert code(client.post("/api/backtest/campaigns", json=file(("btc", "candidate", BTC), **change))) == answer
    assert client.get("/api/backtest").json()["ledger"]["campaigns"] == 0


def test_a_load_that_is_not_there_yet_is_refused_before_it_counts(client):
    later = a_spec(99)
    assert code(client.post("/api/backtest/campaigns", json=file(("btc", "candidate", later)))) == (400, "ingest-cutoff-ahead")


def test_while_the_store_is_busy_nothing_is_registered(client, monkeypatch):
    def busy(**_):
        raise cs.LakeBusy("lake_busy")
    monkeypatch.setattr(cs, "reader", busy)
    assert code(client.post("/api/backtest/campaigns", json=file(("btc", "candidate", BTC)))) == (503, "lake-maintenance")
    assert client.get("/api/backtest").status_code == 200                                    # looking needs no store


def test_without_a_worker_nothing_is_asked(client, monkeypatch):
    campaign = made(client)
    monkeypatch.setattr(backtest_desk.jobs, "worker_problem", lambda: "research_worker_off")
    for ask in ("run", "prove"):
        got = client.post(f"/api/backtest/campaigns/{campaign}/{ask}", json={})
        assert code(got) == (503, "worker-offline") and got.json()["detail"]["message"] == "The program that calculates is switched off."
    got = client.get("/api/backtest").json()
    assert sum(queue.counts().values()) == 0 and not got["worker"]["ready"] and got["chart_health"]["state"] == "unavailable"


def test_who_may_ask(client):
    campaign = made(client)
    for path in ("campaigns", f"campaigns/{campaign}/run", f"campaigns/{campaign}/prove", "jobs/x/cancel"):
        assert client.post(f"/api/backtest/{path}", content="{}", headers={"content-type": "text/plain"}).status_code == 415
        assert code(client.post(f"/api/backtest/{path}", json={}, headers={"origin": "http://elsewhere.example"})) == (403, "forbidden-origin")
    assert client.post("/api/backtest/campaigns", content=b" " * (router.MOST_BYTES + 1), headers=JSON).status_code == 413
    for path in ("campaigns/nothing", "trials/nothing"):
        assert client.get(f"/api/backtest/{path}").status_code == 404
    for path in ("run", "prove"):
        assert code(client.post(f"/api/backtest/campaigns/nothing/{path}", json={})) == (404, "unknown-campaign")


def test_a_broken_ledger_is_said_aloud(client):
    campaign = made(client)
    client.post(f"/api/backtest/campaigns/{campaign}/run", json={})
    ready(campaign)
    trial = client.get(f"/api/backtest/campaigns/{campaign}").json()["tries"][0]["trial_id"]
    with sqlite3.connect(queue.db_path()) as db:
        db.execute("DROP TRIGGER trial_series_no_update")
        db.execute("UPDATE trial_series SET data = x'00'")
        db.execute("DROP TRIGGER campaigns_no_update")
        db.execute("UPDATE campaigns SET hypothesis = 'another'")
    db.close()
    got = client.get("/api/backtest").json()
    assert got["ledger"]["state"] == "broken" and got["chart_health"]["state"] == "unavailable" and len(got["campaigns"]) == 1
    assert code(client.post("/api/backtest/campaigns", json=file(("btc", "candidate", ETH)))) == (503, "ledger-broken")
    assert code(client.get(f"/api/backtest/trials/{trial}?series=taker-1x")) == (503, "ledger-broken")
    for ask in ("run", "prove"):
        assert code(client.post(f"/api/backtest/campaigns/{campaign}/{ask}", json={})) == (503, "ledger-broken")


def test_nobody_can_sort_by_a_number_of_the_test():
    """H14: no field and no parameter that orders or filters, and none that names a result."""
    names = {n.arg for n in ast.walk(ast.parse(open(router.__file__, encoding="utf-8").read())) if isinstance(n, ast.arg)}
    assert names <= {"request", "campaign_id", "trial_id", "job_id", "series", "ask", "raw", "e"}
    assert not {f for m in (models.Asked, models.NewCampaign) for f in m.model_fields} & {"sort", "order", "dsr", "pbo", "sharpe"}


def test_the_desk_stays_quick(client):
    """30 campaigns of 10 tries."""
    for k in range(30):
        campaign = made(client, *((f"n{j}", "candidate" if j == 0 else "registered", a_spec(1, initial_equity=1_000 + j)) for j in range(10)))
        client.post(f"/api/backtest/campaigns/{campaign}/run", json={})
        if k < 3:
            ready(campaign)
    began = time.perf_counter()
    assert len(client.get("/api/backtest").json()["campaigns"]) == 30
    assert time.perf_counter() - began < 1.5


def test_looking_makes_no_database_and_the_worker_is_off_by_itself(isolated_cache):
    client = TestClient(app)
    assert client.get("/api/backtest").json()["worker"] == {"ready": False, "why_not": "research_worker_off", "last_seen_utc": None}
    for path in ("campaigns/x", "trials/x"):
        got = client.get(f"/api/backtest/{path}")
        assert got.status_code == 404 and got.json()["detail"]["message"] != got.json()["detail"]["code"]
    assert not queue.db_path().exists()


def test_every_code_of_the_ledger_has_words():
    codes = set(re.findall(r'Refused\("([a-z0-9-]+)"\)', open(ledger.__file__, encoding="utf-8").read()))
    only_the_worker = {"unregistered-spec", "duplicate-trial", "another-look-is-open", "unknown-look"}
    assert codes - only_the_worker <= set(backtest_desk.WORDS) and len(codes) > 10


def test_the_desk_reads_no_price_and_writes_no_store():
    """H13: metadata of the store only, and never the direction model."""
    tree = ast.parse(open(backtest_desk.__file__, encoding="utf-8").read())
    used = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "catalog_store"}
    assert used == {"reader", "LakeBusy", "LakeUnavailable"}
    names = {a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names} | {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not {n for n in names if n and ("direction" in n or n.startswith(("scipy", "duckdb", "pandas")))}
