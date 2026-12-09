"""AC-11 accuracy measurement (Phase 05b step 16; section 6): no wrong tag on an ordinary-word coin."""
from __future__ import annotations

from pathlib import Path

from api.analytics.pair_trading import headline_tagging as ht
from api.scripts import pair_trading_headline_accuracy as acc

SAMPLE_DIR = Path(__file__).parent / "fixtures" / "headlines" / "accuracy"


def _rules():
    row = {"names": ["Rain"], "ordinary_word_ticker": True, "ordinary_word_name": True, "supporting_phrases": [],
           "source_tags": {}}
    return ht.parse_rules({"coins": [{"coin_id": "rain", "symbol": "RAIN", **row},
                                     {"coin_id": "bitcoin", "symbol": "BTC", **row, "names": ["Bitcoin"],
                                      "ordinary_word_ticker": False, "ordinary_word_name": False}]})


def test_committed_samples_have_no_wrong_tag_on_an_ordinary_word_coin():
    rules = ht.load_rules()
    samples = acc.load_samples(SAMPLE_DIR)
    assert samples, "no committed accuracy sample"
    for name, sample in samples.items():
        report = acc.measure(sample, rules)
        assert report["wrong_on_ordinary_word_coins"] == [], name
        assert report["size"] == len(sample["items"]) and report["rules_hash"] == ht.rules_hash(rules)


def test_measure_counts_correct_missed_and_names_a_wrong_ordinary_word_tag():
    sample = {"kind": "evaluation", "items": [
        {"title": "BTC tops a record", "url": "u1", "source_id": "gdelt-crypto", "labels": ["bitcoin"]},
        {"title": "Rain (RAIN) listed", "url": "u2", "source_id": "gdelt-crypto", "labels": []},
        {"title": "Bitcoin miners sell", "url": "u3", "source_id": "gdelt-crypto", "labels": ["bitcoin", "rain"]}]}
    r = acc.measure(sample, _rules())
    assert (r["produced"], r["correct"], r["labelled"], r["missed"]) == (3, 2, 3, 1)
    assert r["share_correct"] == 2 / 3 and r["share_missed"] == 1 / 3
    assert r["wrong_on_ordinary_word_coins"] == [{"title": "Rain (RAIN) listed", "coin_id": "rain",
                                                   "rule": "bracketed-ticker", "matched_text": "(RAIN)"}]
    assert len(r["sample_hash"]) == 64 and r["sample_hash"] == acc.measure(sample, _rules())["sample_hash"]


def test_rules_table_lists_every_ordinary_word_coin_and_the_coins_only_brackets_can_tag():
    rules = ht.load_rules()
    table = acc.rules_table(rules)
    ordinary = [c for c in rules.coins if c.ordinary_word_ticker or c.ordinary_word_name]
    assert all(f"| {c.coin_id} |" in table for c in ordinary)
    assert ht.rules_hash(rules) in table
    narrow = acc.bracket_only(rules)
    assert {"rain", "pearl-2"} <= {c.coin_id for c in narrow}
