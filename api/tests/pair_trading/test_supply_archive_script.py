"""Daily archive one-shot in process (Phase 06 Stage 1, S1-F2; decisions 10, 20). Fake transports, fake codec."""
from __future__ import annotations

import copy
import hashlib
import io
import json
import logging
import os
import shutil
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from api.data.pair_trading import coingecko_client, coingecko_store, supply_archive as sa
from api.data.pair_trading import unlock_schedules as us
from api.scripts import pair_trading_archive_supply as oneshot
from api.tests.pair_trading.cg_fakes import FakeCodec, approve, client
from api.tests.pair_trading.conftest import FIXTURE_IDENTITY
from api.tests.pair_trading.no_verdict import VALUE_WORDS, hits

NOW = datetime(2026, 11, 27, 12, 0, 0, tzinfo=timezone.utc)
FIX = Path(__file__).parent / "fixtures" / "supply" / "schedules" / "valid" / "quartzine-fixture.json"
ALL = ("curated-unlock-schedules", "coingecko-supply", "xrpl-escrow", "unlock-page-watch")
H = "docs.quartzine.test"
ACCT = "rPEPPER7kfTD9w2To4CQk6UCfuHM9c6GDY"


class Clock:
    def __init__(self, t):
        self.t = t.timestamp()

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def set_rows(statuses: dict[str, str], hosts=(H, "www.quartzine.test")):
    approve(*ALL)
    p = os.environ["PAIR_TRADING_SOURCES_PATH"]
    doc = json.loads(open(p, encoding="utf-8").read())
    for r in doc["sources"]:
        if r["id"] == "unlock-page-watch":
            r["hosts"] = list(hosts)
        if statuses.get(r["id"]) == "pending":
            r["approval"] = {"status": "pending", "date": None, "record_ref": None,
                             "scope": {"collect": False, "retain": False, "display": False, "retain_raw": False}}
    open(p, "w", encoding="utf-8").write(json.dumps(doc))


@pytest.fixture
def world(seeded, tmp_path, monkeypatch):
    ident = json.loads(FIXTURE_IDENTITY.read_text(encoding="utf-8"))
    ident["coins"]["quartzine-fixture"] = {"symbol": "QZX"}
    ident["coins"]["ripple"] = {"symbol": "XRP"}
    ip = tmp_path / "identity-oneshot.json"
    ip.write_text(json.dumps(ident), encoding="utf-8")
    monkeypatch.setenv("PAIR_TRADING_IDENTITY_PATH", str(ip))
    monkeypatch.setattr(coingecko_store, "DEFAULT_CODEC", FakeCodec())

    def no_cg(*a, **k):
        raise AssertionError("the one-shot called CoinGecko")
    monkeypatch.setattr(coingecko_client, "get", no_cg)
    root = tmp_path / "curated"
    root.mkdir()
    e = json.loads(FIX.read_text(encoding="utf-8"))
    e["review"].update(status="approved", approved_on="2026-11-26", approved_by="owner", record_ref="t",
                       content_sha256=us.content_sha256(e))
    (root / "quartzine-fixture.json").write_bytes(us.dump_entry(e))
    set_rows({})
    return root


def seed_supply(at=NOW - timedelta(hours=1)):
    body = json.dumps([{"id": "quartzine-fixture", "current_price": 2.5, "market_cap": 9, "total_volume": 7,
                        "price_change_percentage_24h": 1.5, "circulating_supply": 400000000.5,
                        "total_supply": 900000000, "max_supply": None, "last_updated": "2026-11-27T10:58:00Z"}])
    from api.data.pair_trading import supply_inputs_coingecko as si
    coingecko_store.write("coingecko-supply", {"rows": si.project_row1(body)}, fetched_at=at)


def site():
    seen = []

    def handler(req):
        seen.append(str(req.url))
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, text="page", headers={"ETag": '"1"'})
    return client(handler), seen


BYBIT_FIX = Path(__file__).parent / "fixtures" / "supply" / "bybit_vip_margin.json"


def bybit(resp=None):
    seen = []

    def handler(req):
        seen.append(str(req.url))
        if isinstance(resp, Exception):
            raise resp
        return resp if resp is not None else httpx.Response(200, content=BYBIT_FIX.read_bytes())
    return client(handler), seen


