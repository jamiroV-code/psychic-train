"""P5 Step 3 (D5-10): YouTube and Farcaster initial_batch list cards."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from api.data.attention import llm_onboarding_overlay as ov, llm_onboarding_store as st, voice_lists
from api.tests.network_guard import deny_network
from api.tests.p1b_support import p1b_env, write_lists  # noqa: F401


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_youtube_initial_batch_splits_into_cards_that_validate_and_fit():
    # 64 verified channels (18-12-26) do not fit one 45-line card: parts a (45, canaries first) and b (19).
    batches = voice_lists.initial_batch("youtube", today=date(2026, 12, 18))
    assert [b["batch_id"] for b in batches] == ["yt-20261218a", "yt-20261218b"]
    assert [len(b["add"]) for b in batches] == [45, 19]
    doc = None
    for prop in batches:
        assert prop["list"] == "youtube_channels"
        assert prop["initial"] is True
        voice_lists.check_card_size(prop)
        doc = voice_lists.merged_doc("youtube_channels", doc, prop, "2026-12-18T00:00:00+00:00")
    assert len(doc["entries"]) == 64
    assert sum(1 for e in doc["entries"].values() if e.get("canary")) == 3
    assert all(e.get("canary") for e in list(batches[0]["add"].values())[:3])


def test_farcaster_initial_batch_builds_one_card():
    batches = voice_lists.initial_batch("farcaster", today=date(2026, 12, 18))
    assert [b["batch_id"] for b in batches] == ["fc-20261218"]
    merged = voice_lists.merged_doc("farcaster_channels", None, batches[0], "2026-12-18T00:00:00+00:00")
    assert len(merged["entries"]) == 16
    assert sum(1 for e in merged["entries"].values() if e.get("canary")) == 3


def test_each_list_reads_its_own_overlay(p1b_env):
    write_lists(news={"schema": ov.SCHEMAS[ov.NEWS_SOURCES], "entries": {
        "feed-a": {"kind": "rss", "url": "https://a.example.com/rss", "terms_host": "a.example.com",
                   "origin": "independent", "proposal_id": "nf-1", "decided_at": "2026-12-15T00:00:00+00:00"}}})
    assert voice_lists.read_list("youtube_channels")["entries"] == {}
    assert voice_lists.read_list("farcaster")["entries"] == {}
    # A filled news list must not block the YouTube initial batch.
    assert voice_lists.initial_batch("youtube", today=date(2026, 12, 18))


@pytest.mark.parametrize("list_name,overlay", [("youtube", "yt"), ("farcaster", "fc")], ids=["youtube", "farcaster"])
def test_approved_card_writes_its_own_overlay_never_telegram(p1b_env, list_name, overlay):
    from api.tests.data.attention.test_voice_list_cards import NOW, _dummy_runner

    target = ov.YOUTUBE_CHANNELS if overlay == "yt" else ov.FARCASTER_CHANNELS
    for prop in voice_lists.initial_batch(list_name, today=date(2026, 12, 18)):
        rec = st.create("channel-list", prop["batch_id"], now=NOW, mode="live", proposal=prop)
        st.transition(rec, "sent", actor="system", reason="delivered", now=NOW,
                      expires_at=st.now_iso(NOW + timedelta(days=1)))
        st.transition(rec, "approved", actor="owner", reason="approve", now=NOW)
        out = _dummy_runner(NOW, "live").apply_decision(rec)
        assert out["state"] == "applied", out
    assert voice_lists.read_telegram()["entries"] == {}
    assert len(ov.read_approved(target)["entries"]) == (64 if overlay == "yt" else 16)


def test_batch_with_unknown_list_fails_and_writes_nothing(p1b_env):
    from api.tests.data.attention.test_voice_list_cards import NOW, _dummy_runner

    prop = {**voice_lists.initial_batch("farcaster", today=date(2026, 12, 18))[0], "list": "news"}
    rec = st.create("channel-list", prop["batch_id"], now=NOW, mode="live", proposal=prop)
    st.transition(rec, "sent", actor="system", reason="delivered", now=NOW,
                  expires_at=st.now_iso(NOW + timedelta(days=1)))
    st.transition(rec, "approved", actor="owner", reason="approve", now=NOW)
    assert _dummy_runner(NOW, "live").apply_decision(rec)["state"] == "failed"
    assert voice_lists.read_telegram()["entries"] == {}
    assert voice_lists.read_news()["entries"] == {}
