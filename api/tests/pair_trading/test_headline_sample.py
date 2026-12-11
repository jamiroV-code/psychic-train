"""AC-11 real-sample tooling (Phase 09 S6): reads only an owner-made copy, never the live store; a fixed-seed draw;
the owner table round-trips into labels; owner-vs-agent agreement and stored-vs-retagged differences are reported."""
from __future__ import annotations

import json

import pytest

from api.analytics.pair_trading import headline_tagging as ht
from api.data import cache
from api.scripts import pair_trading_headline_sample as hs


def _rules():
    row = {"ordinary_word_ticker": False, "ordinary_word_name": False, "supporting_phrases": [], "source_tags": {}}
    return ht.parse_rules({"coins": [
        {"coin_id": "bitcoin", "symbol": "BTC", "names": ["Bitcoin"], **row},
        {"coin_id": "rain", "symbol": "RAIN", "names": ["Rain"], **row,
         "ordinary_word_ticker": True, "ordinary_word_name": True}]})


def _item(i: int, title: str, coins=()) -> dict:
    return {"id": f"h{i:04d}", "lane": "publisher", "publisher_id": "gdelt-crypto", "publisher_label": "GDELT",
            "title": title, "source_state": None, "url": f"https://example.invalid/{i}",
            "published_at": "2026-12-01T00:00:00Z", "first_seen_at": "2026-12-01T00:01:00Z",
            "coins": [{"coin_id": c, "symbol": c.upper(), "rule": "full-name", "matched_text": c} for c in coins],
            "story_id": None, "other_source_count": 0}


def _copy(tmp_path, items) -> object:
    d = tmp_path / "p09-ac11"
    d.mkdir()
    p = d / "items-2026-12.json"
    p.write_text(json.dumps({"items": items}), encoding="utf-8")
    return p


def _population(n=40):
    items = [_item(i, f"Bitcoin market note {i}", ["bitcoin"]) for i in range(n)]
    items.append(_item(n, "Rain delays the conference"))                # the only ordinary-word coin title
    return items


def test_read_copy_keeps_only_the_listed_fields(tmp_path):
    p = _copy(tmp_path, [_item(1, "Bitcoin up", ["bitcoin"])])
    [it] = hs.read_copy(p)
    assert set(it) == {"id", "title", "url", "source_id", "published_at", "first_seen_at", "stored_tags"}
    assert it["source_id"] == "gdelt-crypto"
    assert it["stored_tags"] == [{"coin_id": "bitcoin", "rule": "full-name", "matched_text": "bitcoin"}]


def test_refuses_a_path_under_the_active_cache_root(isolated_cache):
    live = cache.cache_root() / "pair_trading" / "headlines"
    live.mkdir(parents=True)
    p = live / "items-2026-12.json"
    p.write_text(json.dumps({"items": []}), encoding="utf-8")
    with pytest.raises(hs.LiveRootError):
        hs.read_copy(p)


