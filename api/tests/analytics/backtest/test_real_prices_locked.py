"""No result on real prices before Step 6 (T2, plan P7), and nobody can go around it."""
from __future__ import annotations

import ast
from dataclasses import replace
from functools import partial
import json
import sqlite3

import pandas as pd
import pytest

from api.analytics.backtest import campaigns, costs, data, grades, run, spec as specs
from api.analytics.backtest.spec import SpecError
from api.analytics.trading_policy import trading_allowed
from api.data import cache, catalog_store as cs, experiments_queue as queue, trial_ledger
from api.scripts import backtest_parity, made_up_store, research_worker
from api.tests.analytics.backtest.conftest import copy_of
from api.tests.analytics.backtest.test_fast_path import a_spec as any_spec
from api.tests.analytics.backtest.test_basket import a_basket
from api.tests.analytics.backtest.test_strategy_book import a_book
from api.tests.data.test_catalog_store import CLOSE, T0, put, rows
from api.tests.tooling_guards._common import API_DIR, walk_py

MADE = "ohlcv:hyperliquid-perp-all:BTC:1h:close"
WINDOW = (made_up_store.LIVE - pd.Timedelta(days=2), made_up_store.LIVE)
MONEY = {"engine", "ledger", "costs", "funding", "margin", "market", "report", "run", "direction_single", "strategy_book", "book_report"}


def a_spec(cutoff, **change):
    """With the fixed size that the proof asks for."""
    return any_spec(cutoff, **(dict(sizing=dict(gross_exposure=1.5, mode="fixed_notional")) | change))


def refused(monkeypatch, series_id):
    """The answer of the closed door, and that it was closed before anything was read."""
    asked = []
    with monkeypatch.context() as mp:
        mp.setattr(cs, "_read", lambda *a, **k: asked.append(a))
        with pytest.raises(SpecError) as e:
            data.outcome_frame([series_id], *WINDOW, ingest_cutoff=10**6)
    assert asked == []
    return e.value.code


def test_a_store_of_the_site_stays_closed(isolated_cache, monkeypatch):
    put(rows(CLOSE, [1.0, 2.0]))
    assert refused(monkeypatch, CLOSE) == "needs-trial-ledger"
    (cs.lake_root() / data.MARK).write_text("by hand")                                       # a copy with the mark put in
    assert refused(monkeypatch, CLOSE) == "needs-trial-ledger"
    seen = data.decision_frame([CLOSE], pd.Timestamp.now("UTC"), ingest_cutoff=data.newest_run())
    assert seen.series(CLOSE).tolist() == [1.0, 2.0]                                         # what was known stays open


def test_one_real_load_closes_a_made_up_store(made_up, tmp_path, monkeypatch):
    with made_up_store.opened(copy_of(made_up, tmp_path / "copy")):
        assert len(data.outcome_frame([MADE], *WINDOW, ingest_cutoff=1).series(MADE)) == 48       # the first load ends before `LIVE`
        put(rows(CLOSE, [1.0]))
        assert refused(monkeypatch, MADE) == "needs-trial-ledger"


def test_the_job_is_refused_on_a_real_store_before_it_reads(isolated_cache, monkeypatch):
    """Through the queue and the worker, as a replay is really asked."""
    put(rows(CLOSE, [1.0, 2.0]))
    (cs.lake_root() / data.MARK).write_text("by hand")
    asked = []
    monkeypatch.setattr(cs, "_read", lambda *a, **k: asked.append(a))
    job = queue.enqueue(queue.BACKTEST, a_spec(1).model_dump(mode="json"), ingest_cutoff=1)
    assert research_worker.work_once(research_worker.Heart("w"))
    assert (queue.get(job).status, queue.get(job).error_code, asked) == ("failed", "needs-trial-ledger", [])
    assert not (cache.data_root() / "research").exists()