def run(root, now=NOW, clock=None, borrow=None, **kw):
    c = clock or Clock(now)
    tp, seen = site()
    code = oneshot.run(now=now, curated_root=root,
                       transports={"unlock-page-watch": tp, "bybit-margin": borrow or bybit()[0]}, clock=c,
                       sleep=c.sleep, **kw)
    return code, seen


def tree_hashes():
    base = sa.archive_root()
    return {str(p.relative_to(base)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in base.rglob("*") if p.is_file() and "runs" not in p.parts and ".staging" not in p.parts}


def test_full_run_writes_every_member_once(world):
    seed_supply()
    code, seen = run(world)
    assert code == 0
    d = date(2026, 11, 27)
    cur = sa.read_day("curated-unlock-schedules", d)
    assert set(cur.members) == {"universe.json", "manifest.json", "schedules/quartzine-fixture.json"}
    assert cur.members["schedules/quartzine-fixture.json"] == (world / "quartzine-fixture.json").read_bytes()
    man = json.loads(cur.members["manifest.json"])
    q = man["coins"]["quartzine-fixture"]
    assert q["effective"] is True and q["review_status"] == "approved" and q["status"] == "has-schedule"
    assert q["file_sha256"] == hashlib.sha256((world / "quartzine-fixture.json").read_bytes()).hexdigest()
    uni = json.loads(cur.members["universe.json"])
    assert uni["reason"] == "snapshot" and uni["as_of"] == "2026-11-16" and uni["coins"]
    assert set(sa.read_day("coingecko-supply", d).members) == {"supply_inputs.json"}
    assert set(sa.read_day("unlock-page-watch", d).members) == {"pages.json", "review_needed.json"}
    assert set(sa.read_day("xrpl-escrow", d).members) == {"check.json"}
    chk = json.loads(sa.read_day("xrpl-escrow", d).members["check.json"])
    assert chk["status"] == "not-effective-yet"
    assert f"https://{H}/tokenomics" in seen
    for s in ALL:
        assert sa.read_day(s, d).runs and sa.read_day(s, d).runs[0]["format"] == sa.FORMAT


def _set_manual(entries):
    p = os.environ["PAIR_TRADING_SOURCES_PATH"]
    doc = json.loads(open(p, encoding="utf-8").read())
    for r in doc["sources"]:
        if r["id"] == "unlock-page-watch":
            r["manual_recheck"] = entries
    open(p, "w", encoding="utf-8").write(json.dumps(doc))


def _day(world, now, body, url):
    seed_supply(now - timedelta(hours=1))
    seen = []

    def handler(req):
        seen.append(str(req.url))
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, text=body if str(req.url) == url else "same")    # no validators: a GET each day
    c = Clock(now)
    code = oneshot.run(now=now, curated_root=world,
                       transports={"unlock-page-watch": client(handler), "bybit-margin": bybit()[0]}, clock=c,
                       sleep=c.sleep)
    d = now.date()
    recs = {x["url"]: x for x in json.loads(sa.read_day("unlock-page-watch", d).members["pages.json"])["records"]}
    items = json.loads(sa.read_day("unlock-page-watch", d).members["review_needed.json"])["items"]
    return code, seen, recs, items


def test_a_manual_recheck_url_is_not_fetched_and_removing_it_gives_a_baseline(world):
    url = f"https://{H}/tokenomics"
    code, seen, recs, _ = _day(world, NOW - timedelta(days=1), "old page", url)         # watched: a hash on file
    assert code == 0 and recs[url]["outcome"] == "fetched"
    _set_manual([{"url": url, "reason": "owner: re-check by hand", "decided_on": "2026-11-28",
                  "record_ref": "plan#owner"}])
    code, seen, recs, items = _day(world, NOW, "changed page", url)
    assert code == 0 and url not in seen and recs[url]["outcome"] == "manual-recheck" and items == []
    assert oneshot.sources._read_status("unlock-page-watch")["reason"] == ""
    _set_manual([])                                                   # listing removed: watched again, a baseline
    code, seen, recs, items = _day(world, NOW + timedelta(days=1), "changed page", url)
    assert code == 0 and url in seen and recs[url]["outcome"] == "fetched" and items == []
    code, seen, recs, items = _day(world, NOW + timedelta(days=2), "newer page", url)   # watched again: a change
    assert code == 0 and recs[url]["outcome"] == "changed"
    assert [(i["url"], i["kind"]) for i in items] == [(url, "content-changed")]


