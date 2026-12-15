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


# --- Step 42: auto-proposal builders (removal, update-url, candidates) ---


def _write_comp(store_name: str, day: date, states: dict[str, str], *, moved_to: dict[str, str] | None = None) -> None:
    voice_commit.write_completeness(
        store_name,
        day,
        {
            "listed_total": len(states),
            "listed_effective": len(states),
            "suspended": 0,
            "reached": sum(1 for s in states.values() if s == "reached"),
            "states": states,
            "moved_to": moved_to or {},
            "canary": True,
            "reason": "ok",
            "day_written": True,
            "late": False,
            "retry": False,
        },
    )


def _cand_html(handle: str, times_iso: list[str]) -> str:
    msgs = "".join(
        f'<div class="tgme_widget_message" data-post="{handle}/{100 + i}">'
        f'<div class="tgme_widget_message_text">$BTC post {i}</div>'
        f'<span class="tgme_widget_message_views">50</span>'
        f'<time datetime="{dt}"></time></div>'
        for i, dt in enumerate(times_iso)
    )
    return f'<!DOCTYPE html><html><body><section class="tgme_channel_history">{msgs}</section></body></html>'


def test_three_bad_days_create_one_removal_card_and_suspend_the_entry():
    entries = {f"chan_{i:02d}": _tg_entry(canary=(i < 2)) for i in range(10)}
    write_lists(telegram={"schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS], "entries": entries})
    for off in range(3):
        st_map = {f"chan_{i:02d}": ("gone" if i == 9 else "reached") for i in range(10)}
        _write_comp("telegram_channels", DAY - timedelta(days=off), st_map)

    tok1 = voice_lists.maybe_propose_removals(
        "telegram", "telegram_channels", DAY, NOW, canary_ok=True, states=st_map
    )
    assert tok1 == "sent"
    assert "chan_09" in voice_lists.suspended_ids("telegram")
    # Second call same day reports open
    tok2 = voice_lists.maybe_propose_removals(
        "telegram", "telegram_channels", DAY, NOW, canary_ok=True, states=st_map
    )
    assert tok2 == "open"


def test_two_bad_days_create_nothing():
    entries = {f"chan_{i:02d}": _tg_entry(canary=(i < 2)) for i in range(10)}
    write_lists(telegram={"schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS], "entries": entries})
    for off in range(2):
        st_map = {f"chan_{i:02d}": ("gone" if i == 9 else "reached") for i in range(10)}
        _write_comp("telegram_channels", DAY - timedelta(days=off), st_map)
    assert voice_lists.maybe_propose_removals("telegram", "telegram_channels", DAY, NOW, canary_ok=True, states=st_map) == "none"


def test_a_systemic_failure_proposes_no_removals():
    entries = {f"chan_{i:02d}": _tg_entry(canary=(i < 2)) for i in range(10)}
    write_lists(telegram={"schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS], "entries": entries})
    # Canary failed
    assert voice_lists.maybe_propose_removals("telegram", "telegram_channels", DAY, NOW, canary_ok=False, states={"chan_09": "gone"}) == "systemic"
    # >= 20% bad on one day (2 of 10)
    st_map = {f"chan_{i:02d}": ("gone" if i >= 8 else "reached") for i in range(10)}
    assert voice_lists.maybe_propose_removals("telegram", "telegram_channels", DAY, NOW, canary_ok=True, states=st_map) == "systemic"


def test_a_due_removal_expires_an_open_candidate_only_card():
    entries = {f"chan_{i:02d}": _tg_entry(canary=(i < 2)) for i in range(10)}
    write_lists(telegram={"schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS], "entries": entries})
    cand_rec = st.create(
        "channel-list",
        "tg-20261214",
        now=NOW - timedelta(days=1),
        mode="live",
        proposal={"batch_id": "tg-20261214", "list": "telegram", "candidate": True, "add": {"cand_x": _tg_entry()}, "remove": [], "update": {}},
    )
    st.transition(cand_rec, "sent", actor="system", reason="sent", now=NOW - timedelta(days=1))
    for off in range(3):
        st_map = {f"chan_{i:02d}": ("gone" if i == 9 else "reached") for i in range(10)}
        _write_comp("telegram_channels", DAY - timedelta(days=off), st_map)
    assert voice_lists.maybe_propose_removals("telegram", "telegram_channels", DAY, NOW, canary_ok=True, states=st_map) == "sent"
    assert st.load(cand_rec["id"])["state"] == "expired"


def test_candidates_are_not_proposed_while_a_removal_is_due(tmp_path, monkeypatch):
    from api.tests.p1b_support import FakeClock, approve_rows, counted_client
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    entries = {f"chan_{i:02d}": _tg_entry(canary=(i < 2)) for i in range(10)}
    write_lists(telegram={"schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS], "entries": entries})
    for off in range(3):
        st_map = {f"chan_{i:02d}": ("gone" if i == 9 else "reached") for i in range(10)}
        _write_comp("telegram_channels", DAY - timedelta(days=off), st_map)
    assert voice_lists.maybe_propose_removals("telegram", "telegram_channels", DAY, NOW, canary_ok=True, states=st_map) == "sent"
    # Removal card is now open -> candidate builder returns "open" without proposing
    clock = FakeClock()
    c, reqs = counted_client(lambda req: None)
    assert voice_lists.maybe_propose_candidates("telegram_channels", DAY, NOW, client=c, sleep=clock.sleep, clock=clock) == "open"
    assert reqs == []


def test_three_moved_days_with_the_same_https_target_create_one_update_url_line():
    entries = {
        "feed-a": _news_entry("rss", host="a.example.com", canary=True),
        "feed-b": _news_entry("rss", host="b.example.com", canary=True),
        "feed-c": _news_entry("rss", host="c.example.com"),
    }
    write_lists(news={"schema": ov.SCHEMAS[ov.NEWS_SOURCES], "entries": entries})
    for off in range(3):
        _write_comp(
            "news_gov",
            DAY - timedelta(days=off),
            {"feed-a": "reached", "feed-b": "reached", "feed-c": "moved"},
            moved_to={"feed-c": "sub.c.example.com/v2/rss.xml"},
        )
    assert voice_lists.maybe_propose_updates("news_gov", DAY, NOW) == "sent"
    recs = [r for r in st.all_records() if r["kind"] == "feed-list"]
    assert len(recs) == 1
    assert recs[0]["proposal"]["update"]["feed-c"]["new_url"] == "https://sub.c.example.com/v2/rss.xml"


def test_a_target_outside_the_terms_host_creates_no_card():
    entries = {
        "feed-a": _news_entry("rss", host="a.example.com", canary=True),
        "feed-b": _news_entry("rss", host="b.example.com", canary=True),
        "feed-c": _news_entry("rss", host="c.example.com"),
    }
    write_lists(news={"schema": ov.SCHEMAS[ov.NEWS_SOURCES], "entries": entries})
    for off in range(3):
        _write_comp(
            "news_gov",
            DAY - timedelta(days=off),
            {"feed-a": "reached", "feed-b": "reached", "feed-c": "moved"},
            moved_to={"feed-c": "otherdomain.invalid/rss.xml"},
        )
    assert voice_lists.maybe_propose_updates("news_gov", DAY, NOW) == "none"


def test_a_due_update_url_expires_an_open_candidate_only_card():
    entries = {
        "feed-a": _news_entry("rss", host="a.example.com", canary=True),
        "feed-b": _news_entry("rss", host="b.example.com", canary=True),
        "feed-c": _news_entry("rss", host="c.example.com"),
    }
    write_lists(news={"schema": ov.SCHEMAS[ov.NEWS_SOURCES], "entries": entries})
    cand = st.create(
        "feed-list",
        "nf-20261214",
        now=NOW - timedelta(days=1),
        mode="live",
        proposal={"batch_id": "nf-20261214", "list": "news", "candidate": True, "add": {}, "remove": [], "update": {}},
    )
    st.transition(cand, "sent", actor="system", reason="sent", now=NOW - timedelta(days=1))
    for off in range(3):
        _write_comp(
            "news_gov",
            DAY - timedelta(days=off),
            {"feed-a": "reached", "feed-b": "reached", "feed-c": "moved"},
            moved_to={"feed-c": "sub.c.example.com/v2/rss.xml"},
        )
    assert voice_lists.maybe_propose_updates("news_gov", DAY, NOW) == "sent"
    assert st.load(cand["id"])["state"] == "expired"


def test_a_channel_forwarded_by_3_distinct_listed_channels_in_7_days_becomes_a_candidate_line(tmp_path, monkeypatch):
    import httpx
    from api.tests.p1b_support import FakeClock, approve_rows, counted_client
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    write_lists(
        telegram={
            "schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS],
            "entries": {"chan_a": _tg_entry(canary=True), "chan_b": _tg_entry(canary=True)},
        }
    )
    voice_commit.record_forwards("telegram_channels", DAY, {"chan_1": ["good_cand"], "chan_2": ["good_cand"], "chan_3": ["good_cand"]})
    clock = FakeClock()
    html = _cand_html("good_cand", ["2026-12-14T12:00:00+00:00", "2026-12-13T12:00:00+00:00"])
    c, _ = counted_client(lambda req: httpx.Response(200, text=html, headers={"Content-Type": "text/html"}))
    assert voice_lists.maybe_propose_candidates("telegram_channels", DAY, NOW, client=c, sleep=clock.sleep, clock=clock) == "sent"
    recs = [r for r in st.all_records() if r["kind"] == "channel-list"]
    assert len(recs) == 1 and "good_cand" in recs[0]["proposal"]["add"]


def test_at_most_3_candidate_cards_a_week_and_one_open_card_per_list(tmp_path, monkeypatch):
    import httpx
    from api.tests.p1b_support import FakeClock, approve_rows, counted_client
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    write_lists(
        telegram={
            "schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS],
            "entries": {"chan_a": _tg_entry(canary=True), "chan_b": _tg_entry(canary=True)},
        }
    )
    # 3 candidate cards already created in last 7 days (all expired so none open)
    for i in range(3):
        r = st.create(
            "channel-list",
            f"tg-2026121{i}",
            now=NOW - timedelta(days=i + 1),
            mode="live",
            proposal={"batch_id": f"tg-2026121{i}", "list": "telegram", "candidate": True, "add": {}, "remove": [], "update": {}},
        )
        st.transition(r, "expired", actor="system", reason="old", now=NOW - timedelta(days=i + 1))
    voice_commit.record_forwards("telegram_channels", DAY, {"c1": ["cand_four"], "c2": ["cand_four"], "c3": ["cand_four"]})
    clock = FakeClock()
    c, reqs = counted_client(lambda req: httpx.Response(200, text="", headers={"Content-Type": "text/html"}))
    assert voice_lists.maybe_propose_candidates("telegram_channels", DAY, NOW, client=c, sleep=clock.sleep, clock=clock) == "none"
    assert reqs == []


def test_held_out_handles_are_never_candidates(tmp_path, monkeypatch):
    import httpx
    from api.tests.p1b_support import FakeClock, approve_rows, counted_client
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    write_lists(
        telegram={
            "schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS],
            "entries": {"chan_a": _tg_entry(canary=True), "chan_b": _tg_entry(canary=True)},
        }
    )
    voice_commit.record_forwards(
        "telegram_channels",
        DAY,
        {"c1": list(voice_lists.HELD_OUT_HANDLES), "c2": list(voice_lists.HELD_OUT_HANDLES), "c3": list(voice_lists.HELD_OUT_HANDLES)},
    )
    clock = FakeClock()
    c, reqs = counted_client(lambda req: httpx.Response(200, text="", headers={"Content-Type": "text/html"}))
    assert voice_lists.maybe_propose_candidates("telegram_channels", DAY, NOW, client=c, sleep=clock.sleep, clock=clock) == "none"
    assert reqs == []


def test_a_channel_over_240_posts_a_day_is_not_a_candidate(tmp_path, monkeypatch):
    import httpx
    from api.tests.p1b_support import FakeClock, approve_rows, counted_client
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    write_lists(
        telegram={
            "schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS],
            "entries": {"chan_a": _tg_entry(canary=True), "chan_b": _tg_entry(canary=True)},
        }
    )
    voice_commit.record_forwards("telegram_channels", DAY, {"c1": ["noisy_chan"], "c2": ["noisy_chan"], "c3": ["noisy_chan"]})
    # 20 messages within 30 minutes (< 2 hours -> >240 posts/day)
    times = [(datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc) + timedelta(minutes=i)).isoformat() for i in range(20)]
    html = _cand_html("noisy_chan", times)
    clock = FakeClock()
    c, _ = counted_client(lambda req: httpx.Response(200, text=html, headers={"Content-Type": "text/html"}))
    assert voice_lists.maybe_propose_candidates("telegram_channels", DAY, NOW, client=c, sleep=clock.sleep, clock=clock) == "none"


def test_an_xk_rejected_candidate_is_never_proposed_again(tmp_path, monkeypatch):
    import httpx
    from types import SimpleNamespace
    from api.data.attention import llm_onboarding_run as run_mod, llm_onboarding_telegram as tg
    from api.tests.p1b_support import FakeClock, approve_rows, counted_client

    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    write_lists(
        telegram={
            "schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS],
            "entries": {"chan_a": _tg_entry(canary=True), "chan_b": _tg_entry(canary=True)},
        }
    )
    # Create a candidate card and reject it via the real Telegram callback with reason code `xk`
    prop = voice_lists.delta_batch(
        "telegram",
        add={"proj_chan": {"label": "Proj", "kind": "aggregator", "niche": "cand", "terms_host": "telegram.org"}},
        today=date(2026, 12, 1),
        candidate=True,
    )
    rec = st.create("channel-list", prop["batch_id"], now=NOW - timedelta(days=45), mode="live", proposal=prop)
    st.transition(rec, "sent", actor="system", reason="delivered", now=NOW - timedelta(days=45), telegram={**rec["telegram"], "message_id": 10})
    runner = object.__new__(run_mod.Runner)
    runner.d = SimpleNamespace(settings=SimpleNamespace(mode="live"), settings_loader=None, clock=lambda: NOW - timedelta(days=45), alert=lambda _: None, api=None, chat_id="9")
    class _Api:
        def edit_message_text(self, *a): pass
        def answer_callback_query(self, *a): pass
    ctx = tg.Ctx(runner=runner, api=_Api(), chat_id="9", owner_user_id="7")
    def _u(data):
        return {"callback_query": {"id": "1", "data": data, "from": {"id": "7"}, "message": {"chat": {"id": "9"}, "message_id": 10}}}
    tg.handle_update(_u(tg.callback_data("r", rec["id"], rec["telegram"]["nonce"])), ctx)
    r_mid = st.load(rec["id"])
    tg.handle_update(_u(tg.callback_data("rr", rec["id"], r_mid["telegram"]["nonce"], "xk")), ctx)
    assert st.load(rec["id"])["decision"]["reason_code"] == "project-or-exchange"

    # Even 45 days later (> 30d cooldown), xk is permanent!
    voice_commit.record_forwards("telegram_channels", DAY, {"c1": ["proj_chan"], "c2": ["proj_chan"], "c3": ["proj_chan"]})
    clock = FakeClock()
    c, reqs = counted_client(lambda req: httpx.Response(200, text="", headers={"Content-Type": "text/html"}))
    assert voice_lists.maybe_propose_candidates("telegram_channels", DAY, NOW, client=c, sleep=clock.sleep, clock=clock) == "none"
    assert reqs == []


def test_a_candidate_is_not_proposed_when_every_default_kind_is_full(tmp_path, monkeypatch):
    import httpx
    from api.tests.p1b_support import FakeClock, approve_rows, counted_client
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    # Patch TG_DEFAULT_KIND_CAP=1 and TG_KIND_CAPS={"aggregator": 1} so aggregator/research/onchain are all full
    monkeypatch.setattr(ov, "TG_DEFAULT_KIND_CAP", 1)
    monkeypatch.setattr(ov, "TG_KIND_CAPS", {"news-wire": 5, "aggregator": 1})
    write_lists(
        telegram={
            "schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS],
            "entries": {
                "ch_agg": _tg_entry("aggregator", canary=True),
                "ch_res": _tg_entry("research", canary=True),
                "ch_onc": _tg_entry("onchain"),
            },
        }
    )
    voice_commit.record_forwards("telegram_channels", DAY, {"c1": ["cand_full"], "c2": ["cand_full"], "c3": ["cand_full"]})
    clock = FakeClock()
    c, reqs = counted_client(lambda req: httpx.Response(200, text="", headers={"Content-Type": "text/html"}))
    assert voice_lists.maybe_propose_candidates("telegram_channels", DAY, NOW, client=c, sleep=clock.sleep, clock=clock) == "none"
    assert reqs == []


def test_discourse_moved_to_latest_json_strips_path_for_update_url():
    entries = {
        "feed-a": _news_entry("rss", host="a.example.com", canary=True),
        "feed-b": _news_entry("rss", host="b.example.com", canary=True),
        "forum-c": {
            "label": "Forum C", "kind": "discourse", "niche": "governance forum",
            "url": "https://c.example.com/", "terms_host": "c.example.com", "origin": "forum",
            "proposal_id": "nf-1", "decided_at": "2026-12-15T00:00:00+00:00",
        },
    }
    write_lists(news={"schema": ov.SCHEMAS[ov.NEWS_SOURCES], "entries": entries})
    for off in range(3):
        _write_comp(
            "news_gov",
            DAY - timedelta(days=off),
            {"feed-a": "reached", "feed-b": "reached", "forum-c": "moved"},
            moved_to={"forum-c": "sub.c.example.com/latest.json?no_definitions=true"},
        )
    # Removals must skip forum-c since it qualifies for update-url (C-3)
    st_ok = {f"feed-{i}": "reached" for i in range(5)}
    st_ok["forum-c"] = "moved"
    assert voice_lists.maybe_propose_removals(
        "news", "news_gov", DAY, NOW, canary_ok=True, states=st_ok
    ) == "none"
    # Updates strips /latest.json and query -> https://sub.c.example.com/ (C-2)
    assert voice_lists.maybe_propose_updates("news_gov", DAY, NOW) == "sent"
    recs = [r for r in st.all_records() if r["kind"] == "feed-list"]
    assert len(recs) == 1
    assert recs[0]["proposal"]["update"]["forum-c"]["new_url"] == "https://sub.c.example.com/"


@pytest.mark.parametrize("mode", ["off", "shadow"])
def test_auto_proposals_require_live_bot_mode(monkeypatch, mode):
    from types import SimpleNamespace
    monkeypatch.setattr(llm_onboarding_settings, "current", lambda: (SimpleNamespace(mode=mode), False))
    entries = {f"chan_{i:02d}": _tg_entry(canary=(i < 2)) for i in range(10)}
    write_lists(telegram={"schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS], "entries": entries})
    for off in range(3):
        _write_comp("telegram_channels", DAY - timedelta(days=off), {f"chan_{i:02d}": ("gone" if i == 9 else "reached") for i in range(10)})
    assert voice_lists.maybe_propose_removals("telegram", "telegram_channels", DAY, NOW, canary_ok=True, states={"chan_09": "gone"}) == "none"
    assert voice_lists.maybe_propose_updates("news_gov", DAY, NOW) == "none"
    assert voice_lists.maybe_propose_candidates("telegram_channels", DAY, NOW) == "none"
    assert st.all_records() == []


def test_dead_canary_returns_canary_dead():
    entries = {f"chan_{i:02d}": _tg_entry(canary=(i < 2)) for i in range(10)}
    write_lists(telegram={"schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS], "entries": entries})
    for off in range(3):
        _write_comp("telegram_channels", DAY - timedelta(days=off), {f"chan_{i:02d}": ("gone" if i == 0 else "reached") for i in range(10)})
    st_ok = {f"chan_{i:02d}": ("gone" if i == 0 else "reached") for i in range(10)}
    assert voice_lists.maybe_propose_removals("telegram", "telegram_channels", DAY, NOW, canary_ok=True, states=st_ok) == "canary-dead"


def test_canary_count_error_maps_to_canary_reason_code():
    err = voice_lists._map_overlay_error(ValueError("llm overlay: news sources must have 2 to 3 rss canaries"))
    assert err.reason_code == "canary"


def test_candidate_probes_are_capped_per_run(tmp_path, monkeypatch):
    import httpx
    from api.tests.p1b_support import FakeClock, approve_rows, counted_client
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"])
    write_lists(
        telegram={
            "schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS],
            "entries": {"chan_a": _tg_entry(canary=True), "chan_b": _tg_entry(canary=True)},
        }
    )
    handles = [f"cand_{i}" for i in range(6)]
    voice_commit.record_forwards("telegram_channels", DAY, {"c1": handles, "c2": handles, "c3": handles})
    clock = FakeClock()
    c, reqs = counted_client(lambda req: httpx.Response(404))
    assert voice_lists.maybe_propose_candidates("telegram_channels", DAY, NOW, client=c, sleep=clock.sleep, clock=clock) == "none"
    assert len(reqs) == voice_lists.MAX_CANDIDATE_PROBES_PER_RUN
