"""The book of every try only grows, and every look at a real price stands in it before the price is read (Step 6 plan, PR 1, U1 and U2)."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import json
import random
import sqlite3

import pytest

from api.data import experiments_queue as q, trial_ledger as tl

A, B, C = (tl.Registered(text, "registered", "x").sha256 for text in ("a", "b", "c"))    # the digests of the three descriptions below
NOW = "2027-01-02T03:00:00.000000Z"
ASKED = dict(name="Momentum", hypothesis="What rose goes on rising", stage=1, period=(date(2021, 1, 1), date(2025, 12, 31)), ingest_cutoff=7,
             specs=[tl.Registered("a", "candidate", "90 days"), tl.Registered("b", "registered", "60 days"), tl.Registered("c", "explains", "without the compass")])
DAYS = tl.Days(date(2021, 1, 1), 10_000_000_000, (5, -3, 0, 2**62))


@pytest.fixture
def clock(isolated_cache, monkeypatch):
    now = {"t": datetime(2027, 1, 2, 3, tzinfo=timezone.utc)}
    monkeypatch.setattr(q, "_now", lambda: now["t"])

    def later(**kw):
        now["t"] += timedelta(**kw)
    yield later
    tl._open.clear()                                                                         # what a worker that "died" left behind


def register(**change) -> str:
    with q.ledger() as con:
        return tl.register(con, now=NOW, **(ASKED | change))


def taken(owner="w") -> q.Job:
    q.enqueue(q.BACKTEST, {})
    return q.claim(owner)


def tried(campaign: str, spec: str, *, series=None, **numbers) -> q.Job:
    job = taken()
    with q.looking(job, campaign, spec) as token:
        q.completed(job, token, run_digest="r", code_commit="abc", numbers=numbers, series=series or {"taker-1x": DAYS})
    assert q.finish(job.job_id, "w", result={})
    return job


def trials(campaign, **how):
    with q.read_ledger() as con:
        return tl.trials(con, campaign, **how)


def by_hand(*statements: str) -> None:
    db = sqlite3.connect(q.db_path())
    try:
        for s in statements:
            db.execute(s)
        db.commit()
    finally:
        db.close()


def test_what_is_written_comes_back(clock):
    campaign = register(human_prior_cutoff=date(2026, 12, 30))
    job = tried(campaign, A, change=0.25)
    [got] = trials(campaign, names=["taker-1x"])
    assert (got.job_id, got.role, got.name, got.status, got.sealed, got.numbers, got.series) == (job.job_id, "candidate", "90 days", "completed", False, {"change": 0.25}, {"taker-1x": DAYS})
    assert trials(campaign)[0].series == {}                                                  # only what is asked for is unpacked
    with q.read_ledger() as con:
        found = tl.campaign(con, campaign)
        assert (found.period, found.role(A), found.human_prior_cutoff, len(found.specs)) == (("2021-01-01", "2025-12-31"), "candidate", "2026-12-30", 3)
        assert tl.verify(con) == {"campaigns": 1, "looks": 1, "trials": 1, "validation_reports": 0}


@pytest.mark.parametrize("change, code", [
    (dict(specs=[tl.Registered("a", "registered", "x")]), "one-candidate-needed"),
    (dict(specs=[tl.Registered("a", "candidate", "x"), tl.Registered("b", "candidate", "y")]), "one-candidate-needed"),
    (dict(specs=[tl.Registered("a", "candidate", "x"), tl.Registered("a", "registered", "y")]), "duplicate-spec"),
    (dict(specs=[tl.Registered("a", "candidate", "x"), tl.Registered("b", "look", "y")]), "unknown-role"),
    (dict(stage=True), "stage-or-cutoff"), (dict(stage=3), "stage-or-cutoff"), (dict(ingest_cutoff=True), "stage-or-cutoff"), (dict(ingest_cutoff=0), "stage-or-cutoff"),
    (dict(hypothesis="  "), "question-needed"), (dict(period=(date(2021, 1, 1),) * 2), "period-empty"), (dict(carried_from="nobody"), "unknown-campaign")])
def test_a_campaign_that_is_refused_leaves_nothing(clock, change, code):
    with pytest.raises(tl.Refused, match=code):
        register(**change)
    with q.read_ledger() as con:
        assert tl.verify(con)["campaigns"] == 0


def _book(*names: str, days: int = 20) -> str:
    return json.dumps({"kind": "strategy_book"} | {n: {"rule": {"days": days}} for n in names})


def test_a_campaign_that_only_explains(clock):
    """It goes on from another one, holds no combination, and hides nothing: nothing in it can earn anything."""
    why = [tl.Registered(_book("trend_legs", days=d), "explains", f"{d}") for d in (10, 30)]
    with pytest.raises(tl.Refused, match="explains-what"):
        register(specs=why)
    before = register()
    tried(before, A)
    with pytest.raises(tl.Refused, match="one-candidate-needed"):
        register(specs=[*why, tl.Registered(_book("trend_legs", "strong_weak"), "explains", "both")], carried_from=before)
    campaign = register(specs=why, carried_from=before)
    tried(campaign, why[0].sha256, change=0.5)
    [got] = trials(campaign)
    assert not got.sealed and got.numbers == {"change": 0.5}
    with q.read_ledger() as con:
        assert tl.looks_before(con, campaign) == 1


def test_the_second_exchange_stands_in_the_same_campaign(clock):
    """Registered before the first look, run after it, no try of its own; also the combination."""
    here = [tl.Registered(_book(*names), "candidate", "here " + "+".join(names)) for names in (("trend_legs",), ("strong_weak",), ("trend_legs", "strong_weak"))]
    there = [tl.Registered(s.text.replace('"kind"', '"venue": "other", "kind"'), "robustness", s.name.replace("here", "there")) for s in here]
    campaign = register(specs=[*here, *there])
    for s in (*here, *there):
        tried(campaign, s.sha256)
    assert [t.role for t in trials(campaign)] == ["candidate"] * 3 + ["robustness"] * 3
    on = register(carried_from=campaign)
    with q.read_ledger() as con:
        assert tl.looks_before(con, on) == 3


@pytest.mark.parametrize("table, column", [("campaigns", "name"), ("looks", "begun_utc"), ("trials", "numbers_json"), ("validation_reports", "results_json"), ("trial_series", "data")])
def test_no_row_is_ever_changed_or_removed(clock, table, column):
    campaign = register()
    tried(campaign, A)
    with q.ledger() as con:
        tl.report(con, now=NOW, campaign_id=campaign, kind="note", method={}, results={"p": 0.5})
    for statement in (f"UPDATE {table} SET {column} = 'x'", f"DELETE FROM {table}"):
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            by_hand(statement)


@pytest.mark.parametrize("table, harm", [
    ("campaigns", "UPDATE campaigns SET hypothesis = 'What fell'"), ("looks", "DELETE FROM looks WHERE seq = 1"), ("looks", "DELETE FROM looks WHERE seq = 2"),
    ("trials", "UPDATE trials SET numbers_json = '{}' WHERE seq = 2"), ("trials", "UPDATE trials SET seq = 3 WHERE seq = 2"),
    ("trial_series", "UPDATE trial_series SET data = x'0102' WHERE rowid = 1"), ("trial_series", "UPDATE trial_series SET data = 7 WHERE rowid = 1"),
    ("trial_series", "DELETE FROM trial_series WHERE rowid = 1"), ("trial_series", "UPDATE trial_series SET data = (SELECT data FROM trial_series WHERE rowid = 2) WHERE rowid = 1")])
def test_who_goes_around_the_lock_breaks_the_chain_and_nothing_is_written_any_more(clock, table, harm):
    campaign = register()
    tried(campaign, A, x=1)
    tried(campaign, B, x=2, series={"taker-1x": tl.Days(DAYS.first, 1, (1, 2, 3, 4))})
    by_hand(f"DROP TRIGGER {table}_no_update", f"DROP TRIGGER {table}_no_delete", harm)
    job = taken()
    with pytest.raises(tl.LedgerBroken):
        register()
    with pytest.raises(tl.LedgerBroken), q.looking(job, campaign, C):
        pytest.fail("it may not look")
    assert q.finish(job.job_id, "w", error_code="ledger-broken") and q.get(job.job_id).status == "failed"


def test_the_sign_of_the_ledger_changes_with_every_row(clock):
    signs = []

    def sign():
        with q.read_ledger() as con:
            signs.append(tl.head(con))

    sign()
    campaign = register()
    sign()
    job = taken()
    with q.looking(job, campaign, A) as token:
        sign()
        q.completed(job, token, run_digest="r", code_commit=None, numbers={}, series={"x": DAYS})
    sign()
    with q.ledger() as con:
        tl.report(con, now=NOW, campaign_id=campaign, kind="decision", method={}, results={})
    sign()
    assert len(set(signs)) == 5


def test_the_sign_goes_out_every_day(clock):
    from api.data.supervisor_store import SupervisorStore
    from api.data.telegram_notifier import TelegramNotifier

    def told():
        text = TelegramNotifier(SupervisorStore(), bot_token="123456:x", chat_id="-100999").build_digest_message(now_utc=datetime(2027, 1, 2, 8, tzinfo=timezone.utc))
        return [line for line in text.splitlines() if "Ledger" in line]

    assert told() == []                                                                      # asking makes no database
    tried(register(), A)
    with q.read_ledger() as con:
        assert told() == [f"Ledger of the tests: 1 campaigns, 1 looks, sign {tl.head(con)[:16]}"]
    by_hand("DROP TRIGGER looks_no_delete", "DELETE FROM looks")
    assert len(told()) == 1 and "changed or damaged" in told()[0]


# --- strategies together (D21, U10) --------------------------------------------------------------------------------------

def book(role="candidate", cutoff=7, **rules) -> tl.Registered:
    """`trend_legs=20`: that strategy is in it, with this number in its rule."""
    parts = {s: {"share": 1 / len(rules), "rule": {"n": rules[s]}} if s in rules else None for s in tl.STRATEGIES}
    return tl.Registered(json.dumps({"kind": "strategy_book", "ingest_cutoff": cutoff, **parts}), role, "x")


TREND, WEAK, SPOT = book(trend_legs=1), book(strong_weak=2), book(spot_season=3)
ALL = book(trend_legs=1, strong_weak=2, spot_season=3)


def test_what_explains_a_combination_may_stand_beside_it(clock):
    without = tl.Registered(ALL.text.replace('"ingest_cutoff": 7', '"ingest_cutoff": 7, "compass": null'), "explains", "without the compass")
    assert register(specs=[TREND, WEAK, SPOT, ALL, without, tl.Registered(without.text.replace("null", "1"), "robustness", "y")])


def test_a_book_that_is_no_book_is_refused(clock):
    odd = tl.Registered(json.dumps({"kind": "strategy_book", "trend_legs": True, "strong_weak": True}), "candidate", "x")
    with pytest.raises(tl.Refused, match="combination-after-the-look"):
        register(specs=[TREND, WEAK, odd])


@pytest.mark.parametrize("specs", [
    [ALL], [TREND, WEAK, ALL], [TREND, WEAK, book(trend_legs=1, strong_weak=9)], [TREND, WEAK, book("explains", trend_legs=1, strong_weak=2)],
    [TREND, WEAK, SPOT, book(trend_legs=1, strong_weak=2)], [TREND, WEAK, SPOT, ALL, book("explains", trend_legs=1, strong_weak=2)],
    [TREND, WEAK, book(trend_legs=1, strong_weak=2), book("robustness", trend_legs=1, strong_weak=2, spot_season=3)], [TREND, tl.Registered(WEAK.text, "registered", "x"), book(trend_legs=1, strong_weak=2)]])
def test_a_combination_without_its_parts_is_refused(clock, specs):
    with pytest.raises(tl.Refused, match="combination-after-the-look"):
        register(specs=specs)


def test_three_strategies_and_the_three_together(clock):
    campaign = register(specs=[TREND, WEAK, SPOT, ALL])
    for spec in (TREND, ALL):
        tried(campaign, spec.sha256)
    for twice in ([TREND, book(trend_legs=8)], [TREND, WEAK, SPOT, ALL, book(trend_legs=8)], [book(trend_legs=8), TREND, WEAK, book(trend_legs=1, strong_weak=2)]):
        with pytest.raises(tl.Refused, match="one-candidate-per-strategy"):                  # four versions of one strategy are not four strategies
            register(specs=twice)
    with pytest.raises(tl.Refused, match="one-candidate"):
        register(specs=[TREND, tl.Registered("a", "candidate", "x")])


@pytest.mark.parametrize("seen", [TREND, book(trend_legs=1, cutoff=8), book(trend_legs=55)])
def test_who_has_seen_a_part_may_not_combine_it_any_more(clock, seen):
    """Also with other numbers: who has seen one version of a strategy knows something about it."""
    waiting = register(specs=[TREND, WEAK, book(trend_legs=1, strong_weak=2)])                # registered in time, but not run yet
    other = register(specs=[seen])
    register(specs=[TREND, WEAK, book(trend_legs=1, strong_weak=2)])                          # nobody has looked: still allowed
    tried(other, seen.sha256)
    with pytest.raises(tl.Refused, match="combination-after-the-look"):
        register(specs=[TREND, WEAK, book(trend_legs=1, strong_weak=2)])
    job = taken()
    with pytest.raises(tl.Refused, match="combination-after-the-look"), q.looking(job, waiting, book(trend_legs=1, strong_weak=2).sha256):
        pytest.fail("it may not look")
    q.finish(job.job_id, "w", error_code="x")
    tried(waiting, WEAK.sha256)                                                              # a part by itself stays open
    assert register(stage=2, specs=[TREND, WEAK, book(trend_legs=1, strong_weak=2)])          # new days have been seen by nobody


def test_no_decision_while_somebody_is_still_looking(clock):
    campaign, job = register(), taken()
    with q.looking(job, campaign, A):
        with pytest.raises(tl.Refused, match="another-look-is-open"), q.ledger() as con:
            tl.report(con, now=NOW, campaign_id=campaign, kind="decision", method={}, results={})
        with q.ledger() as con:
            tl.report(con, now=NOW, campaign_id=campaign, kind="note", method={}, results={})
        q.finish(job.job_id, "w", error_code="x")
    with q.ledger() as con:
        tl.report(con, now=NOW, campaign_id=campaign, kind="decision", method={}, results={})


def test_after_the_decision_a_campaign_is_closed(clock):
    campaign = register()
    tried(campaign, A)
    with q.ledger() as con:
        tl.report(con, now=NOW, campaign_id=campaign, kind="decision", method={}, results={})
    job = taken()
    with pytest.raises(tl.Refused, match="campaign-decided"), q.looking(job, campaign, B):
        pytest.fail("it may not look")
    with pytest.raises(tl.Refused, match="campaign-decided"), q.ledger() as con:
        tl.report(con, now=NOW, campaign_id=campaign, kind="decision", method={}, results={})


# --- who may look -------------------------------------------------------------------------------------------------------

def test_the_look_is_on_the_disk_before_there_is_a_token(clock):
    campaign, job = register(), taken()
    assert not tl.admitted(None) and not tl.admitted("anything")
    with q.looking(job, campaign, A) as token:
        db = sqlite3.connect(q.db_path())
        assert db.execute("SELECT look_id, job_id, spec_sha256 FROM looks").fetchall() == [(tl.look_behind(token).look_id, job.job_id, A)]
        db.close()
        assert tl.admitted(token)
    assert not tl.admitted(token)                                                            # the token dies with the job


def test_a_token_is_of_one_job_one_description_and_one_thread(clock):
    campaign, mine = register(), taken()
    other = taken()
    with q.looking(mine, campaign, A) as token:
        assert tl.admitted(token, A) and not tl.admitted(token, B) and not tl.admitted(tl.look_behind(token).look_id)
        with pytest.raises(tl.Refused, match="not-the-look"):
            q.completed(other, token, run_digest="r", code_commit=None, numbers={}, series={"x": DAYS})
        with ThreadPoolExecutor(1) as pool:
            assert not pool.submit(tl.admitted, token).result()
    with pytest.raises(tl.Refused, match="not-the-look"):                                    # the job is over
        q.completed(mine, token, run_digest="r", code_commit=None, numbers={}, series={"x": DAYS})


def test_what_hangs_in_the_air_breaks_the_ledger(clock):
    """The last row of a table can be cut off without a break in its own chain: what points at it then points at nothing."""
    first = register()
    register(carried_from=first)
    with q.ledger() as con:
        tl.report(con, now=NOW, campaign_id=first, kind="note", method={}, results={})
    by_hand("DROP TRIGGER campaigns_no_delete", "DELETE FROM campaigns WHERE seq = 2")
    with q.ledger():
        pass                                                                                 # cut off at the end, and nothing knew it: for this the sign goes out
    by_hand("DELETE FROM campaigns")
    with pytest.raises(tl.LedgerBroken, match="report"), q.ledger():
        pass


def test_a_look_that_was_not_written_gives_no_token(clock, monkeypatch):
    campaign, job, made = register(), taken(), []
    monkeypatch.setattr(tl, "admit", lambda *a: made.append(a))
    for spec, code in (("z", "unregistered-spec"), (A, "unknown-campaign")):
        with pytest.raises(tl.Refused, match=code), q.looking(job, campaign if spec == "z" else "nobody", spec):
            pytest.fail("it may not look")
    with monkeypatch.context() as mp:
        mp.setattr(tl, "_append", lambda *_: (_ for _ in ()).throw(RuntimeError("the power failed")))
        with pytest.raises(RuntimeError), q.looking(job, campaign, A):
            pytest.fail("it may not look")
    assert made == [] and trials_raw("looks") == 0


def trials_raw(table):
    with q.read_ledger() as con:
        return con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def test_who_lost_the_job_may_not_look_and_may_not_write(clock):
    campaign, job = register(), taken()
    with q.looking(job, campaign, A) as token:
        clock(minutes=11)
        with pytest.raises(tl.Refused, match="lease-lost"):
            q.completed(job, token, run_digest="r", code_commit=None, numbers={}, series={"x": DAYS})
    other = taken()                                                                          # this takes the new job, and settles the old one
    clock(minutes=11)
    with pytest.raises(tl.Refused, match="lease-lost"), q.looking(other, campaign, B):
        pytest.fail("it may not look")
    assert [t.status for t in trials(campaign)] == ["interrupted"]


def test_the_same_try_twice(clock):
    campaign = register()
    tried(campaign, A)
    job = taken()
    with pytest.raises(tl.Refused, match="duplicate-trial"), q.looking(job, campaign, A):
        pytest.fail("it may not look")
    q.finish(job.job_id, "w", error_code="duplicate-trial")
    job = taken()
    with q.looking(job, campaign, B):
        q.finish(job.job_id, "w", error_code="funding-gap")                                  # a try that failed may be done again, and both count
    tried(campaign, B)
    assert [(t.spec_sha256, t.status, t.error_code) for t in trials(campaign)] == [(A, "completed", None), (B, "failed", "funding-gap"), (B, "completed", None)]
    second = register(carried_from=campaign)
    tried(second, A)
    with q.read_ledger() as con:
        assert (tl.looks_before(con, campaign), tl.looks_before(con, second), tl.looks_before(con, "nobody")) == (0, 3, 0)
    checks = register(specs=[tl.Registered("a", "candidate", "x"), tl.Registered("b", "robustness", "y")])
    for spec in (A, B):
        tried(checks, spec)
    third = register(carried_from=checks)
    with q.read_ledger() as con:
        assert tl.looks_before(con, third) == 1                                              # a check of sturdiness is no try


# --- a worker that dies (U2) --------------------------------------------------------------------------------------------

def until(stage: int, campaign: str, job: q.Job) -> None:
    """A worker that dies after this many steps: it writes nothing more, and gives nothing back."""
    if stage == 0:                                                                           # taken, nothing else
        return
    look = q.looking(job, campaign, A)
    token = look.__enter__()
    if stage >= 2:                                                                           # the trial too
        q.completed(job, token, run_digest="r", code_commit=None, numbers={}, series={"x": DAYS})
    if stage == 3:                                                                           # and the answer
        assert q.finish(job.job_id, "w", result={"ok": 1})


@pytest.mark.parametrize("stage, job_after, looked", [(0, "claimed", []), (1, "interrupted", ["interrupted"]), (2, "interrupted", ["completed"]), (3, "done", ["completed"])])
def test_a_worker_that_dies_leaves_no_look_or_one_look_with_one_trial(clock, stage, job_after, looked):
    campaign, job = register(), taken()
    until(stage, campaign, job)
    clock(minutes=11)
    again = q.claim("next")
    assert (again.job_id if again else None) == (job.job_id if stage == 0 else None)         # only who never looked is done again
    assert q.get(job.job_id).status == job_after
    clock(minutes=11)
    q.claim("third")
    assert [t.status for t in trials(campaign)] == looked and trials_raw("trials") == len(looked)


def test_an_answer_without_its_trial_is_refused(clock):
    campaign, job = register(), taken()
    with q.looking(job, campaign, A):
        with pytest.raises(RuntimeError, match="without its trial"):
            q.finish(job.job_id, "w", result={"secret": 1})
    assert q.get(job.job_id).status == "claimed" and q.get(job.job_id).result is None


def test_who_is_asked_to_stop(clock):
    campaign, job = register(), taken()
    assert not q.asked_to_stop(job.job_id) and q.cancel(job.job_id) and q.asked_to_stop(job.job_id)
    with q.looking(job, campaign, A):
        q.finish(job.job_id, "w", error_code=q.STOPPED)
    assert q.get(job.job_id).status == "cancelled" and not q.cancel(job.job_id)
    assert [(t.status, t.error_code) for t in trials(campaign)] == [("cancelled", q.STOPPED)]


# --- what stays closed (U3, D9) -----------------------------------------------------------------------------------------

def test_an_explanation_is_closed_until_the_decision(clock):
    campaign = register()
    tried(campaign, C, change=0.987654)
    for kind in (None, "note"):
        if kind:
            with q.ledger() as con:
                tl.report(con, now=NOW, campaign_id=campaign, kind=kind, method={}, results={})
        [shut] = trials(campaign, names=["taker-1x"])
        assert shut.sealed and shut.numbers is None and shut.series is None and len(shut.digest) == 64 and "987654" not in repr(shut)
    other = register()
    with q.ledger() as con:
        tl.report(con, now=NOW, campaign_id=other, kind="decision", method={}, results={})
    with q.read_ledger() as con:                                                             # the proof itself counts with it
        assert tl.trials(con, campaign, names=["taker-1x"], for_the_proof=True)[0].series == {"taker-1x": DAYS}
    assert trials(campaign)[0].sealed                                                        # the decision of another one opens nothing
    with q.ledger() as con:
        tl.report(con, now=NOW, campaign_id=campaign, kind="decision", method={}, results={})
    [open_] = trials(campaign, names=["taker-1x"])
    assert not open_.sealed and open_.numbers == {"change": 0.987654} and open_.series == {"taker-1x": DAYS}


# --- small parts --------------------------------------------------------------------------------------------------------

def test_a_thousand_series_come_back_to_the_bit():
    rng = random.Random(1)
    for _ in range(1_000):
        days = tl.Days(date(2021, 1, 1), rng.randrange(1, 10**12), tuple(rng.randrange(-2**63, 2**63) >> rng.randrange(64) for _ in range(rng.randrange(1, 60))))
        assert tl.unpack(days.about(), tl.CODEC, days.packed()) == days
    long = tl.Days(date(2019, 1, 1), 10**10, tuple(round(rng.gauss(0, 2e8)) for _ in range(3_000)))    # 200 dollars a day on 10,000
    assert len(long.packed()) <= 24 * 1024
    with pytest.raises(tl.LedgerBroken):
        tl.unpack(long.about(), "other/v1", long.packed())


def test_the_change_of_a_day():
    days = tl.Days(date(2021, 1, 1), 1_000, (100, -550, -550, 300, 300))
    assert days.returns() == [0.1, -0.5, -1.0, 0.0, 0.0]                                     # nothing left: nothing more is earned
    assert days.returns(1_000) == [0.1, -0.55, -0.55, 0.0, 0.0]
    for bad in (0, -5, True, 1.5):
        with pytest.raises(ValueError):
            days.returns(bad)


@pytest.mark.parametrize("micro", [(), (1.5,), (True,), (2**63,)])
def test_a_series_is_whole_and_fits(micro):
    with pytest.raises(ValueError):
        tl.Days(date(2021, 1, 1), 1, micro).packed()


def test_a_trial_that_is_half_is_refused(clock):
    campaign, job = register(), taken()
    with q.looking(job, campaign, A) as token:
        for bad in (dict(status="completed"), dict(status="completed", series={"x": DAYS}, error_code="x"), dict(status="failed"), dict(status="lost", error_code="x")):
            with pytest.raises(ValueError), q.ledger() as con:
                tl.record(con, now=NOW, look_id=tl.look_behind(token).look_id, **bad)
        with pytest.raises(ValueError), q.ledger() as con:                                   # not a number is no number
            tl.record(con, now=NOW, look_id=tl.look_behind(token).look_id, status="completed", series={"x": DAYS}, numbers={"x": float("nan")})
    with q._connection() as con, pytest.raises(RuntimeError, match="transaction"):
        tl.register(con, now=NOW, **ASKED)


def test_version_2_becomes_version_3_and_keeps_its_jobs(clock):
    done = q.enqueue("lake_probe", {"a": 1})
    q.claim("w")
    q.finish(done, "w", result=5)
    same = q.submit({}, "Q", b"1")
    db = sqlite3.connect(q.db_path())
    old = db.execute("SELECT sql FROM sqlite_master WHERE name = 'jobs'").fetchone()[0].replace(", 'interrupted'", "").replace(",\n      cancel_asked_utc TEXT", "")
    names = [r[1] for r in db.execute("PRAGMA table_info(jobs)") if r[1] != "cancel_asked_utc"]
    db.executescript(f"DROP INDEX jobs_open; DROP INDEX jobs_same_question; ALTER TABLE jobs RENAME TO x; {old}; INSERT INTO jobs SELECT {', '.join(names)} FROM x; DROP TABLE x;"
                     + "".join(f"DROP TABLE {t};" for t in (*tl.TABLES, "trial_series")) + "CREATE INDEX jobs_open ON jobs (status, created_utc); PRAGMA user_version = 2;")
    db.close()
    assert q.get(done).result == 5 and q.submit({}, "Q", b"1").job_id == same.job_id and q.cancel(same.job_id)
    assert register() and json.loads(json.dumps(q.counts()))["cancelled"] == 1
