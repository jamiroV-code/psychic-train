"""WP5 Step 38: Curated voice lists, batch builders, exclusions, and suspension tests (Q10)."""
from __future__ import annotations

import ast
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from api.data.attention import (
    llm_onboarding_overlay as ov,
    llm_onboarding_settings,
    llm_onboarding_store as st,
    voice_commit,
    voice_lists,
)
from api.tests.network_guard import deny_network
from api.tests.p1b_support import p1b_env, write_lists  # noqa: F401

DAY = date(2026, 12, 14)
NOW = datetime(2026, 12, 15, 0, 35, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch, p1b_env):
    deny_network(monkeypatch)


def _tg_entry(kind: str = "research", *, canary: bool = False) -> dict:
    e = {
        "label": "Test Channel",
        "kind": kind,
        "niche": "crypto research",
        "terms_host": "telegram.org",
        "proposal_id": "tg-20261215",
        "decided_at": "2026-12-15T00:00:00+00:00",
    }
    if canary:
        e["canary"] = True
    return e


def _news_entry(kind: str = "rss", *, host: str = "example.com", canary: bool = False) -> dict:
    e = {
        "label": "Test Feed",
        "kind": kind,
        "niche": "crypto news",
        "url": f"https://{host}/" if kind == "discourse" else f"https://{host}/rss.xml",
        "terms_host": host,
        "origin": "forum" if kind == "discourse" else "independent",
        "proposal_id": "nf-20261215a",
        "decided_at": "2026-12-15T00:00:00+00:00",
    }
    if canary:
        e["canary"] = True
    return e


def test_initial_batch_from_the_seeds_validates_against_the_overlay_rules():
    tg_batches = voice_lists.initial_batch("telegram", today=date(2026, 12, 15))
    assert len(tg_batches) == 1
    assert tg_batches[0]["batch_id"] == "tg-20261215"
    assert len(voice_lists.batch_lines(tg_batches[0])) <= voice_lists.MAX_BATCH_LINES
    tg_doc = voice_lists.merged_doc("telegram", None, tg_batches[0], NOW.isoformat())
    ov.validate(ov.TELEGRAM_CHANNELS, tg_doc)
    assert len(tg_doc["entries"]) == 37

    nf_batches = voice_lists.initial_batch("news", today=date(2026, 12, 15))
    assert [b["batch_id"] for b in nf_batches] == ["nf-20261215a", "nf-20261215b"]
    for b in nf_batches:
        assert len(voice_lists.batch_lines(b)) <= voice_lists.MAX_BATCH_LINES
    doc_a = voice_lists.merged_doc("news", None, nf_batches[0], NOW.isoformat())
    ov.validate(ov.NEWS_SOURCES, doc_a)
    doc_ab = voice_lists.merged_doc("news", doc_a, nf_batches[1], NOW.isoformat())
    ov.validate(ov.NEWS_SOURCES, doc_ab)
    assert len(doc_ab["entries"]) == 53  # 38 feeds/newsletters + 15 forums


def test_initial_batch_is_refused_when_the_overlay_already_has_entries():
    write_lists(
        telegram={
            "schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS],
            "entries": {
                "chan_a": _tg_entry(canary=True),
                "chan_b": _tg_entry(canary=True),
            },
        }
    )
    with pytest.raises(voice_lists.BatchError) as exc:
        voice_lists.initial_batch("telegram", today=date(2026, 12, 15))
    assert exc.value.reason_code == "not-empty"


def test_delta_batch_adds_removes_and_updates_urls_and_keeps_every_other_entry():
    cur = {
        "schema": ov.SCHEMAS[ov.NEWS_SOURCES],
        "entries": {
            "feed-a": _news_entry("rss", host="a.example.com", canary=True),
            "feed-b": _news_entry("rss", host="b.example.com", canary=True),
            "feed-c": _news_entry("rss", host="c.example.com"),
            "feed-d": _news_entry("rss", host="d.example.com"),
        },
    }
    write_lists(news=cur)
    batch = voice_lists.delta_batch(
        "news",
        add={
            "feed-e": {
                "label": "Feed E",
                "kind": "rss",
                "niche": "macro",
                "url": "https://e.example.com/feed.xml",
                "terms_host": "e.example.com",
                "origin": "independent",
            }
        },
        remove=["feed-c"],
        update={"feed-d": "https://sub.d.example.com/v2/rss.xml"},
        today=date(2026, 12, 15),
    )
    merged = voice_lists.merged_doc("news", cur, batch, NOW.isoformat())
    assert set(merged["entries"]) == {"feed-a", "feed-b", "feed-d", "feed-e"}
    assert merged["entries"]["feed-d"]["url"] == "https://sub.d.example.com/v2/rss.xml"
    assert merged["entries"]["feed-a"] == cur["entries"]["feed-a"]