def test_a_redirect_into_a_listed_url_does_not_request_it(world, caplog):
    seed_supply()
    listed, entry = f"https://{H}/tokenomics", "https://www.quartzine.test/blog/treasury"   # both cited
    _set_manual([{"url": listed, "reason": "owner: re-check by hand", "decided_on": "2026-11-28",
                  "record_ref": "plan#owner"}])
    seen = []

    def handler(req):
        seen.append(str(req.url))
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        if str(req.url) == entry:                                    # a redirect to another approved host
            return httpx.Response(302, headers={"Location": listed})
        return httpx.Response(200, text="page")
    c = Clock(NOW)
    with caplog.at_level(logging.INFO):
        code = oneshot.run(now=NOW, curated_root=world,
                           transports={"unlock-page-watch": client(handler), "bybit-margin": bybit()[0]}, clock=c,
                           sleep=c.sleep)
    d = date(2026, 11, 27)
    recs = {x["url"]: x for x in json.loads(sa.read_day("unlock-page-watch", d).members["pages.json"])["records"]}
    items = json.loads(sa.read_day("unlock-page-watch", d).members["review_needed.json"])["items"]
    assert listed not in seen and entry in seen
    assert recs[entry]["outcome"] == recs[listed]["outcome"] == "manual-recheck"
    assert code == 0 and items == [] and oneshot.sources._read_status("unlock-page-watch")["reason"] == ""
    assert "unlock-page-watch:" not in caplog.text


def test_a_clean_run_leaves_the_watcher_status_reason_empty(world):
    seed_supply()
    assert run(world)[0] == 0
    assert oneshot.sources._read_status("unlock-page-watch")["reason"] == ""


def test_robots_disallowed_urls_are_flagged_and_counted_in_the_status_reason(world, caplog):
    seed_supply()

    def handler(req):
        if req.url.path == "/robots.txt":                          # everything on H disallowed for us
            return httpx.Response(200, text="User-agent: *\nDisallow: /\n") if req.url.host == H else \
                httpx.Response(404)
        return httpx.Response(200, text="page", headers={"ETag": '"1"'})
    c = Clock(NOW)
    with caplog.at_level(logging.INFO):
        code = oneshot.run(now=NOW, curated_root=world,
                           transports={"unlock-page-watch": client(handler), "bybit-margin": bybit()[0]}, clock=c,
                           sleep=c.sleep)
    recs = json.loads(sa.read_day("unlock-page-watch", date(2026, 11, 27)).members["pages.json"])["records"]
    n = sum(x["outcome"] == "robots-disallowed" for x in recs)
    reason = oneshot.sources._read_status("unlock-page-watch")["reason"]
    assert n >= 1 and code == 2 and reason == f"{n} robots-disallowed"
    assert f"unlock-page-watch: {n} robots-disallowed" in caplog.text
    assert hits(reason, VALUE_WORDS) == []


def test_supply_member_is_supply_only_encrypted_and_dated(world):
    seed_supply()
    run(world)
    raw = sa.read_day("coingecko-supply", date(2026, 11, 27)).members["supply_inputs.json"]
    with pytest.raises(ValueError):
        json.loads(raw)
    doc = coingecko_store.decode_doc(raw).value
    (rec,) = doc["records"]
    assert set(rec) == {"coin_id", "circulating_supply", "max_supply", "total_supply", "observed_at", "fetched_at",
                        "date", "label"}
    assert rec["circulating_supply"] == "400000000.5" and rec["max_supply"] is None
    assert rec["label"] == "via CoinGecko" and rec["date"] == "2026-11-27" and doc["kind"] == "dated-history"
    assert "2.5" not in json.dumps(doc)


