"""Daily unlock and supply archive one-shot (Phase 06 Stage 1, S1-F1; contracts REF 12.1; decisions 1-3, 10, 18-20).

    uv run --project api python api/scripts/pair_trading_archive_supply.py [--dry-run | --review]

One run, dated by the UTC date at its start (a run crossing midnight keeps it):
  1. `curated-unlock-schedules`: `universe.json`, `schedules/<coin_id>.json` (exact file bytes) and `manifest.json`
     (no network);
  2. `coingecko-supply`: `supply_inputs.json`, the supply-only projection of the newest readable row-1 snapshot the
     collector stored at most 24 h before the run (no CoinGecko call), encrypted through `coingecko_store`;
  3. `xrpl-escrow`: `escrows.json` and `check.json` (only when the XRP entry is effective);
  4. `unlock-page-watch` (last, at most 30 minutes): `pages.json` and `review_needed.json`.
Every member is written once (`supply_archive.write_member`); a rerun the same day adds only missing members.
After the archive, one `bybit-margin` borrow sample (Phase 06 Stage 2b, S2-E3) goes to `supply_store` (not the
archive); its failure is recorded in its status file only and never changes the exit code.

Exit codes (decision 20, first that applies in the order 1, 3, 2, 0): 1 nothing written (curated folder unreadable
and no other member written); 3 a required source (`curated-unlock-schedules`, `coingecko-supply`) not approved;
2 written with a flagged item (invalid entry, no row-1 snapshot within 24 h, refused, failed or robots-disallowed
URL, failed or incomplete XRPL read); 0 every source done or classified. `--dry-run` writes nothing and requests no
page; `--review` reads the archive only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import subprocess
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from api.data.pair_trading import (coingecko_store, onchain_xrpl_escrow, sources, supply_archive,  # noqa: E402
                                   supply_inputs_coingecko, unlock_page_watch, unlock_schedules)
from api.data.pair_trading import supply_borrow_bybit  # noqa: E402  Phase 06 Stage 2b

log = logging.getLogger("pair_trading_archive_supply")

CURATED, SUPPLY, XRPL, WATCH = "curated-unlock-schedules", "coingecko-supply", "xrpl-escrow", "unlock-page-watch"
REQUIRED = (CURATED, SUPPLY)
SNAPSHOT_MAX_AGE = timedelta(hours=24)
XRP_ID = "ripple"
SKIPPED_CURATED = "skipped: curated step failed"
BLOCKED_OUTCOMES = ("refused", "failed", "robots-disallowed")     # flagged and counted in the watcher's status
STEP_FAILED = "step-failed"                                       # closed code: the borrow step raised


def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class _Run:
    def __init__(self, now: datetime):
        self.now, self.run_date, self.run_at = now, now.astimezone(timezone.utc).date(), _iso(now)
        self.written = 0
        self.flags: list[str] = []
        self.not_approved: list[str] = []
        self.curated_failed = False
        self.curated_raised = False       # the curated step raised: its set is unknown, XRPL and watcher wait

    def member(self, source_id: str, name: str, payload: bytes, outcomes: dict, details: dict) -> str:
        r = supply_archive.write_member(source_id, self.run_date, name, payload, {}, run_date=self.run_date)
        outcomes[name] = r.outcome
        details[name] = {"sha256": r.sha256, "bytes": r.bytes, **({"reason": r.reason} if r.reason else {})}
        if r.outcome == "written":
            self.written += 1
        elif r.outcome == "write-failed":
            self.flags.append(f"{source_id}/{name}: {r.reason}")
        return r.outcome

    def run_file(self, source_id: str, doc: dict) -> None:
        supply_archive.write_run(source_id, self.run_date, {"run_at": self.run_at, **doc}, run_date=self.run_date)

    def exit_code(self) -> int:
        if self.curated_failed and self.written == 0:
            return 1
        if self.not_approved:
            return 3
        return 2 if self.flags else 0


def _git_commit(root: Path) -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root if root.is_dir() else root.parent,
                             capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    sha = out.stdout.strip()
    return sha if out.returncode == 0 and len(sha) == 40 else None


def _universe(run_date: date):
    from api.data.pair_trading import universe
    u = universe.load(run_date)
    rows = [{"symbol": c.symbol, "coin_id": c.coin_id, "name": c.name, "market_cap_rank": c.market_cap_rank,
             "outcome": "listed" if c.coin_id else "no-coin-id"} for c in u.coins]
    return u, rows


def _registry():
    from api.data.pair_trading import identity
    return identity.load_registry()


# --- 1. curated -----------------------------------------------------------------------------------------------------

def _record_status(r: _Run, source_id: str, **kw) -> None:
    """`sources.record_status` that never ends the run: a failed status write (a locked file on Windows) is a flag."""
    try:
        sources.record_status(source_id, **kw)
    except Exception as exc:  # noqa: BLE001 - the members are already written; the status panel shows the old state
        log.exception("status write failed for %s", source_id)
        r.flags.append(f"{source_id}: status not recorded ({type(exc).__name__})")


def _curated(r: _Run, root: Path) -> unlock_schedules.CuratedSet | None:
    if not sources.permits(CURATED, "collect"):
        r.not_approved.append(CURATED)
        r.run_file(CURATED, {"outcome": "not approved", "members": {}})
        return None
    outcomes, details = {}, {}
    try:
        u, urows = _universe(r.run_date)
        eligible = [x["coin_id"] for x in urows if x["coin_id"]]
        cs = unlock_schedules.load_schedules(root, eligible_ids=eligible, identity=_registry(), today=r.run_date)
    except Exception as exc:  # noqa: BLE001 - recorded; the other sources still run
        cs, err = None, f"{type(exc).__name__}: {exc}"
    else:
        err = cs.error
    if cs is None or err:
        r.curated_failed = True
        r.flags.append(f"{CURATED}: {err}")
        r.run_file(CURATED, {"read_at": r.run_at, "outcome": "failed", "reason": err, "members": {}})
        _record_status(r, CURATED, ok=False, at=r.run_at, reason=str(err))
        return None
    r.member(CURATED, "universe.json", supply_archive.json_bytes(
        {"reason": u.reason, "as_of": u.as_of, "read_at": r.run_at, "coins": urows}), outcomes, details)
    manifest = {}
    for cid, c in sorted(cs.coins.items()):
        if c.raw is not None:
            r.member(CURATED, f"schedules/{cid}.json", c.raw, outcomes, details)
        rv = (c.entry or {}).get("review") if isinstance((c.entry or {}).get("review"), dict) else {}
        manifest[cid] = {"has_file": c.has_file,
                         "file_sha256": hashlib.sha256(c.raw).hexdigest() if c.raw is not None else None,
                         "status": c.status, "review_status": rv.get("status"), "approved_on": rv.get("approved_on"),
                         "batch": rv.get("batch"), "effective": c.effective,
                         "problems": [str(p) for p in c.problems]}
        if c.problems:
            r.flags.append(f"{CURATED}: {cid} invalid")
    r.member(CURATED, "manifest.json", supply_archive.json_bytes(
        {"read_at": r.run_at, "git_commit": _git_commit(root), "coins": manifest}), outcomes, details)
    r.run_file(CURATED, {"read_at": r.run_at, "outcome": "done", "members": outcomes, "details": details})
    _record_status(r, CURATED, ok=True, at=r.run_at)
    return cs


# --- 2. supply ------------------------------------------------------------------------------------------------------

def _newest_snapshot(now: datetime, codec=None):
    """`(fetched_at, doc, reason)`: the newest readable row-1 snapshot fetched at most 24 h before `now`."""
    found = coingecko_store.read(SUPPLY, now - SNAPSHOT_MAX_AGE, codec=codec)
    unreadable = False
    for at, s in found:
        if at > now:
            continue
        if s.state == "ok":
            return at, s.value, ""
        unreadable = True
    if unreadable:
        return None, None, coingecko_store.UNREADABLE
    newest = coingecko_store.newest(SUPPLY, codec=codec)
    if newest is not None:
        hours = (now - newest[0]).total_seconds() / 3600
        return None, None, f"no row-1 snapshot within 24 h (newest {hours:.1f} h old)"
    st = sources._read_status(SUPPLY) or {}
    why = f"; collector: {st['reason']}" if st.get("reason") else ""
    return None, None, f"no row-1 snapshot within 24 h (none stored{why})"


def _supply(r: _Run, eligible: list[str], codec=None) -> None:
    if not sources.permits(SUPPLY, "retain"):
        r.not_approved.append(SUPPLY)
        r.run_file(SUPPLY, {"outcome": "not approved", "members": {}})
        return
    at, doc, reason = _newest_snapshot(r.now, codec)
    if doc is None:
        if not reason.startswith("no row-1"):
            reason = f"no row-1 snapshot within 24 h ({reason})"
        r.flags.append(f"{SUPPLY}: {reason}")
        r.run_file(SUPPLY, {"read_at": r.run_at, "outcome": "failed", "reason": reason, "members": {}})
        return
    try:
        reg = _registry()
        alt = {cid: list(c.alt_ids) for cid, c in reg.coins.items()}
    except Exception:  # noqa: BLE001 - ids only, no alt_ids
        alt = {}
    records = supply_inputs_coingecko.supply_projection(doc, wanted_ids=eligible or None, alt_ids=alt)
    day = r.run_date.isoformat()
    member = {"format": supply_archive.FORMAT, "kind": "dated-history", "label": coingecko_store.LABEL,
              "archive_date": day, "snapshot_fetched_at": _iso(at),
              "records": [{**x, "date": day, "label": coingecko_store.LABEL} for x in records]}
    outcomes, details = {}, {}
    r.member(SUPPLY, "supply_inputs.json", coingecko_store.encode_doc(member, codec), outcomes, details)
    r.run_file(SUPPLY, {"read_at": r.run_at, "outcome": "done", "snapshot_fetched_at": _iso(at),
                        "snapshot_age_s": int((r.now - at).total_seconds()), "coins": len(records),
                        "members": outcomes, "details": details})


# --- 3. XRPL --------------------------------------------------------------------------------------------------------

def _xrpl(r: _Run, cs, transports, clock, sleep) -> list[dict]:
    if not sources.permits(XRPL, "collect"):
        r.run_file(XRPL, {"outcome": "skipped: source pending", "members": {}})
        return []
    if r.curated_raised:                  # no member, so a same-day rerun can still write the real results
        r.run_file(XRPL, {"outcome": SKIPPED_CURATED, "members": {}})
        return []
    existing = supply_archive.read_day(XRPL, r.run_date).members
    if "check.json" in existing:
        r.run_file(XRPL, {"outcome": "done", "members": {"check.json": "already-present"}})
        return []
    entry = unlock_schedules.effective_entries(cs).get(XRP_ID) if cs is not None else None
    res = onchain_xrpl_escrow.run(entry, transport=transports.get(XRPL), clock=clock, sleep=sleep)
    outcomes, details = {}, {}
    if res.state == "not-effective-yet":
        r.member(XRPL, "check.json", supply_archive.json_bytes({"status": "not-effective-yet", "checked_at": r.run_at}),
                 outcomes, details)
        r.run_file(XRPL, {"outcome": "not-effective-yet", "members": outcomes, "details": details})
        return []
    r.member(XRPL, "escrows.json", supply_archive.json_bytes({"fetched_at": r.run_at, **res.escrows_doc}),
             outcomes, details)
    r.member(XRPL, "check.json", supply_archive.json_bytes({"checked_at": r.run_at, **res.check_doc}),
             outcomes, details)
    ok = res.state == "ok"
    if not ok:
        r.flags.append(f"{XRPL}: {res.state} ({res.reason})")
    r.run_file(XRPL, {"fetched_at": r.run_at, "outcome": res.state, "reason": res.reason,
                      "requests": res.requests, "members": outcomes, "details": details})
    sources.record_status(XRPL, ok=ok, at=r.run_at, reason=res.reason)
    return res.check_doc.get("review", [])


# --- 4. page watcher ------------------------------------------------------------------------------------------------

def _history(before: date) -> dict[str, list[unlock_page_watch.PageRecord]]:
    hist: dict[str, list] = {}
    for d in sorted(supply_archive.dates(WATCH), reverse=True):
        if d >= before:
            continue
        raw = supply_archive.read_day(WATCH, d).members.get("pages.json")
        if not raw:
            continue
        for doc in json.loads(raw).get("records", []):
            hist.setdefault(doc["url"], []).append(unlock_page_watch.record_from(doc))
    return hist


def _watch(r: _Run, cs, transports, clock, sleep) -> None:
    if not sources.permits(WATCH, "collect"):
        r.run_file(WATCH, {"outcome": "skipped: source pending", "members": {}})
        return
    if r.curated_raised:
        r.run_file(WATCH, {"outcome": SKIPPED_CURATED, "members": {}})
        return
    if "pages.json" in supply_archive.read_day(WATCH, r.run_date).members:
        r.run_file(WATCH, {"outcome": "done", "members": {"pages.json": "already-present"}})
        return
    hosts = set(sources.get(WATCH).hosts)
    rows = unlock_schedules.cited_urls(cs) if cs is not None else []
    manual = unlock_page_watch.manual_recheck()
    planned, skipped = unlock_page_watch.plan_rows(rows, hosts, manual=manual)
    earlier = _history(r.run_date)
    deadline = clock() + unlock_page_watch.MAX_RUN_S
    pacers = unlock_page_watch.Pacers()                    # one pacer per host for the whole run (redirects too)
    records = list(skipped)
    by_host: dict[str, list] = {}
    for u in planned:
        by_host.setdefault(u.host, []).append(u)
    for host in sorted(by_host):
        records += unlock_page_watch.check_host(host, by_host[host], transport=transports.get(WATCH), clock=clock,
                                                sleep=sleep, earlier=earlier, approved_hosts=hosts,
                                                deadline=deadline, pacers=pacers, manual=manual)
    items = unlock_page_watch.changes(earlier, records, unlock_page_watch.citations(rows))
    outcomes, details = {}, {}
    r.member(WATCH, "pages.json", supply_archive.json_bytes(
        {"fetched_at": r.run_at, "records": [unlock_page_watch.record_doc(x) for x in records]}), outcomes, details)
    r.member(WATCH, "review_needed.json", supply_archive.json_bytes(
        {"items": [vars(i) for i in items]}), outcomes, details)
    counts: dict[str, int] = {}
    for x in records:
        counts[x.outcome] = counts.get(x.outcome, 0) + 1
    blocked = ", ".join(f"{counts[k]} {k}" for k in BLOCKED_OUTCOMES if counts.get(k))
    if blocked:                                  # a page that keeps blocking us stays visible every day
        r.flags.append(f"{WATCH}: {blocked}")
    r.run_file(WATCH, {"fetched_at": r.run_at, "outcome": "done", "outcomes": counts, "members": outcomes,
                       "details": details})
    reason = "; ".join(x for x in (f"{len(items)} cited pages changed: review needed" if items else "", blocked) if x)
    sources.record_status(WATCH, ok=True, at=r.run_at, reason=reason)
    if reason:
        log.info("%s: %s", WATCH, reason)


# --- 5. borrow sample (Phase 06 Stage 2b, S2-E3) ---------------------------------------------------------------------

def _borrow(r: _Run, coins: list[tuple[str, str]], transports: dict) -> None:
    """One Bybit borrow sample; any failure is a status reason (closed code), never a flag or an exit change."""
    if not sources.permits(supply_borrow_bybit.SOURCE_ID, "collect"):
        log.info("%s: not approved, no request", supply_borrow_bybit.SOURCE_ID)
        return
    tp = transports.get(supply_borrow_bybit.SOURCE_ID)
    try:
        res = supply_borrow_bybit.collect(coins, now=r.now, client_factory=(lambda: tp) if tp is not None else None)
        ok, reason = res.ok, res.reason
    except Exception:  # noqa: BLE001 - the archive is done; only this sample is missing today
        log.exception("borrow sample failed")
        ok, reason = False, STEP_FAILED
    try:
        sources.record_status(supply_borrow_bybit.SOURCE_ID, ok=ok, at=r.run_at, reason=reason)
    except Exception:  # noqa: BLE001 - a locked status file never changes the archive's exit
        log.exception("status write failed for %s", supply_borrow_bybit.SOURCE_ID)
    log.info("%s: %s", supply_borrow_bybit.SOURCE_ID, "sample stored" if ok else reason)


# --- modes ----------------------------------------------------------------------------------------------------------

def run(*, now: datetime, curated_root: Path | None = None, transports: dict | None = None, clock=None, sleep=None,
        codec=None) -> int:
    """One run. `now` is read once and gives the run date; `transports`, `clock`, `sleep` and `codec` are seams."""
    transports = transports or {}
    clock = clock or time.time
    sleep = sleep or time.sleep
    r = _Run(now)
    root = Path(curated_root) if curated_root is not None else unlock_schedules.DEFAULT_ROOT
    try:
        cs = _curated(r, root)
    except Exception as exc:  # noqa: BLE001 - like every step: the other sources still run today
        log.exception("archive step failed")
        cs = None
        r.curated_failed = r.curated_raised = True
        r.flags.append(f"step failed: {type(exc).__name__}")
        _record_status(r, CURATED, ok=False, at=r.run_at, reason=f"step failed: {type(exc).__name__}")
    eligible: list[str] = []
    coins: list[tuple[str, str]] = []
    try:
        _, urows = _universe(r.run_date)
        eligible = [x["coin_id"] for x in urows if x["coin_id"]]
        coins = [(x["coin_id"], x["symbol"]) for x in urows if x["coin_id"] and x["symbol"]]
    except Exception:  # noqa: BLE001 - the curated run file already names the failure
        pass
    for step in (lambda: _supply(r, eligible, codec), lambda: _xrpl(r, cs, transports, clock, sleep),
                 lambda: _watch(r, cs, transports, clock, sleep)):
        try:
            step()
        except Exception as exc:  # noqa: BLE001 - one source failing never stops the others
            log.exception("archive step failed")
            r.flags.append(f"step failed: {type(exc).__name__}")
    _borrow(r, coins, transports)
    code = r.exit_code()
    log.info("archive %s: %d members written, exit %d; %s", r.run_date, r.written, code,
             "; ".join(r.not_approved + r.flags) or "no flag")
    return code


def _key_tree(obj, path="$", out=None) -> dict:
    out = {} if out is None else out
    kind = type(obj).__name__
    types, n = out.get(path, (set(), 0))
    out[path] = (types | {kind}, n + 1)
    if isinstance(obj, dict):
        for k, v in obj.items():
            _key_tree(v, f"{path}.{k}", out)
    elif isinstance(obj, list):
        for v in obj:
            _key_tree(v, f"{path}[]", out)
    return out


def dry_run(*, now: datetime, curated_root: Path | None, transports: dict, out) -> int:
    run_date = now.astimezone(timezone.utc).date()
    u, urows = _universe(run_date)
    print(f"universe: {u.reason} as_of {u.as_of}; {len(urows)} eligible, "
          f"{sum(1 for x in urows if not x['coin_id'])} without a coin id", file=out)
    root = Path(curated_root) if curated_root is not None else unlock_schedules.DEFAULT_ROOT
    cs = unlock_schedules.load_schedules(root, eligible_ids=[x["coin_id"] for x in urows if x["coin_id"]],
                                         identity=_registry(), today=run_date)
    by: dict[str, int] = {}
    for c in cs.coins.values():
        key = f"{c.status}/{c.review_status or '-'}/{'effective' if c.effective else 'not-effective'}"
        by[key] = by.get(key, 0) + 1
    print(f"curated: {len(cs.coins)} coins, {sum(bool(c.problems) for c in cs.coins.values())} invalid; "
          + ", ".join(f"{k} {v}" for k, v in sorted(by.items())), file=out)
    newest = coingecko_store.newest(SUPPLY)
    if newest is None:
        print("row-1 snapshot: none stored", file=out)
    else:
        at, s = newest
        coins = len((s.value or {}).get("rows") or []) if s.state == "ok" else 0
        print(f"row-1 snapshot: {(now - at).total_seconds() / 3600:.1f} h old, {coins} coins"
              f"{'' if s.state == 'ok' else ' (' + s.reason + ')'}", file=out)
    xrp = unlock_schedules.effective_entries(cs).get(XRP_ID)
    if not sources.permits(XRPL, "collect"):
        print("xrpl: source pending", file=out)
    elif xrp is None:
        print("xrpl: not-effective-yet (no effective XRP entry)", file=out)
    else:
        accts = onchain_xrpl_escrow.accounts_of(xrp)
        res = onchain_xrpl_escrow.fetch_escrows(accts[:1], transport=transports.get(XRPL), max_requests=1)
        print(f"xrpl: {len(accts)} accounts; key tree of one page ({res.state}):", file=out)
        for p, (types, n) in sorted(_key_tree([pg["result"] for pg in res.pages]).items()):
            print(f"   {p}  {'/'.join(sorted(types))}  x{n}", file=out)
    planned, skipped = unlock_page_watch.plan_rows(unlock_schedules.cited_urls(cs),
                                                   set(sources.get(WATCH).hosts) if WATCH in sources.load() else set(),
                                                   manual=unlock_page_watch.manual_recheck())
    hosts: dict[str, int] = {}
    for x in planned:
        hosts[x.host] = hosts.get(x.host, 0) + 1
    for h, n in sorted(hosts.items()):
        print(f"watcher: {h}: {n} URL(s) planned", file=out)
    manual = sum(x.outcome == unlock_page_watch.MANUAL for x in skipped)
    print(f"watcher: {manual} URL(s) on the owner's manual re-check list, "
          f"{len(skipped) - manual} host-not-approved or not effective; no request made", file=out)
    return 0


def review(*, out) -> int:
    n = 0
    w = supply_archive.latest(WATCH)
    if w is not None:
        raw = supply_archive.read_day(WATCH, w).members.get("review_needed.json")
        for item in json.loads(raw).get("items", []) if raw else []:
            n += 1
            cites = ", ".join(f"{c} ({' '.join(e) or '-'})" for c, e in item.get("citations") or [])
            print(f"[{w}] page {item['kind']}: {item['url']} cited by {cites or '-'}", file=out)
    x = supply_archive.latest(XRPL)
    if x is not None:
        raw = supply_archive.read_day(XRPL, x).members.get("check.json")
        for item in json.loads(raw).get("review", []) if raw else []:
            n += 1
            print(f"[{x}] xrpl {item['outcome']} {item['date']}: on-ledger {item['onchain_xrp']} XRP, "
                  f"curated {item['curated_tokens']}", file=out)
    print(f"{n} open review item(s)", file=out)
    return 0


def main(argv: list[str] | None = None, *, curated_root: Path | None = None, transports: dict | None = None,
         now: datetime | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pair_trading_archive_supply")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--review", action="store_true")
    a = ap.parse_args(argv)
    now = now or datetime.now(timezone.utc)
    if a.review:
        return review(out=sys.stdout)
    if a.dry_run:
        return dry_run(now=now, curated_root=curated_root, transports=transports or {}, out=sys.stdout)
    return run(now=now, curated_root=curated_root, transports=transports)


if __name__ == "__main__":
    logging.Formatter.converter = time.gmtime
    logging.basicConfig(level=logging.INFO, format="%(asctime)sZ %(levelname)s %(name)s %(message)s",
                        datefmt="%Y-%m-%dT%H:%M:%S", stream=sys.stdout)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    sys.exit(main())
