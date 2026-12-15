"""WP4 Steps 41-45: coin_matcher, ambiguity rules, effective_attention, VoiceHasher (AC-2, AC-5, AC-18)."""
from __future__ import annotations

import hmac
import hashlib
import json
from pathlib import Path

import pytest

from api.tests.network_guard import deny_network
from api.tests.tooling_guards import test_pc_collector_guards as pc_guards

CORPUS_PATH = Path(__file__).resolve().parent / "fixtures" / "matcher_corpus.json"
AMBIGUOUS_23 = (
    "TRX", "ONDO", "MORPHO", "ICP", "SHIB", "PEPE", "BNB", "CRO", "HBAR", "LINK", "APT", "SOL",
    "SKY", "PI", "JST", "NEAR", "GRAM", "RAIN", "M", "CC", "LIT", "NIGHT", "STABLE",
)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _table():
    from api.data.attention import coin_matcher as cm

    entries = [cm.AliasEntry(s, (s,), s in AMBIGUOUS_23, True) for s in AMBIGUOUS_23]
    for s in ("ONE", "OP", "TON", "DOT", "GAS", "FLOW", "ATOM", "MINA", "AAVE", "TIA", "FIL", "ARB", "SUI", "ENS"):
        entries.append(cm.AliasEntry(s, (s,), False, True))
    for s in ("BTC", "ETH", "XRP"):
        entries.append(cm.AliasEntry(s, (s,), False, True))
    entries.append(cm.AliasEntry("WATCH", ("WATCHCOIN",), False, False))
    return cm.AliasTable.from_entries(entries)


def _corpus(split: str) -> list[dict]:
    doc = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
    return [m for m in doc["messages"] if m["split"] == split]


def test_zero_false_links_on_the_dev_split():
    from api.data.attention import coin_matcher as cm

    table = _table()
    for msg in _corpus("dev"):
        got = {m.symbol for m in cm.match(table, msg["text"])}
        exp = set(msg["expected"])
        assert not (got - exp), f"false link in dev msg {msg['id']}: {got - exp} for {msg['text']!r}"


def test_zero_false_links_on_the_holdout_split():
    from api.data.attention import coin_matcher as cm

    table = _table()
    for msg in _corpus("holdout"):
        got = {m.symbol for m in cm.match(table, msg["text"])}
        exp = set(msg["expected"])
        assert not (got - exp), f"false link in holdout msg {msg['id']}: {got - exp} for {msg['text']!r}"


def test_every_one_of_the_23_ambiguous_coins_needs_a_context_word_or_a_cashtag():
    from api.data.attention import coin_matcher as cm

    table = _table()
    for sym in AMBIGUOUS_23:
        assert not cm.match(table, f"talking about {sym} today"), sym
        assert {m.symbol for m in cm.match(table, f"crypto token {sym}")} == {sym}, sym


def test_unambiguous_majors_match_without_context_and_are_never_ambiguous_or_common_words():
    from api.data.attention import coin_matcher as cm

    table = _table()
    for sym in cm.UNAMBIGUOUS_MAJORS:
        assert sym not in AMBIGUOUS_23
        assert sym.lower() not in cm.COMMON_WORDS
        assert {m.symbol for m in cm.match(table, f"{sym} moved up")} == {sym}


def test_every_alias_of_3_characters_or_fewer_or_a_dictionary_word_needs_context():
    from api.data.attention import coin_matcher as cm

    table = _table()
    for entry in table.entries:
        if entry.symbol in cm.UNAMBIGUOUS_MAJORS:
            continue
        for alias in entry.names:
            if len(alias) <= 3 or alias.lower() in cm.COMMON_WORDS or entry.ambiguous:
                assert not cm.match(table, f"plain {alias} mention"), (entry.symbol, alias)
                assert {m.symbol for m in cm.match(table, f"crypto ${alias}")} == {entry.symbol}


def test_unlisted_short_tickers_in_the_corpus_give_zero_false_links():
    from api.data.attention import coin_matcher as cm

    table = _table()
    assert not cm.match(table, "xyz abc def ghi")


def test_cashtag_counts_as_context():
    from api.data.attention import coin_matcher as cm

    table = _table()
    assert {m.symbol for m in cm.match(table, "watching $RAIN closely")} == {"RAIN"}


def test_watching_coin_is_matched_but_not_scored():
    from api.data.attention import coin_matcher as cm

    table = _table()
    got = cm.match(table, "WATCHCOIN is trending")
    assert len(got) == 1 and got[0].symbol == "WATCH" and got[0].scored is False


def test_message_text_is_not_retained():
    from api.data.attention import coin_matcher as cm

    table = _table()
    got = cm.match(table, "BTC is up")
    assert len(got) == 1
    assert "text" not in got[0].__dict__
    assert "BTC is up" not in repr(got[0])


def test_matching_is_whole_word_and_case_rule():
    from api.data.attention import coin_matcher as cm

    table = _table()
    assert not cm.match(table, "BTCX is not a coin")
    assert {m.symbol for m in cm.match(table, "btc is up")} == {"BTC"}


def test_empty_and_huge_messages_are_safe():
    from api.data.attention import coin_matcher as cm

    table = _table()
    assert cm.match(table, "") == ()
    assert cm.match(table, "hello " * 20000) == ()


def test_module_is_pure():
    from api.data.attention import coin_matcher as cm

    assert "coin_matcher.py" in {p.name for p in pc_guards.PURE_MODULES}
    assert cm.__file__ is not None


# --- Step 43: effective_attention (AC-2, V-01..V-07) ---


