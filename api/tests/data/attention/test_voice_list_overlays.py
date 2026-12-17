"""WP1 step 13: curated voice-list overlays in llm_onboarding_overlay (FR-18, Q10, B4)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from api.data.attention import llm_onboarding_overlay as ov
from api.tests.network_guard import deny_network
from api.tests.p1b_support import p1b_env  # noqa: F401

pytestmark = pytest.mark.usefixtures("p1b_env")

SEEDS_DIR = Path(__file__).resolve().parents[3] / "data" / "attention" / "list_seeds"
CLOSED_TG_KINDS = (
    "news-wire", "research", "onchain", "trader", "defi",
    "memecoin", "airdrop", "ecosystem-community", "asia-desk", "aggregator",
)
EXCLUDED_14 = (
    "arbitrum", "toncoin", "bnbchain", "seinetwork", "hyperliquid_announcements",
    "bybit_announcements", "binance_announcements", "bitget_announcements", "kucoin_news", "upbit_news",
    "alpha_feed", "laevitas", "msgeth", "misttrack_alert",
)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _tg_entry(
    *,
    label: str = "Channel",
    kind: str = "research",
    niche: str = "market research",
    terms_host: str = "telegram.org",
    proposal_id: str = "batch-1",
    decided_at: str = "2026-12-15T00:00:00Z",
    canary: bool | None = None,
) -> dict:
    e: dict = {
        "label": label,
        "kind": kind,
        "niche": niche,
        "terms_host": terms_host,
        "proposal_id": proposal_id,
        "decided_at": decided_at,
    }
    if canary is not None:
        e["canary"] = canary
    return e


def _news_entry(
    *,
    label: str = "Outlet",
    kind: str = "rss",
    niche: str = "general news",
    url: str = "https://example.com/rss",
    terms_host: str = "example.com",
    origin: str = "independent",
    proposal_id: str = "batch-1",
    decided_at: str = "2026-12-15T00:00:00Z",
    canary: bool | None = None,
) -> dict:
    e: dict = {
        "label": label,
        "kind": kind,
        "niche": niche,
        "url": url,
        "terms_host": terms_host,
        "origin": origin,
        "proposal_id": proposal_id,
        "decided_at": decided_at,
    }
    if canary is not None:
        e["canary"] = canary
    return e


def _tg_doc(entries: dict) -> dict:
    return {"schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS], "entries": entries}


def _news_doc(entries: dict) -> dict:
    return {"schema": ov.SCHEMAS[ov.NEWS_SOURCES], "entries": entries}


def test_two_files_are_appended_to_files_with_schemas():
    assert ov.TELEGRAM_CHANNELS == "telegram_channels.json"
    assert ov.NEWS_SOURCES == "news_sources.json"
    # Pin move (P2 step 6): YOUTUBE_CHANNELS and FARCASTER_CHANNELS follow NEWS_SOURCES.
    assert ov.FILES[-4:] == (ov.TELEGRAM_CHANNELS, ov.NEWS_SOURCES, ov.YOUTUBE_CHANNELS, ov.FARCASTER_CHANNELS)
    assert ov.SCHEMAS[ov.TELEGRAM_CHANNELS] == "llm-approved-telegram-channels-v1"
    assert ov.SCHEMAS[ov.NEWS_SOURCES] == "llm-approved-news-sources-v1"


def test_empty_documents_validate_and_apply_all_writes_both():
    for name in (ov.TELEGRAM_CHANNELS, ov.NEWS_SOURCES):
        doc = ov.empty(name)
        ov.validate(name, doc)
    res = ov.apply_all({ov.TELEGRAM_CHANNELS: ov.empty(ov.TELEGRAM_CHANNELS), ov.NEWS_SOURCES: ov.empty(ov.NEWS_SOURCES)})
    assert res.ok
    assert ov.read_approved(ov.TELEGRAM_CHANNELS) == ov.empty(ov.TELEGRAM_CHANNELS)
    assert ov.read_approved(ov.NEWS_SOURCES) == ov.empty(ov.NEWS_SOURCES)


def test_telegram_entry_shape_and_handle_rule():
    good = _tg_doc({
        "chan_one": _tg_entry(canary=True),
        "chan_two": _tg_entry(canary=True),
    })
    ov.validate(ov.TELEGRAM_CHANNELS, good)

    # Bad handle (too short / uppercase / hyphen)
    for bad_handle in ("abc", "BadCase", "bad-handle", "a" * 33):
        with pytest.raises(ValueError):
            ov.validate(ov.TELEGRAM_CHANNELS, _tg_doc({bad_handle: _tg_entry(canary=True), "chan_two": _tg_entry(canary=True)}))

    # Bad terms_host
    with pytest.raises(ValueError):
        ov.validate(ov.TELEGRAM_CHANNELS, _tg_doc({"chan_one": _tg_entry(terms_host="example.com", canary=True), "chan_two": _tg_entry(canary=True)}))


@pytest.mark.parametrize("kind", CLOSED_TG_KINDS, ids=list(CLOSED_TG_KINDS))
def test_kind_is_the_closed_set(kind):
    doc = _tg_doc({"chan_one": _tg_entry(kind=kind, canary=True), "chan_two": _tg_entry(kind=kind, canary=True)})
    ov.validate(ov.TELEGRAM_CHANNELS, doc)


@pytest.mark.parametrize("bad_kind", ["project", "exchange", "official", ""], ids=["project", "exchange", "official", "empty"])
def test_project_and_exchange_kinds_are_refused_with_reason_code_xk(bad_kind):
    doc = _tg_doc({"chan_one": _tg_entry(kind=bad_kind, canary=True), "chan_two": _tg_entry(canary=True)})
    with pytest.raises(ValueError) as ei:
        ov.validate(ov.TELEGRAM_CHANNELS, doc)
    assert "(xk)" in str(ei.value)


def test_excluded_handles_are_named_and_refused():
    seed = json.loads((SEEDS_DIR / "telegram_channels.seed.json").read_text(encoding="utf-8"))
    for handle in EXCLUDED_14:
        assert handle not in seed["entries"], handle
    for handle in EXCLUDED_14[:10]:
        kind = "project" if handle in EXCLUDED_14[:5] else "exchange"
        with pytest.raises(ValueError) as ei:
            ov.validate(ov.TELEGRAM_CHANNELS, _tg_doc({handle: _tg_entry(kind=kind, canary=True), "chan_two": _tg_entry(canary=True)}))
        assert "xk" in str(ei.value)


@pytest.mark.parametrize("count,ok", [(50, True), (51, False)], ids=["50-in", "51-out"])
def test_size_bounds(count, ok):
    kinds = ["research", "onchain", "defi"]
    entries = {
        f"chan_{i:03d}": _tg_entry(kind=kinds[i % len(kinds)], canary=(i < 2))
        for i in range(count)
    }
    doc = _tg_doc(entries)
    if ok:
        ov.validate(ov.TELEGRAM_CHANNELS, doc)
    else:
        with pytest.raises(ValueError):
            ov.validate(ov.TELEGRAM_CHANNELS, doc)


def test_at_most_5_news_wire_20_aggregator_and_20_per_other_kind():
    # 6 news-wire refused
    entries_nw = {f"wire_{i:02d}": _tg_entry(kind="news-wire", niche="other", canary=(i < 2)) for i in range(6)}
    with pytest.raises(ValueError):
        ov.validate(ov.TELEGRAM_CHANNELS, _tg_doc(entries_nw))
    # 21 aggregator refused
    entries_agg = {f"agg_{i:02d}": _tg_entry(kind="aggregator", canary=(i < 2)) for i in range(21)}
    with pytest.raises(ValueError):
        ov.validate(ov.TELEGRAM_CHANNELS, _tg_doc(entries_agg))
    # 21 research refused
    entries_res = {f"res_{i:02d}": _tg_entry(kind="research", canary=(i < 2)) for i in range(21)}
    with pytest.raises(ValueError):
        ov.validate(ov.TELEGRAM_CHANNELS, _tg_doc(entries_res))


def test_two_to_three_canaries_when_entries_exist():
    for n_canaries, ok in ((0, False), (1, False), (2, True), (3, True), (4, False)):
        entries = {f"chan_{i:02d}": _tg_entry(canary=(i < n_canaries)) for i in range(5)}
        doc = _tg_doc(entries)
        if ok:
            ov.validate(ov.TELEGRAM_CHANNELS, doc)
        else:
            with pytest.raises(ValueError):
                ov.validate(ov.TELEGRAM_CHANNELS, doc)


def test_news_kinds_and_bounds():
    for kind, limit, origin, url_tpl in (
        ("rss", 15, "independent", "https://r{i}.example.com/rss"),
        ("newsletter", 40, "independent", "https://n{i}.example.com/feed"),
        ("discourse", 15, "forum", "https://f{i}.example.com/"),
    ):
        ok_entries = {
            f"{kind[:2]}-{i:02d}": _news_entry(
                kind=kind,
                origin=origin,
                url=url_tpl.format(i=i),
                terms_host="example.com",
                canary=(kind == "rss" and i < 2),
            )
            for i in range(limit)
        }
        ov.validate(ov.NEWS_SOURCES, _news_doc(ok_entries))
        bad_entries = dict(ok_entries)
        bad_entries[f"{kind[:2]}-extra"] = _news_entry(
            kind=kind, origin=origin, url=url_tpl.format(i=99), terms_host="example.com"
        )
        with pytest.raises(ValueError):
            ov.validate(ov.NEWS_SOURCES, _news_doc(bad_entries))


def test_news_origin_rule():
    with pytest.raises(ValueError) as ei:
        ov.validate(ov.NEWS_SOURCES, _news_doc({"nl-proj": _news_entry(kind="newsletter", origin="project")}))
    assert "(xk)" in str(ei.value)
    with pytest.raises(ValueError) as ei2:
        ov.validate(ov.NEWS_SOURCES, _news_doc({"forum-bad": _news_entry(kind="discourse", origin="independent", url="https://gov.example.com/")}))
    assert "(xk)" in str(ei2.value)


def test_news_url_rules():
    for bad_url in (
        "http://example.com/rss",
        "https://user:pass@example.com/rss",
        "https://example.com:8443/rss",
        "https://example.com/rss#frag",
        "https://127.0.0.1/rss",
        "https://localhost/rss",
        "https://feed.local/rss",
        "https://feed.internal/rss",
    ):
        with pytest.raises(ValueError):
            ov.validate(ov.NEWS_SOURCES, _news_doc({"nl-bad": _news_entry(kind="newsletter", url=bad_url, terms_host="example.com")}))
    # Discourse with path beyond / refused
    with pytest.raises(ValueError):
        ov.validate(ov.NEWS_SOURCES, _news_doc({"forum-bad": _news_entry(kind="discourse", origin="forum", url="https://gov.example.com/latest", terms_host="example.com")}))
    # terms_host mismatch refused
    with pytest.raises(ValueError):
        ov.validate(ov.NEWS_SOURCES, _news_doc({"nl-host": _news_entry(kind="newsletter", url="https://sub.other.org/feed", terms_host="example.com")}))


def test_news_canaries_are_two_to_three_rss_entries():
    # Forum-only doc needs no canary
    ov.validate(ov.NEWS_SOURCES, _news_doc({"forum-uni": _news_entry(kind="discourse", origin="forum", url="https://gov.uniswap.org/", terms_host="gov.uniswap.org")}))
    # 1 RSS canary refused
    with pytest.raises(ValueError):
        ov.validate(ov.NEWS_SOURCES, _news_doc({"rss-1": _news_entry(kind="rss", canary=True), "rss-2": _news_entry(kind="rss")}))


def test_news_id_rule():
    for bad_id in ("a", "Bad_ID", "a" * 25):
        with pytest.raises(ValueError):
            ov.validate(ov.NEWS_SOURCES, _news_doc({bad_id: _news_entry(kind="newsletter")}))


def test_seed_lists_pass_the_real_validators():
    tg_seed = json.loads((SEEDS_DIR / "telegram_channels.seed.json").read_text(encoding="utf-8"))
    nf_seed = json.loads((SEEDS_DIR / "news_feeds.seed.json").read_text(encoding="utf-8"))
    df_seed = json.loads((SEEDS_DIR / "discourse_forums.seed.json").read_text(encoding="utf-8"))

    tg_stamped = {
        "schema": tg_seed["schema"],
        "entries": {k: {**v, "proposal_id": "seed", "decided_at": "2026-12-15"} for k, v in tg_seed["entries"].items()},
    }
    ov.validate(ov.TELEGRAM_CHANNELS, tg_stamped)
    assert len(tg_stamped["entries"]) >= 30

    news_entries = {**nf_seed["entries"], **df_seed["entries"]}
    news_stamped = {
        "schema": nf_seed["schema"],
        "entries": {k: {**v, "proposal_id": "seed", "decided_at": "2026-12-15"} for k, v in news_entries.items()},
    }
    ov.validate(ov.NEWS_SOURCES, news_stamped)
    assert sum(1 for v in news_stamped["entries"].values() if v["kind"] in ("rss", "newsletter")) >= 10
    assert sum(1 for v in news_stamped["entries"].values() if v["kind"] == "discourse") >= 8


def test_apply_all_is_all_or_nothing_with_the_new_files():
    seed = {name: ov.empty(name) for name in ov.FILES}
    assert ov.apply_all(seed).ok
    before = {name: ov.file_bytes(name) for name in ov.FILES}
    changes = {
        ov.TELEGRAM_CHANNELS: _tg_doc({"chan_one": _tg_entry(canary=True), "chan_two": _tg_entry(canary=True)}),
        ov.NEWS_SOURCES: _news_doc({"forum-uni": _news_entry(kind="discourse", origin="forum", url="https://gov.uniswap.org/", terms_host="gov.uniswap.org")}),
    }
    for fail_name in (ov.TELEGRAM_CHANNELS, ov.NEWS_SOURCES):
        def _fail(data: bytes, path: Path, _t: str = fail_name) -> None:
            if path.name == _t:
                raise OSError("boom")
            ov._write_bytes(data, path)

        res = ov.apply_all(changes, writer=_fail)
        assert not res.ok
        for name in ov.FILES:
            assert ov.file_bytes(name) == before[name]
