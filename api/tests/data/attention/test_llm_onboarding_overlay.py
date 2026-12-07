"""Approved-choices overlay and the loader merges (AC-10 loader half, AC-20, AC-22, AC-24 location)."""
from __future__ import annotations

import json
import os

import pytest

from api.analytics.attention import narratives
from api.analytics.narrative import narrative_config
from api.data import cache
from api.data.attention import llm_onboarding_overlay as ov
from api.data.attention import onboarding_resolver, trends_keywords, web_queries
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _root(tmp_path, monkeypatch, isolated_cache):
    deny_network(monkeypatch)
    monkeypatch.setattr(ov, "ROOT_OVERRIDE", tmp_path / "llm_onboarding")
    ov.reset_caches()
    yield tmp_path / "llm_onboarding"
    ov.reset_caches()


def _write(name: str, doc: dict) -> None:
    path = ov.approved_path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(ov.encode(doc))
    st = path.stat()
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000))   # distinct mtime even on coarse clocks


def _disc(*entries) -> dict:
    return {"schema": ov.SCHEMAS[ov.DISCOVERY],
            "entries": [{"symbol": s, "narrative_id": n, "primary": p, "provenance": "owner-approved via Telegram"}
                        for s, n, p in entries]}


def _placed(doc) -> dict[str, list[str]]:
    return {n["id"]: [c["symbol"] for c in n["coins"]] for n in doc["narratives"]}


def test_default_root_is_data_root_outside_checkout(monkeypatch):
    monkeypatch.setattr(ov, "ROOT_OVERRIDE", None)
    assert ov.root() == cache.data_root() / "llm_onboarding"
    assert ov.approved_dir() == ov.root() / "approved" and ov.state_dir() == ov.root() / "state"


def test_no_approved_file_leaves_owner_view_unchanged():
    owner = narratives.load_narratives(narratives.NARRATIVES_PATH)
    assert narratives.load_narratives() == owner
    assert narratives.file_sha() == narratives.file_sha(narratives.NARRATIVES_PATH)


def test_approved_discovery_group_appears_and_changes_file_sha():
    sha0 = narratives.file_sha()
    _write(ov.DISCOVERY, _disc(("NEWC", "infrastructure", True), ("NEWC", "defi", False)))
    doc = narratives.load_narratives()
    narratives.validate(doc)
    placed = _placed(doc)
    assert "NEWC" in placed["infrastructure"] and "NEWC" in placed["defi"]
    assert narratives.file_sha() != sha0
    assert "NEWC" in web_queries.placed_symbols()
    # explicit-path loads never merge (E4)
    assert "NEWC" not in _placed(narratives.load_narratives(narratives.NARRATIVES_PATH))["infrastructure"]
    assert "NEWC" not in web_queries.placed_symbols(web_queries.NARRATIVES_PATH)


def test_owner_wins_and_group_drop_rules():
    owner = narratives.load_narratives(narratives.NARRATIVES_PATH)
    owner_sym = owner["narratives"][0]["coins"][0]["symbol"]
    doc, dropped = ov.merge_discovery(owner, _disc((owner_sym, "defi", True), ("GONE", "no-such-id", True),
                                                   ("ALIVE", "defi", True), ("ALIVE", "no-such-id", False)))
    reasons = dict(dropped)
    assert reasons[owner_sym] == "owner entry wins" and reasons["GONE"] == "primary narrative no longer exists"
    assert ("ALIVE", "secondary narrative no longer exists") in dropped
    narratives.validate(doc)
    assert sum(owner_sym in v for v in _placed(doc).values()) == sum(owner_sym in v for v in _placed(owner).values())
    assert "ALIVE" in _placed(doc)["defi"]


def test_invalid_approved_file_is_ignored_with_last_known_good():
    _write(ov.DISCOVERY, _disc(("GOOD", "defi", True)))
    assert "GOOD" in _placed(narratives.load_narratives())["defi"]
    path = ov.approved_path(ov.DISCOVERY)
    path.write_text("{not json", encoding="utf-8")
    os.utime(path, ns=(path.stat().st_atime_ns, path.stat().st_mtime_ns + 2_000_000))
    doc = narratives.load_narratives()                       # never raises
    assert "GOOD" in _placed(doc)["defi"]                    # last-known-good kept
    assert ov.invalid_files() == [ov.DISCOVERY]


def test_invalid_file_without_history_gives_owner_view():
    path = ov.approved_path(ov.DISCOVERY)
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"schema": "wrong"}), encoding="utf-8")
    assert narratives.load_narratives() == narratives.load_narratives(narratives.NARRATIVES_PATH)


def test_pending_infrastructure_hidden_until_keyword_approved_then_live():
    ids = [n["id"] for n in narrative_config.load_narratives()]
    assert "infrastructure" not in ids and "rwa" in ids
    assert [n["id"] for n in narrative_config.pending_narratives()] == ["infrastructure"]
    _write(ov.HISTORY, {"schema": ov.SCHEMAS[ov.HISTORY], "coins": {"infrastructure": ["NEWC"]},
                        "keywords": {"infrastructure": ["crypto infrastructure"]}, "provenance": {}})
    live = {n["id"]: n for n in narrative_config.load_narratives()}
    assert live["infrastructure"]["keywords"] == ["crypto infrastructure"]
    assert "NEWC" in live["infrastructure"]["coins"] and "LINK" in live["infrastructure"]["coins"]
    assert narrative_config.pending_narratives() == []
    assert "infrastructure" in narrative_config.narratives_for_coin("NEWC")


