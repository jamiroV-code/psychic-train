"""The committed curated folder and this stage's `sources.json` rows (Phase 06 Stage 1, S1-A5, S1-G0; read only)."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from api.data.pair_trading import unlock_schedules as us
from api.tests.pair_trading.conftest import REAL_IDENTITY, REAL_SOURCES

REF16 = "pair-trading-contracts_REF_16-11-26.md section 16 (owner decision 2026-11-19)"
OWNER_18 = ("process/features/pair-trading/active/pair-trading_16-11-26/phase-06-supply_PLAN_16-11-26.md"
            "#owner-decisions-2026-11-18-through-main")
REPORT = "process/features/pair-trading/active/pair-trading_16-11-26/phase-06-supply_REPORT_16-11-26.md#stage-1"
SCOPE_CR = {"collect": True, "retain": True, "display": False, "retain_raw": False}
SCOPE_CG = {"collect": True, "retain": True, "display": True, "retain_raw": False}
NONE = {"collect": False, "retain": False, "display": False, "retain_raw": False}
# id: (label, family, hosts, docs_url, key_required, stale_after_seconds, status, date, scope, record_ref)
PINS = {
    "defillama-emissions": ("DefiLlama emissions", "unlocks", ["defillama-datasets.llama.fi"], None, False, 172800,
                            "rejected", "2026-11-17", NONE, REPORT),
    "coingecko-supply": ("CoinGecko markets", "supply-inputs", ["api.coingecko.com"],
                         "https://docs.coingecko.com/demo/reference/coins-markets", True, 172800, "approved",
                         "2026-11-19", SCOPE_CG, REF16),
    "coingecko-coin-profile": ("CoinGecko coin profile", "coin-profile", ["api.coingecko.com"],
                               "https://docs.coingecko.com/demo/reference/coins-id", True, 691200, "approved",
                               "2026-11-19", SCOPE_CG, REF16),
    "curated-unlock-schedules": ("Curated unlock schedules (project documents)", "unlocks", [], None, False, 172800,
                                 "approved", "2026-11-18", SCOPE_CG, OWNER_18),      # display: owner Q8, 08-12-26
    "unlock-page-watch": ("Cited unlock page check", "unlocks-watch", None, None, False, 172800, "approved",
                          "2026-11-18", SCOPE_CR, OWNER_18),
    "xrpl-escrow": ("XRPL escrow check (Ripple accounts)", "unlocks-onchain", ["xrplcluster.com"],
                    "https://xrpl.org/docs/references/http-websocket-apis/public-api-methods/account-methods/"
                    "account_objects", False, 172800, "approved", "2026-11-18", SCOPE_CR, OWNER_18),
}


def _real():
    from api.models.pair_trading.universe import Registry
    reg = Registry.model_validate(json.loads(REAL_IDENTITY.read_text(encoding="utf-8")))
    return us.load_schedules(us.DEFAULT_ROOT, eligible_ids=[], identity=reg,
                             today=datetime.now(timezone.utc).date())


def _rows():
    return {r["id"]: r for r in json.loads(REAL_SOURCES.read_text(encoding="utf-8"))["sources"]}


def test_every_committed_entry_is_valid_and_every_approved_one_effective():
    cs = _real()
    assert cs.error is None
    for cid, c in cs.coins.items():
        assert not c.problems, (cid, [str(p) for p in c.problems])
        if c.review_status == "approved":
            assert c.effective, cid


def test_every_host_of_an_approved_entry_is_in_the_watch_row():
    cs = _real()
    approved = us.CuratedSet(root=cs.root, folder_exists=cs.folder_exists,
                             coins={k: v for k, v in cs.coins.items() if v.review_status == "approved"})
    hosts = set(_rows()["unlock-page-watch"]["hosts"])
    assert set(us.project_hosts(approved)) <= hosts


def test_the_committed_manual_recheck_list_is_whitebit_wbt_cited_by_an_approved_entry(monkeypatch):
    from api.data.pair_trading import unlock_page_watch as pw
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(REAL_SOURCES))
    listed = pw.manual_recheck()
    assert list(listed) == ["https://whitebit.com/wbt"]
    e = listed["https://whitebit.com/wbt"]
    assert e["decided_on"] == "2026-11-28"
    assert e["record_ref"].endswith("#wbt-page-on-the-manual-re-check-list-28-11-26")
    cited = {u.url for u in us.cited_urls(_real()) if u.coin_id == "whitebit"}
    assert "https://whitebit.com/wbt" in cited                       # still cited: the curation batch sees it


def test_stage1_rows_are_pinned():
    rows = _rows()
    for sid, (label, family, hosts, docs, key, stale, status, day, scope, ref) in PINS.items():
        r = rows[sid]
        assert (r["label"], r["family"], r["docs_url"], r["key_required"], r["stale_after_seconds"]) == (
            label, family, docs, key, stale), sid
        if hosts is not None:                                    # the watch row's hosts grow batch by batch
            assert r["hosts"] == hosts, sid
        ap = r["approval"]
        assert (ap["status"], ap["date"], ap["scope"], ap["record_ref"]) == (status, day, scope, ref), sid
        assert family not in ("bars", "conversion")


def test_rate_helper_source_labels_match_the_registry_rows():
    rows = _rows()
    for sid, label in (us.SUPPLY_SOURCE, us.CURATED_SOURCE):
        assert rows[sid]["label"] == label, sid