@pytest.fixture
def real(made_up, tmp_path):
    """The made-up store with one real load in it: for the lock this is the store of the site."""
    with made_up_store.opened(copy_of(made_up, tmp_path / "real")):
        put(rows(CLOSE, [1.0]))
        yield


def a_campaign(**tries):
    """`name=(role, description)`. The file as the owner would give it."""
    raw = json.dumps(dict(name="t", hypothesis="h", stage=1, human_prior_cutoff=None, carried_from=None,
                          tries=[dict(name=n, role=role, spec=spec.model_dump(mode="json")) for n, (role, spec) in tries.items()]))
    with queue.ledger() as con:
        return trial_ledger.register(con, now=queue.stamp(), **campaigns.read(raw))


def asked(campaign, spec, before=lambda job: None):
    job = queue.enqueue(queue.BACKTEST, {"campaign_id": campaign, "spec": spec.model_dump(mode="json")})
    before(job)
    assert research_worker.work_once(research_worker.Heart("w"))
    return queue.get(job)


def tried(campaign, *names):
    with queue.read_ledger() as con:
        return trial_ledger.trials(con, campaign, names=names)


def test_a_registered_try_looks_at_real_prices_and_is_counted_first(real, monkeypatch):
    """U1: when the first question goes to the store, the look is on the disk, and the trial before the answer."""
    spec, order = a_spec(1), []
    campaign = a_campaign(mine=("candidate", spec), other=("registered", a_spec(1, instrument="ETH")))
    for module, name in ((cs, "_read"), (queue, "finish")):
        def first(*a, _real=getattr(module, name), _name=name, **k):
            with sqlite3.connect(queue.db_path()) as db:
                order.append((_name, *(db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("looks", "trials"))))
            return _real(*a, **k)
        monkeypatch.setattr(module, name, first)
    done = asked(campaign, spec)
    assert (done.status, done.error_code) == ("done", None)
    assert set(order[:-1]) == {("_read", 1, 0)} and order[-1] == ("finish", 1, 1)
    [trial] = tried(campaign, "taker-1x", "slow-mix")
    assert trial.trial_id == done.result["trial_id"] and trial.numbers["results"] == done.result["results"]
    for name, days in trial.series.items():
        told = (done.result["results"] | done.result["yardsticks"])[name]
        assert len(days.micro) == 15 and (days.start_micro + sum(days.micro)) / 1e6 == pytest.approx(told["account_end"], abs=1e-6)
    assert refused(monkeypatch, MADE) == "needs-trial-ledger"                                # the token died with the job
    again = asked(campaign, spec)
    assert (again.status, again.error_code, again.result) == ("failed", "duplicate-trial", None)
    unknown = asked(campaign, a_spec(1, instrument="SOL"))
    assert (unknown.error_code, len(tried(campaign))) == ("unregistered-spec", 1)


@pytest.mark.parametrize("token", ["", "x", "00000000-0000-0000-0000-000000000000"])
def test_a_token_that_was_made_up_opens_nothing(real, monkeypatch, token):
    asked_ = []
    monkeypatch.setattr(cs, "_read", lambda *a, **k: asked_.append(a))
    for way in (lambda: data.outcome_frame([MADE], *WINDOW, ingest_cutoff=1, token=token), lambda: run.run(a_spec(1), cache.data_root() / "x", token=token)):
        with pytest.raises(SpecError) as e:
            way()
        assert e.value.code == "needs-trial-ledger"
    assert asked_ == []


def test_the_token_of_another_job_opens_nothing(real, monkeypatch):
    first, second = a_spec(1), a_spec(1, instrument="ETH")
    campaign = a_campaign(mine=("candidate", first), other=("registered", second))
    queue.enqueue(queue.BACKTEST, {})
    asked_, job = [], queue.claim("w")
    monkeypatch.setattr(cs, "_read", lambda *a, **k: asked_.append(a))
    with queue.looking(job, campaign, trial_ledger.Registered(specs.text(first), "x", "x").sha256) as token:
        with pytest.raises(SpecError, match="needs-trial-ledger"):
            run.run(second, cache.data_root() / "x", token=token)
    with pytest.raises(SpecError, match="needs-trial-ledger"):                               # a token that was kept after its job
        data.outcome_frame([MADE], *WINDOW, ingest_cutoff=1, token=token)
    assert asked_ == []