def test_owner_keyword_wins_over_approved_and_duplicates_dropped():
    entries = [{"id": "a", "label": "A", "keywords": ["owner kw"], "coins": [], "enabled": True},
               {"id": "b", "label": "B", "keywords": [], "coins": [], "enabled": True, "pending_keyword": True}]
    approved = {"schema": ov.SCHEMAS[ov.HISTORY], "coins": {}, "keywords": {"a": ["new kw"], "b": ["OWNER KW"]},
                "provenance": {}}
    out, dropped = ov.merge_history(entries, approved)
    assert out[0]["keywords"] == ["owner kw"] and out[1]["keywords"] == []
    assert ("a", "owner keywords win") in dropped and ("b", "keyword used by another narrative") in dropped


def test_narratives_path_override_never_merges(monkeypatch, tmp_path):
    _write(ov.HISTORY, {"schema": ov.SCHEMAS[ov.HISTORY], "coins": {"rwa": ["NEWC"]}, "keywords": {},
                        "provenance": {}})
    assert "NEWC" in next(n for n in narrative_config.load_narratives() if n["id"] == "rwa")["coins"]
    copy = tmp_path / "n.json"
    copy.write_text(narrative_config.NARRATIVES_PATH.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv(narrative_config.NARRATIVES_PATH_ENV, str(copy))
    assert "NEWC" not in next(n for n in narrative_config.load_narratives() if n["id"] == "rwa")["coins"]


def test_trends_wiki_queries_layers_owner_first():
    km_owner = trends_keywords.load()
    owner_sym = next(iter(km_owner.entries))
    _write(ov.TRENDS, {"schema": ov.SCHEMAS[ov.TRENDS], "entries": {
        "NEWC": {"term": "newcoin crypto", "label": "Newcoin", "source": "llm", "resolved_at": "2026-12-07"},
        owner_sym: {"term": "hijack crypto", "label": "X", "source": "llm", "resolved_at": "2026-12-07"}}})
    km = trends_keywords.load_merged()
    assert km.entries["NEWC"]["term"] == "newcoin crypto"
    assert km.entries[owner_sym] == km_owner.entries[owner_sym]
    assert "NEWC" not in trends_keywords.load_merged(trends_keywords.KEYWORDS_PATH).entries

    _write(ov.WIKI, {"schema": ov.SCHEMAS[ov.WIKI], "entries": {
        "NEWC": {"title": "Newcoin", "source": "llm", "resolved_at": "2026-12-07"}}})
    merged, _ = onboarding_resolver.merge_wiki({"BTC": "Bitcoin"}, {"entries": {
        "NEWC": {"title": "Other"}, "ZZZ": {"title": "Newcoin"}}})
    assert merged["NEWC"] == "Newcoin" and "ZZZ" not in merged     # approved beats overlay; title unique

    _write(ov.QUERIES, {"schema": ov.SCHEMAS[ov.QUERIES], "entries": {
        "NEWC": {"name": "Newcoin", "cashtag_only": True, "source": "llm", "resolved_at": "2026-12-07"}}})
    q = web_queries.load_merged(placed_symbols=["NEWC"])
    assert q.coins["NEWC"] == {"name": "Newcoin", "cashtag_only": True}


def test_apply_all_writes_in_order_and_restores_on_failure():
    good = {ov.DISCOVERY: _disc(("NEWC", "defi", True)),
            ov.HISTORY: {"schema": ov.SCHEMAS[ov.HISTORY], "coins": {}, "keywords": {}, "provenance": {}}}
    res = ov.apply_all(good)
    assert res.ok and [f["name"] for f in res.files] == [ov.DISCOVERY, ov.HISTORY]
    before = {n: ov.file_bytes(n) for n in ov.FILES}
    calls = []

    def flaky(data, path):
        calls.append(path.name)
        if len(calls) == 2:
            raise OSError("disk full")
        ov._write_bytes(data, path)

    change = {ov.DISCOVERY: _disc(("NEWC", "defi", True), ("MORE", "defi", True)),
              ov.HISTORY: {"schema": ov.SCHEMAS[ov.HISTORY], "coins": {"rwa": ["MORE"]}, "keywords": {},
                           "provenance": {}},
              ov.WIKI: {"schema": ov.SCHEMAS[ov.WIKI], "entries": {}}}
    res = ov.apply_all(change, writer=flaky)
    assert not res.ok and "restore incomplete" not in res.error
    assert {n: ov.file_bytes(n) for n in ov.FILES} == before
    assert ov.file_bytes(ov.WIKI) is None


def test_apply_all_refuses_invalid_change_and_writes_nothing():
    res = ov.apply_all({ov.DISCOVERY: {"schema": "x", "entries": []}})
    assert not res.ok and ov.file_bytes(ov.DISCOVERY) is None


def test_load_narratives_never_raises_on_conflicting_approved_file():
    owner = narratives.load_narratives(narratives.NARRATIVES_PATH)
    sym = owner["narratives"][0]["coins"][0]["symbol"]
    _write(ov.DISCOVERY, _disc((sym, "defi", True), ("DUP", "defi", True), ("DUP", "layer-1", True)))
    doc = narratives.load_narratives()
    narratives.validate(doc)
    assert "DUP" not in {s for v in _placed(doc).values() for s in v}
