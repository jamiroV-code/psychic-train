"""Supply fixture for the Pair Trading E2E and writers for the Phase 06 Stage 2a tests (S2-H1). Runs after the
Phase 04 pair seed.

`seed()` writes three curated archive days (ten days ago, nine days ago, today: an eight-day `archive_gap`), one
supply-input snapshot (today) and daily bars for three Phase 03 seed coins, then runs the real analytics. Designed
states: an event with all four measures on a USDT coin (FIL), circulating supply missing (SUI), one window day
missing (QNT: its native daily bar, since the shared conversion series belong to earlier seeds), each kind and the
"as published" case, a treasury transfer and a re-lock, all four revision kinds, a reconstructed event, a
`continuous-emission` coin (LINK), one coin per curation reason (XLM, ZRO, LTC awaiting review, BCH without a file)
and the gap. The FIL figures in the manifest are worked by hand from the stored closes; `check()` names every
designed state that did not come out, and that the earlier E2E facts are unchanged.

Every archive day goes through the real first-write-wins writer (`supply_archive.write_member`, run date injected);
the CoinGecko supply member is encrypted through `coingecko_store.encode_doc` (real DPAPI under Playwright, the fake
codec under pytest). The curated manifest is built with the real validator, so `effective` means what it means in
the daily one-shot.
"""
from __future__ import annotations

import calendar
import copy
import hashlib
import os
from datetime import date, datetime, timedelta, timezone

import pandas as pd

from api.data.pair_trading import bar_store, coingecko_store, supply_archive, unlock_schedules

CURATED, SUPPLY = "curated-unlock-schedules", "coingecko-supply"


def approve(entry: dict, on: str, batch: str = "B01") -> dict:
    """A copy of `entry` approved by the owner on `on`, with the content hash of its current content."""
    e = copy.deepcopy(entry)
    e["review"] = {"status": "approved", "batch": batch, "approved_on": on, "approved_by": "owner",
                   "content_sha256": None, "record_ref": "fixture"}
    e["review"]["content_sha256"] = unlock_schedules.content_sha256(e)
    return e


def write_curated_day(d: date, entries: dict[str, dict | None], *, universe: list[dict] | None = None) -> dict:
    """One `curated-unlock-schedules` day: `entries` maps coin id -> entry (None: a universe coin with no file).
    Returns the manifest's coin rows."""
    ids = set(entries)
    manifest = {}
    for cid, e in sorted(entries.items()):
        if e is None:
            manifest[cid] = {"has_file": False, "file_sha256": None, "status": "not-yet-researched",
                             "review_status": None, "approved_on": None, "batch": None, "effective": False,
                             "problems": []}
            continue
        raw = unlock_schedules.dump_entry(e)
        problems = unlock_schedules.validate_entry(e, coin_ids=ids, today=d, expected_id=cid)
        rv = e.get("review") or {}
        supply_archive.write_member(CURATED, d, f"schedules/{cid}.json", raw, {}, run_date=d)
        manifest[cid] = {"has_file": True, "file_sha256": hashlib.sha256(raw).hexdigest(), "status": e.get("status"),
                         "review_status": rv.get("status"), "approved_on": rv.get("approved_on"),
                         "batch": rv.get("batch"), "effective": not problems and rv.get("status") == "approved",
                         "problems": [str(p) for p in problems]}
    rows = universe if universe is not None else [{"symbol": cid.upper(), "coin_id": cid} for cid in sorted(ids)]
    supply_archive.write_member(CURATED, d, "universe.json", supply_archive.json_bytes(
        {"reason": "snapshot", "as_of": d.isoformat(), "coins": rows}), {}, run_date=d)
    supply_archive.write_member(CURATED, d, "manifest.json", supply_archive.json_bytes(
        {"read_at": f"{d.isoformat()}T12:00:00Z", "coins": manifest}), {}, run_date=d)
    return manifest


def write_supply_day(d: date, records: list[dict], *, codec=None) -> None:
    """One `coingecko-supply` day holding `records` (supply projection rows), encrypted like the one-shot writes it."""
    day = d.isoformat()
    member = {"format": supply_archive.FORMAT, "kind": "dated-history", "label": coingecko_store.LABEL,
              "archive_date": day, "snapshot_fetched_at": f"{day}T11:00:00Z",
              "records": [{**r, "date": day, "label": coingecko_store.LABEL} for r in records]}
    supply_archive.write_member(SUPPLY, d, "supply_inputs.json", coingecko_store.encode_doc(member, codec), {},
                                run_date=d)


