"""Headline collector jobs (Phase 05a Step I3; CR-P05-3): fake clock, injected fetchers, zero network."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from api.data.pair_trading import announcements_bybit as ab
from api.data.pair_trading import collector, headline_store, headlines_jobs
from api.data.pair_trading import status_incidents as si
from api.data.supervisor_adapters import PAIR_TRADING_CLOSED_CODES

T0 = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _iso_cache(isolated_cache):
    return isolated_cache


class Clock:
    def __init__(self, t: datetime):
        self.t = t.timestamp()

    def __call__(self):
        return self.t


def _ann(title="New Listing: PEPEUSDT Perpetual", url="https://announcements.bybit.com/en/article/pepe-1",
         category="new_crypto", published="2026-12-09T08:00:00Z"):
    return {"title": title, "url": url, "published_at": published, "category": category, "source_tags": [],
            "starts_at": None, "ends_at": None, "scheduled_for": None, "event_key": ""}


class Fake:
    """Injected fetchers; `ann`/`status` hold what the next call returns."""

    def __init__(self):
        self.ann = ab.AnnouncementsResult(True, "", 1, [_ann()])
        self.instruments = {"spot": {}, "linear": {}}
        self.status: dict[str, si.StatusResult] = {}
        self.calls: list[str] = []

    def fetchers(self):
        def ann(ctx):
            self.calls.append(ab.SOURCE_ID)
            return self.ann

        def inst(ctx, category):
            self.calls.append(f"{ab.DIFF_SOURCE_ID}:{category}")
            return ab.InstrumentsResult(True, "", 1, dict(self.instruments[category]), complete=True)

        out = {ab.SOURCE_ID: ann, ab.DIFF_SOURCE_ID: inst}
        for sid in si.SOURCES:
            def st(ctx, sid=sid):
                self.calls.append(sid)
                return self.status.get(sid, si.StatusResult(True, "", 1, []))
            out[sid] = st
        return out


def _ctx(clock, fake, statuses):
    return collector.Context(clock=clock, sleep=lambda s: None, permits=lambda *a, **k: True,
                             record_status=lambda sid, **kw: statuses.append((sid, kw)), fetchers=fake.fetchers())


def _job(name):
    return next(j for j in headlines_jobs.collector_jobs() if j.name == name)


def test_eight_fetch_jobs_and_a_daily_prune_all_at_least_60_s():
    jobs = headlines_jobs.collector_jobs()
    assert [j.name for j in jobs] == [ab.SOURCE_ID, ab.DIFF_SOURCE_ID, *si.SOURCES, "headlines-prune"]
    assert all(j.cadence_s >= 60 for j in jobs)
    cad = {j.name: j.cadence_s for j in jobs}
    assert cad[ab.SOURCE_ID] == 300 and cad[ab.DIFF_SOURCE_ID] == 900 and cad["status-kraken"] == 300
    assert _job("headlines-prune").daily_at_s == 600
    assert {j.host for j in jobs[:2]} == {"api.bybit.com"} and _job("status-base").host == "status.base.org"


def test_second_run_adds_only_new_items_and_keeps_first_seen():
    clock, fake, st = Clock(T0), Fake(), []
    r1 = _job(ab.SOURCE_ID).run(_ctx(clock, fake, st))
    assert r1.ok and r1.requests == 1
    (item,) = headline_store.read()
    assert item["coins"][0]["coin_id"] == "pepe" and item["event_type"] == "listing" and item["scope"] == "coin"
    assert item["first_seen_at"] == "2026-12-09T12:00:00Z"
    clock.t += 300
    fake.ann = ab.AnnouncementsResult(True, "", 1, [_ann(), _ann("Scheduled maintenance", "https://a.example/m",
                                                                  "maintenance_updates", "2026-12-09T11:00:00Z")])
    r2 = _job(ab.SOURCE_ID).run(_ctx(clock, fake, st))
    items = {i["title"]: i for i in headline_store.read()}
    assert r2.ok and len(items) == 2 and "1 new" in r2.detail
    assert items["New Listing: PEPEUSDT Perpetual"]["first_seen_at"] == "2026-12-09T12:00:00Z"
    assert items["Scheduled maintenance"]["scope"] == "market-wide"
    assert [s for s, kw in st] == [ab.SOURCE_ID, ab.SOURCE_ID] and all(kw["ok"] for _, kw in st)
    assert [r["ok"] for r in headline_store.runs(ab.SOURCE_ID)] == [True, True]
    assert headline_store.read_tagging_state()["collectable"]["pepe"] is True


def test_failure_records_a_closed_reason_and_writes_no_item():
    clock, fake, st = Clock(T0), Fake(), []
    fake.ann = ab.AnnouncementsResult(False, "rate_limited", 1)
    r = _job(ab.SOURCE_ID).run(_ctx(clock, fake, st))
    assert not r.ok and headline_store.read() == []
    assert st == [(ab.SOURCE_ID, {"ok": False, "at": "2026-12-09T12:00:00Z", "reason": "rate_limited"})]
    assert headline_store.runs(ab.SOURCE_ID)[0]["reason"] in PAIR_TRADING_CLOSED_CODES


def test_instruments_first_run_is_baseline_then_listing_joins_the_notice_story():
    clock, fake, st = Clock(T0), Fake(), []
    fake.instruments["linear"] = {"BTCUSDT": {"status": "Trading", "base": "BTC", "quote": "USDT", "launch_ms": 1,
                                              "delivery_ms": 0}}
    r = _job(ab.DIFF_SOURCE_ID).run(_ctx(clock, fake, st))
    assert r.ok and r.requests == 2 and headline_store.read() == []
    assert headline_store.runs(ab.DIFF_SOURCE_ID)[0]["baseline"] is True
    _job(ab.SOURCE_ID).run(_ctx(clock, fake, st))                    # the Bybit listing notice
    clock.t += 900
    fake.instruments["linear"]["PEPEUSDT"] = {"status": "Trading", "base": "PEPE", "quote": "USDT",
                                              "launch_ms": 0, "delivery_ms": 0}
    r = _job(ab.DIFF_SOURCE_ID).run(_ctx(clock, fake, st))
    assert r.ok and headline_store.runs(ab.DIFF_SOURCE_ID)[-1]["baseline"] is False
    items = {i["publisher_id"]: i for i in headline_store.read()}
    diff = items[ab.DIFF_SOURCE_ID]
    assert diff["title"] == "PEPEUSDT" and diff["event_type"] == "listing" and diff["coins"][0]["coin_id"] == "pepe"
    assert diff["story_id"] == items[ab.SOURCE_ID]["id"] and items[ab.SOURCE_ID]["other_source_count"] == 1


def test_status_items_scope_and_format_failure_switches_the_source_off():
    clock, fake, st = Clock(T0), Fake(), []
    rec = {"title": "Degraded RPC", "url": "https://status.solana.com/incidents/x",
           "published_at": "2026-12-09T11:00:00Z", "updated_at": None, "source_state": "investigating, major"}
    fake.status["status-solana"] = si.StatusResult(True, "", 1, [rec])
    fake.status["status-kraken"] = si.StatusResult(True, "", 1, [{**rec, "url": "https://stspg.io/k"}])
    assert _job("status-solana").run(_ctx(clock, fake, st)).ok
    assert _job("status-kraken").run(_ctx(clock, fake, st)).ok
    items = {i["publisher_id"]: i for i in headline_store.read(lane="service-status")}
    sol, kr = items["status-solana"], items["status-kraken"]
    assert (sol["scope"], [c["coin_id"] for c in sol["coins"]], sol["event_type"]) == ("coin", ["solana"], None)
    assert (kr["scope"], kr["coins"], kr["source_state"]) == ("market-wide", [], "investigating, major")
    assert sol["story_id"] == sol["id"] and kr["story_id"] == kr["id"]

    fake.status["status-base"] = si.StatusResult(False, "source_unavailable", 1, format_failed=True)
    assert not _job("status-base").run(_ctx(clock, fake, st)).ok
    assert headline_store.disabled("status-base")
    fake.calls.clear()
    clock.t += 300
    r = _job("status-base").run(_ctx(clock, fake, st))
    assert not r.ok and r.requests == 0 and fake.calls == []          # switched off: no further request
    assert st[-1] == ("status-base", {"ok": False, "at": "2026-12-09T12:05:00Z", "reason": "source_unavailable"})


def test_no_body_field_on_disk_from_a_fixture_with_a_body(isolated_cache):
    clock, fake, st = Clock(T0), Fake(), []
    fake.ann = ab.AnnouncementsResult(True, "", 1, [{**_ann(), "description": "BODY TEXT"}])
    _job(ab.SOURCE_ID).run(_ctx(clock, fake, st))
    raw = "".join(p.read_text() for p in (isolated_cache / "pair_trading" / "headlines").rglob("*.json"))
    assert "BODY TEXT" not in raw and "description" not in raw


def test_one_failing_source_does_not_stop_the_run():
    clock, fake, st = Clock(T0), Fake(), []

    def broken(ctx):
        raise RuntimeError("boom")

    ctx = _ctx(clock, fake, st)
    ctx.fetchers["status-kraken"] = broken
    out = dict(collector.run_once(clock(), headlines_jobs.collector_jobs(), {}, ctx))
    assert not out["status-kraken"].ok
    assert out[ab.SOURCE_ID].ok and out["status-solana"].ok and not out["status-optimism"].ok  # probe 2026-12-09
    assert len(headline_store.read()) == 1


def test_an_incomplete_instruments_snapshot_is_a_visible_failure_not_silence():
    clock, fake, st = Clock(T0), Fake(), []
    ctx = _ctx(clock, fake, st)
    ctx.fetchers[ab.DIFF_SOURCE_ID] = lambda c, category: ab.InstrumentsResult(
        True, "", ab.INSTRUMENTS_MAX_PAGES, {"PEPEUSDT": {"status": "Trading"}}, complete=category == "spot")
    r = _job(ab.DIFF_SOURCE_ID).run(ctx)
    assert not r.ok and st[-1][1]["reason"] == "source_unavailable" and st[-1][1]["ok"] is False
    assert r.requests == 2 * ab.INSTRUMENTS_MAX_PAGES
    assert headline_store.read_snapshot("bybit-linear")["symbols"] == {"PEPEUSDT": {"status": "Trading"}}


@pytest.mark.parametrize("sid", sorted(headlines_jobs.FORMAT_DISABLED))
def test_probe_mismatched_status_hosts_never_call_and_report_a_named_state(sid):
    clock, fake, st = Clock(T0), Fake(), []
    r = _job(sid).run(_ctx(clock, fake, st))
    assert (r.ok, r.requests, r.notice, fake.calls) == (False, 0, True, [])
    assert st == [(sid, {"ok": False, "at": "2026-12-09T12:00:00Z", "reason": "source_unavailable"})]


def test_only_arbitrum_and_optimism_are_off_by_probe():
    assert headlines_jobs.FORMAT_DISABLED == {"status-arbitrum", "status-optimism"}


def test_prune_job_drops_old_items():
    clock, fake, st = Clock(T0 - timedelta(days=91)), Fake(), []
    _job(ab.SOURCE_ID).run(_ctx(clock, fake, st))
    clock.t = T0.timestamp()
    r = _job("headlines-prune").run(_ctx(clock, fake, st))
    assert r.ok and headline_store.read() == []