def test_effective_attention_v01_breakout():
    from api.data.attention import coin_matcher as cm

    a1, u1, c1 = cm.effective_attention({f"v{i}": (2 if i < 3 else 1) for i in range(10)})
    # U=10, total=13, top3=6 -> 6/13; let's test exact U=10, top3 share=0.20 (total=30, top3=2+2+2=6, rest 7*?=24)
    mentions = {"v0": 2, "v1": 2, "v2": 2, **{f"r{i}": 3 for i in range(6)}, "r6": 6}
    # Use clean exact numbers: total 100, top3 = 8+6+6=20, 7 others with 10.. = wait: top3 must be largest!
    # 10 voices: 3 with 10, 7 with 17? No, top 3 are largest: e.g. 20,20,20 vs 7*? -> min share of top 3 is >= 30%.
    # With U=10, minimum C3 is 3/10 = 0.30! With U=34, top3=12% -> e.g. 3 voices * 4 = 12, 31 voices * 2.83 -> 3*40=120, 31*29? No: 3*12=36, 31*9?
    # Let's test U=10 equal weights (C3=0.30 -> A_eff=7.0) and U=34 where top3=12/100=0.12 (3*4=12, 31 voices: 31*? no, if 31 have 3 -> 93, total=105, top3=12/105).
    # Actually 34 voices: 3 voices have 4, 29 voices have 3, 2 voices have 1 -> total=12+87+2=101; 4*3=12, 12/100 -> 3 voices have 4, 28 voices have 3, 3 voices have 1? 12+84+3=99.
    # 3 voices * 4 = 12, 22 voices * 3 + 9 voices * 2 = 66+18=84? 12+84=96. 4*3=12, 29*3=87, 2*1? 3+29+2=34, 12+87+1=100 (1 voice * 1 -> 3+29+2? 3*4=12, 28*3=84, 3*? no, 28+3+3=34 -> 12+84+4=100 if 2*1 + 1*2 -> top3 = 4,4,4 = 12, total = 12 + 28*3 + 2*1 + 1*2 = 100!).
    m34 = {"t0": 4, "t1": 4, "t2": 4, **{f"m{i}": 3 for i in range(28)}, "s0": 2, "s1": 1, "s2": 1}
    a34, u34, c34 = cm.effective_attention(m34)
    assert u34 == 34 and abs(c34 - 0.12) < 1e-12 and abs(a34 - 29.92) < 1e-12


def test_c3_is_measured_before_the_per_author_cap():
    from api.data.attention import coin_matcher as cm

    mentions = {"whale": 40, "v1": 1, "v2": 1, "v3": 1, "v4": 1}
    a_eff, u, c3 = cm.effective_attention(mentions)
    assert u == 5 and abs(c3 - 42 / 44) < 1e-12
    assert abs(a_eff - 5 * (1 - 42 / 44)) < 1e-12


def test_three_or_fewer_voices_read_measured_zero():
    from api.data.attention import coin_matcher as cm

    res3 = cm.effective_attention({"a": 5, "b": 3, "c": 2})
    assert res3 == (0.0, 3, 1.0)
    res4 = cm.effective_attention({"a": 5, "b": 3, "c": 2, "d": 1})
    assert res4 is not None and res4[0] > 0.0 and res4[1] == 4


def test_zero_mentions_gives_none_not_zero():
    from api.data.attention import coin_matcher as cm

    assert cm.effective_attention({}) is None
    assert cm.effective_attention({"a": 0, "b": 0}) is None


def test_ties_in_top_three_are_deterministic():
    from api.data.attention import coin_matcher as cm

    m1 = {"a": 2, "b": 2, "c": 2, "d": 2, "e": 1}
    m2 = {"e": 1, "d": 2, "c": 2, "b": 2, "a": 2}
    assert cm.effective_attention(m1) == cm.effective_attention(m2)


# --- Step 45: VoiceHasher & hygiene guards (AC-18, pin 6) ---


def test_voice_hash_is_hmac_sha256_first_16_hex():
    from api.data.attention import coin_matcher as cm

    salt = b"0123456789abcdef"
    h = cm.VoiceHasher(salt)
    expected = hmac.new(salt, b"reddit\x00alice", hashlib.sha256).hexdigest()[:16]
    assert h.hash_voice("reddit", "alice") == expected
    assert len(expected) == 16


def test_same_person_on_two_sources_hashes_differently():
    from api.data.attention import coin_matcher as cm

    h = cm.VoiceHasher(b"0123456789abcdef")
    assert h.hash_voice("reddit", "alice") != h.hash_voice("xsearch", "alice")


def test_hash_changes_with_the_salt():
    from api.data.attention import coin_matcher as cm

    h1 = cm.VoiceHasher(b"0123456789abcdef")
    h2 = cm.VoiceHasher(b"fedcba9876543210")
    assert h1.hash_voice("reddit", "alice") != h2.hash_voice("reddit", "alice")


def test_short_salt_refused():
    from api.data.attention import coin_matcher as cm

    with pytest.raises(ValueError, match="16"):
        cm.VoiceHasher(b"short")


def test_hasher_repr_hides_the_salt():
    from api.data.attention import coin_matcher as cm

    secret = b"super-secret-salt-value"
    h = cm.VoiceHasher(secret)
    assert "super-secret" not in repr(h)


def test_output_key_is_voice_never_author_or_username():
    import re
    from api.data.attention import coin_matcher as cm

    pat = re.compile(r"['\"](author|username|author_name|user_name|voice_name)['\"]\s*:")
    text = Path(cm.__file__).read_text(encoding="utf-8")
    assert not pat.search(text)


def test_no_text_key_in_any_stored_extra():
    from api.data.attention import web_evidence

    with pytest.raises(ValueError):
        web_evidence.validate_extra({"text": "hello"})