# --- entry builders (fictional projects on `.test` hosts; every amount a string) -------------------------------------

def event(event_id: str, *, kind: str | None = "one-off", date: str = "2026-12-20", precision: str = "day",
          end: str | None = None, tokens: str | None = "10000000", per_year: str | None = None,
          rate_basis: str | None = None, kind_text: str | None = None, label: str = "Team and advisors",
          host: str = "docs.example.test", flag: tuple[str, bool] | None = None, checked_at: str = "2026-11-20",
          published: str | None = None) -> dict:
    """One curated event row in schema order. `flag` = ("treasury_transfer" | "relocked", value)."""
    return {"event_id": event_id, "kind": kind, "kind_text": kind_text, "date": date, "date_precision": precision,
            "end": end, "tokens": tokens, "tokens_derivation": "stated" if tokens is not None else None,
            "derivation_inputs": None, "tokens_per_year": per_year, "rate_basis": rate_basis,
            "recipient_label": label,
            "treasury_transfer": flag[1] if flag and flag[0] == "treasury_transfer" else None,
            "relocked": flag[1] if flag and flag[0] == "relocked" else None,
            "flag_basis": "project-statement" if flag else None,
            "flag_source_url": f"https://{host}/blog/statement" if flag else None,
            "source_url": f"https://{host}/tokenomics", "source_published_on": published, "checked_at": checked_at,
            "reviewer": "fixture-worker"}


def rate_row(event_id: str, *, rate: str = "5", host: str = "docs.example.test", valid_from: str = "2026-11-20",
             base: str = "total-supply", stated_amount: str | None = None) -> dict:
    stated = None if stated_amount is None else {
        "amount": stated_amount, "amount_text": f"{stated_amount} staked", "source_url": f"https://{host}/staking",
        "checked_at": valid_from}
    return {"event_id": event_id, "kind": unlock_schedules.RATE_KIND, "valid_from": valid_from, "rate_percent": rate,
            "rate_text": f"Issuance is {rate}% per year", "rate_base": base, "rate_base_text": "of the supply",
            "rate_base_source_url": None, "stated_rule": None, "stated_base": stated,
            "recipient_label": "Validators", "recipient_label_source_url": None,
            "source_url": f"https://{host}/issuance", "source_published_on": None, "checked_at": valid_from,
            "reviewer": "fixture-worker"}


def entry(coin_id: str, symbol: str, status: str, events: list[dict], *, host: str = "docs.example.test",
          checked_at: str = "2026-11-20") -> dict:
    outcome = "no-schedule-stated" if status == "no-schedule-published" else "used"
    return {"format": 1, "coin_id": coin_id, "symbol": symbol, "status": status,
            "project_domains": [{"host": host, "path_prefix": "/", "evidence_url": f"https://{host}/"}],
            "checked_sources": [] if status == "not-yet-researched" else [
                {"url": f"https://{host}/tokenomics", "checked_at": checked_at, "reviewer": "fixture-worker",
                 "outcome": outcome}],
            "events": events, "onchain_checks": [],
            "review": {"status": "proposed", "batch": "B01", "approved_on": None, "approved_by": None,
                       "content_sha256": None, "record_ref": None}}


# --- E2E seed ---------------------------------------------------------------------------------------------------------

ROLES = {"all_four": "FIL", "circ_missing": "SUI", "missing_day": "QNT", "continuous": "LINK",
         "no-schedule-published": "XLM", "not-yet-researched": "ZRO", "awaiting-review": "LTC", "no-file": "BCH"}
SUPPLY_ROWS = {"FIL": ("1000000000", "2000000000"), "SUI": (None, "10000000000"), "QNT": ("14000000", "14600000"),
               "LINK": ("600000000", "1000000000")}
FIL_TOKENS = "10000000"
ON_WINDOWS = os.name == "nt"                          # DPAPI exists only there; elsewhere the supply day is skipped
MISSING_DAY = 5                                       # QNT has no daily bar 5 days before today