def test_a_removed_entry_is_listed_in_the_proposal_and_the_overlay_keeps_it_until_approval():
    cur = {
        "schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS],
        "entries": {
            "chan_a": _tg_entry(canary=True),
            "chan_b": _tg_entry(canary=True),
            "chan_c": _tg_entry(),
        },
    }
    write_lists(telegram=cur)
    batch = voice_lists.delta_batch("telegram", remove=["chan_c"], today=date(2026, 12, 15))
    assert "chan_c" in batch["remove"]
    # Overlay untouched until approval
    assert "chan_c" in voice_lists.read_telegram()["entries"]


def test_an_add_that_breaks_a_bound_is_refused_at_build_time_with_a_fixed_reason_code():
    entries = {f"wire_{i}": _tg_entry("news-wire", canary=(i < 2)) for i in range(5)}
    write_lists(telegram={"schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS], "entries": entries})
    with pytest.raises(voice_lists.BatchError) as exc:
        voice_lists.delta_batch(
            "telegram",
            add={"wire_extra": {"label": "Wire 6", "kind": "news-wire", "niche": "wire", "terms_host": "telegram.org"}},
            today=date(2026, 12, 15),
        )
    assert exc.value.reason_code == "cap"


def test_project_and_exchange_kinds_and_excluded_handles_are_refused_at_build_time_with_xk():
    write_lists(
        telegram={
            "schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS],
            "entries": {"chan_a": _tg_entry(canary=True), "chan_b": _tg_entry(canary=True)},
        }
    )
    for bad_kind in ("project", "exchange"):
        with pytest.raises(voice_lists.BatchError) as exc:
            voice_lists.delta_batch(
                "telegram",
                add={"newchan": {"label": "X", "kind": bad_kind, "niche": "x", "terms_host": "telegram.org"}},
                today=date(2026, 12, 15),
            )
        assert exc.value.reason_code == "xk"

    assert len(voice_lists.EXCLUDED_HANDLES) == 14
    for handle in ("arbitrum", "binance_announcements", "misttrack_alert"):
        assert handle in voice_lists.EXCLUDED_HANDLES
        with pytest.raises(voice_lists.BatchError) as exc:
            voice_lists.delta_batch(
                "telegram",
                add={handle: {"label": "X", "kind": "research", "niche": "x", "terms_host": "telegram.org"}},
                today=date(2026, 12, 15),
            )
        assert exc.value.reason_code == "xk"


def test_removing_a_canary_needs_a_replacement_canary_in_the_same_batch():
    write_lists(
        telegram={
            "schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS],
            "entries": {"chan_a": _tg_entry(canary=True), "chan_b": _tg_entry(canary=True), "chan_c": _tg_entry()},
        }
    )
    with pytest.raises(voice_lists.BatchError) as exc:
        voice_lists.delta_batch("telegram", remove=["chan_a"], today=date(2026, 12, 15))
    assert exc.value.reason_code == "canary"

    # With replacement canary in same batch -> succeeds
    batch = voice_lists.delta_batch(
        "telegram",
        add={"chan_d": {"label": "D", "kind": "research", "niche": "research", "terms_host": "telegram.org", "canary": True}},
        remove=["chan_a"],
        today=date(2026, 12, 15),
    )
    assert "chan_a" in batch["remove"] and "chan_d" in batch["add"]


def test_one_open_record_per_list_and_at_most_one_new_batch_a_day():
    # Create an open record for channel-list
    st.create(
        "channel-list",
        "tg-20261215",
        now=NOW,
        mode="live",
        proposal={"batch_id": "tg-20261215", "list": "telegram", "add": {}, "remove": [], "update": {}},
    )
    assert voice_lists.has_open_record("telegram") is True
    assert voice_lists.has_batch_today("telegram", date(2026, 12, 15)) is True


def test_a_batch_whose_rendered_text_exceeds_3900_characters_is_refused():
    # 45 lines each ~95 chars > 3900
    huge_add = {
        f"a_{i:02d}_" + ("x" * 24): {
            "label": "Long",
            "kind": "ecosystem-community",
            "niche": "n",
            "url": f"https://{'z' * 20}.example.com/rss.xml",
            "terms_host": f"{'z' * 20}.example.com",
            "origin": "independent",
        }
        for i in range(45)
    }
    # Construct a synthetic proposal exceeding 3900 chars directly
    big_prop = {
        "batch_id": "nf-20261215",
        "list": "news",
        "add": {f"feed-{i:02d}-" + ("a" * 30): {"kind": "newsletter", "terms_host": "sub." + ("b" * 24)} for i in range(55)},
        "remove": [],
        "update": {},
    }
    assert voice_lists.rendered_char_count(big_prop) > voice_lists.MAX_CARD_CHARS
    with pytest.raises(voice_lists.BatchError) as exc:
        voice_lists.check_card_size(big_prop)
    assert exc.value.reason_code == "too-large"


def test_suspended_ids_come_from_open_removal_records_only():
    r1 = st.create(
        "channel-list",
        "tg-20261215",
        now=NOW,
        mode="live",
        proposal={"batch_id": "tg-20261215", "list": "telegram", "add": {}, "remove": ["dead_a", "dead_b"], "update": {}},
    )
    assert voice_lists.suspended_ids("telegram") == frozenset({"dead_a", "dead_b"})
    # Once expired, no longer suspended
    st.transition(r1, "expired", actor="system", reason="test", now=NOW)
    assert voice_lists.suspended_ids("telegram") == frozenset()


def test_a_rejected_removal_is_not_proposed_again_for_30_days():
    r = st.create(
        "channel-list",
        "tg-20261201",
        now=NOW - timedelta(days=14),
        mode="live",
        proposal={"batch_id": "tg-20261201", "list": "telegram", "add": {}, "remove": ["flaky_chan"], "update": {}},
    )
    st.transition(r, "sent", actor="system", reason="sent", now=NOW - timedelta(days=14))
    st.transition(
        r,
        "rejected",
        actor="owner",
        reason="wrong-list-entry",
        now=NOW - timedelta(days=14),
        decision={"reason_code": "wrong-list-entry"},
    )
    assert voice_lists.was_rejected_recently("telegram", "flaky_chan", "remove", NOW) is True
    assert voice_lists.was_rejected_recently("telegram", "flaky_chan", "remove", NOW + timedelta(days=20)) is False


def test_the_seed_files_are_read_only_by_the_initial_batch_builder():
    src = Path(voice_lists.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    # Only initial_batch (and its private helper _load_seed) may reference SEEDS_DIR or list_seeds
    refs: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            body_src = ast.get_source_segment(src, node) or ""
            if "SEEDS_DIR" in body_src or "list_seeds" in body_src:
                refs.append(node.name)
    assert set(refs) <= {"_load_seed", "initial_batch"}


def test_the_forum_batch_applies_alone_and_in_either_order():
    b_feeds, b_forums = voice_lists.initial_batch("news", today=date(2026, 12, 15))
    # Forums alone
    d_forums = voice_lists.merged_doc("news", None, b_forums, NOW.isoformat())
    ov.validate(ov.NEWS_SOURCES, d_forums)
    assert len(d_forums["entries"]) == 15
    # Then feeds on top of forums
    d_both_1 = voice_lists.merged_doc("news", d_forums, b_feeds, NOW.isoformat())
    ov.validate(ov.NEWS_SOURCES, d_both_1)
    assert len(d_both_1["entries"]) == 53
    # Feeds first, then forums
    d_feeds = voice_lists.merged_doc("news", None, b_feeds, NOW.isoformat())
    d_both_2 = voice_lists.merged_doc("news", d_feeds, b_forums, NOW.isoformat())
    assert set(d_both_1["entries"]) == set(d_both_2["entries"])


def test_a_removal_that_takes_the_list_below_the_bar_is_still_proposed_and_flagged():
    entries = {
        f"chan_{i:02d}": _tg_entry("research" if i < 15 else "onchain", canary=(i < 2))
        for i in range(30)
    }
    res = write_lists(telegram={"schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS], "entries": entries})
    assert res.ok
    batch = voice_lists.delta_batch("telegram", remove=["chan_29"], today=date(2026, 12, 15))
    assert batch["size_after"] == 29
    assert batch["switch_on_bar"] == 30
    assert batch["below_bar"] is True
    lines = voice_lists.batch_lines(batch)
    assert any("!" in ln and "chan_29" in ln for ln in lines)