def test_rerun_same_day_fills_only_missing_members(world):
    run(world)                                                    # no supply snapshot yet: supply member fails
    before = tree_hashes()
    seed_supply()
    code, seen = run(world)
    after = tree_hashes()
    assert {k: v for k, v in after.items() if k in before} == before
    assert set(after) - set(before) == {os.path.join("coingecko-supply", "2026-11-27", "supply_inputs.json")}
    assert code == 0 and seen == []                               # the watcher's member exists: no request
    runs = sa.read_day("curated-unlock-schedules", date(2026, 11, 27)).runs
    assert any(set(r["members"].values()) == {"already-present"} for r in runs)


def test_next_day_starts_new_folders_and_keeps_the_first(world):
    seed_supply()
    run(world)
    first = tree_hashes()
    seed_supply(NOW + timedelta(hours=23))
    assert run(world, now=NOW + timedelta(days=1))[0] == 0
    after = tree_hashes()
    assert {k: after[k] for k in first} == first
    assert sa.dates("curated-unlock-schedules") == [date(2026, 11, 27), date(2026, 11, 28)]
    assert sa.gaps("curated-unlock-schedules", date(2026, 11, 28)) == []


def test_a_run_crossing_midnight_keeps_its_start_date(world):
    seed_supply()
    late = datetime(2026, 11, 27, 23, 59, 59, tzinfo=timezone.utc)
    c = Clock(late)
    c.t += 3600
    run(world, now=late, clock=c)
    assert sa.dates("unlock-page-watch") == [date(2026, 11, 27)]


def test_invalid_entry_is_archived_not_effective_exit_2(world):
    seed_supply()
    (world / "broken-fixture.json").write_bytes(b'{"format": 1, "format": 2}')
    code, _ = run(world)
    cur = sa.read_day("curated-unlock-schedules", date(2026, 11, 27))
    assert cur.members["schedules/broken-fixture.json"] == b'{"format": 1, "format": 2}'
    man = json.loads(cur.members["manifest.json"])["coins"]["broken-fixture"]
    assert man["effective"] is False and man["problems"]
    assert code == 2


def test_supply_pending_gives_3_even_with_an_invalid_entry(world):
    set_rows({"coingecko-supply": "pending"})
    seed_supply()
    (world / "broken-fixture.json").write_bytes(b"{}")
    code, _ = run(world)
    assert code == 3
    assert sa.dates("curated-unlock-schedules") == [date(2026, 11, 27)]
    assert sa.dates("coingecko-supply") == []


def test_optional_sources_pending_make_no_request_and_keep_the_exit(world):
    set_rows({"xrpl-escrow": "pending", "unlock-page-watch": "pending"})
    seed_supply()
    code, seen = run(world)
    assert code == 0 and seen == []
    assert sa.dates("xrpl-escrow") == [] and sa.dates("unlock-page-watch") == []
    assert sa.read_day("unlock-page-watch", date(2026, 11, 27)).runs[0]["outcome"] == "skipped: source pending"


def test_unreadable_curated_folder_and_nothing_else_gives_1(world, tmp_path):
    set_rows({"xrpl-escrow": "pending", "unlock-page-watch": "pending"})
    bad = tmp_path / "not-a-folder"
    bad.write_text("x")
    code, _ = run(bad)
    assert code == 1


def _fail_for_curated(real, exc):
    def wrapped(source_id, *a, **kw):
        if source_id == "curated-unlock-schedules":
            raise exc
        return real(source_id, *a, **kw)
    return wrapped


def test_curated_status_write_failing_keeps_the_run_and_its_members(world, monkeypatch, caplog):
    seed_supply()
    monkeypatch.setattr(oneshot.sources, "record_status",
                        _fail_for_curated(oneshot.sources.record_status, PermissionError(5, "Access is denied")))
    with caplog.at_level(logging.INFO):
        code, _ = run(world)
    d = date(2026, 11, 27)
    assert "schedules/quartzine-fixture.json" in sa.read_day("curated-unlock-schedules", d).members
    assert "supply_inputs.json" in sa.read_day("coingecko-supply", d).members
    assert "pages.json" in sa.read_day("unlock-page-watch", d).members
    assert "check.json" in sa.read_day("xrpl-escrow", d).members
    assert code == 2
    assert "curated-unlock-schedules: status not recorded (PermissionError)" in caplog.text


