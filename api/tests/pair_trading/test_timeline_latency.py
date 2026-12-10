"""`/timeline` and `/evidence` read each store once (Phase 07 latency fix): the cached read path gives the same
responses as the uncached one on the seed, an unchanged archive day is not read again, and within one request every
archive folder is listed once. Timing-independent: counts reads, never measures time."""
from __future__ import annotations

import json
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from api.analytics.pair_trading import evidence, governance, screen, unlock_revisions
from api.analytics.pair_trading import timeline as tl
from api.data.pair_trading import budget, coingecko_store, identity, sources
from api.data.pair_trading import supply_archive as sa
from api.data.pair_trading import universe as universe_data
from api.scripts.pair_trading_seed import collection, universe
from api.scripts.pair_trading_seed import pair as pair_seed
from api.scripts.pair_trading_seed import screen as screen_seed
from api.scripts.pair_trading_seed import supply as supply_seed
from api.scripts.pair_trading_seed import timeline as timeline_seed
from api.tests.pair_trading.cg_fakes import FakeCodec


def _old_read_day(source_id: str, d: date) -> sa.Day:
    """The read before the fix, verbatim: every file of the day, every call."""
    root = sa._day_dir(source_id, d)
    members: dict[str, bytes] = {}
    runs: list[dict] = []
    if root.is_dir():
        for p in sorted(root.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(root).as_posix()
            if rel.startswith(sa.RUNS + "/"):
                try:
                    runs.append(json.loads(p.read_bytes()))
                except ValueError:
                    runs.append({"unreadable": rel})
            else:
                members[rel] = p.read_bytes()
    return sa.Day(members, runs)


def _old_dates(source_id: str) -> list[date]:
    base = sa.archive_root() / source_id
    out = []
    if base.is_dir():
        for p in base.iterdir():
            if p.is_dir() and sa.DATE_RE.fullmatch(p.name) and any(
                    f.is_file() and f.relative_to(p).parts[0] != sa.RUNS for f in p.rglob("*")):
                out.append(date.fromisoformat(p.name))
    return sorted(out)


def _clear() -> None:
    sa.clear_cache()
    sources._LOADED.clear()
    identity._LOADED.clear()
    unlock_revisions._PARSED.clear()
    screen.clear_cache()


@pytest.fixture
def seeded(tmp_path, monkeypatch, isolated_cache):
    from api.data import cache
    monkeypatch.setattr(cache, "CACHE_ROOT", tmp_path)
    cache.bootstrap_cache_dirs()
    monkeypatch.setenv(identity.ENV, str(tmp_path / "identity.json"))
    monkeypatch.setenv(sources.ENV, str(tmp_path / "sources.json"))
    monkeypatch.setenv(governance.ENV, str(tmp_path / "spaces.json"))
    monkeypatch.setattr(budget, "SHARES_PATH", budget.DEFAULT_SHARES_PATH)
    monkeypatch.setattr(coingecko_store, "DEFAULT_CODEC", FakeCodec())
    monkeypatch.setattr(supply_seed, "ON_WINDOWS", True)
    _clear()
    today = datetime.now(timezone.utc).date()
    facts = {"universe": universe.seed(today)}
    facts["collection"] = collection.seed(today)
    facts["screen"] = screen_seed.seed(today, facts)
    facts["pair"] = pair_seed.seed(today, facts)
    facts["supply"] = supply_seed.seed(today, facts)
    facts["timeline"] = timeline_seed.seed(today, facts)
    assert facts["timeline"].get("legs_in_universe", True), "the seed legs must be in the universe"
    now = datetime.fromisoformat(facts["timeline"]["now"].replace("Z", "+00:00"))
    pu = universe_data.load(now.date())
    ids = {c.symbol: c.coin_id for c in pu.coins if c.coin_id}
    yield now, pu, ids[timeline_seed.LONG], ids[timeline_seed.SHORT]
    _clear()


def _responses(now, pu, long, short) -> dict:
    start, end = tl.default_range(now)
    return {"pinned": tl.compose(start, end, long, short, [], None, now=now, universe=pu).model_dump(mode="json"),
            "unpinned": tl.compose(start, end, None, None, [], None, now=now, universe=pu).model_dump(mode="json"),
            "evidence": evidence.leg_evidence(long, short, now=now, universe=pu).model_dump(mode="json")}


def test_cached_reads_give_the_same_rows_counts_and_events_as_reading_every_file(seeded, monkeypatch):
    now, pu, long, short = seeded
    with monkeypatch.context() as m:
        m.setattr(sa, "read_day", _old_read_day)
        m.setattr(sa, "dates", _old_dates)
        reference = _responses(now, pu, long, short)
    _clear()
    cold = _responses(now, pu, long, short)
    warm = _responses(now, pu, long, short)
    assert reference["pinned"]["rows"] and reference["pinned"]["counts"]["total"] > 0
    assert any(e["record"]["kind"] == "unlock" for r in reference["pinned"]["rows"] for e in r["events"])
    assert cold == reference and warm == reference


def test_an_unchanged_archive_day_is_read_once_and_a_new_member_is_seen(seeded, monkeypatch):
    now, pu, long, short = seeded
    _clear()
    _responses(now, pu, long, short)
    root = sa.archive_root()
    reads: list[Path] = []
    real = Path.read_bytes

    def counting(self):
        if self.is_relative_to(root):
            reads.append(self)
        return real(self)

    monkeypatch.setattr(Path, "read_bytes", counting)
    _responses(now, pu, long, short)
    assert reads == []                                    # every archived member came from the first request

    d = sa.latest(unlock_revisions.CURATED)
    added = root / unlock_revisions.CURATED / d.isoformat() / "schedules" / "zz-added-fixture.json"
    added.write_bytes(b'{"x": 1}\n')
    assert sa.read_day(unlock_revisions.CURATED, d).members["schedules/zz-added-fixture.json"] == b'{"x": 1}\n'
    assert reads == [added]                               # only the new member is read, the rest stays cached


def test_one_request_lists_every_archive_folder_once(seeded, monkeypatch):
    now, pu, long, short = seeded
    _clear()
    scans: Counter = Counter()
    real = sa.os.scandir

    def counting(path):
        scans[str(path)] += 1
        return real(path)

    monkeypatch.setattr(sa.os, "scandir", counting)
    _responses(now, pu, long, short)
    assert scans                                           # the archive was read
    with sa.read_scope():
        scans.clear()
        start, end = tl.default_range(now)
        tl.compose(start, end, long, short, [], None, now=now, universe=pu)
        evidence.leg_evidence(long, short, now=now, universe=pu)
    archive = str(sa.archive_root())
    assert max(n for p, n in scans.items() if p.startswith(archive)) == 1


def test_the_day_cache_stays_at_its_cap_and_evicts_the_oldest(isolated_cache, monkeypatch):
    monkeypatch.setattr(sa, "MAX_DAYS", 3)
    sa.clear_cache()
    days = [date(2026, 11, 20 + i) for i in range(5)]
    for d in days:
        sa.write_member("xrpl-escrow", d, "escrows.json", f"day {d}".encode(), {}, run_date=d)
        assert sa.read_day("xrpl-escrow", d).members["escrows.json"] == f"day {d}".encode()
        assert len(sa._DAYS) <= 3
    assert [p.name for p in sa._DAYS] == [d.isoformat() for d in days[-3:]]
    assert sa.read_day("xrpl-escrow", days[0]).members["escrows.json"] == f"day {days[0]}".encode()   # re-read
    assert len(sa._DAYS) == 3 and next(iter(sa._DAYS)).name == days[3].isoformat()
    sa.clear_cache()


def test_a_caller_cannot_change_the_cached_manifest(isolated_cache):
    unlock_revisions._PARSED.clear()
    d = datetime.now(timezone.utc).date()
    doc = {"coins": {"x-coin": {"effective": True, "status": "has-schedule", "batch": ["b1"]}}}
    sa.write_member(unlock_revisions.CURATED, d, "manifest.json", sa.json_bytes(doc), {}, run_date=d)
    row = unlock_revisions.snapshot("x-coin", d).row
    with pytest.raises(TypeError):
        row["effective"] = False                                   # type: ignore[index]
    with pytest.raises(AttributeError):
        row["batch"].append("b2")
    with pytest.raises(TypeError):
        unlock_revisions.manifest(d)["y-coin"] = {}               # type: ignore[index]
    again = unlock_revisions.manifest(d)
    assert list(again) == ["x-coin"] and again["x-coin"]["effective"] is True and again["x-coin"]["batch"] == ("b1",)
    unlock_revisions._PARSED.clear()