@pytest.mark.parametrize("dies_at", ["completed", "_atomic_to_parquet"])
def test_no_file_before_the_trial(real, monkeypatch, dies_at):
    """U2: a worker that is killed just before its trial leaves no file; one that is killed just after it has the trial."""
    class Killed(BaseException):
        pass

    spec = a_spec(1)
    campaign = a_campaign(mine=("candidate", spec))
    monkeypatch.setattr(queue if dies_at == "completed" else cache, dies_at, lambda *a, **k: (_ for _ in ()).throw(Killed()))
    queue.enqueue(queue.BACKTEST, {"campaign_id": campaign, "spec": spec.model_dump(mode="json")})
    with pytest.raises(Killed):
        research_worker.work_once(research_worker.Heart("w"))
    assert not [p for p in (cache.data_root() / "research").rglob("*") if p.is_file()]
    with queue.read_ledger() as con:
        assert trial_ledger.verify(con)["trials"] == (dies_at != "completed")


def test_a_try_that_fails_or_is_stopped_is_counted_and_leaves_no_numbers(real, monkeypatch):
    first, second = a_spec(1), a_spec(1, instrument="ETH")
    campaign = a_campaign(mine=("candidate", first), other=("registered", second))
    early = research_worker.JobError
    real_load = run.market.load
    monkeypatch.setattr(run.market, "load", lambda *a, **k: (real_load(*a, **k), queue.cancel(running[0]))[0])
    running = []
    stopped = asked(campaign, first, running.append)
    monkeypatch.setattr(run.market, "load", lambda *a, **k: (_ for _ in ()).throw(early("funding-gap")))
    failed = asked(campaign, second)
    assert [(j.status, j.error_code, j.result) for j in (stopped, failed)] == [("cancelled", queue.STOPPED, None), ("failed", "funding-gap", None)]
    assert [(t.status, t.error_code) for t in tried(campaign)] == [("cancelled", queue.STOPPED), ("failed", "funding-gap")]
    assert not list((cache.data_root() / "research").rglob("*.json"))


def test_an_explanation_gives_no_number_anywhere(real, caplog):
    """U3: not in the answer, not in a folder the site serves, not in the log."""
    spec = a_spec(1, instrument="ETH")
    campaign = a_campaign(mine=("candidate", a_spec(1)), why=("explains", spec))
    with caplog.at_level("DEBUG"):
        done = asked(campaign, spec)
    [trial] = tried(campaign, "taker-1x")
    assert done.result == {"sealed": True, "trial_id": trial.trial_id} and trial.sealed and trial.numbers is None
    folders = [p.relative_to(cache.data_root() / "research").parts[0] for p in (cache.data_root() / "research").rglob("result.json")]
    assert folders == ["sealed"] and "account_end" not in caplog.text
    with queue.ledger() as con:
        trial_ledger.report(con, now=queue.stamp(), campaign_id=campaign, kind="decision", method={}, results={})
    assert tried(campaign)[0].numbers["results"]["taker-1x"]["account_end"] > 0


def test_a_book_waits_until_its_spreads_are_measured(real, monkeypatch):
    book, asked_ = a_book(1, order=["trend_legs"], strong_weak=None, spot_season=None), []
    with pytest.raises(SpecError, match="prior-not-measured"):
        a_campaign(mine=("candidate", book))
    monkeypatch.setattr(cs, "_read", lambda *a, **k: asked_.append(a))
    monkeypatch.setattr(trial_ledger, "admitted", lambda *a: True)                           # also with a token that is right
    with pytest.raises(SpecError, match="prior-not-measured"):
        run.run(book, cache.data_root() / "x", token="t")
    assert asked_ == []
    monkeypatch.setitem(costs.PRIOR, "frozen", True)
    assert a_campaign(mine=("candidate", book))


