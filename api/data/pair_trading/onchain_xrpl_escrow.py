"""XRPL escrow check for Ripple's accounts (Phase 06 Stage 1, S1-D1; decision 19; source `xrpl-escrow`).

Evidence, not a replacement: the curated XRP entry stays the schedule; this reads the escrows Ripple's listed
accounts hold on the public ledger and compares them, by UTC date and exact sum, with the entry's dated events.

JSON-RPC `account_objects` (`type: "escrow"`, `ledger_index: "validated"`, `limit: 400`) over HTTPS POST to the
owner-approved server, paged by `marker`, one account at a time, one request at a time at least 1 s apart, at most
40 requests a run; the run stops at the first HTTP error, 429, JSON-RPC error (`slowDown` included) or a response
without `validated: true`. Accounts come only from the effective XRP entry's `onchain_checks[].accounts`.
"""
from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal

import httpx

from api.data.pair_trading import sources

SOURCE_ID = "xrpl-escrow"
URL = "https://xrplcluster.com/"
USER_AGENT = "justowling-unlock-watch/1.0"
LIMIT = 400
MIN_GAP_S = 1.0
MAX_REQUESTS = 40
TIMEOUT_S = 20.0
RIPPLE_EPOCH = 946684800
DROPS = Decimal(1_000_000)


@dataclass
class FetchResult:
    state: str                                  # ok | incomplete | source-not-approved
    pages: list[dict] = field(default_factory=list)   # {"account", "result"} per page, as answered
    requests: int = 0
    reason: str = ""
    incomplete_accounts: list[str] = field(default_factory=list)


@dataclass
class CheckRun:
    state: str                                  # ok | incomplete | not-effective-yet | source-not-approved
    reason: str = ""
    requests: int = 0
    escrows_doc: dict | None = None
    check_doc: dict | None = None


def _new_client() -> httpx.Client:
    return httpx.Client(timeout=TIMEOUT_S, follow_redirects=False)


def fetch_escrows(accounts: list[str], *, transport: httpx.Client | None = None, clock=None, sleep=None,
                  max_requests: int = MAX_REQUESTS) -> FetchResult:
    clock = clock or time.monotonic
    sleep = sleep or time.sleep
    client = sources.gated_client(SOURCE_ID, "collect",
                                  lambda: transport if transport is not None else _new_client())
    if client is None:
        return FetchResult("source-not-approved", reason="source-not-approved")
    res = FetchResult("ok")
    last: float | None = None
    try:
        for i, account in enumerate(accounts):
            marker = None
            while True:
                if res.requests >= max_requests:
                    res.state, res.reason = "incomplete", f"request cap {max_requests} reached"
                    res.incomplete_accounts = list(accounts[i:])
                    return res
                if last is not None and clock() - last < MIN_GAP_S:
                    sleep(MIN_GAP_S - (clock() - last))
                params = {"account": account, "type": "escrow", "ledger_index": "validated", "limit": LIMIT}
                if marker is not None:
                    params["marker"] = marker
                last = clock()
                res.requests += 1
                problem, result = _request(client, params)
                if problem:
                    res.state, res.reason = "incomplete", problem
                    res.incomplete_accounts = list(accounts[i:])
                    return res
                res.pages.append({"account": account, "result": result})
                marker = result.get("marker")
                if not marker:
                    break
    finally:
        if transport is None:
            client.close()
    return res


def _request(client: httpx.Client, params: dict) -> tuple[str, dict]:
    try:
        resp = client.post(URL, json={"method": "account_objects", "params": [params]},
                           headers={"User-Agent": USER_AGENT})
    except Exception as exc:  # noqa: BLE001 - any transport failure stops the run
        return f"request failed: {type(exc).__name__}", {}
    if resp.status_code != 200:
        return f"HTTP {resp.status_code}", {}
    try:
        result = resp.json().get("result")
    except (ValueError, AttributeError):
        return "unreadable response", {}
    if not isinstance(result, dict):
        return "unreadable response", {}
    if result.get("status") == "error" or "error" in result:
        return f"JSON-RPC error {result.get('error')}", {}
    if result.get("validated") is not True:
        return "response not validated", {}
    return "", result


