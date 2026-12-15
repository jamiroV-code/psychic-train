"""WP2 Step 23: Pure voice-day syndication dedupe and aggregation tests (AC-2..AC-5)."""
from __future__ import annotations

import ast
from datetime import datetime, timedelta, timezone
import itertools
from pathlib import Path

import pytest

from api.data.attention import coin_matcher, voice_day
from api.tests.network_guard import deny_network

SALT = b"0123456789abcdef"
T0 = datetime(2026, 12, 14, 12, 0, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _table(*specs: tuple[str, tuple[str, ...]]) -> coin_matcher.AliasTable:
    return coin_matcher.AliasTable.from_entries(
        coin_matcher.AliasEntry(sym, names) for sym, names in specs
    )


def _item(
    voice_hash: str,
    tokens: tuple[str, ...],
    *,
    coin: str = "BTC",
    dt: datetime = T0,
    digest: bytes | None = None,
    views: int | None = None,
    reactions: int | None = None,
) -> voice_day.SyndItem:
    return voice_day.SyndItem(
        coin=coin,
        voice_hash=voice_hash,
        time=dt,
        tokens=tokens,
        link_digest=digest,
        views=views,
        reactions=reactions,
    )


def test_normalise_strips_urls_punctuation_case_and_symbols():
    toks = voice_day.normalise("Breaking! $BTC rallies 10% — see https://example.com/news?a=1#x now.")
    assert toks == ("breaking", "btc", "rallies", "10", "see", "now")


def test_link_digest_drops_scheme_query_and_fragment_and_lowercases_host_and_path():
    d1 = voice_day.link_digest("https://Example.COM/News/Item?utm_source=x#top")
    d2 = voice_day.link_digest("http://example.com/news/item")
    d3 = voice_day.link_digest("https://example.com/news/other")
    assert d1 is not None and len(d1) == 8
    assert d1 == d2
    assert d1 != d3
    assert voice_day.link_digest(None) is None
    assert voice_day.link_digest("not-a-url") is None


def test_same_link_different_wording_merges():
    d = voice_day.link_digest("https://news.example.com/article/42")
    a = _item("v1", ("alpha", "beta", "gamma", "delta", "epsilon", "zeta"), dt=T0, digest=d)
    b = _item("v2", ("completely", "different", "headline", "words", "here", "today"), dt=T0 + timedelta(seconds=5), digest=d)
    kept = voice_day.merge_syndicated([b, a])
    assert [x.voice_hash for x in kept] == ["v1"]


def test_one_word_changed_in_a_12_word_headline_merges():
    base = tuple(f"tok{i}" for i in range(12))
    changed = base[:-1] + ("tok99",)
    a = _item("v1", base, dt=T0)
    b = _item("v2", changed, dt=T0 + timedelta(seconds=1))
    kept = voice_day.merge_syndicated([a, b])
    assert len(kept) == 1
    assert kept[0].voice_hash == "v1"


def test_similarity_boundary():
    # Jaccard 7/10 = 0.70 merges (7 shared, 3 unique -> union 10)
    shared7 = tuple(f"s{i}" for i in range(7))
    a_70 = _item("v1", shared7 + ("a1", "a2"), dt=T0)
    b_70 = _item("v2", shared7 + ("b1",), dt=T0 + timedelta(seconds=1))
    assert len(voice_day.merge_syndicated([a_70, b_70])) == 1

    # Jaccard 69/100 = 0.69 does NOT merge (69 shared, 16+15 unique -> union 100; containment 69/84 = 0.821 < 0.85)
    shared69 = tuple(f"s{i}" for i in range(69))
    a_69 = _item("v1", shared69 + tuple(f"a{i}" for i in range(16)), dt=T0)
    b_69 = _item("v2", shared69 + tuple(f"b{i}" for i in range(15)), dt=T0 + timedelta(seconds=1))
    assert len(voice_day.merge_syndicated([a_69, b_69])) == 2

    # Containment 17/20 = 0.85 merges (smaller 20, larger 40, 17 shared; Jaccard = 17/43 = 0.395)
    shared17 = tuple(f"c{i}" for i in range(17))
    small20 = shared17 + ("x1", "x2", "x3")
    big40 = shared17 + tuple(f"y{i}" for i in range(23))
    assert len(voice_day.merge_syndicated([_item("v1", small20, dt=T0), _item("v2", big40, dt=T0 + timedelta(seconds=1))])) == 1

    # Containment 84/100 = 0.84 does NOT merge (smaller 100, larger 200, 84 shared)
    shared84 = tuple(f"d{i}" for i in range(84))
    small100 = shared84 + tuple(f"p{i}" for i in range(16))
    big200 = shared84 + tuple(f"q{i}" for i in range(116))
    assert len(voice_day.merge_syndicated([_item("v1", small100, dt=T0), _item("v2", big200, dt=T0 + timedelta(seconds=1))])) == 2


def test_different_links_and_a_shared_sentence_stem_below_threshold_do_not_merge():
    a = _item("v1", ("bitcoin", "price", "moved", "sharply", "today", "in", "asia"), digest=voice_day.link_digest("https://a.invalid/1"))
    b = _item("v2", ("bitcoin", "price", "moved", "lower", "after", "europe", "open"), digest=voice_day.link_digest("https://b.invalid/2"))
    assert len(voice_day.merge_syndicated([a, b])) == 2


def test_short_posts_merge_only_on_exact_normalised_equality():
    a = _item("v1", ("btc", "hits", "new", "high"), dt=T0)
    b = _item("v2", ("btc", "hits", "new", "high"), dt=T0 + timedelta(seconds=1))
    c = _item("v3", ("btc", "hits", "new", "high", "now"), dt=T0 + timedelta(seconds=2))
    kept = voice_day.merge_syndicated([a, b, c])
    assert [x.voice_hash for x in kept] == ["v1", "v3"]


def test_same_voice_repeats_are_not_merged():
    d = voice_day.link_digest("https://news.example.com/same")
    toks = tuple(f"w{i}" for i in range(10))
    a = _item("v1", toks, dt=T0, digest=d)
    b = _item("v1", toks, dt=T0 + timedelta(seconds=5), digest=d)
    assert len(voice_day.merge_syndicated([a, b])) == 2


def test_dedupe_is_deterministic_for_every_input_order():
    items = [
        _item("v1", tuple(f"w{i}" for i in range(10)), dt=T0),
        _item("v2", tuple(f"w{i}" for i in range(9)) + ("z1",), dt=T0 + timedelta(seconds=1)),
        _item("v3", tuple(f"q{i}" for i in range(10)), dt=T0 + timedelta(seconds=2)),
        _item("v4", tuple(f"q{i}" for i in range(9)) + ("z2",), dt=T0 + timedelta(seconds=3)),
    ]
    results = {tuple((x.voice_hash, x.time) for x in voice_day.merge_syndicated(list(perm))) for perm in itertools.permutations(items)}
    assert len(results) == 1


def test_a_short_post_inside_a_long_post_does_not_merge():
    # 6-token post completely inside a 12-token post: smaller < 8 -> containment disabled; Jaccard 6/12 = 0.50 < 0.70
    short6 = tuple(f"k{i}" for i in range(6))
    long12 = short6 + tuple(f"m{i}" for i in range(6))
    assert len(voice_day.merge_syndicated([_item("v1", short6, dt=T0), _item("v2", long12, dt=T0 + timedelta(seconds=1))])) == 2
    # 8-token post inside a 40-token post (5x > 4x ratio) -> containment disabled
    short8 = tuple(f"k{i}" for i in range(8))
    long40 = short8 + tuple(f"m{i}" for i in range(32))
    assert len(voice_day.merge_syndicated([_item("v1", short8, dt=T0), _item("v2", long40, dt=T0 + timedelta(seconds=1))])) == 2


def test_a_common_word_does_not_hide_a_duplicate():
    # 60 filler posts all share "bitcoin", "crypto", "market"
    items = [
        _item(f"f{i}", ("bitcoin", "crypto", "market", f"u{i}a", f"u{i}b", f"u{i}c"), dt=T0 + timedelta(seconds=i))
        for i in range(60)
    ]
    # Two duplicates share rare tokens "raret1", "raret2", "raret3" as well as common words
    dup_toks = ("bitcoin", "crypto", "market", "raret1", "raret2", "raret3", "raret4", "raret5")
    items.append(_item("d1", dup_toks, dt=T0 + timedelta(seconds=100)))
    items.append(_item("d2", dup_toks, dt=T0 + timedelta(seconds=101)))
    kept = voice_day.merge_syndicated(items)
    assert "d1" in {x.voice_hash for x in kept}
    assert "d2" not in {x.voice_hash for x in kept}


def test_dedupe_cost_is_bounded():
    items = [
        _item(f"v{i}", ("common", f"b{i % 20}", f"u{i}a", f"u{i}b", f"u{i}c", f"u{i}d"), dt=T0 + timedelta(seconds=i))
        for i in range(2000)
    ]
    counter = [0]
    voice_day.merge_syndicated(items, comparisons_out=counter)
    assert counter[0] < 2000 * voice_day.BUCKET_MAX


def test_same_outlet_in_two_sources_is_one_voice_in_each_and_never_merged_across_sources():
    table = _table(("BTC", ("BTC", "Bitcoin")))
    hasher = coin_matcher.VoiceHasher(SALT)
    headline = "Bitcoin BTC surges past resistance in global markets today"
    m_tg = voice_day.Mention("telegram_channels", "cointelegraph", T0, headline, link="https://cointelegraph.com/1")
    m_ng = voice_day.Mention("news_gov", "cointelegraph", T0, headline, link="https://cointelegraph.com/1")
    res_tg = voice_day.aggregate_day([m_tg], table, hasher, universe_counts={"BTC": 1}, symbols=["BTC"])
    res_ng = voice_day.aggregate_day([m_ng], table, hasher, universe_counts={"BTC": 1}, symbols=["BTC"])
    assert res_tg is not None and res_ng is not None
    assert res_tg["BTC"].voices == 1
    assert res_ng["BTC"].voices == 1
    assert res_tg["BTC"].sketch != res_ng["BTC"].sketch


def test_a_eff_follows_effective_attention():
    table = _table(("BTC", ("BTC",)), ("ETH", ("ETH",)), ("SOL", ("SOL",)))
    hasher = coin_matcher.VoiceHasher(SALT)
    mentions = [
        voice_day.Mention("telegram_channels", f"ch{i}", T0 + timedelta(seconds=i), f"$BTC ch{i}w1 ch{i}w2 ch{i}w3 ch{i}w4 ch{i}w5 ch{i}w6")
        for i in range(10)
    ] + [
        voice_day.Mention("telegram_channels", f"eth{i}", T0 + timedelta(seconds=i), f"$ETH eth{i}w1 eth{i}w2 eth{i}w3 eth{i}w4 eth{i}w5 eth{i}w6")
        for i in range(3)
    ]
    res = voice_day.aggregate_day(mentions, table, hasher, universe_counts={"BTC": 1, "ETH": 1, "SOL": 1}, symbols=["BTC", "ETH", "SOL"])
    assert res is not None
    assert res["BTC"].value == pytest.approx(7.0)
    assert res["ETH"].value == 0.0
    assert res["ETH"].voices == 3
    assert res["SOL"] is None


def test_c3_is_taken_before_the_per_voice_cap_of_3():
    table = _table(("BTC", ("BTC",)))
    hasher = coin_matcher.VoiceHasher(SALT)
    # 1 loud voice with 9 mentions + 3 quiet voices with 1 mention each => total=12, top3=9+1+1=11 => c3=11/12
    mentions = [
        voice_day.Mention("telegram_channels", "loud", T0 + timedelta(seconds=i), f"$BTC loud msg {i} distinct word{i}")
        for i in range(9)
    ] + [
        voice_day.Mention("telegram_channels", f"quiet{i}", T0 + timedelta(seconds=20 + i), f"$BTC quiet msg {i} distinct q{i}")
        for i in range(3)
    ]
    res = voice_day.aggregate_day(mentions, table, hasher, universe_counts={"BTC": 1}, symbols=["BTC"])
    assert res is not None
    dv = res["BTC"]
    assert dv.top3_share == pytest.approx(11 / 12)
    assert dv.mentions == 6  # 3 (capped loud) + 3 (quiet)


def test_voice_sketch_is_the_16_smallest_distinct_hashes_sorted():
    table = _table(("BTC", ("BTC",)))
    hasher = coin_matcher.VoiceHasher(SALT)
    mentions = [
        voice_day.Mention("telegram_channels", f"v{i}", T0 + timedelta(seconds=i), f"$BTC unique note {i} xyz{i}")
        for i in range(25)
    ]
    res = voice_day.aggregate_day(mentions, table, hasher, universe_counts={"BTC": 1}, symbols=["BTC"])
    expected = tuple(sorted(hasher.hash_voice("telegram_channels", f"v{i}") for i in range(25))[:16])
    assert res["BTC"].sketch == expected


def test_views_and_reactions_sum_over_counted_mentions_only():
    table = _table(("BTC", ("BTC",)))
    hasher = coin_matcher.VoiceHasher(SALT)
    # 5 mentions from same voice: only first 3 (by time) count toward mentions, views, reactions
    mentions = [
        voice_day.Mention("telegram_channels", "v1", T0 + timedelta(seconds=i), f"$BTC msg {i} u{i}", views=100, reactions=10)
        for i in range(5)
    ]
    res = voice_day.aggregate_day(mentions, table, hasher, universe_counts={"BTC": 1}, symbols=["BTC"])
    assert res["BTC"].mentions == 3
    assert res["BTC"].views == 300
    assert res["BTC"].reactions == 30


@pytest.mark.parametrize("ticker", ["one", "sun", "op", "sky", "near", "link", "ton", "sol"])
def test_short_and_common_tickers_follow_the_real_matcher(ticker):
    sym = ticker.upper()
    table = _table((sym, (sym,)))
    hasher = coin_matcher.VoiceHasher(SALT)
    uc = {sym: 1}
    # Bare word gives no mention
    r_bare = voice_day.aggregate_day([voice_day.Mention("telegram_channels", "v1", T0, f"the {ticker} rose today")], table, hasher, universe_counts=uc, symbols=[sym])
    assert r_bare[sym] is None
    # Cashtag gives one
    r_cash = voice_day.aggregate_day([voice_day.Mention("telegram_channels", "v1", T0, f"watching ${sym} today")], table, hasher, universe_counts=uc, symbols=[sym])
    assert r_cash[sym] is not None and r_cash[sym].mentions == 1
    # Context word gives one
    r_ctx = voice_day.aggregate_day([voice_day.Mention("telegram_channels", "v1", T0, f"crypto token {ticker} news")], table, hasher, universe_counts=uc, symbols=[sym])
    assert r_ctx[sym] is not None and r_ctx[sym].mentions == 1
    # Cashtag inside a URL gives none
    r_url = voice_day.aggregate_day([voice_day.Mention("telegram_channels", "v1", T0, f"see https://example.com/${sym}/page")], table, hasher, universe_counts=uc, symbols=[sym])
    assert r_url[sym] is None


def test_symbols_not_unique_in_the_universe_are_dropped_and_none_counts_return_none():
    table = _table(("BTC", ("BTC",)), ("DUP", ("DUP",)))
    hasher = coin_matcher.VoiceHasher(SALT)
    mentions = [voice_day.Mention("telegram_channels", "v1", T0, "$BTC and $DUP")]
    assert voice_day.aggregate_day(mentions, table, hasher, universe_counts=None, symbols=["BTC", "DUP"]) is None
    res = voice_day.aggregate_day(mentions, table, hasher, universe_counts={"BTC": 1, "DUP": 2}, symbols=["BTC", "DUP"])
    assert "BTC" in res and "DUP" not in res


def test_a_coin_the_alias_table_does_not_name_is_never_written_as_a_measured_zero():
    table = _table(("BTC", ("BTC",)))
    hasher = coin_matcher.VoiceHasher(SALT)
    res = voice_day.aggregate_day([], table, hasher, universe_counts={"BTC": 1, "UNLISTED": 1}, symbols=["BTC", "UNLISTED"])
    assert "BTC" in res and res["BTC"] is None
    assert "UNLISTED" not in res


def test_coverage_boundary():
    assert voice_day.coverage_ok(45, 50, 30) is True
    assert voice_day.coverage_ok(44, 50, 30) is False
    assert voice_day.coverage_ok(44, 48, 30) is True  # 44*10=440 >= 48*9=432
    assert voice_day.coverage_ok(0, 0, 30) is False
    assert voice_day.coverage_ok(29, 29, 30) is False  # under floor


def test_zero_decision_table():
    assert voice_day.zero_ok(True, True, voice_day.Median(None, "no-history")) is True
    assert voice_day.zero_ok(True, True, voice_day.Median(4.99, "ok")) is True
    assert voice_day.zero_ok(True, True, voice_day.Median(5.0, "ok")) is False
    assert voice_day.zero_ok(True, True, voice_day.Median(None, "unreadable")) is False
    assert voice_day.zero_ok(False, True, voice_day.Median(None, "no-history")) is False
    assert voice_day.zero_ok(True, False, voice_day.Median(None, "no-history")) is False


def test_module_is_pure():
    src = Path(voice_day.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    mods: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module)
    for banned in ("httpx", "requests", "urllib.request", "logging", "sqlite3", "duckdb"):
        assert not any(m == banned or m.startswith(banned + ".") for m in mods), banned
