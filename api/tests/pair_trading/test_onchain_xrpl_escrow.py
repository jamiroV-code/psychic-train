"""XRPL escrow check (Phase 06 Stage 1, S1-D2; decision 19). Hand-made fixtures with the documented field names."""
from __future__ import annotations

import json

import httpx
import pytest

from api.data.pair_trading import onchain_xrpl_escrow as xe
from api.tests.pair_trading.cg_fakes import approve, client, set_pending

A1, A2, A3 = "rPEPPER7kfTD9w2To4CQk6UCfuHM9c6GDY", "rHb9CJAWyB4rj91VRWn96DkukG4bwdtyTh", "rDsbeomae4FXwgQTJp9Rs64Qg9vDiTCdBv"
OTHER = "rf1BiGeXwwQoi8Z2ueFYTEXSwuJYfV2Jpn"


class Clock:
    def __init__(self):
        self.t, self.calls = 1000.0, []

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def escrow(index, account, amount, finish, dest=OTHER, **extra):
    return {"LedgerEntryType": "Escrow", "index": index, "Account": account, "Destination": dest,
            "Amount": amount, "FinishAfter": finish, "CancelAfter": finish + 86400, "Flags": 0,
            "PreviousTxnID": "AB" * 32, **extra}


def result(objs, marker=None, validated=True, **extra):
    r = {"account": "x", "account_objects": objs, "ledger_index": 99, "ledger_hash": "CD" * 32,
         "validated": validated, "status": "success", "limit": 400, **extra}
    if marker:
        r["marker"] = marker
    return {"result": r}


class Server:
    """Answers per (account, marker) from a script; records each request and its fake time."""

    def __init__(self, pages, clock, status=200):
        self.pages, self.clock, self.status, self.seen = pages, clock, status, []

    def __call__(self, req: httpx.Request):
        body = json.loads(req.content)
        p = body["params"][0]
        self.seen.append((self.clock(), p["account"], p.get("marker"), dict(req.headers), p))
        if self.status != 200:
            return httpx.Response(self.status, json={})
        return httpx.Response(200, json=self.pages[(p["account"], p.get("marker"))])


@pytest.fixture
def approved():
    approve("xrpl-escrow")


def fetch(pages, accounts=(A1,), status=200):
    c = Clock()
    srv = Server(pages, c, status)
    res = xe.fetch_escrows(list(accounts), transport=client(srv), clock=c, sleep=c.sleep)
    return res, srv


def test_pending_source_gets_no_client(monkeypatch):
    set_pending("xrpl-escrow")
    built = []
    monkeypatch.setattr(xe, "_new_client", lambda: built.append(1))
    res = xe.fetch_escrows([A1], clock=Clock())
    assert res.state == "source-not-approved" and res.requests == 0 and built == []


def test_entry_not_effective_makes_no_request(approved):
    c = Clock()
    srv = Server({}, c)
    out = xe.run(None, transport=client(srv), clock=c, sleep=c.sleep)
    assert out.state == "not-effective-yet" and srv.seen == []


def test_two_pages_joined_through_marker_with_an_empty_page(approved):
    pages = {(A1, None): result([], marker="m1"),
             (A1, "m1"): result([escrow("E1", A1, "1000000000000000", 545354132)], marker="m2"),
             (A1, "m2"): result([escrow("E2", A1, "5", 0)])}
    res, srv = fetch(pages)
    assert res.state == "ok" and res.requests == 3 and [s[2] for s in srv.seen] == [None, "m1", "m2"]
    req = srv.seen[0][4]
    assert (req["type"], req["ledger_index"], req["limit"]) == ("escrow", "validated", 400)
    assert srv.seen[0][3]["user-agent"] == xe.USER_AGENT
    esc = {e["index"]: e for e in xe.project_escrows(res.pages, listed=[A1])["escrows"]}
    assert esc["E1"]["amount_xrp"] == "1000000000" and esc["E2"]["amount_xrp"] == "0.000005"
    assert esc["E1"]["finish_after"] == "2017-04-12T23:15:32Z" and esc["E2"]["finish_after"] == "2000-01-01T00:00:00Z"
    assert set(esc["E1"]) == {"index", "account", "destination", "amount_xrp", "amount_kind", "finish_after",
                              "cancel_after", "role", "ledger_index", "ledger_hash"}


def test_at_least_one_second_between_requests(approved):
    pages = {(A1, None): result([], marker="m1"), (A1, "m1"): result([]), (A2, None): result([])}
    res, srv = fetch(pages, accounts=(A1, A2))
    times = [s[0] for s in srv.seen]
    assert all(b - a >= 1.0 for a, b in zip(times, times[1:]))


def test_token_amount_is_not_xrp_and_duplicates_count_once(approved):
    token = {"currency": "USD", "issuer": OTHER, "value": "10"}
    shared = escrow("E9", A1, "3000000", 600000000, dest=A2)
    pages = {(A1, None): result([shared, escrow("T1", A1, token, 600000000)]),
             (A2, None): result([shared, escrow("D1", A3, "7000000", 600000000, dest=A2)])}
    res, _ = fetch(pages, accounts=(A1, A2))
    proj = xe.project_escrows(res.pages, listed=[A1, A2])
    by = {e["index"]: e for e in proj["escrows"]}
    assert len(proj["escrows"]) == 3
    assert by["T1"]["amount_kind"] == "not-xrp" and by["T1"]["amount_xrp"] is None
    assert by["D1"]["role"] == "destination-only" and by["E9"]["role"] == "owner"