def ripple_time(seconds) -> str | None:
    if not isinstance(seconds, int) or isinstance(seconds, bool):
        return None
    return datetime.fromtimestamp(seconds + RIPPLE_EPOCH, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def drops_to_xrp(drops: str) -> str:
    return format((Decimal(drops) / DROPS).normalize(), "f")


def project_escrows(pages: list[dict], *, listed: list[str]) -> dict:
    """Allow-listed escrows, de-duplicated by `index`; role `owner` or `destination-only`."""
    listed_set = set(listed)
    seen: dict[str, dict] = {}
    ledger_index = ledger_hash = None
    for page in pages:
        r = page.get("result") or {}
        ledger_index = r.get("ledger_index", ledger_index)
        ledger_hash = r.get("ledger_hash", ledger_hash)
        for obj in r.get("account_objects") or []:
            if not isinstance(obj, dict) or obj.get("LedgerEntryType", "Escrow") != "Escrow":
                continue
            idx = obj.get("index")
            if not isinstance(idx, str) or idx in seen:
                continue
            amount = obj.get("Amount")
            xrp = isinstance(amount, str) and amount.isdigit()
            seen[idx] = {"index": idx, "account": obj.get("Account"), "destination": obj.get("Destination"),
                         "amount_xrp": drops_to_xrp(amount) if xrp else None,
                         "amount_kind": "xrp" if xrp else "not-xrp",
                         "finish_after": ripple_time(obj.get("FinishAfter")),
                         "cancel_after": ripple_time(obj.get("CancelAfter")),
                         "role": "owner" if obj.get("Account") in listed_set else "destination-only",
                         "ledger_index": r.get("ledger_index"), "ledger_hash": r.get("ledger_hash")}
    return {"ledger_index": ledger_index, "ledger_hash": ledger_hash, "escrows": list(seen.values())}


def compare(xrp_entry: dict, escrows: list[dict], *, incomplete_accounts=()) -> dict:
    """Exact comparison by UTC date (decision 19); `incomplete` writes no absence outcome."""
    by_date: dict[str, list[dict]] = defaultdict(list)
    for e in escrows:
        if e.get("role") == "owner" and e.get("amount_kind") == "xrp" and e.get("finish_after"):
            by_date[e["finish_after"][:10]].append(e)
    incomplete = bool(incomplete_accounts)
    outcomes = []
    event_dates = set()
    for ev in (xrp_entry or {}).get("events") or []:
        if ev.get("date_precision") != "day" or not ev.get("tokens"):
            continue
        d = ev["date"]
        event_dates.add(d)
        found = by_date.get(d, [])
        total = sum((Decimal(e["amount_xrp"]) for e in found), Decimal(0))
        if found:
            outcome = "matches" if total == Decimal(ev["tokens"]) else "differs"
        elif incomplete:
            continue
        else:
            outcome = "no-onchain-counterpart"
        outcomes.append({"outcome": outcome, "date": d, "event_id": ev.get("event_id"), "curated_tokens": ev["tokens"],
                         "onchain_xrp": format(total.normalize(), "f") if found else None,
                         "escrows": [e["index"] for e in found]})
    if not incomplete:
        for d in sorted(set(by_date) - event_dates):
            total = sum((Decimal(e["amount_xrp"]) for e in by_date[d]), Decimal(0))
            outcomes.append({"outcome": "onchain-only", "date": d, "event_id": None, "curated_tokens": None,
                             "onchain_xrp": format(total.normalize(), "f"),
                             "escrows": [e["index"] for e in by_date[d]]})
    return {"status": "incomplete" if incomplete else "complete",
            "accounts_not_fully_read": list(incomplete_accounts), "outcomes": outcomes,
            "review": [o for o in outcomes if o["outcome"] in ("differs", "onchain-only")]}


def accounts_of(entry: dict | None) -> list[str]:
    out: list[str] = []
    for oc in (entry or {}).get("onchain_checks") or []:
        if isinstance(oc, dict) and oc.get("kind") == "xrpl-escrow":
            out.extend(a for a in oc.get("accounts") or [] if a not in out)
    return out


def run(effective_xrp_entry: dict | None, *, transport: httpx.Client | None = None, clock=None,
        sleep=None) -> CheckRun:
    """The one-shot's step: nothing is requested unless the XRP entry is effective and names accounts."""
    accounts = accounts_of(effective_xrp_entry)
    if effective_xrp_entry is None or not accounts:
        return CheckRun("not-effective-yet", "the XRP entry is not effective or names no account")
    res = fetch_escrows(accounts, transport=transport, clock=clock, sleep=sleep)
    if res.state == "source-not-approved":
        return CheckRun(res.state, res.reason)
    proj = project_escrows(res.pages, listed=accounts)
    chk = compare(effective_xrp_entry, proj["escrows"], incomplete_accounts=res.incomplete_accounts)
    return CheckRun(res.state, res.reason, res.requests, {"accounts": accounts, **proj}, chk)