def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _fil_events(today: date, second: bool) -> list[dict]:
    d = lambda n: (today + timedelta(days=n)).isoformat()   # noqa: E731
    month = today + timedelta(days=90)
    month_end = date(month.year, month.month, calendar.monthrange(month.year, month.month)[1]).isoformat()
    host = "docs.filecoin-fixture.test"
    evs = [event("team-cliff", date=d(20), tokens=FIL_TOKENS, host=host, checked_at=d(-12)),
           event("moves", date=d(37 if second else 30), tokens="300000", host=host, checked_at=d(-12)),
           event("grows", date=d(25), tokens="2500000" if second else "1000000", host=host, checked_at=d(-12)),
           event("step", kind="step-change", tokens=None, per_year="5000000", rate_basis="stated yearly amount",
                 date=d(60), host=host, checked_at=d(-12)),
           event("pub", kind=None, kind_text="released per the published plan", tokens="400000", date=d(45),
                 host=host, flag=("treasury_transfer", True), checked_at=d(-12)),
           event("relock", date=month.strftime("%Y-%m"), precision="month", end=month_end, tokens="200000",
                 host=host, flag=("relocked", True), checked_at=d(-12)),
           event("past", date=d(-40), tokens="700000", host=host, checked_at=d(-12))]
    evs.append(event("comes", date=d(50), tokens="900000", host=host, checked_at=d(-12)) if second
               else event("goes", date=d(55), tokens="800000", host=host, checked_at=d(-12)))
    return evs


def _entries(today: date, second: bool, cid) -> dict[str, dict | None]:
    on = (today - timedelta(days=11)).isoformat()
    chk = (today - timedelta(days=12)).isoformat()
    one = lambda sym, tokens: [event(f"{sym.lower()}-cliff", date=(today + timedelta(days=15)).isoformat(),   # noqa: E731
                                     tokens=tokens, checked_at=chk)]
    return {
        cid("FIL"): approve(entry(cid("FIL"), "FIL", "has-schedule", _fil_events(today, second),
                                  host="docs.filecoin-fixture.test", checked_at=chk), on),
        cid("SUI"): approve(entry(cid("SUI"), "SUI", "has-schedule", one("SUI", "3000000"), checked_at=chk), on),
        cid("QNT"): approve(entry(cid("QNT"), "QNT", "has-schedule", one("QNT", "50000"), checked_at=chk), on),
        cid("LINK"): approve(entry(cid("LINK"), "LINK", "continuous-emission", [
            event("issuance", kind="continuous-emission", tokens=None, per_year="1000000",
                  rate_basis="stated issuance per year", date="2020-01-01", checked_at=chk)], checked_at=chk), on),
        cid("XLM"): approve(entry(cid("XLM"), "XLM", "no-schedule-published", [], checked_at=chk), on),
        cid("ZRO"): approve(entry(cid("ZRO"), "ZRO", "not-yet-researched", [], checked_at=chk), on),
        cid("LTC"): entry(cid("LTC"), "LTC", "has-schedule", one("LTC", "1000"), checked_at=chk),
        cid("BCH"): None,
    }


def _daily(cid: str, sym: str, quote: str, today: date, now: datetime, skip: int | None = None) -> dict:
    """32 daily bars ending yesterday; close 2.0 + 0.01 i, quote volume 4,000,000 + 100,000 i."""
    rows = []
    for i in range(32):
        day = today - timedelta(days=32 - i)
        if skip is not None and day == today - timedelta(days=skip):
            continue
        c = 2.0 + 0.01 * i
        rows.append({"ts_open": pd.Timestamp(day, tz="UTC"), "open": c, "high": c, "low": c, "close": c,
                     "volume_base": 1.0, "volume_quote": 4_000_000.0 + 100_000.0 * i, "trade_count": 1,
                     "taker_buy_base": None, "source_id": "binance-spot", "market": f"{sym}{quote}", "quote": quote,
                     "fetched_at": pd.Timestamp(now)})
    bar_store.write_bars(cid, "binance-spot", f"{sym}{quote}", "1d", rows, now=now)
    return {r["ts_open"].date().isoformat(): (r["close"], r["volume_quote"]) for r in rows}


def _fil_by_hand(today: date, now: datetime, bars: dict) -> dict:
    """The four FIL figures from the stored closes and the stored USDT/USD daily closes, plain arithmetic."""
    price_day = today - timedelta(days=1)
    fx = bar_store.read_bars("usdt-usd", "1d", pd.Timestamp(price_day - timedelta(days=30), tz="UTC"),
                             pd.Timestamp(today, tz="UTC"), now=now).frame
    fx_close = {t.date().isoformat(): float(c) for t, c in zip(fx["ts_open"], fx["close"])}
    tokens = float(FIL_TOKENS)
    circ, mx = (float(x) for x in SUPPLY_ROWS["FIL"])
    usd = tokens * bars[price_day.isoformat()][0] * fx_close[price_day.isoformat()]
    window = [(price_day - timedelta(days=30 - i)).isoformat() for i in range(30)]
    mean = sum(bars[d][1] * fx_close[d] for d in window) / 30
    return {"pct_circulating": tokens / circ * 100, "pct_max_supply": tokens / mx * 100, "usd_value": usd,
            "usd_vs_average_daily_volume": usd / mean, "price_date": price_day.isoformat(),
            "supply_date": today.isoformat(), "window_start": window[0], "window_end": window[-1]}