def xrp_entry(*events):
    return {"coin_id": "ripple", "events": [
        {"event_id": f"e{i}", "date": d, "date_precision": "day", "tokens": t} for i, (d, t) in enumerate(events)]}


def day(iso):
    from datetime import datetime, timezone
    return int(datetime.fromisoformat(iso + "T05:00:00+00:00").astimezone(timezone.utc).timestamp()) - xe.RIPPLE_EPOCH


def proj(*escs, listed=(A1,)):
    return {"escrows": xe.project_escrows([{"account": A1, "result": result(list(escs))["result"]}],
                                          listed=list(listed))["escrows"]}


def test_three_escrows_on_one_date_are_summed_and_match():
    p = proj(*(escrow(f"E{i}", A1, "1000000000000000", day("2027-01-01") + i) for i in range(3)))
    chk = xe.compare(xrp_entry(("2027-01-01", "3000000000")), p["escrows"])
    assert chk["status"] == "complete"
    (o,) = chk["outcomes"]
    assert (o["outcome"], o["event_id"], o["onchain_xrp"], len(o["escrows"])) == ("matches", "e0", "3000000000", 3)


def test_each_outcome_kind():
    p = proj(escrow("A", A1, "2000000", day("2027-01-01")), escrow("B", A1, "5000000", day("2027-03-01")),
             escrow("D", A3, "9000000", day("2027-04-01"), dest=A1))
    chk = xe.compare(xrp_entry(("2027-01-01", "1"), ("2027-02-01", "4")), p["escrows"])
    outs = sorted((o["outcome"], o["date"]) for o in chk["outcomes"])
    assert outs == [("differs", "2027-01-01"), ("no-onchain-counterpart", "2027-02-01"),
                    ("onchain-only", "2027-03-01")]                     # the destination-only escrow is not compared
    assert len(chk["review"]) == 2


def test_incomplete_writes_no_absence_outcomes():
    p = proj(escrow("B", A1, "5000000", day("2027-03-01")))
    chk = xe.compare(xrp_entry(("2027-02-01", "4")), p["escrows"], incomplete_accounts=[A2])
    assert chk["status"] == "incomplete" and chk["accounts_not_fully_read"] == [A2]
    assert all(o["outcome"] not in ("no-onchain-counterpart", "onchain-only") for o in chk["outcomes"])


def test_request_cap_leaves_the_run_incomplete(approved):
    pages = {(A1, None): result([], marker="m0")}
    pages.update({(A1, f"m{i}"): result([], marker=f"m{i + 1}") for i in range(60)})
    res, srv = fetch(pages, accounts=(A1, A2))
    assert len(srv.seen) == 40 and res.requests == 40
    assert res.state == "incomplete" and res.incomplete_accounts == [A1, A2]


@pytest.mark.parametrize("pages,status,reason", [
    ({(A1, None): result([], validated=False)}, 200, "not validated"),
    ({(A1, None): {"result": {"error": "slowDown", "status": "error"}}}, 200, "slowDown"),
    ({}, 429, "HTTP 429"),
    ({}, 503, "HTTP 503"),
])
def test_errors_stop_the_run(approved, pages, status, reason):
    res, srv = fetch(pages, accounts=(A1, A2), status=status)
    assert len(srv.seen) == 1 and res.state == "incomplete" and reason in res.reason
    assert res.incomplete_accounts == [A1, A2]


def test_fields_outside_the_allow_list_are_dropped(approved):
    res, _ = fetch({(A1, None): result([escrow("E1", A1, "1", 0, Memo="secret", Condition="A0")])})
    text = json.dumps(xe.project_escrows(res.pages, listed=[A1]))
    assert "secret" not in text and "Condition" not in text and "PreviousTxnID" not in text


def test_run_reads_accounts_only_from_the_effective_entry(approved):
    entry = {"coin_id": "ripple", "events": [],
             "onchain_checks": [{"kind": "xrpl-escrow", "accounts": [A1], "accounts_source_url": "https://r.test/"}]}
    c = Clock()
    srv = Server({(A1, None): result([])}, c)
    out = xe.run(entry, transport=client(srv), clock=c, sleep=c.sleep)
    assert out.state == "ok" and [s[1] for s in srv.seen] == [A1]
    assert out.escrows_doc["ledger_index"] == 99 and out.check_doc["status"] == "complete"


@pytest.mark.integration
def test_live_shape_pin_owner_only():
    """Owner-run (S1-H3): one `account_objects` page for Ripple Escrow Wallet #01; key tree only, never values."""
    res = xe.fetch_escrows(["r9NpyVfLfUG8hatuCCHKzosyDtKnBdsEN3"], max_requests=1)
    assert res.requests == 1 and res.pages
    r = res.pages[0]["result"]
    assert {"account_objects", "validated", "ledger_index"} <= set(r)
    for obj in r["account_objects"]:
        assert {"index", "Account", "Destination", "Amount", "FinishAfter"} <= set(obj)
