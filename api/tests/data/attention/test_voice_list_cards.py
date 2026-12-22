"""WP5 Step 39: channel-list and feed-list Telegram batch card tests (Q10, P1-11)."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from api.data.attention import (
    llm_onboarding_overlay as ov,
    llm_onboarding_run as run_mod,
    llm_onboarding_store as st,
    llm_onboarding_telegram as tg,
    voice_lists,
)
from api.tests.network_guard import deny_network
from api.tests.p1b_support import p1b_env, write_lists  # noqa: F401

NOW = datetime(2026, 12, 15, 1, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _no_net(monkeypatch, p1b_env):
    deny_network(monkeypatch)


class _FakeApi:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str, dict | None]] = []
        self.edited: list[tuple[str, int, str, dict | None]] = []
        self.answered: list[tuple[str, str | None]] = []

    def send_message(self, chat_id: str, text: str, markup: dict | None) -> int:
        self.sent.append((chat_id, text, markup))
        return 100 + len(self.sent)

    def edit_message_text(self, chat_id: str, mid: int, text: str, markup: dict | None) -> None:
        self.edited.append((chat_id, mid, text, markup))

    def answer_callback_query(self, cq_id: str, text: str | None = None, alert: bool = False) -> None:
        self.answered.append((cq_id, text))


def _dummy_runner(now: datetime = NOW, mode: str = "live", api: _FakeApi | None = None) -> run_mod.Runner:
    settings = SimpleNamespace(
        mode=mode, picker_page_size=8, expiry_days=7, approval_ttl_days=7,
        quiet_start="22:00", quiet_end="07:00", quiet_delivery="08:00",
    )
    runner = object.__new__(run_mod.Runner)
    runner.d = SimpleNamespace(
        settings=settings,
        settings_loader=None,
        clock=lambda: now,
        alert=lambda _: None,
        api=api or _FakeApi(),
        chat_id="999",
    )
    runner._alerted = set()
    runner.names = lambda: {"ai": "AI"}
    runner.offered = lambda: [("ai", "AI")]
    return runner


def _ctx(runner: run_mod.Runner, api: _FakeApi) -> tg.Ctx:
    return tg.Ctx(runner=runner, api=api, chat_id="999", owner_user_id="777")


def _cb_update(data: str, *, cq_id: str = "cq1") -> dict:
    return {
        "callback_query": {
            "id": cq_id,
            "data": data,
            "from": {"id": "777"},
            "message": {"chat": {"id": "999"}, "message_id": 101},
        }
    }


def _tg_entry(kind: str = "research", *, canary: bool = False) -> dict:
    e = {
        "label": "Chan",
        "kind": kind,
        "niche": "crypto research",
        "terms_host": "telegram.org",
        "proposal_id": "tg-20261215",
        "decided_at": "2026-12-15T00:00:00+00:00",
    }
    if canary:
        e["canary"] = True
    return e


def _news_entry(kind: str = "rss", *, host: str = "a.example.com", canary: bool = False) -> dict:
    e = {
        "label": "Feed",
        "kind": kind,
        "niche": "crypto news",
        "url": f"https://{host}/rss.xml",
        "terms_host": host,
        "origin": "independent",
        "proposal_id": "nf-20261215a",
        "decided_at": "2026-12-15T00:00:00+00:00",
    }
    if canary:
        e["canary"] = True
    return e


def test_the_two_kinds_are_known_store_kinds():
    assert "channel-list" in st.KINDS
    assert "feed-list" in st.KINDS


def test_one_open_record_per_batch_and_a_rejected_batch_can_be_redrafted():
    prop = voice_lists.initial_batch("telegram", today=date(2026, 12, 15))[0]
    r1 = st.create("channel-list", prop["batch_id"], now=NOW, mode="live", proposal=prop)
    assert st.open_for("channel-list", prop["batch_id"]) is not None
    assert voice_lists.has_open_record("telegram") is True

    # Deliver and reject via real callback
    api = _FakeApi()
    runner = _dummy_runner(datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc), "live", api)
    st.transition(r1, "sent", actor="system", reason="delivered", now=NOW, telegram={**r1["telegram"], "message_id": 101})
    ctx = _ctx(runner, api)
    assert tg.handle_update(_cb_update(tg.callback_data("r", r1["id"], r1["telegram"]["nonce"])), ctx) == "reason"
    r1_mid = st.load(r1["id"])
    assert tg.handle_update(_cb_update(tg.callback_data("rr", r1["id"], r1_mid["telegram"]["nonce"], "wl")), ctx) == "rejected"
    assert st.open_for("channel-list", prop["batch_id"]) is None
    # Redraft allowed after rejection
    r2 = st.create("channel-list", prop["batch_id"], now=NOW + timedelta(hours=1), mode="live", proposal=prop)
    assert st.open_for("channel-list", prop["batch_id"])["id"] == r2["id"]


def test_render_worst_case_is_refused_or_split_never_cut():
    api = _FakeApi()
    runner = _dummy_runner(datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc), "live", api)
    # 45 lines of max-length id, kind, terms_host
    entries45 = {
        f"c{i:02d}_" + ("a" * 28): {"kind": "ecosystem-community", "terms_host": "sub." + ("b" * 24)}
        for i in range(45)
    }
    p45 = {"batch_id": "tg-20261215", "list": "telegram", "add": entries45, "remove": [], "update": {}}
    r45 = st.create("channel-list", "tg-20261215", now=NOW, mode="live", proposal=p45)
    text, _ = tg.render(r45, runner)
    assert "more" not in text
    assert len(text) <= tg.TELEGRAM_MAX_MESSAGE_LEN
    for ident in entries45:
        assert ident in text

    # Over 4096 chars -> render raises CardTooLargeError, deliver marks invalid with reason too-large and sends nothing
    entries_huge = {
        f"c{i:02d}_" + ("a" * 28): {"kind": "ecosystem-community", "terms_host": "sub." + ("b" * 24)}
        for i in range(60)
    }
    p_huge = {"batch_id": "tg-20261216", "list": "telegram", "add": entries_huge, "remove": [], "update": {}}
    r_huge = st.create("channel-list", "tg-20261216", now=NOW, mode="live", proposal=p_huge)
    with pytest.raises(tg.CardTooLargeError):
        tg.render(r_huge, runner)
    from api.data.attention.llm_onboarding_record import K
    from api.data.attention.llm_onboarding_run import PassResult

    res_obj = PassResult()
    assert runner.deliver(r_huge, res_obj) is False
    assert res_obj.delivery == {r_huge["id"]: K.deliver_too_large}
    assert st.load(r_huge["id"])["state"] == "invalid"
    assert st.load(r_huge["id"])["history"][-1]["reason"] == "too-large"
    assert api.sent == []


def test_card_shows_kind_and_terms_host_on_every_line():
    runner = _dummy_runner()
    prop = voice_lists.initial_batch("telegram", today=date(2026, 12, 15))[0]
    rec = st.create("channel-list", prop["batch_id"], now=NOW, mode="live", proposal=prop)
    text, _ = tg.render(rec, runner)
    assert "approve = you reviewed the terms of every line" in text
    for ln in voice_lists.batch_lines(prop):
        assert ln in text
        assert "telegram.org" in ln


def test_update_line_shows_old_and_new_host():
    write_lists(
        news={
            "schema": ov.SCHEMAS[ov.NEWS_SOURCES],
            "entries": {
                "feed-a": _news_entry("rss", host="a.example.com", canary=True),
                "feed-b": _news_entry("rss", host="b.example.com", canary=True),
            },
        }
    )
    prop = voice_lists.delta_batch("news", update={"feed-a": "https://sub.a.example.com/v2/rss.xml"}, today=date(2026, 12, 15))
    rec = st.create("feed-list", prop["batch_id"], now=NOW, mode="live", proposal=prop)
    text, _ = tg.render(rec, _dummy_runner())
    assert "new address: check it is the same publisher" in text
    assert "U feed-a a.example.com -> sub.a.example.com/v2/rss.xml" in text


def test_removal_header_states_the_list_size_after_approval_and_the_bar():
    entries = {f"chan_{i:02d}": _tg_entry("research" if i < 15 else "onchain", canary=(i < 2)) for i in range(30)}
    write_lists(telegram={"schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS], "entries": entries})
    prop = voice_lists.delta_batch("telegram", remove=["chan_29"], today=date(2026, 12, 15))
    rec = st.create("channel-list", prop["batch_id"], now=NOW, mode="live", proposal=prop)
    text, _ = tg.render(rec, _dummy_runner())
    assert "after approval the list has 29 entries, switch-on bar is 30" in text
    assert "R chan_29 onchain telegram.org !" in text


def test_a_candidate_card_offers_the_closed_kind_set_and_the_pick_is_applied():
    write_lists(
        telegram={
            "schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS],
            "entries": {"chan_a": _tg_entry(canary=True), "chan_b": _tg_entry(canary=True)},
        }
    )
    offered = voice_lists.available_tg_kinds(voice_lists.read_telegram()["entries"])
    prop = voice_lists.delta_batch(
        "telegram",
        add={"new_cand": {"label": "New", "kind": "aggregator", "niche": "candidate", "terms_host": "telegram.org"}},
        today=date(2026, 12, 15),
        candidate=True,
        offered_kinds=offered,
    )
    rec = st.create("channel-list", prop["batch_id"], now=NOW, mode="live", proposal=prop)
    st.transition(rec, "sent", actor="system", reason="delivered", now=NOW, telegram={**rec["telegram"], "message_id": 101})
    api = _FakeApi()
    runner = _dummy_runner(datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc), "live", api)
    ctx = _ctx(runner, api)

    # Out-of-range index -> stale
    assert tg.handle_update(_cb_update(tg.callback_data("kp", rec["id"], rec["telegram"]["nonce"], 99)), ctx) == "stale"

    # Valid pick: index of "onchain"
    idx = offered.index("onchain")
    assert tg.handle_update(_cb_update(tg.callback_data("kp", rec["id"], rec["telegram"]["nonce"], idx)), ctx) == "kind-picked"
    updated = st.load(rec["id"])
    assert updated["proposal"]["kind"] == "onchain"

    # Stale old nonce after rotation -> stale
    assert tg.handle_update(_cb_update(tg.callback_data("kp", rec["id"], rec["telegram"]["nonce"], idx)), ctx) == "stale"

    # Approve via real callback -> applied with picked kind "onchain"!
    assert tg.handle_update(_cb_update(tg.callback_data("a", rec["id"], updated["telegram"]["nonce"])), ctx) == "approved"
    assert voice_lists.read_telegram()["entries"]["new_cand"]["kind"] == "onchain"


def test_approve_applies_adds_removes_and_url_updates_in_one_apply_all():
    write_lists(
        news={
            "schema": ov.SCHEMAS[ov.NEWS_SOURCES],
            "entries": {
                "feed-a": _news_entry("rss", host="a.example.com", canary=True),
                "feed-b": _news_entry("rss", host="b.example.com", canary=True),
                "feed-c": _news_entry("rss", host="c.example.com"),
                "feed-d": _news_entry("rss", host="d.example.com"),
            },
        }
    )
    prop = voice_lists.delta_batch(
        "news",
        add={"feed-e": {"label": "E", "kind": "rss", "niche": "macro", "url": "https://e.example.com/rss.xml", "terms_host": "e.example.com", "origin": "independent"}},
        remove=["feed-c"],
        update={"feed-d": "https://sub.d.example.com/new.xml"},
        today=date(2026, 12, 15),
    )
    rec = st.create("feed-list", prop["batch_id"], now=NOW, mode="live", proposal=prop)
    st.transition(rec, "sent", actor="system", reason="delivered", now=NOW, telegram={**rec["telegram"], "message_id": 101})
    api = _FakeApi()
    runner = _dummy_runner(datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc), "live", api)
    assert tg.handle_update(_cb_update(tg.callback_data("a", rec["id"], rec["telegram"]["nonce"])), _ctx(runner, api)) == "approved"
    after = voice_lists.read_news()["entries"]
    assert set(after.keys()) == {"feed-a", "feed-b", "feed-d", "feed-e"}
    assert after["feed-d"]["url"] == "https://sub.d.example.com/new.xml"
    assert after["feed-e"]["proposal_id"] == prop["batch_id"]


def test_the_applied_entry_shape_is_valid():
    prop = voice_lists.initial_batch("telegram", today=date(2026, 12, 15))[0]
    rec = st.create("channel-list", prop["batch_id"], now=NOW, mode="live", proposal=prop)
    st.transition(rec, "sent", actor="system", reason="delivered", now=NOW, telegram={**rec["telegram"], "message_id": 101})
    api = _FakeApi()
    runner = _dummy_runner(datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc), "live", api)
    tg.handle_update(_cb_update(tg.callback_data("a", rec["id"], rec["telegram"]["nonce"])), _ctx(runner, api))
    doc = voice_lists.read_telegram()
    ov.validate(ov.TELEGRAM_CHANNELS, doc)
    assert len(doc["entries"]) == 37


def test_reject_writes_nothing():
    prop = voice_lists.initial_batch("telegram", today=date(2026, 12, 15))[0]
    rec = st.create("channel-list", prop["batch_id"], now=NOW, mode="live", proposal=prop)
    st.transition(rec, "sent", actor="system", reason="delivered", now=NOW, telegram={**rec["telegram"], "message_id": 101})
    api = _FakeApi()
    runner = _dummy_runner(datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc), "live", api)
    ctx = _ctx(runner, api)
    tg.handle_update(_cb_update(tg.callback_data("r", rec["id"], rec["telegram"]["nonce"])), ctx)
    r_mid = st.load(rec["id"])
    tg.handle_update(_cb_update(tg.callback_data("rr", rec["id"], r_mid["telegram"]["nonce"], "tm")), ctx)
    assert voice_lists.read_telegram()["entries"] == {}
    assert st.load(rec["id"])["state"] == "rejected"


@pytest.mark.parametrize(
    "code,expected",
    [
        ("wl", "wrong-list-entry"),
        ("tm", "terms-problem"),
        ("dp", "duplicate"),
        ("xk", "project-or-exchange"),
        ("ot", "other"),
    ],
)
def test_list_reasons_are_list_specific(code, expected):
    assert "wc" not in tg._reasons_for("channel-list")
    assert "wc" not in tg._reasons_for("feed-list")
    prop = voice_lists.initial_batch("telegram", today=date(2026, 12, 15))[0]
    rec = st.create("channel-list", prop["batch_id"], now=NOW, mode="live", proposal=prop)
    st.transition(rec, "sent", actor="system", reason="delivered", now=NOW, telegram={**rec["telegram"], "message_id": 101})
    api = _FakeApi()
    runner = _dummy_runner(datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc), "live", api)
    ctx = _ctx(runner, api)
    tg.handle_update(_cb_update(tg.callback_data("r", rec["id"], rec["telegram"]["nonce"])), ctx)
    r_mid = st.load(rec["id"])
    assert tg.handle_update(_cb_update(tg.callback_data("rr", rec["id"], r_mid["telegram"]["nonce"], code)), ctx) == "rejected"
    assert st.load(rec["id"])["decision"]["reason_code"] == expected


def test_applies_only_in_live_llm_mode_and_shadow_records_a_would_apply_narrowed_to_the_batch():
    prop = voice_lists.initial_batch("telegram", today=date(2026, 12, 15))[0]
    rec = st.create("channel-list", prop["batch_id"], now=NOW, mode="shadow", proposal=prop)
    st.transition(rec, "sent", actor="system", reason="delivered", now=NOW, telegram={**rec["telegram"], "message_id": 101})
    api = _FakeApi()
    runner = _dummy_runner(NOW, "shadow", api)
    tg.handle_update(_cb_update(tg.callback_data("a", rec["id"], rec["telegram"]["nonce"])), _ctx(runner, api))
    final = st.load(rec["id"])
    assert final["state"] == "recorded_shadow"
    assert voice_lists.read_telegram()["entries"] == {}
    would = final["apply"]["would_apply"][ov.TELEGRAM_CHANNELS]
    assert would["batch_id"] == prop["batch_id"]
    assert "entries" not in would  # narrowed to batch, not full merged file


def test_an_expired_batch_applies_nothing():
    prop = voice_lists.initial_batch("telegram", today=date(2026, 12, 15))[0]
    rec = st.create("channel-list", prop["batch_id"], now=NOW, mode="live", proposal=prop)
    st.transition(rec, "sent", actor="system", reason="delivered", now=NOW, expires_at=st.now_iso(NOW - timedelta(minutes=1)))
    st.transition(rec, "approved", actor="owner", reason="approve", now=NOW)
    runner = _dummy_runner(NOW, "live")
    out = runner.apply_decision(rec)
    assert out["state"] == "failed"
    assert voice_lists.read_telegram()["entries"] == {}


def test_existing_kinds_render_and_apply_as_before():
    assert set(tg._reasons_for("coin").keys()) == set(tg.COIN_REASONS.keys())
    assert set(tg._reasons_for("dex-contracts").keys()) == set(tg.DEX_CONTRACTS_REASONS.keys())


def test_no_model_is_involved():
    prop = voice_lists.initial_batch("telegram", today=date(2026, 12, 15))[0]
    rec = st.create("channel-list", prop["batch_id"], now=NOW, mode="live", proposal=prop)
    assert rec["provider"] is None and rec["model"] is None


def test_render_refuses_disallowed_kind():
    p = {"batch_id": "tg-20261215", "list": "telegram", "add": {"bad": {"kind": "project", "terms_host": "telegram.org"}}, "remove": [], "update": {}}
    rec = st.create("channel-list", "tg-20261215", now=NOW, mode="live", proposal=p)
    with pytest.raises(ValueError, match="xk"):
        tg.render(rec, _dummy_runner())


def _send(prop: dict) -> dict:
    rec = st.create("channel-list", prop["batch_id"], now=NOW, mode="live", proposal=prop)
    st.transition(rec, "sent", actor="system", reason="delivered", now=NOW, telegram={**rec["telegram"], "message_id": 101})
    return rec


def test_a_later_youtube_part_approved_first_waits_for_the_canary_part_then_applies():
    """21-12-26: the owner approved part b 11 s before part a; b (no canaries) must not fail, it applies after a."""
    parts = voice_lists.initial_batch("youtube_channels", today=date(2026, 12, 21))
    assert len(parts) >= 2
    rec_a, rec_b = _send(parts[0]), _send(parts[1])
    api = _FakeApi()
    runner = _dummy_runner(datetime(2026, 12, 21, 9, 23, tzinfo=timezone.utc), "live", api)
    tg.handle_update(_cb_update(tg.callback_data("a", rec_b["id"], rec_b["telegram"]["nonce"]), cq_id="b"), _ctx(runner, api))
    rec_b = st.load(rec_b["id"])
    assert rec_b["state"] == "approved"
    assert rec_b["apply"]["result"] == "waiting"
    assert not voice_lists.read_list("youtube_channels").get("entries")
    tg.handle_update(_cb_update(tg.callback_data("a", rec_a["id"], rec_a["telegram"]["nonce"]), cq_id="a"), _ctx(runner, api))
    assert st.load(rec_a["id"])["state"] == "applied"
    runner.apply_safely(st.load(rec_b["id"]))   # what the sweep does with an approved record
    assert st.load(rec_b["id"])["state"] == "applied"
    entries = voice_lists.read_list("youtube_channels")["entries"]
    assert len(entries) == sum(len(p["add"]) for p in parts[:2])


def test_a_later_part_with_no_open_earlier_part_still_fails_on_canaries():
    parts = voice_lists.initial_batch("youtube_channels", today=date(2026, 12, 21))
    rec_b = _send(parts[1])
    api = _FakeApi()
    runner = _dummy_runner(datetime(2026, 12, 21, 9, 23, tzinfo=timezone.utc), "live", api)
    tg.handle_update(_cb_update(tg.callback_data("a", rec_b["id"], rec_b["telegram"]["nonce"])), _ctx(runner, api))
    rec_b = st.load(rec_b["id"])
    assert rec_b["state"] == "failed"
    assert "canar" in rec_b["apply"]["error"]