def test_refuses_a_path_under_the_os_default_data_root(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "lad"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
    for root in hs.live_roots():
        if str(root).startswith(str(tmp_path)):
            target = root / "pair_trading" / "headlines"
            target.mkdir(parents=True)
            (target / "items-2026-12.json").write_text('{"items": []}', encoding="utf-8")
            with pytest.raises(hs.LiveRootError):
                hs.read_copy(target / "items-2026-12.json")
            return
    pytest.fail("no OS default data root under the patched home")


def test_cli_refuses_the_live_root_and_writes_nothing(isolated_cache, tmp_path):
    live = cache.cache_root() / "pair_trading" / "headlines"
    live.mkdir(parents=True)
    p = live / "items-2026-12.json"
    p.write_text('{"items": []}', encoding="utf-8")
    out = tmp_path / "out"
    with pytest.raises(SystemExit) as exc:
        hs.main(["draw", "--copy", str(p), "--out-sample", str(out / "s.json"), "--out-table", str(out / "t.md")])
    assert "REFUSING" in str(exc.value.code)
    assert not out.exists()


def test_draw_is_fixed_by_the_seed_and_adds_the_missed_ordinary_word_coin(tmp_path):
    items = hs.read_copy(_copy(tmp_path, _population()))
    a = hs.draw(items, seed=7, n=10, rules=_rules(), copy_sha="x" * 64, on="2026-12-10")
    b = hs.draw(items, seed=7, n=10, rules=_rules(), copy_sha="x" * 64, on="2026-12-10")
    assert a == b
    sample = a["sample"]
    titles = [it["title"] for it in sample["items"]]
    assert len(titles) == len(set(titles))
    random_part = [it for it in sample["items"] if "stratum" not in it]
    assert len(random_part) == 10
    if "Rain delays the conference" not in [it["title"] for it in random_part]:
        assert a["added_strata"] == ["rain"]
        assert [it["title"] for it in sample["items"] if it.get("stratum") == "ordinary-word:rain"] == [
            "Rain delays the conference"]
    assert all(it["labels"] is None for it in sample["items"])
    assert sample["kind"] == "real" and "seed 7" in sample["note"] and "x" * 64 in sample["note"]
    assert len(a["owner_rows"]) == min(hs.OWNER_ROWS, len(sample["items"]))


def test_owner_table_round_trips_into_labels_and_reports_agreement(tmp_path):
    items = hs.read_copy(_copy(tmp_path, _population()))
    d = hs.draw(items, seed=3, n=12, rules=_rules(), copy_sha="y" * 64, on="2026-12-10", owner_rows=4)
    table = hs.owner_table(d["sample"], d["owner_rows"])
    rows = d["owner_rows"]
    lines = []                                      # owner says: about bitcoin, except the second row: none
    for line in table.splitlines():
        if line.startswith("| ") and line.split("|")[1].strip().isdigit():
            idx = int(line.split("|")[1])
            line = line.rstrip()[:-1].rstrip() + (" - |" if idx == rows[1] else " BTC |")
        lines.append(line)
    owner = hs.parse_owner_table("\n".join(lines) + "\n", _rules())
    assert owner == {idx: ([] if idx == rows[1] else ["bitcoin"]) for idx in rows}
    agent = {i: ["bitcoin"] for i in range(len(d["sample"]["items"]))}
    merged, report = hs.merge(d["sample"], owner, agent)
    assert [it["labels"] for it in merged["items"]][rows[1]] == []
    assert all(it["labelled_by"] == ("owner" if i in rows else "agent") for i, it in enumerate(merged["items"]))
    assert report["owner_rows"] == 4 and report["agreement"] == 3
    assert report["disagreements"] == [{"index": rows[1], "owner": [], "agent": ["bitcoin"]}]


def test_unfilled_or_unknown_owner_cells_are_named(tmp_path):
    items = hs.read_copy(_copy(tmp_path, _population()))
    d = hs.draw(items, seed=3, n=12, rules=_rules(), copy_sha="y" * 64, on="2026-12-10", owner_rows=2)
    table = hs.owner_table(d["sample"], d["owner_rows"])
    with pytest.raises(hs.OwnerTableError, match="not filled"):
        hs.parse_owner_table(table, _rules())
    bad = table.replace(" |\n", " DOGE |\n")
    with pytest.raises(hs.OwnerTableError, match="DOGE"):
        hs.parse_owner_table(bad, _rules())


def test_merge_refuses_missing_agent_labels(tmp_path):
    items = hs.read_copy(_copy(tmp_path, _population()))
    d = hs.draw(items, seed=3, n=5, rules=_rules(), copy_sha="y" * 64, on="2026-12-10", owner_rows=1)
    with pytest.raises(ValueError, match="agent labels missing"):
        hs.merge(d["sample"], {d["owner_rows"][0]: []}, {})


def test_retag_differences_lists_stored_vs_produced(tmp_path):
    items = hs.read_copy(_copy(tmp_path, [_item(1, "Bitcoin up", ["bitcoin"]), _item(2, "BTC falls", [])]))
    d = hs.draw(items, seed=1, n=2, rules=_rules(), copy_sha="z" * 64, on="2026-12-10")
    diffs = hs.retag_differences(d["sample"], _rules())
    assert diffs == [{"title": "BTC falls", "stored": [], "retagged": ["bitcoin"]}]


def test_a_link_to_a_live_file_is_refused(isolated_cache, tmp_path):
    import os
    import subprocess
    live = cache.cache_root() / "pair_trading" / "headlines"
    live.mkdir(parents=True)
    (live / "items-2026-12.json").write_text('{"items": []}', encoding="utf-8")
    link = tmp_path / "outside"
    try:
        os.symlink(live, link, target_is_directory=True)
    except OSError:
        if os.name != "nt":
            pytest.skip("cannot create a directory symlink here")
        made = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(live)], capture_output=True)
        if made.returncode != 0:
            pytest.skip("cannot create a symlink or junction here")
    with pytest.raises(hs.LiveRootError):
        hs.read_copy(link / "items-2026-12.json")