def test_the_proof_of_a_campaign_through_the_worker(real, monkeypatch):
    """Too short a history: a note, and nothing opens. Then a year and more by hand: the decision, once, and the sealed one opens."""
    campaign = a_campaign(mine=("candidate", a_spec(1)), why=("explains", a_spec(1, instrument="ETH")))
    asked(campaign, a_spec(1))

    def prove(**more):
        job = queue.enqueue(queue.VALIDATION, {"campaign_id": campaign, **more})
        assert research_worker.work_once(research_worker.Heart("w"))
        return queue.get(job)

    assert prove().error_code == "tries-never-run" and prove(also_unrun=True).result == {"no_answer": "not-applicable-short-history"}
    asked(campaign, a_spec(1, instrument="ETH"))
    assert prove().result == {"no_answer": "not-applicable-short-history"} and tried(campaign)[1].sealed
    real_days, handed = grades.grade_1, []
    monkeypatch.setattr(grades, "grade_1", lambda c, t, **k: handed.append(t) or real_days(c, [replace(x, series={
        n: trial_ledger.Days(d.first, d.start_micro, d.micro * 60) for n, d in x.series.items()}) for x in t], draws=500, **k))
    done = prove()
    assert done.status == "done" and done.result["tries"] == 2 and len(done.result["grades"]) == 1
    assert all(t.series for t in handed[0]) and {"btc.1d.close", "ohlcv:hyperliquid-perp-all:BTC:1h:"} & set(handed[0][0].numbers["inputs"])
    assert not tried(campaign)[1].sealed and prove().error_code == "campaign-decided"


@pytest.mark.parametrize("change, code", [
    (dict(decision_time="00:00:30"), "clock-before-availability"), (dict(sizing=dict(gross_exposure=3.0, mode="fixed_notional")), "gross-above-leverage"),
    (dict(sizing=dict(gross_exposure=1.0, mode="compounding")), "fixed-size-required"),
    (dict(margin=dict(mode="isolated", leverage=500)), "leverage-exceeds-tier")])
def test_what_can_be_known_beforehand_costs_no_look(real, change, code):
    with pytest.raises(SpecError) as e:
        a_campaign(mine=("candidate", a_spec(1, **change)))
    assert e.value.code == code
    with queue.read_ledger() as con:
        assert trial_ledger.verify(con)["campaigns"] == 0


def test_a_campaign_is_about_the_same_days(real):
    with pytest.raises(SpecError) as e:
        a_campaign(mine=("candidate", a_spec(1)), other=("registered", a_spec(1, period=dict(start="2026-06-10", end="2026-06-23"))))
    assert e.value.code == "campaign-mismatch"


@pytest.mark.parametrize("period, fits", [(dict(start="2026-06-10", end="2026-06-23"), True), (dict(start="2026-01-01", end="2026-06-23"), False), (dict(start="2026-06-10", end="2026-12-30"), False)])
def test_what_tries_the_sturdiness_may_look_at_a_part_of_the_days(real, period, fits):
    tries = dict(mine=("candidate", a_spec(1)), other=("robustness", a_spec(1, period=period)))
    if fits:
        assert a_campaign(**tries)
        return
    with pytest.raises(SpecError) as e:
        a_campaign(**tries)
    assert e.value.code == "campaign-mismatch"


def test_an_empty_store_with_the_mark_is_closed(isolated_cache, monkeypatch):
    cs.register_series([CLOSE], "raw_exchange", dataset_id="x")
    (cs.lake_root() / data.MARK).write_text("")
    assert refused(monkeypatch, CLOSE) == "needs-trial-ledger"


