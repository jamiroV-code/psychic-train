"""Timetable v2 Slice 1a Step Zero tool (`api/scripts/pair_trading_timeline_step_zero.py`): it refuses to run while a
collector may write, on the checkout's own cache, or with its reports inside the data root; on the seeded world it
writes only its two reports, leaves the data tree unchanged, profiles the v1 composition, and audits the supply
archive point in time through the (fake) codec without printing a CoinGecko value."""
from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta, timezone

import pytest

from api.analytics.pair_trading import governance, screen, unlock_revisions
from api.analytics.pair_trading import unlock_measures as um
from api.data.pair_trading import budget, coingecko_store, identity, sources
from api.data.pair_trading import supply_archive as sa
from api.scripts import pair_trading_timeline_step_zero as sz
from api.scripts.pair_trading_seed import collection, universe
from api.scripts.pair_trading_seed import pair as pair_seed
from api.scripts.pair_trading_seed import screen as screen_seed
from api.scripts.pair_trading_seed import supply as supply_seed
from api.scripts.pair_trading_seed import timeline as timeline_seed
from api.tests.pair_trading.cg_fakes import FakeCodec


def _clear() -> None:
    sa.clear_cache()
    sources._LOADED.clear()
    identity._LOADED.clear()
    unlock_revisions._PARSED.clear()
    screen.clear_cache()


def _rec(cid: str, day: date, **kw) -> dict:
    base = {"coin_id": cid, "circulating_supply": "400000000", "max_supply": "1000000000",
            "total_supply": "500000000", "observed_at": f"{day.isoformat()}T10:00:00Z",
            "fetched_at": f"{day.isoformat()}T10:05:00Z"}
    return {**base, **kw}


@pytest.fixture
def seeded(tmp_path, monkeypatch, isolated_cache):
    """The Phase 07 timeline seed world (as `test_timeline_latency`), plus two earlier supply days: coin A from five
    days back, coin B from two days back (one record without times, one with zero circulating supply)."""
    from api.data import cache
    monkeypatch.setattr(cache, "CACHE_ROOT", tmp_path)
    cache.bootstrap_cache_dirs()
    monkeypatch.setenv(identity.ENV, str(tmp_path / "identity.json"))
    monkeypatch.setenv(sources.ENV, str(tmp_path / "sources.json"))
    monkeypatch.setenv(governance.ENV, str(tmp_path / "spaces.json"))
    monkeypatch.setattr(budget, "SHARES_PATH", budget.DEFAULT_SHARES_PATH)
    monkeypatch.setattr(coingecko_store, "DEFAULT_CODEC", FakeCodec())
    monkeypatch.setattr(supply_seed, "ON_WINDOWS", True)
    _clear()
    today = datetime.now(timezone.utc).date()
    facts = {"universe": universe.seed(today)}
    facts["collection"] = collection.seed(today)
    facts["screen"] = screen_seed.seed(today, facts)
    facts["pair"] = pair_seed.seed(today, facts)
    facts["supply"] = supply_seed.seed(today, facts)
    facts["timeline"] = timeline_seed.seed(today, facts)
    now = datetime.fromisoformat(facts["timeline"]["now"].replace("Z", "+00:00"))
    d5, d2 = now.date() - timedelta(days=5), now.date() - timedelta(days=2)
    supply_seed.write_supply_day(d5, [_rec("a-step0-fixture", d5)])
    supply_seed.write_supply_day(d2, [_rec("a-step0-fixture", d2),
                                      _rec("b-step0-fixture", d2, observed_at=None, fetched_at=None,
                                           circulating_supply="0")])
    def stamp(d: date, after_midnight: timedelta) -> None:   # the file time the collector would have left
        at = (datetime.combine(d, datetime.min.time(), tzinfo=timezone.utc) + after_midnight).timestamp()
        os.utime(sa.archive_root() / um.SUPPLY_SOURCE / d.isoformat() / "supply_inputs.json", (at, at))
    stamp(d2, timedelta(hours=11))                             # written on its own day
    stamp(d5, timedelta(days=1, hours=30))                     # 30 h after the day ended: reported as late
    _clear()
    yield now, d5, d2
    _clear()


def test_refuses_while_a_collector_may_write_on_the_real_cache_or_with_reports_inside_the_data_root(tmp_path):
    data, real = tmp_path / "copy", tmp_path / "real"
    ok = {"PAIR_TRADING_COLLECTOR": "0", "SCREENER_CACHE_ROOT": str(data)}
    assert sz.check_guards(ok, tmp_path / "out", data, real) == []
    assert any("PAIR_TRADING_COLLECTOR" in r for r in sz.check_guards({**ok, "PAIR_TRADING_COLLECTOR": "1"},
                                                                      tmp_path / "out", data, real))
    assert any("PAIR_TRADING_COLLECTOR" in r for r in sz.check_guards(
        {"SCREENER_CACHE_ROOT": str(data)}, tmp_path / "out", data, real))
    assert any("not set" in r for r in sz.check_guards({"PAIR_TRADING_COLLECTOR": "0"}, tmp_path / "out", data, real))
    assert any("own cache" in r for r in sz.check_guards(ok, tmp_path / "out", real, real))
    assert any("inside the data root" in r for r in sz.check_guards(ok, data / "reports", data, real))
    assert any("inside the data root" in r for r in sz.check_guards(ok, data, data, real))
    assert any("live data root" in r for r in sz.check_guards({**ok, sz.LIVE_ENV: str(data)}, tmp_path / "out",
                                                              data, real))