def _effective_xrp(world):
    e = json.loads(FIX.read_text(encoding="utf-8"))
    e.update(coin_id="ripple", symbol="XRP")
    e["onchain_checks"] = [{"kind": "xrpl-escrow", "accounts": [ACCT],
                            "accounts_source_url": "https://docs.quartzine.test/accounts"}]
    e["review"].update(status="approved", approved_on="2026-11-26", approved_by="owner", record_ref="t",
                       content_sha256=us.content_sha256(e))
    (world / "ripple.json").write_bytes(us.dump_entry(e))


def _xrpl_transport():
    return client(lambda req: httpx.Response(200, json={"result": {
        "account_objects": [], "validated": True, "ledger_index": 5, "status": "success"}}))


def _run_with_xrpl(world, now):
    c = Clock(now)
    tp, seen = site()
    code = oneshot.run(now=now, curated_root=world, transports={"unlock-page-watch": tp,
                                                                "xrpl-escrow": _xrpl_transport(),
                                                                "bybit-margin": bybit()[0]},
                       clock=c, sleep=c.sleep)
    return code, seen


def test_curated_step_raising_skips_xrpl_and_watch_so_a_rerun_fills_them(world, monkeypatch, caplog):
    seed_supply()
    _effective_xrp(world)
    real = sa.write_run
    monkeypatch.setattr(sa, "write_run", _fail_for_curated(real, OSError("disk full")))
    with caplog.at_level(logging.INFO):
        code, seen = _run_with_xrpl(world, NOW)
    d = date(2026, 11, 27)
    assert code == 2 and "step failed: OSError" in caplog.text
    assert "supply_inputs.json" in sa.read_day("coingecko-supply", d).members
    for s in ("xrpl-escrow", "unlock-page-watch"):
        day = sa.read_day(s, d)
        assert not day.members and [x["outcome"] for x in day.runs] == ["skipped: curated step failed"], s
    assert seen == []
    monkeypatch.setattr(sa, "write_run", real)                       # the fault is gone; same UTC day
    code2, seen2 = _run_with_xrpl(world, NOW + timedelta(hours=1))
    assert code2 == 0 and seen2
    xr = sa.read_day("xrpl-escrow", d).members
    assert json.loads(xr["check.json"])["status"] == "complete" and "escrows.json" in xr
    assert {"pages.json", "review_needed.json"} <= set(sa.read_day("unlock-page-watch", d).members)


@pytest.mark.parametrize("age", [None, timedelta(hours=24, seconds=1)])
def test_no_recent_snapshot_gives_2_with_its_age(world, age):
    if age is not None:
        seed_supply(NOW - age)
    code, _ = run(world)
    assert code == 2 and sa.dates("coingecko-supply") == []
    (r,) = sa.read_day("coingecko-supply", date(2026, 11, 27)).runs
    assert "no row-1 snapshot within 24 h" in r["reason"]
    if age is not None:
        assert "24.0 h old" in r["reason"]
    assert sa.dates("curated-unlock-schedules") == [date(2026, 11, 27)]   # the curated members are intact


def test_unreadable_newest_snapshot_falls_back_to_the_next_readable(world):
    seed_supply(NOW - timedelta(hours=2))
    p = coingecko_store.write("coingecko-supply", {"rows": []}, fetched_at=NOW - timedelta(hours=1))
    p.write_bytes(b"damaged")
    assert run(world)[0] == 0
    doc = coingecko_store.decode_doc(sa.read_day("coingecko-supply", date(2026, 11, 27)).members[
        "supply_inputs.json"]).value
    assert doc["snapshot_fetched_at"] == "2026-11-27T10:00:00Z"


def test_xrpl_runs_against_an_effective_xrp_entry(world):
    seed_supply()
    _effective_xrp(world)
    code, _ = _run_with_xrpl(world, NOW)
    day = sa.read_day("xrpl-escrow", date(2026, 11, 27))
    assert code == 0 and set(day.members) == {"escrows.json", "check.json"}
    assert json.loads(day.members["check.json"])["status"] == "complete"


