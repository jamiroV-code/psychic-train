"""What a start of the API fetches at once and what may wait (download fix 3)."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from api.data import cache, chain_growth_config, defillama_adapter, etf_flows_adapter, fred_adapter, onchain_sources, stored_checks
from api.data.dataset_registry import REGISTRY, DatasetRegistry, DatasetSpec
from api.data.freshness_supervisor import DatasetRunResult, FreshnessSupervisor, running_commit
from api.data.supervisor_store import SupervisorStore

T0 = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
SPEC = DatasetSpec(dataset_id="macro", domain="regime", provider="fred", recovery_mode="backfillable", calendar_profile="macro_lag_2bd",
                   freshness_ttl_seconds=21600, stale_after_seconds=432000, proactive_lead_seconds=600, priority=2)


def start(at: datetime, result: DatasetRunResult | None = None, *, commit="abc", check=lambda: True, symbols=None) -> tuple[bool, SupervisorStore]:
    """One life of the API: start at `at`, run what is due in the first minute. Was the source fetched?"""
    runs = []

    def fetch(ctx):
        runs.append(ctx)
        return result or DatasetRunResult(status="current", last_bar_utc=at - timedelta(days=1), updated=True)
    clock = {"utc": at, "mono": 100.0}
    sup = FreshnessSupervisor(registry=DatasetRegistry((SPEC,)), handlers={"macro": fetch}, utc_clock=lambda: clock["utc"],
                              mono_clock=lambda: clock["mono"], commit=commit, stored_checks={"macro": check} if check else {})
    sup.initialize()
    clock["utc"], clock["mono"] = at + timedelta(seconds=30), 130.0
    if symbols:
        sup.enqueue_symbol("macro", symbols)
    sup.step(wait=True)
    return bool(runs), sup.store


LATER = T0 + timedelta(hours=1)


def test_a_fresh_source_waits_for_its_own_time(isolated_cache):
    assert start(T0)[0]
    fetched, store = start(LATER)
    assert not fetched
    assert store.get_dataset_state("macro")["next_refresh_utc"] == "2026-12-04T17:50:30Z"      # untouched
    assert start(T0 + timedelta(hours=5, minutes=51))[0]


def broken():
    raise OSError("damaged")


@pytest.mark.parametrize("second", [
    {"check": None}, {"check": lambda: False}, {"check": broken}, {"commit": "def"}, {"commit": None}],
    ids=["no check", "no rows", "damaged", "other commit", "commit unknown"])
def test_any_doubt_means_fetching(isolated_cache, second):
    assert start(T0)[0]
    assert start(LATER, **second)[0]


@pytest.mark.parametrize("change", [
    "status = 'warning'", "next_refresh_utc = NULL", "last_success_utc = NULL", "fetched_by_commit = NULL",
    "last_success_utc = '2026-12-04T06:00:00Z'", "last_success_utc = '2026-12-05T06:00:00Z'", "last_bar_utc = '2026-11-20T00:00:00Z'",
    "next_refresh_utc = '2026-12-09T00:00:00Z'", "next_refresh_utc = 'x'", "internal_gaps_json = '[\"2026-12-01\"]'"])
def test_a_row_that_is_not_wholly_good_means_fetching(isolated_cache, change):
    _, store = start(T0)
    with store.write_tx() as conn:
        conn.execute(f"UPDATE dataset_state SET {change}")
    assert start(LATER)[0]


def test_a_source_without_a_newest_bar_is_judged_by_the_rest(isolated_cache):
    start(T0, DatasetRunResult(status="current"))
    assert not start(LATER)[0]


def test_a_fetch_that_was_not_whole_is_done_again(isolated_cache):
    start(T0, DatasetRunResult(status="warning", reason="partial"))
    assert start(T0 + timedelta(seconds=40))[0]


def test_an_older_store_gains_the_column_and_is_fetched(isolated_cache):
    _, store = start(T0)
    db = sqlite3.connect(store.db_path)
    db.execute("ALTER TABLE dataset_state DROP COLUMN fetched_by_commit")
    db.commit()
    db.close()
    fetched, store = start(LATER)
    assert fetched and store.get_dataset_state("macro")["fetched_by_commit"] == "abc"


def test_the_commit_is_that_of_this_checkout():
    assert len(running_commit()) == 40


# --- the checks on stored data ------------------------------------------------------------------------------------------

def frame(rows: int = 3) -> pd.DataFrame:
    return pd.DataFrame({"date": pd.date_range("2026-12-01", periods=rows).strftime("%Y-%m-%d"), "value": 1.0})


def put(path, df) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path)


def test_every_check_belongs_to_a_source_and_says_no_to_an_empty_store(isolated_cache, tmp_path, monkeypatch):
    monkeypatch.setenv("SCREENER_HTF_ROOT", str(tmp_path / "htf"))
    assert set(stored_checks.CHECKS) <= {s.dataset_id for s in REGISTRY.all()}
    assert not any(check() for check in stored_checks.CHECKS.values())


def fred_paths():
    return [cache.liquidity_series_path(s) for s in (fred_adapter.WALCL, fred_adapter.TGA_WEDNESDAY, fred_adapter.TGA,
                                                     fred_adapter.RRP, fred_adapter.BROAD_DOLLAR)]


def onchain_paths(dataset_id: str):
    return [cache.onchain_series_path(spec.source, chain.id, metric) for chain in chain_growth_config.load_chains() if chain.enabled
            for metric in chain_growth_config.METRICS if (spec := chain.metric(metric)) and spec.source_key
            and onchain_sources.SOURCES[spec.source].dataset_id == dataset_id]


def onchain_frame(rows: int = 3) -> pd.DataFrame:
    return frame(rows).assign(first_seen_utc="2026-12-04T00:00:00Z", as_of_utc="2026-12-04T00:00:00Z", revised=False, previous_value=0.0)


@pytest.mark.parametrize("dataset_id, paths, make", [
    ("fred_liquidity", fred_paths, frame),
    ("defillama_stablecoins", lambda: [cache.liquidity_series_path(defillama_adapter.SERIES_ID)], frame),
    ("onchain_growth", lambda: onchain_paths("onchain_growth"), onchain_frame),
    ("onchain_bnb", lambda: onchain_paths("onchain_bnb"), onchain_frame),
    ("onchain_solana", lambda: onchain_paths("onchain_solana"), onchain_frame),
    ("narrative_proxies", lambda: [cache.narrative_series_path("pytrends", "ai"), cache.exchange_series_path("ai")], frame),
])
@pytest.mark.parametrize("damage", ["none", "gone", "empty", "broken"])
def test_one_bad_file_is_enough_to_fetch(isolated_cache, dataset_id, paths, make, damage):
    files = paths()
    assert files
    for path in files:
        put(path, make())
    if damage == "gone":
        for path in files if dataset_id == "narrative_proxies" else files[-1:]:   # which words exist is not written down anywhere
            path.unlink()
    elif damage == "empty":
        put(files[-1], make(0))
    elif damage == "broken":
        files[-1].write_bytes(files[-1].read_bytes()[:-20])
    try:
        good = stored_checks.CHECKS[dataset_id]()
    except Exception:
        good = False                                             # `initialize` takes an error as "no"
    assert good is (damage == "none")


def test_liqtide_needs_its_days_the_raw_answers_and_the_etf_flows(isolated_cache):
    check = stored_checks.CHECKS["liqtide"]
    cache.write_liqtide_payload("2026-12-03", frame(1))
    cache.write_liqtide_raw("2026-12-03", {"value": 1})
    assert not check()
    put(etf_flows_adapter.cache_path(), frame().rename(columns={"value": "net_flow_usd_m"}))
    assert check()
    cache.liqtide_raw_path("2026-12-03").write_text("{", encoding="utf-8")
    with pytest.raises(ValueError):
        check()