def test_what_happened_is_read_up_to_the_cutoff(made_up):
    """The correction of 20 June came with a later load."""
    sid, day = "ohlcv:binance-usdm-hourly:BTCUSDT:1h:close", pd.Timestamp("2026-06-20", tz="UTC")
    with made_up_store.opened(made_up):
        with cs.reader() as con:
            runs = [r[0] for r in con.execute("SELECT DISTINCT regexp_extract(source_version, '/r([0-9]+)$', 1)::BIGINT FROM lake.obs_raw_exchange "
                                              "WHERE series_id = ? AND event_ts_utc = ?::TIMESTAMPTZ ORDER BY 1", [sid, day.isoformat()]).fetchall()]
        first, corrected = (data.outcome_frame([sid], day, day, ingest_cutoff=n).series(sid).iloc[0] for n in runs)
    assert corrected == pytest.approx(first * 1.003)


def test_the_made_up_store_never_goes_beside_something_else(tmp_path):
    (tmp_path / "x").write_text("1")
    with pytest.raises(SystemExit):
        made_up_store.make(tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["x"]


def test_the_program_goes_back_to_its_own_store(tmp_path):
    before = cache.CACHE_ROOT
    with pytest.raises(RuntimeError), made_up_store.opened(tmp_path):
        assert cs.lake_root().is_relative_to(tmp_path)
        raise RuntimeError
    assert cache.CACHE_ROOT == before


# --- nobody goes around it ----------------------------------------------------------------------------------------------

def makes(name: str, source: str) -> bool:
    """Calls the class `name`, under whatever name it was imported."""
    tree = ast.parse(source)
    names = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names if a.name == name}
    calls = [n.func for n in ast.walk(tree) if isinstance(n, ast.Call)]
    return any(isinstance(f, ast.Name) and f.id in names | {name} or isinstance(f, ast.Attribute) and f.attr == name for f in calls)


makes_an_outcome = partial(makes, "OutcomeFrame")


def imported(source: str) -> set[str]:
    out = set()
    for n in ast.walk(ast.parse(source)):
        if isinstance(n, ast.Import):
            out |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            out |= {n.module, *(f"{n.module}.{a.name}" for a in n.names)}
    return out


def knows_money(source: str) -> set[str]:
    return {name for name in imported(source) if name.startswith("api.analytics.backtest.")
            and (name.split(".")[3] in MONEY or name.endswith((".outcome_frame", ".OutcomeFrame")))}


def test_only_the_door_makes_an_outcome():
    package = API_DIR / "analytics" / "backtest"
    makers = [p.relative_to(API_DIR).as_posix() for p in walk_py(API_DIR)
              if "tests" not in p.relative_to(API_DIR).parts and makes_an_outcome(p.read_text(encoding="utf-8"))]
    assert makers == ["analytics/backtest/data.py"]
    readers = [p.name for p in walk_py(package) if "api.data.catalog_store" in imported(p.read_text(encoding="utf-8"))]
    assert readers == ["data.py"]                                                            # no other way into the store
    for way in ("from api.analytics.backtest.data import OutcomeFrame as F\nF(1, 2)", "from api.analytics.backtest import data\ndata.OutcomeFrame(1, 2)"):
        assert makes_an_outcome(way)


def test_only_the_market_is_made_from_an_outcome():
    """`engine.replay` walks through a `Market`, and nothing else in the program makes one."""
    for name, place in (("Market", "analytics/backtest/market.py"), ("Hours", "analytics/backtest/market.py")):
        makers = [p.relative_to(API_DIR).as_posix() for p in walk_py(API_DIR)
                  if "tests" not in p.relative_to(API_DIR).parts and makes(name, p.read_text(encoding="utf-8"))]
        assert makers == [place]