def test_dry_run_writes_nothing_and_requests_nothing(world, capsys):
    seed_supply()
    before = tree_hashes()
    tp, seen = site()
    code = oneshot.main(["--dry-run"], curated_root=world, transports={"unlock-page-watch": tp}, now=NOW)
    out = capsys.readouterr().out
    assert code == 0 and seen == [] and tree_hashes() == before == {}
    assert "universe: snapshot as_of 2026-11-16" in out and "row-1 snapshot: 1.0 h old" in out
    assert f"{H}: 1 URL" in out and "www.quartzine.test: 1 URL" in out


def test_review_lists_open_items_without_requests(world, capsys):
    seed_supply()
    run(world)
    d = date(2026, 11, 28)
    # a later day whose page changed: one review item
    c = Clock(NOW + timedelta(days=1))

    def changed(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, text="new page", headers={"ETag": '"2"'})
    seed_supply(NOW + timedelta(hours=23))
    oneshot.run(now=NOW + timedelta(days=1), curated_root=world,
                transports={"unlock-page-watch": client(changed), "bybit-margin": bybit()[0]}, clock=c, sleep=c.sleep)
    items = json.loads(sa.read_day("unlock-page-watch", d).members["review_needed.json"])["items"]
    assert {i["kind"] for i in items} == {"content-changed"}
    tp, seen = site()
    code = oneshot.main(["--review"], transports={"unlock-page-watch": tp}, now=NOW + timedelta(days=1))
    out = capsys.readouterr().out
    assert code == 0 and seen == [] and "content-changed" in out and "quartzine-fixture" in out


# --- Phase 06 Stage 2b, S2-E3: one Bybit borrow sample after the schedule archive ---------------------------------

def test_borrow_sample_written_once_after_the_archive_exit_unchanged(world):
    from api.data.pair_trading import sources, supply_store
    seed_supply()
    tp, seen = bybit()
    code, _ = run(world, borrow=tp)
    assert code == 0 and len(seen) == 1 and "/v5/spot-margin-trade/data" in seen[0]
    day, doc = supply_store.latest("bybit-margin")
    assert day == date(2026, 11, 27) and "rows" in doc and "not_covered" in doc
    st = json.loads(sources.status_path("bybit-margin").read_text())
    assert st["last_success_at"] == "2026-11-27T12:00:00Z" and st["reason"] == ""
    assert "supply" in str(supply_store.root("bybit-margin")) and "archive" not in supply_store.root("bybit-margin").parts


@pytest.mark.parametrize("resp,reason", [(httpx.Response(403), "http-403"),
                                         (httpx.ConnectError("boom"), "network_error")])
def test_borrow_failure_records_a_closed_reason_and_keeps_exit_0(world, resp, reason):
    from api.data.pair_trading import sources, supply_store
    seed_supply()
    tp, _ = bybit(resp)
    code, _ = run(world, borrow=tp)
    assert code == 0 and supply_store.latest("bybit-margin") is None
    st = json.loads(sources.status_path("bybit-margin").read_text())
    assert st["last_success_at"] is None and st["reason"] == reason


def test_borrow_adapter_raising_keeps_exit_0_and_records_the_step(world, monkeypatch):
    from api.data.pair_trading import sources, supply_borrow_bybit
    seed_supply()

    def boom(*a, **k):
        raise RuntimeError("C:/secret/path")
    monkeypatch.setattr(supply_borrow_bybit, "collect", boom)
    code, _ = run(world)
    assert code == 0
    st = json.loads(sources.status_path("bybit-margin").read_text())
    assert st["reason"] == "step-failed" and "secret" not in json.dumps(st)


def test_borrow_pending_sends_nothing(world):
    from api.data.pair_trading import supply_store
    set_rows({"bybit-margin": "pending"})
    seed_supply()
    tp, seen = bybit()
    code, _ = run(world, borrow=tp)
    assert code == 0 and seen == [] and supply_store.latest("bybit-margin") is None


def test_borrow_status_is_classed_as_an_archive_source():
    from api.data import supervisor_adapters
    assert "bybit-margin" in supervisor_adapters._PAIR_TRADING_ARCHIVE_SOURCES
    assert "bybit-margin" not in supervisor_adapters._PAIR_TRADING_COLLECTOR_SOURCES