def seed(today: date, facts: dict) -> dict:
    """Extend the fixture; `facts` is the manifest so far. Returns the Phase 06 Stage 2a facts."""
    from api.analytics.pair_trading import screen, supply
    from api.scripts.pair_trading_seed import pair as pair_seed
    from api.scripts.pair_trading_seed import screen as screen_seed

    cid = lambda sym: screen_seed.COINS[sym][0]   # noqa: E731
    now = datetime.now(timezone.utc).replace(microsecond=0)
    before = pair_seed.guarded(facts)
    d1, d2 = today - timedelta(days=10), today - timedelta(days=9)
    write_curated_day(d1, _entries(today, False, cid))
    write_curated_day(d2, _entries(today, True, cid))
    write_curated_day(today, _entries(today, True, cid))
    try:                    # encrypted like the one-shot writes it; never in clear text (DPAPI is Windows only)
        write_supply_day(today, [{"coin_id": cid(sym), "circulating_supply": c, "max_supply": m, "total_supply": m,
                                  "observed_at": f"{today.isoformat()}T00:00:00Z",
                                  "fetched_at": f"{today.isoformat()}T00:00:00Z"}
                                 for sym, (c, m) in SUPPLY_ROWS.items()])
        supply_seeded = True
    except OSError:
        if ON_WINDOWS:
            raise
        supply_seeded = False
    fil_bars = _daily(cid("FIL"), "FIL", "USDT", today, now)
    _daily(cid("SUI"), "SUI", "USD", today, now)
    _daily(cid("QNT"), "QNT", "USD", today, now, skip=MISSING_DAY)
    screen.clear_cache()
    after = pair_seed._recompute(today, facts)
    u = {sym: supply.unlocks(cid(sym), sym, now) for sym in ("FIL", "SUI", "QNT", "LINK", "XLM", "ZRO", "LTC", "BCH")}
    revs = supply.revisions(cid("FIL"), "FIL", now)
    fil = {e.event_id: e for e in u["FIL"].events}
    treasury_seeded = _evidence_sources(today, now, cid)
    ev = {sym: supply.evidence(cid(sym), sym, now) for sym in ("FIL", "SUI", "QNT")}
    btc = supply.evidence("bitcoin", "BTC", now)
    return {
        "now": _iso(now), "supply_seeded": supply_seeded, "guarded_before": before, "guarded_after": after, "roles": ROLES,
        "treasury_seeded": treasury_seeded,
        "evidence": {
            "borrow": {sym: [e.borrow[0].state, e.borrow[0].borrowable, e.borrow[0].sample_date] for sym, e in ev.items()},
            "treasury": {"bitcoin": [t.state for t in btc.treasury], "FIL": [t.state for t in ev["FIL"].treasury]},
        },
        "fil": {"symbol": "FIL", "event": f"{cid('FIL')}:team-cliff", **_fil_by_hand(today, now, fil_bars)},
        "ids": {k: f"{cid(sym)}:{sym.lower()}-cliff" for k, sym in (("circ_missing", "SUI"), ("missing_day", "QNT"))},
        "gap": {"start": (d2 + timedelta(days=1)).isoformat(), "end": (today - timedelta(days=1)).isoformat(),
                "days": (today - d2).days - 1},
        "analytics": {
            "fil": {k: [getattr(fil["team-cliff"], k).state, getattr(fil["team-cliff"], k).value]
                    for k in ("pct_circulating", "pct_max_supply", "usd_value", "usd_vs_average_daily_volume")},
            "kinds": sorted({e.kind_text for e in u["FIL"].events}),
            "flags": [fil["pub"].treasury_transfer, fil["relock"].relocked] if {"pub", "relock"} <= set(fil) else [],
            "reconstructed": fil["past"].reconstructed_from if "past" in fil else None,
            "sui": [x.pct_circulating.state for x in u["SUI"].events] + [x.usd_value.state for x in u["SUI"].events],
            "qnt": [x.usd_vs_average_daily_volume.reason for x in u["QNT"].events] +
                   [x.usd_value.state for x in u["QNT"].events],
            "link": [u["LINK"].coverage.state, len(u["LINK"].emission_rates)],
            "curation": {sym: u[sym].curation.reason for sym in ("XLM", "ZRO", "LTC", "BCH")},
            "revisions": sorted({r.change for r in revs.revisions}),
            "gaps": [[g.kind, g.start, g.end, g.days] for g in revs.gaps],
        },
    }


