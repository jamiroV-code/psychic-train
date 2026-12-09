"""Headline tagging accuracy (Phase 05b step 16; AC-11, plan section 6). Offline: no network, no store.

A sample is a JSON file `{"kind", "note", "items": [{"title", "url", "source_id", "labels": [coin_id, ...],
"source_tags"?}]}` under `api/tests/pair_trading/fixtures/headlines/accuracy/` (Q-B8). Labels say which universe
coins each title is about; they are drafted without the tagger output. `measure()` reports the share of produced
tags that are correct, the share of labelled mentions missed, and every wrong tag on an ordinary-word coin, with the
sample size and hash and the rules hash. No pass mark is set for the two shares; the list of wrong ordinary-word tags
must be empty (`test_headline_accuracy.py`).

`rules_table()` is the one-page owner review table (section 6.1, Q-B9): every coin with an ordinary-word ticker or
name, its supporting phrases and source tags, and the coins that only a bracketed ticker, pair symbol or cashtag can
tag.

    uv run --project api python -m api.scripts.pair_trading_headline_accuracy [--sample-dir D] [--rules-table OUT.md]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from api.analytics.pair_trading import headline_tagging as ht  # noqa: E402

DEFAULT_SAMPLE_DIR = _REPO_ROOT / "api" / "tests" / "pair_trading" / "fixtures" / "headlines" / "accuracy"


def load_samples(sample_dir: Path = DEFAULT_SAMPLE_DIR) -> dict[str, dict]:
    return {p.name: json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(sample_dir).glob("*.json"))}


def sample_hash(sample: dict) -> str:
    return hashlib.sha256(json.dumps(sample["items"], sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def measure(sample: dict, rules: ht.TagRules) -> dict:
    ordinary = {c.coin_id for c in rules.coins if c.ordinary_word_ticker or c.ordinary_word_name}
    produced = correct = labelled = missed = 0
    wrong = []
    for it in sample["items"]:
        tags = ht.tag(it["title"], it.get("source_tags") or [], rules, source_id=it["source_id"])
        labels = set(it["labels"])
        got = {t.coin_id for t in tags}
        produced += len(tags)
        correct += len(got & labels)
        labelled += len(labels)
        missed += len(labels - got)
        wrong += [{"title": it["title"], "coin_id": t.coin_id, "rule": t.rule, "matched_text": t.matched_text}
                  for t in tags if t.coin_id not in labels and t.coin_id in ordinary]
    return {"kind": sample.get("kind"), "size": len(sample["items"]), "sample_hash": sample_hash(sample),
            "rules_hash": ht.rules_hash(rules), "produced": produced, "correct": correct, "labelled": labelled,
            "missed": missed, "share_correct": correct / produced if produced else None,
            "share_missed": missed / labelled if labelled else None, "wrong_on_ordinary_word_coins": wrong}


def bracket_only(rules: ht.TagRules) -> list[ht.CoinRule]:
    """Coins no full-name or plain-ticker rule can tag: only `(SYM)`, `SYMUSDT` and `$SYM` (or a source tag)."""
    return [c for c in rules.coins
            if c.ordinary_word_ticker and c.ordinary_word_name and not c.supporting_phrases]


def _cell(values) -> str:
    return ", ".join(values) if values else "-"


def rules_table(rules: ht.TagRules) -> str:
    lines = [f"Rules hash: `{ht.rules_hash(rules)}` ({len(rules.coins)} coins).", "",
             "| coin | symbol | ticker is an ordinary word | name is an ordinary word | names | supporting phrases "
             "| source tags |", "|---|---|---|---|---|---|---|"]
    for c in rules.coins:
        if c.ordinary_word_ticker or c.ordinary_word_name:
            tags = [f"{sid}: {', '.join(v)}" for sid, v in c.source_tags.items()]
            lines.append(f"| {c.coin_id} | {c.symbol} | {'yes' if c.ordinary_word_ticker else 'no'} | "
                         f"{'yes' if c.ordinary_word_name else 'no'} | {_cell(c.names)} | "
                         f"{_cell(c.supporting_phrases)} | {_cell(tags)} |")
    narrow = bracket_only(rules)
    lines += ["", "Coins only a bracketed ticker, pair symbol or cashtag (or a source tag) can tag: "
              + (", ".join(f"{c.coin_id} ({c.symbol})" for c in narrow) or "none") + "."]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sample-dir", type=Path, default=DEFAULT_SAMPLE_DIR)
    ap.add_argument("--rules-table", type=Path, help="write the owner review table (markdown) to this path")
    args = ap.parse_args(argv)
    rules = ht.load_rules()
    if args.rules_table:
        args.rules_table.write_text(rules_table(rules), encoding="utf-8")
    print(json.dumps({name: measure(s, rules) for name, s in load_samples(args.sample_dir).items()}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
