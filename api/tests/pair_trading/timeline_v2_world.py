"""Hand-built inputs for the Timetable v2 read-model tests, written through the real writers into the isolated
cache: headline items and runs (`headline_store`), curated unlock days and supply days (`supply_archive` via the
Phase 06 seed writers, the supply member through the fake codec), a reviewed governance map. No network, no DPAPI.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

from api.analytics.pair_trading import governance, timeline_index
from api.data.pair_trading import coingecko_store, headline_store
from api.scripts.pair_trading_seed import supply as supply_seed
from api.tests.pair_trading.cg_fakes import FakeCodec
from api.tests.pair_trading.test_unlock_kinds import allow_display

CODEC = FakeCodec()
VERIFIED = {"method": "owner-check", "ref": "fixture", "checked_at": "2026-11-01"}


def utc(*a) -> datetime:
    return datetime(*a, tzinfo=timezone.utc)


def ms(ts: str) -> int:
    return timeline_index._ms(ts)


def iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def item(iid: str, *, published: str, first_seen: str | None, lane: str = "exchange-announcement",
         publisher: str = "bybit-announcements", coins: tuple[tuple[str, str], ...] = (), scope: str = "coin",
         event: str | None = "listing", scheduled: str | None = None, starts: str | None = None,
         ends: str | None = None, state: str | None = None, rule: str = "cashtag", story: str | None = None) -> dict:
    return {"id": iid, "lane": lane, "publisher_id": publisher, "publisher_label": publisher.title(),
            "title": f"Notice {iid}", "url": f"https://x.example/{iid}", "published_at": published,
            "first_seen_at": first_seen, "coins": [{"coin_id": c, "symbol": s, "rule": rule, "matched_text": m}
                                                    for c, s, m in ((c, s, f"${s}" if rule != "source-tag" else s)
                                                                    for c, s in coins)],
            "story_id": story or iid, "other_source_count": 0, "is_roundup": False, "event_type": event,
            "scope": scope, "source_state": state, "scheduled_for": scheduled, "starts_at": starts, "ends_at": ends}


def write_items(items: list[dict], month: str | None = None) -> Path:
    """Items into one month file (default: each item's first-seen month) as the store lays them out."""
    root = headline_store.root()
    root.mkdir(parents=True, exist_ok=True)
    by: dict[str, list[dict]] = {}
    for it in items:
        by.setdefault(month or (it["first_seen_at"] or "2026-11")[:7], []).append(it)
    for m, its in by.items():
        p = root / f"items-{m}.json"
        old = json.loads(p.read_text()).get("items", []) if p.exists() else []
        p.write_text(json.dumps({"items": old + its}))
    return root / f"items-{month or (items[0]['first_seen_at'] or '2026-11')[:7]}.json"


def spaces(tmp_path: Path, monkeypatch, rows: dict[str, list[tuple[str, str]]]) -> Path:
    """A reviewed map: coin -> [(space, status)]."""
    p = tmp_path / "spaces.json"
    doc = {"as_of": "2026-11-01", "status": "reviewed", "spaces": {
        cid: [{"space_id": s, "status": st, "valid_from": None, "valid_to": None, "note": "", "evidence": VERIFIED}
              for s, st in rs] for cid, rs in rows.items()}}
    p.write_text(json.dumps(doc))
    monkeypatch.setenv(governance.ENV, str(p))
    return p


def unlock_ev(event_id: str, d: str, *, precision: str = "day", end: str | None = None, tokens: str = "1000000",
              published: str | None = None, checked: str = "2026-11-20", label: str = "Team",
              kind: str | None = "one-off") -> dict:
    return supply_seed.event(event_id, date=d, precision=precision, end=end, tokens=tokens, published=published,
                             checked_at=checked, label=label, kind=kind)


def curated_day(d: date, coins: dict[str, list[dict]], *, extra: dict[str, None] | None = None,
                approved: str = "2026-11-01") -> None:
    """One curated archive day; every listed coin's entry is approved and effective (checked and approved dates
    must not be after the day)."""
    entries = {cid: supply_seed.approve(supply_seed.entry(cid, cid[:4].upper(), "has-schedule", evs,
                                                          checked_at=approved), approved)
               for cid, evs in coins.items()}
    supply_seed.write_curated_day(d, {**entries, **(extra or {})})


def supply_day(d: date, records: dict[str, str | None], *, observed: str | None = None) -> None:
    """One supply day: coin -> circulating supply text (None: the coin returned without a figure)."""
    supply_seed.write_supply_day(d, [{"coin_id": c, "circulating_supply": v, "max_supply": None,
                                      "total_supply": None, "observed_at": observed or f"{d.isoformat()}T10:00:00Z",
                                      "fetched_at": f"{d.isoformat()}T10:05:00Z"} for c, v in records.items()],
                                 codec=CODEC)


def setup(monkeypatch) -> None:
    allow_display()
    monkeypatch.setattr(coingecko_store, "DEFAULT_CODEC", CODEC)


def manager(now: datetime, **kw) -> timeline_index.IndexManager:
    m = timeline_index.IndexManager(now=lambda: now, **kw)
    m.refresh(force=True)
    return m


def row(snap: timeline_index.IndexSnapshot, iid: str, rev: int = -1) -> int:
    return snap.id_rows[iid][rev]


def snapshot(rows: list[dict], *, split_ms: int = timeline_index.SHORT_MS, now: datetime | None = None,
             gen: int = 1) -> timeline_index.IndexSnapshot:
    """A snapshot from in-memory rows (no files): each row a dict with `id`, `start`, `known` and optionally `end`,
    `kind`, `coin`, `rev`, `tomb`, `part` (the partition it comes from)."""
    import math

    from api.analytics.pair_trading import timeline_supply
    ti = timeline_index
    ctx = ti.Context(coins={}, coin_list=[])
    builders: dict[int, ti._Rows] = {}
    for r in rows:
        code = ctx.code(r.get("coin", "coin-a"))
        builders.setdefault(r.get("part", 0), ti._Rows()).add(
            id=r["id"], start=r["start"], end=r.get("end", r["start"]), known=r["known"], ann=None,
            kind=r.get("kind", "listing"), family="exchange", coin=code, prec="instant", basis=0, revised=False,
            tokens=math.nan, rev_seq=r.get("rev", 0), tomb=r.get("tomb", False), tags=(code,), amount=None,
            detail=(), frag=b"{}")
    parts = [b.freeze(f"p{i}", (), ()) for i, b in sorted(builders.items())]
    arch, hist = timeline_supply.build([], {}, {}, None)
    cov = ti.CoverageInputs(lanes={}, spaces=None, sched={}, headlines_ok=True, governance_ok=True, supply_ok=True,
                            stale_after={})
    return ti.assemble(parts, gen=gen, now=now or utc(2026, 12, 1), ctx=ctx, states={}, universe=ti._EMPTY_VIEW,
                       coverage=cov, supply_archive=arch, supply_hist=hist, recorded={}, fingerprints={},
                       split_ms=split_ms)


BIG_COINS = (("shiba-inu", "SHIB"), ("pepe", "PEPE"), ("mantle", "MNT"), ("polygon-ecosystem-token", "POL"),
             ("pump-fun", "PUMP"), ("blockstack", "STX"), ("sky", "SKY"), ("quartzine-fixture", "QZX"))


def big_world(tmp_path: Path, monkeypatch, now: datetime, n: int = 20_000) -> dict:
    """The frozen 20,000-event fixture: listings, delistings and market-wide notices over two years, votes (five
    spanning two years), incidents (some still running) and revised unlocks with a supply history."""
    import random
    from datetime import timedelta
    rnd = random.Random(20261212)
    setup(monkeypatch)
    spaces(tmp_path, monkeypatch, {c: [(f"{c}.eth", "verified")] for c, _ in BIG_COINS[:3]})
    t0 = now - timedelta(days=700)
    items, counts = [], {"exchange": 0, "vote": 0, "incident": 0}
    n_vote, n_inc = 600, 300
    n_ex = n - n_vote - n_inc - 100
    for i in range(n_ex):
        t = t0 + timedelta(minutes=rnd.randrange(0, 730 * 24 * 60))
        c, s = BIG_COINS[rnd.randrange(len(BIG_COINS))]
        wide = rnd.random() < 0.15
        items.append(item(f"ex{i}", published=iso(t), first_seen=iso(t + timedelta(minutes=3)),
                          coins=((c, s), BIG_COINS[(BIG_COINS.index((c, s)) + 1) % len(BIG_COINS)]) if wide else ((c, s),),
                          scope="market-wide" if wide else "coin", event="other" if wide else rnd.choice(
                              ("listing", "delisting")), scheduled=iso(t + timedelta(days=2)) if rnd.random() < .2
                          else None))
        counts["exchange"] += 1
    for i in range(n_vote):
        t = t0 + timedelta(minutes=rnd.randrange(0, 700 * 24 * 60))
        length = timedelta(days=730) if i < 5 else timedelta(days=rnd.randrange(1, 10))
        c, _ = BIG_COINS[i % 3]
        items.append(item(f"vote{i}", lane="protocol", publisher="snapshot-governance", published=iso(t),
                          first_seen=iso(t + timedelta(minutes=5)), event=None, coins=((c, f"{c}.eth"),),
                          rule="source-tag", starts=iso(t), ends=iso(t + length), state="closed"))
        counts["vote"] += 1
    for i in range(n_inc):
        t = t0 + timedelta(minutes=rnd.randrange(0, 730 * 24 * 60))
        items.append(item(f"inc{i}", lane="service-status", publisher="status-kraken", published=iso(t),
                          first_seen=iso(t + timedelta(minutes=1)), event=None, starts=iso(t),
                          ends=None if i % 10 == 0 else iso(t + timedelta(hours=3))))
        counts["incident"] += 1
    by_month: dict[str, list[dict]] = {}
    for it in items:
        by_month.setdefault(it["first_seen_at"][:7], []).append(it)
    root = headline_store.root()
    root.mkdir(parents=True, exist_ok=True)
    for m, its in by_month.items():
        (root / f"items-{m}.json").write_text(json.dumps({"items": its}))
    days = [now.date() - timedelta(days=k) for k in (40, 30, 20, 10, 1)]
    coins = ("shiba-inu", "pepe", "mantle")
    for j, d in enumerate(days):
        curated_day(d, {c: [unlock_ev(f"u{k}", (now.date() + timedelta(days=k * 7 - 300 + j * (k % 2))).isoformat(),
                                      tokens=str(1_000_000 * (k + 1))) for k in range(33 + (ci == 0))]
                        for ci, c in enumerate(coins)})
        supply_day(d, {c: str(10**9 * (j + 1)) for c in coins})
    return {"items": len(items), "unlock_ids": sum(33 + (ci == 0) for ci in range(3)), **counts}


def clear_caches() -> None:
    from api.analytics.pair_trading import screen, unlock_revisions
    from api.data.pair_trading import identity, sources, supply_archive
    supply_archive.clear_cache()
    sources._LOADED.clear()
    identity._LOADED.clear()
    unlock_revisions._PARSED.clear()
    screen.clear_cache()


def seed_phase07(tmp_path: Path, monkeypatch) -> tuple[datetime, object, str, str]:
    """The Phase 07 timeline seed world (as `test_timeline_latency`): universe, collection, screen, pair, supply
    and timeline seeds through the real writers. Returns (now, universe, long coin id, short coin id)."""
    from api.data import cache
    from api.data.pair_trading import budget, identity, sources
    from api.data.pair_trading import universe as universe_data
    from api.scripts.pair_trading_seed import collection, universe
    from api.scripts.pair_trading_seed import pair as pair_seed
    from api.scripts.pair_trading_seed import screen as screen_seed
    from api.scripts.pair_trading_seed import timeline as timeline_seed
    monkeypatch.setattr(cache, "CACHE_ROOT", tmp_path)
    cache.bootstrap_cache_dirs()
    monkeypatch.setenv(identity.ENV, str(tmp_path / "identity.json"))
    monkeypatch.setenv(sources.ENV, str(tmp_path / "sources.json"))
    monkeypatch.setenv(governance.ENV, str(tmp_path / "spaces.json"))
    monkeypatch.setattr(budget, "SHARES_PATH", budget.DEFAULT_SHARES_PATH)
    monkeypatch.setattr(coingecko_store, "DEFAULT_CODEC", CODEC)
    monkeypatch.setattr(supply_seed, "ON_WINDOWS", True)
    clear_caches()
    today = datetime.now(timezone.utc).date()
    facts = {"universe": universe.seed(today)}
    facts["collection"] = collection.seed(today)
    facts["screen"] = screen_seed.seed(today, facts)
    facts["pair"] = pair_seed.seed(today, facts)
    facts["supply"] = supply_seed.seed(today, facts)
    facts["timeline"] = timeline_seed.seed(today, facts)
    now = datetime.fromisoformat(facts["timeline"]["now"].replace("Z", "+00:00"))
    pu = universe_data.load(now.date())
    ids = {c.symbol: c.coin_id for c in pu.coins if c.coin_id}
    clear_caches()
    return now, pu, ids[timeline_seed.LONG], ids[timeline_seed.SHORT]
