"""AC-11 real headline sample (Phase 09 S6; plan section 12, PVL-09-3/4/6). Offline: no network, no live store.

Reads only `--copy`, a file the owner copied out of the live store first; any path under the live cache root (the
active `cache.cache_root()`, the checkout default and the OS default data root) is refused. Per item it keeps
`id`, `title`, `url`, `publisher_id` (as `source_id`), `published_at`, `first_seen_at` and the stored tags
(`coin_id`, `rule`, `matched_text`); the store keeps no body and none is read.

    draw   --copy P [--seed 20261210] [--n 500]   -> the sample fixture (labels null) and the owner table
    merge  [--sample S] [--owner-table T] --agent-labels L   -> labels filled; owner-vs-agent agreement printed

`draw` sorts the population by `id` and takes `random.Random(seed).sample(n)`; every ordinary-word coin with a
title in the population but none in the draw gets one named stratum item (`random.Random(seed + 2)`). The owner
table holds `OWNER_ROWS` items drawn with `random.Random(seed + 1)`. The agent labels every item from the title
alone (a JSON object index -> coin ids), without the tagger output; the owner's rows win and agreement on them is
reported. Measure afterwards with `pair_trading_headline_accuracy --sample-dir <dir holding the real sample only>`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from api.analytics.pair_trading import headline_tagging as ht  # noqa: E402
from api.data import cache  # noqa: E402

OWNER_ROWS = 50
DEFAULT_SAMPLE = _REPO_ROOT / "api" / "tests" / "pair_trading" / "fixtures" / "headlines" / "accuracy" / \
    "real_sample_2026-12.json"
DEFAULT_TABLE = _REPO_ROOT / "process" / "features" / "pair-trading" / "active" / "pair-trading_16-11-26" / \
    "phase-09-ac11-owner-table_10-12-26.md"
TABLE_HEAD = ["| # | title | publisher | tags (rule, matched text) | about these coins (owner) |",
              "|---|---|---|---|---|"]


class LiveRootError(ValueError):
    """The path is inside a live cache root."""


class OwnerTableError(ValueError):
    """The owner table is not filled or names an unknown coin; the message names the rows."""


def live_roots() -> list[Path]:
    """Every root the live store can sit under, independent of test patches."""
    roots = [cache.cache_root(), cache.DEFAULT_CACHE_ROOT]
    if os.environ.get("SCREENER_DATA_ROOT"):
        roots.append(Path(os.environ["SCREENER_DATA_ROOT"]) / "cache")
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA")
        roots.append((Path(base) if base else Path.home() / ".local" / "share") / "my_site" / "data" / "cache")
    else:
        roots += [Path("/var/lib/my_site/cache"), Path.home() / ".local" / "share" / "my_site" / "data" / "cache"]
    return [Path(r).resolve() for r in roots]


def inside(path: Path, root: Path) -> bool:
    """`path` is `root` or below it, after resolving links and junctions on both sides (case-insensitive on
    Windows)."""
    p, r = os.path.normcase(str(Path(path).resolve())), os.path.normcase(str(Path(root).resolve()))
    return p == r or p.startswith(r.rstrip(os.sep) + os.sep)


def _guard(path: Path) -> Path:
    p = Path(path).resolve()
    for root in live_roots():
        if inside(p, root):
            raise LiveRootError(f"REFUSING: {path} resolves under the live cache root {root}; copy the file out first")
    return p


def read_copy(path: Path) -> list[dict]:
    p = _guard(Path(path))
    with open(p, "rb") as fh:                                    # read-only
        doc = json.loads(fh.read().decode("utf-8"))
    out = []
    for it in doc.get("items", []):
        if not isinstance(it, dict) or not it.get("title"):
            continue
        out.append({"id": it.get("id"), "title": it["title"], "url": it.get("url"), "source_id": it.get("publisher_id"),
                    "published_at": it.get("published_at"), "first_seen_at": it.get("first_seen_at"),
                    "stored_tags": [{"coin_id": t.get("coin_id"), "rule": t.get("rule"),
                                     "matched_text": t.get("matched_text")} for t in it.get("coins") or []]})
    return out


def _ordinary(rules: ht.TagRules) -> list[ht.CoinRule]:
    return [c for c in rules.coins if c.ordinary_word_ticker or c.ordinary_word_name]


def _mentions(rule: ht.CoinRule, title: str) -> bool:
    words = (rule.symbol, *rule.names)
    return any(re.search(rf"(?<![A-Za-z0-9]){re.escape(w)}(?![A-Za-z0-9])", title, re.IGNORECASE) for w in words)


def _sample_item(it: dict, stratum: str | None = None) -> dict:
    out = {"title": it["title"], "url": it["url"], "source_id": it["source_id"], "stored_tags": it["stored_tags"],
           "labels": None}
    if stratum:
        out["stratum"] = stratum
    return out


def draw(items: list[dict], *, seed: int, n: int, rules: ht.TagRules, copy_sha: str, on: str,
         owner_rows: int = OWNER_ROWS) -> dict:
    population = sorted(items, key=lambda it: it["id"] or "")
    picked = random.Random(seed).sample(population, min(n, len(population)))
    chosen = {it["id"] for it in picked}
    added = []
    extra = []
    for rule in _ordinary(rules):
        if any(_mentions(rule, it["title"]) for it in picked):
            continue
        pool = [it for it in population if it["id"] not in chosen and _mentions(rule, it["title"])]
        if pool:
            hit = random.Random(seed + 2).choice(pool)
            chosen.add(hit["id"])
            added.append(rule.coin_id)
            extra.append(_sample_item(hit, f"ordinary-word:{rule.coin_id}"))
    sample_items = [_sample_item(it) for it in picked] + extra
    note = (f"AC-11 real sample drawn {on}: copy sha256 {copy_sha}, population {len(population)}, seed {seed}, "
            f"n {len(picked)}, ordinary-word strata {added or 'none'}, rules hash {ht.rules_hash(rules)}. "
            "Labels: owner rows from the owner table, the rest agent-labelled from the title alone.")
    rows = sorted(random.Random(seed + 1).sample(range(len(sample_items)), min(owner_rows, len(sample_items))))
    return {"sample": {"kind": "real", "note": note, "items": sample_items}, "owner_rows": rows,
            "added_strata": added}


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def owner_table(sample: dict, rows: list[int]) -> str:
    lines = list(TABLE_HEAD)
    for i in rows:
        it = sample["items"][i]
        tags = "; ".join(f"{t['coin_id']} ({t['rule']}, {t['matched_text']})" for t in it["stored_tags"]) or "-"
        lines.append(f"| {i} | {_cell(it['title'])} | {it['source_id']} | {_cell(tags)} |  |")
    return "\n".join(lines) + "\n"


def parse_owner_table(text: str, rules: ht.TagRules) -> dict[int, list[str]]:
    """Owner cell: coin ids or symbols, comma separated; `-` or `none` = about no universe coin."""
    by_token = {c.coin_id.lower(): c.coin_id for c in rules.coins}
    by_token.update({c.symbol.lower(): c.coin_id for c in rules.coins})
    out: dict[int, list[str]] = {}
    unfilled, unknown = [], []
    for line in text.splitlines():
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line)[1:-1]]
        if len(cells) != 5 or not cells[0].isdigit():
            continue
        idx, cell = int(cells[0]), cells[4]
        if not cell:
            unfilled.append(idx)
            continue
        if cell.lower() in ("-", "none"):
            out[idx] = []
            continue
        ids = []
        for tok in (t.strip() for t in cell.split(",") if t.strip()):
            if tok.lower() not in by_token:
                unknown.append(f"row {idx}: {tok}")
            else:
                ids.append(by_token[tok.lower()])
        out[idx] = sorted(set(ids))
    if unfilled:
        raise OwnerTableError(f"owner table rows not filled: {unfilled}")
    if unknown:
        raise OwnerTableError(f"owner table names unknown coins: {unknown}")
    return out


def merge(sample: dict, owner: dict[int, list[str]], agent: dict[int, list[str]]) -> tuple[dict, dict]:
    items = sample["items"]
    missing = [i for i in range(len(items)) if i not in agent]
    if missing:
        raise ValueError(f"agent labels missing for rows {missing[:20]}")
    out = []
    disagree = []
    for i, it in enumerate(items):
        a = sorted(set(agent[i]))
        if i in owner:
            o = sorted(set(owner[i]))
            if o != a:
                disagree.append({"index": i, "owner": o, "agent": a})
            out.append({**it, "labels": o, "labelled_by": "owner"})
        else:
            out.append({**it, "labels": a, "labelled_by": "agent"})
    report = {"owner_rows": len(owner), "agreement": len(owner) - len(disagree), "disagreements": disagree}
    return {**sample, "items": out}, report


def retag_differences(sample: dict, rules: ht.TagRules) -> list[dict]:
    """Stored tags vs the reviewed rules applied to the title alone (source-tag rules need tags the store lacks)."""
    out = []
    for it in sample["items"]:
        stored = sorted({t["coin_id"] for t in it["stored_tags"]})
        got = sorted({t.coin_id for t in ht.tag(it["title"], [], rules, source_id=it["source_id"] or "")})
        if stored != got:
            out.append({"title": it["title"], "stored": stored, "retagged": got})
    return out


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("draw")
    d.add_argument("--copy", type=Path, required=True)
    d.add_argument("--seed", type=int, default=20261210)
    d.add_argument("--n", type=int, default=500)
    d.add_argument("--on", default=None, help="draw date YYYY-MM-DD (default: today UTC)")
    d.add_argument("--out-sample", type=Path, default=DEFAULT_SAMPLE)
    d.add_argument("--out-table", type=Path, default=DEFAULT_TABLE)
    m = sub.add_parser("merge")
    m.add_argument("--sample", type=Path, default=DEFAULT_SAMPLE)
    m.add_argument("--owner-table", type=Path, default=DEFAULT_TABLE)
    m.add_argument("--agent-labels", type=Path, required=True)
    args = ap.parse_args(argv)
    rules = ht.load_rules()
    if args.cmd == "draw":
        try:
            items = read_copy(args.copy)
        except LiveRootError as exc:
            sys.exit(str(exc))
        from datetime import datetime, timezone
        on = args.on or datetime.now(timezone.utc).date().isoformat()
        sha = hashlib.sha256(Path(args.copy).read_bytes()).hexdigest()
        res = draw(items, seed=args.seed, n=args.n, rules=rules, copy_sha=sha, on=on)
        _write(args.out_sample, json.dumps(res["sample"], indent=1, ensure_ascii=False) + "\n")
        _write(args.out_table, owner_table(res["sample"], res["owner_rows"]))
        print(json.dumps({"population": len(items), "sample": len(res["sample"]["items"]),
                          "owner_rows": res["owner_rows"], "added_strata": res["added_strata"],
                          "sample_path": str(args.out_sample), "table_path": str(args.out_table)}, indent=2))
        return 0
    sample = json.loads(args.sample.read_text(encoding="utf-8"))
    owner = parse_owner_table(args.owner_table.read_text(encoding="utf-8"), rules)
    agent = {int(k): v for k, v in json.loads(args.agent_labels.read_text(encoding="utf-8")).items()}
    merged, report = merge(sample, owner, agent)
    _write(args.sample, json.dumps(merged, indent=1, ensure_ascii=False) + "\n")
    report["retag_differences"] = retag_differences(merged, rules)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
