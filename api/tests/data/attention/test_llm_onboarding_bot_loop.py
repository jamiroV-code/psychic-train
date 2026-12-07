"""Narrative bot loop: env gate, lock before first poll, 409 handling, offset persistence, stale drops, daily tick,
heartbeat sync (AC-27, AC-28, PR-3 rules)."""
from __future__ import annotations

from datetime import timedelta

import pytest

from api.data.attention import llm_onboarding_bot as bot
from api.data.attention import llm_onboarding_store as st
from api.data.telegram_notifier import PollConflict
from api.tests.data.attention import llm_onboarding_fakes as f
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _env(monkeypatch, isolated_cache):
    deny_network(monkeypatch)
    f.approve_definitions("layer-1", "defi")


def make(mode="live", alive=lambda pid: True, pid=111):
    api = f.FakeApi()
    alerts = []
    r = f.runner(mode, api=api, alerts=alerts, client=f.FakeClient())
    b = bot.Bot(runner=r, ctx=f.ctx(r), pid=pid, sleep=lambda s: None, alive=alive)
    return b, api, alerts


def ts(dt):
    return int(dt.timestamp())


def test_main_refuses_without_switch(capsys):
    assert bot.main({}) == 2
    assert "refused" in capsys.readouterr().out


def test_lock_taken_before_first_poll_and_second_instance_exits():
    b1, api1, _ = make(pid=111)
    assert b1.start()
    b2, api2, _ = make(pid=222)
    assert b2.run(rounds=1) == 3 and api2.polls == []
    # a dead or stale holder does not block
    b3, _, _ = make(pid=333, alive=lambda pid: False)
    assert b3.start()


def test_stopped_lock_is_free():
    b1, _, _ = make(pid=111)
    b1.start()
    b1.stop()
    b2, _, _ = make(pid=222)
    assert b2.start()


def test_offset_persisted_after_each_update_and_old_ids_skipped():
    b, api, _ = make()
    b.start()
    now = b.now()
    api.updates = [[{"update_id": 10, "message": {"chat": {"id": 1}, "from": {"id": 1}, "date": ts(now), "text": "x"}},
                    {"update_id": 11, "message": {"chat": {"id": 1}, "from": {"id": 1}, "date": ts(now), "text": "y"}}]]
    assert b.poll_once() == "ok"
    assert bot.read_offset() == 12
    api.updates = [[{"update_id": 5, "message": {"date": ts(now)}}]]
    b.poll_once()
    assert api.polls == [None, 12] and bot.read_offset() == 12


def test_conflict_alerts_once_backs_off_keeps_offset():
    b, api, alerts = make()
    b.start()
    bot.write_offset(50)
    sleeps = []
    b.sleep = sleeps.append
    api.updates = [PollConflict("409"), PollConflict("409")]
    assert b.poll_once() == "conflict" and b.poll_once() == "conflict"
    assert len([a for a in alerts if "409" in a]) == 1
    assert sleeps == [bot.BACKOFF_START, bot.BACKOFF_START * 2]
    assert bot.read_offset() == 50


def test_conflict_exits_when_lock_held_by_live_other_pid():
    b, api, _ = make(pid=111)
    b.start()
    bot.beat(999, b.now(), b.now())              # another live process took the lock
    api.updates = [PollConflict("409")]
    assert b.poll_once() == "exit"


def test_stale_updates_dropped_but_open_proposal_button_handled():
    b, api, _ = make("shadow")
    r = b.runner
    rec = f.sent_coin(r)
    b.start()
    old = ts(b.now() - timedelta(hours=2))
    data = f.tg.callback_data("a", rec["id"], rec["telegram"]["nonce"])
    api.updates = [[
        {"update_id": 1, "message": {"chat": {"id": int(f.CHAT)}, "from": {"id": int(f.OWNER)}, "date": old,
                                     "text": "pause"}},
        {"update_id": 2, "callback_query": {"id": "c", "data": data, "from": {"id": int(f.OWNER)},
                                            "message": {"chat": {"id": int(f.CHAT)}, "date": old}}},
    ]]
    b.poll_once()
    assert not st.paused()                                     # stale command dropped
    assert st.load(rec["id"])["state"] == "recorded_shadow"   # open proposal button handled


def test_daily_tick_runs_once_per_brussels_day():
    b, _, _ = make("live")
    calls = []
    b.runner.run_daily = lambda: calls.append(1) or type("R", (), {"ran": True, "reason": "", "created": [],
                                                                   "sent": []})()
    b.tick()
    b.tick()
    assert calls == [1]
    b.runner.d.clock.t = f.NOON + timedelta(days=1)
    b.tick()
    assert calls == [1, 1]


def test_trends_verdict_reads_campaign_file(tmp_path):
    p = tmp_path / "trends_campaign.json"
    p.write_text('{"version": 1, "coins": {"QQQX": {"groups": {"g": {"terms": ["qqqx crypto"], "outcome": "ok", '
                 '"metrics": {"verdict": "use-term"}, "tested_at": "2026-12-01T00:00:00"}}}}}', encoding="utf-8")
    v = bot.campaign_trends_verdict(p)
    assert v("QQQX", "term", "qqqx crypto") == "use-term"
    assert v("QQQX", "term", "other") == "untested"
    assert bot.campaign_trends_verdict(tmp_path / "missing.json")("QQQX", "term", "x") == "untested"


def test_heartbeat_sync_upserts_supervisor_row():
    from api.data import supervisor_adapters

    rows = []

    class Store:
        def upsert_heartbeat(self, **kw):
            rows.append(kw)

    assert not supervisor_adapters.sync_narrative_bot_heartbeat(Store())
    b, _, _ = make()
    b.start()
    assert supervisor_adapters.sync_narrative_bot_heartbeat(Store(), 1.0)
    assert rows[0]["worker_name"] == "narrative-bot" and rows[0]["pid"] == 111


def test_heartbeat_advances_during_multi_coin_pass():
    b, _, _ = make("live")
    clock = b.runner.d.clock
    b.start()
    seen = []

    def detail(cid):                                      # runs after the per-coin beat
        seen.append(bot._read_json(bot.heartbeat_path())["last_beat"])
        clock.t = clock.t + timedelta(minutes=5)          # each coin takes minutes
        return None
    b.runner.definitions = lambda res: None
    b.runner.keywords = lambda res: None
    b.runner.eligible = lambda: [(f"c{i}", f"C{i}XX", {}) for i in range(3)]
    b.runner.d.fetch_detail = detail
    b.runner.run_daily()
    assert len(set(seen)) == 3
    # 10 minutes after start, one minute after the last per-coin beat: the lock is still held
    assert bot.lock_holder(999, clock.t - timedelta(minutes=4), lambda pid: True) == 111