def test_only_the_job_of_the_worker_asks_for_a_token():
    def calls(source: str, *names: str) -> bool:
        return any(isinstance(n, ast.Call) and getattr(n.func, "attr", getattr(n.func, "id", "")) in names for n in ast.walk(ast.parse(source)))

    def knows(source: str) -> bool:
        return any(m.endswith(("trial_ledger", "experiments_queue")) or "trial_ledger." in m for m in imported(source))

    for names, place in ((("admit",), ["data/experiments_queue.py"]), (("looking",), ["scripts/research_worker.py"])):
        assert [p.relative_to(API_DIR).as_posix() for p in walk_py(API_DIR)
                if "tests" not in p.relative_to(API_DIR).parts and knows(source := p.read_text(encoding="utf-8")) and calls(source, *names)] == place
    for name in ("admit", "looking"):                                                        # also under another name
        others = [p for p in walk_py(API_DIR) if "tests" not in p.relative_to(API_DIR).parts and makes(name, p.read_text(encoding="utf-8")) and knows(p.read_text(encoding="utf-8"))]
        assert len(others) == 1
    assert makes("admit", "from api.data.trial_ledger import admit as x\nx('a')")
    assert calls("from api.data.trial_ledger import admit\nadmit('x')", "admit") and knows("from api.data.trial_ledger import admit")
    others = [p.name for p in walk_py(API_DIR) if "tests" not in p.relative_to(API_DIR).parts and p.name != "trial_ledger.py" and knows(p.read_text(encoding="utf-8"))
              and any(isinstance(n, ast.Attribute) and n.attr == "_open" or isinstance(n, ast.ImportFrom) and any(a.name == "_open" for a in n.names)
                      for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))))]
    assert others == []
    with open(trial_ledger.__file__, encoding="utf-8") as f:
        source = f.read()
    assert not calls(source, "connect") and not [m for m in imported(source) if m.startswith("api.")]


def test_only_the_proof_counts_with_what_is_sealed():
    """Nobody else may ask the ledger for the numbers of an explanation before the decision."""
    def asks(source: str) -> bool:
        return any(isinstance(n, ast.keyword) and n.arg == "for_the_proof" or isinstance(n, ast.keyword) and n.arg is None and "proof" in ast.unparse(n) for n in ast.walk(ast.parse(source)))

    assert [p.relative_to(API_DIR).as_posix() for p in walk_py(API_DIR)
            if "tests" not in p.relative_to(API_DIR).parts and asks(p.read_text(encoding="utf-8"))] == ["scripts/research_worker.py"]
    assert asks("ledger.trials(con, x, for_the_proof=True)") and asks("ledger.trials(con, x, **{'for_the_proof': True})") and not asks("ledger.trials(con, x)")


def test_what_a_basket_follows_is_written_down():
    """Every series of every step, so a source that may not be traded on can not hide in the second one (D5 (f))."""
    signal = dict(series="ohlcv:binance-usdm:BTCUSDT:1d:close", steps=[dict(op="spread", params={}, inputs={"y": "onchain:coinmetrics:BTC:1d:x"})], max_age_hours=48)
    found = run._signal(a_basket(1, direction_config=None, signal=signal))
    assert {"ohlcv:binance-usdm:BTCUSDT:1d:close", "onchain:coinmetrics:BTC:1d:x"} <= found and not all(map(trading_allowed, found))
    book = run._signal(a_book(1, compass=dict(coin="DOGE", short=5, long=20), direction_config=None))
    assert {"ohlcv:hyperliquid-perp-all:DOGE:1d:", "ohlcv:binance-usdm:ETHUSDT:1d:", "funding:hyperliquid-perp-all:SOL:1h:rate"} <= book and all(map(trading_allowed, book))


def test_the_parity_command_knows_no_money():
    with open(backtest_parity.__file__, encoding="utf-8") as f:
        assert knows_money(f.read()) == set()
    assert knows_money("from api.analytics.backtest import ledger") == {"api.analytics.backtest.ledger"}
    assert knows_money("from api.analytics.backtest.data import outcome_frame") == {"api.analytics.backtest.data.outcome_frame"}
    assert knows_money("import api.analytics.backtest.costs") == {"api.analytics.backtest.costs"}