def _evidence_sources(today: date, now: datetime, cid) -> bool:
    """Phase 06 Stage 2b: one Bybit borrow sample (plain JSON, every OS; FIL borrowable, SUI not, QNT not listed)
    and, on Windows only (DPAPI), CoinGecko treasury rows for `bitcoin` (companies listed, governments not)."""
    from api.data.pair_trading import supply_store, supply_treasury_coingecko as tr
    rows = [{"coin_id": cid(sym), "symbol": sym, "vipLevel": "No VIP", "currency": sym, "borrowable": ok,
             "hourlyBorrowRate": rate, "maxBorrowingAmount": cap}
            for sym, ok, rate, cap in (("FIL", True, "0.0000045630000000", "20000"),
                                       ("SUI", False, "0.0000061200000000", "50000"))]
    supply_store.append_sample("bybit-margin", today, {"rows": rows, "not_covered": [cid("QNT")]}, fetched_at=now)
    if not ON_WINDOWS:                                  # never in clear text: the treasury reads not-collected-yet
        return False
    coingecko_store.replace_newest(tr.SOURCE_ID, "bitcoin__companies", {
        "coin_id": "bitcoin", "entity": "companies", "covered": True, "total_holdings": 1000000.5,
        "entries": [{"name": "Fixture Holdings Inc.", "symbol": "FXH", "country": "US", "total_holdings": 600000,
                     "total_entry_value_usd": 3.3e10, "percentage_of_total_supply": 2.857}]}, fetched_at=now)
    coingecko_store.replace_newest(tr.SOURCE_ID, "bitcoin__governments",
                                   {"coin_id": "bitcoin", "entity": "governments", "covered": False}, fetched_at=now)
    return True


def check(facts: dict) -> list[str]:
    a = facts.get("analytics", {})
    b = facts.get("evidence", {}).get("borrow", {})
    t = facts.get("evidence", {}).get("treasury", {})
    fil, hand = a.get("fil", {}), facts.get("fil", {})
    gap = facts.get("gap", {})
    want = {
        "guarded earlier facts unchanged": facts.get("guarded_before") == facts.get("guarded_after"),
        "FIL event with all four measures equal to the hand figures": not facts.get("supply_seeded", True) or all(
            fil.get(k, [None])[0] == "ok" and fil[k][1] is not None and abs(fil[k][1] - hand[k]) <= 1e-9 * abs(hand[k])
            for k in ("pct_circulating", "pct_max_supply", "usd_value", "usd_vs_average_daily_volume")),
        "each kind and as published": a.get("kinds") == ["as-published", "one-off", "step-change"],
        "treasury transfer and re-lock": a.get("flags") == [True, True],
        "reconstructed event": a.get("reconstructed") is not None,
        "circulating supply missing (SUI)": a.get("sui") == ["unavailable-input", "ok"],   # holds seeded or not
        "one window day missing (QNT)": a.get("qnt") == ["1 day missing", "ok"],
        "continuous-emission coin": a.get("link") == ["zero-events", 1],
        "borrow sample dated (FIL)": b.get("FIL", [None])[0] == "ok" and b["FIL"][1] is True and bool(b["FIL"][2]),
        "borrowable=false kept as stated (SUI)": b.get("SUI", [None, None])[:2] == ["ok", False],
        "borrow not covered (QNT)": b.get("QNT", [None])[0] == "not-covered",
        "treasury dated via CoinGecko": t.get("bitcoin") == (["ok", "not-covered"] if facts.get("treasury_seeded")
                                                              else ["not-collected-yet"] * 2),
        "treasury not covered for a coin the docs do not list": t.get("FIL") == ["not-covered"] * 2,
        "one coin per curation reason": a.get("curation") == {"XLM": "no-schedule-published",
                                                              "ZRO": "not-yet-researched", "LTC": "awaiting-review",
                                                              "BCH": "no-file"},
        "all four revision kinds": a.get("revisions") == ["added", "moved", "removed", "resized"],
        "archive gap": a.get("gaps") == [["archive_gap", gap.get("start"), gap.get("end"), gap.get("days")]],
    }
    return [name for name, ok in want.items() if not ok]