def test_main_exits_2_and_writes_nothing_without_the_collector_flag(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("PAIR_TRADING_COLLECTOR", raising=False)
    out = tmp_path / "out"
    assert sz.main(["--out-dir", str(out)]) == 2
    assert not out.exists()
    assert "REFUSING" in capsys.readouterr().err


def test_p95_is_nearest_rank():
    assert sz.p95([]) is None
    assert sz.p95([5.0]) == 5.0
    assert sz.p95([float(i) for i in range(1, 21)]) == 19.0      # ceil(0.95 * 20) - 1 = 18 -> the 19th value
    assert sz.p95([float(i) for i in range(1, 101)]) == 95.0


def test_window_mix_covers_every_window_and_both_scopes():
    plan = sz.call_plan(date(2026, 12, 12), 20, pinned=True)
    assert len(plan) == 20
    assert {int(label.split("d")[0]) for label, _s, _e in plan} == set(sz.WINDOW_DAYS)
    assert {label.split()[1] for label, _s, _e in plan} == {"all", "pinned"}
    for label, s, e in plan:
        assert (date.fromisoformat(e) - date.fromisoformat(s)).days == int(label.split("d")[0])


def test_seeded_run_reads_only_and_audits_the_supply_archive_point_in_time(seeded, tmp_path_factory):
    now, d5, d2 = seeded
    out = tmp_path_factory.mktemp("step-zero-out")
    rep = sz.run(out, now=now, calls=3)

    assert sorted(p.name for p in out.iterdir()) == [sz.REPORT_JSON, sz.REPORT_MD]
    assert rep["read_only"]["verdict"] == "data tree unchanged", rep["read_only"]

    p = rep["profile"]
    assert p["warm"]["n"] == 3 and p["cold_first_call"]["events"] > 0
    assert set(p["cold_layers_ms_under_cprofile"]) == set(sz.LAYER_ORDER)
    assert p["cold_dominant_layer"] in sz.LAYER_ORDER
    assert p["decisions"]["payload_encoding"]["decision"] in ("absolute milliseconds",
                                                               "relative seconds (default range above 300 KB)")
    assert rep["check_cost"]["n"] == sz.CHECK_REPEATS and rep["check_cost"]["folders"] >= 3

    a = rep["supply_audit"]
    days = sa.dates(um.SUPPLY_SOURCE)
    assert a["archive_days"] == len(days) and a["first_day"] == d5.isoformat()
    assert (d5 + timedelta(days=1)).isoformat() in a["calendar_gaps"]
    assert a["written_more_than_24h_after_day_end"] == [{"day": d5.isoformat(), "hours_after_day_end": 30.0}]
    assert a["records_without_observed_or_fetched_at"] == 1
    assert a["records_without_positive_circulating_supply"] >= 1
    assert a["per_coin"]["a-step0-fixture"]["first_day"] == d5.isoformat()
    assert a["per_coin"]["a-step0-fixture"]["days_missing_inside_span"] == 2
    assert a["per_coin"]["b-step0-fixture"]["first_day"] == d2.isoformat()
    assert a["later_snapshot_or_value_before_first_day"] == []
    assert all(k.split(":")[0] in ("unavailable-input", "missing") for k in a["load_supply_day_before_first"])
    assert a["time_granularity"]["observed_at"]["instant"] >= 2
    assert a["outcome"] == "REPORT TO OWNER before PLAN closes"        # the late day is reported, never hidden
    assert "known_at stays D+1 00:00 UTC" in a["known_at_basis"]     # a fetch time precedes the write
    m = rep["profile"]["memory"]
    assert m["tracemalloc_peak_mb_default_range"] > 0 and m["tracemalloc_on_during_timing"] is False
    assert m["rss_mb_after_cold"] and m["rss_mb_end"]


def test_timed_calls_run_without_tracemalloc(seeded):
    import tracemalloc

    from api.analytics.pair_trading import timeline as tl

    now, _d5, _d2 = seeded
    tracing = []

    def spy(*a, **k):
        tracing.append(tracemalloc.is_tracing())
        return tl.compose(*a, **k)

    p = sz.profile(now, None, None, 2, compose=spy)
    assert tracing[-1] is True and not any(tracing[:-1])        # only the memory call traces
    assert not tracemalloc.is_tracing() and p["memory"]["tracemalloc_peak_mb_default_range"] > 0


def test_no_coingecko_value_reaches_the_reports(seeded, tmp_path_factory):
    now, _d5, _d2 = seeded
    out = tmp_path_factory.mktemp("step-zero-values")
    sz.run(out, now=now, calls=1, parts=("audit",))
    values = set()
    for d in sa.dates(um.SUPPLY_SOURCE):
        raw = sa.read_day(um.SUPPLY_SOURCE, d).members["supply_inputs.json"]
        for r in coingecko_store.decode_doc(raw).value["records"]:
            values |= {str(r[k]) for k in ("circulating_supply", "max_supply", "total_supply") if r.get(k)}
    text = (out / sz.REPORT_JSON).read_text(encoding="utf-8") + (out / sz.REPORT_MD).read_text(encoding="utf-8")
    values = {v for v in values if len(v) >= 4}                 # "0" also reads as a count; every real figure is longer
    assert values and not [v for v in values if json.dumps(v) in text or f" {v} " in text]
