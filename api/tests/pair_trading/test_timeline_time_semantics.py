"""Timetable v2 Slice 1a time semantics (TT-5, T1a-9; frozen 4.3, C-3): every indexed event carries
`effective_at` and `known_at` per table 4.3, unlock versions carry the archive day first seen (a change across a gap
on the later day), `known_after_event` is set when known after the effective time, and an archive day D is known
at D+1 00:00 UTC, not at D 23:59:59.999. Ingest validation counts and never invents a time."""
from __future__ import annotations

from datetime import date

import pytest

from api.analytics.pair_trading import timeline_index as ti
from api.tests.pair_trading import timeline_v2_world as w

NOW = w.utc(2026, 12, 10, 12)
PUB = "2026-12-01T09:00:00Z"
SEEN = "2026-12-01T09:05:00Z"


@pytest.fixture
def world(seeded, tmp_path, monkeypatch):
    w.setup(monkeypatch)
    w.spaces(tmp_path, monkeypatch, {"pepe": [("pepe.eth", "verified")], "mantle": [("mnt.eth", "unverified")]})
    w.write_items([
        w.item("list-sched", published=PUB, first_seen=SEEN, coins=(("pepe", "PEPE"),),
               scheduled="2026-12-05T10:00:00Z"),
        w.item("list-plain", published=PUB, first_seen=SEEN, coins=(("pepe", "PEPE"),)),
        w.item("delist", published=PUB, first_seen=SEEN, coins=(("shiba-inu", "SHIB"),), event="delisting"),
        w.item("wide", published=PUB, first_seen=SEEN, coins=(("pepe", "PEPE"), ("shiba-inu", "SHIB")),
               scope="market-wide", event="other"),
        w.item("late-seen", published="2026-11-30T09:00:00Z", first_seen="2026-12-01T10:00:00Z",
               coins=(("pepe", "PEPE"),)),
        w.item("off", lane="official", publisher="sec-press", published=PUB, first_seen=SEEN, event=None),
        w.item("news", lane="publisher", publisher="rekt-news", published=PUB, first_seen=SEEN, event=None,
               coins=(("pepe", "PEPE"),)),
        w.item("rel", lane="protocol", publisher="github-releases", published=PUB, first_seen=SEEN, event=None),
        w.item("adv", lane="protocol", publisher="github-advisories", published=PUB, first_seen=SEEN, event=None),
        w.item("inc", lane="service-status", publisher="status-kraken", published=PUB, first_seen=SEEN, event=None,
               starts="2026-12-01T08:00:00Z"),
        w.item("inc-done", lane="service-status", publisher="status-kraken", published=PUB, first_seen=SEEN,
               event=None, starts="2026-12-01T08:00:00Z", ends="2026-12-01T12:00:00Z"),
        w.item("vote", lane="protocol", publisher="snapshot-governance", published=PUB, first_seen=SEEN,
               event=None, coins=(("pepe", "pepe.eth"),), rule="source-tag", starts="2026-12-02T00:00:00Z",
               ends="2026-12-06T00:00:00Z", state="closed"),
        w.item("vote-unverified", lane="protocol", publisher="snapshot-governance", published=PUB, first_seen=SEEN,
               event=None, coins=(("mantle", "mnt.eth"),), rule="source-tag", starts="2026-12-02T00:00:00Z",
               ends="2026-12-06T00:00:00Z"),
        w.item("no-seen", published=PUB, first_seen=None, coins=(("pepe", "PEPE"),)),
    ], month="2026-12")
    # Unlocks: archived 11-27, a gap 11-28 to 12-02, then 12-03 with one moved event and one removed.
    w.curated_day(date(2026, 11, 27), {"sui": [
        w.unlock_ev("a", "2026-12-20", published="2026-11-10"), w.unlock_ev("b", "2026-11-20"),
        w.unlock_ev("q", "2027-Q1", precision="quarter", end="2027-03-31"), w.unlock_ev("gone", "2027-01-15")]})
    w.curated_day(date(2026, 12, 3), {"sui": [
        w.unlock_ev("a", "2026-12-22", published="2026-11-10"), w.unlock_ev("b", "2026-11-20"),
        w.unlock_ev("q", "2027-Q1", precision="quarter", end="2027-03-31")]})
    return w.manager(NOW).current


def _r(snap, iid, rev=-1):
    return w.row(snap, iid, rev)


def test_headline_kinds_take_effective_known_and_announced_from_table_4_3(world):
    s = world
    kinds = {i: ti.KINDS[s.kind[_r(s, i)]] for i in ("list-plain", "delist", "wide", "off", "news", "rel", "adv",
                                                       "inc", "vote")}
    assert kinds == {"list-plain": "listing", "delist": "delisting", "wide": "market-wide", "off": "official-notice",
                     "news": "news", "rel": "protocol-release", "adv": "security-advisory",
                     "inc": "service-incident", "vote": "governance-vote"}
    k = _r(s, "list-sched")
    assert (s.start_ms[k], s.known_ms[k], s.ann_ms[k]) == (w.ms("2026-12-05T10:00:00Z"), w.ms(SEEN), w.ms(PUB))
    for iid in ("list-plain", "delist", "wide", "off", "news", "rel", "adv"):
        k = _r(s, iid)
        assert (s.start_ms[k], s.end_ms[k], s.known_ms[k], s.ann_ms[k]) == (w.ms(PUB), w.ms(PUB), w.ms(SEEN),
                                                                            w.ms(PUB)), iid
    k = _r(s, "vote")
    assert (s.start_ms[k], s.end_ms[k], s.known_ms[k]) == (w.ms("2026-12-02T00:00:00Z"),
                                                           w.ms("2026-12-06T00:00:00Z"), w.ms(SEEN))


def test_incidents_start_at_starts_at_and_a_running_one_has_an_open_end(world):
    s = world
    k = _r(s, "inc")
    assert s.start_ms[k] == w.ms("2026-12-01T08:00:00Z") and s.end_ms[k] == ti.INT64_MAX
    assert s.iflags[k] & ti.F_OPEN_END
    k = _r(s, "inc-done")
    assert s.end_ms[k] == w.ms("2026-12-01T12:00:00Z") and not s.iflags[k] & ti.F_OPEN_END


def test_known_after_event_flag(world):
    s = world
    assert s.iflags[_r(s, "late-seen")] & ti.F_KNOWN_AFTER                 # first seen after its publication
    assert not s.iflags[_r(s, "list-sched")] & ti.F_KNOWN_AFTER            # seen before trading starts
    assert s.iflags[_r(s, "sui:b")] & ti.F_KNOWN_AFTER                     # dated before the first archive day


def test_a_vote_of_an_unverified_space_is_not_indexed_and_a_missing_known_at_is_dropped_and_counted(world):
    assert "vote-unverified" not in world.id_rows and "no-seen" not in world.id_rows
    assert world.ingest_anomalies >= 1


def test_unlock_versions_are_known_at_the_end_of_the_archive_day_first_seen(world):
    s = world
    d1, d2 = w.ms("2026-11-28"), w.ms("2026-12-04")                        # 11-27 and 12-03, each + 1 day
    a0, a1 = s.id_rows["sui:a"]
    assert (s.known_ms[a0], s.known_ms[a1]) == (d1, d2)                    # moved across the gap: the later day
    assert (s.start_ms[a0], s.start_ms[a1]) == (w.ms("2026-12-20"), w.ms("2026-12-22"))
    assert (s.rev_seq[a0], s.rev_seq[a1]) == (0, 1) and s.superseded_ms[a0] == d2
    assert s.ann_ms[a0] == w.ms("2026-11-10")
    assert len(s.id_rows["sui:b"]) == 1                                    # unchanged: no new version
    q = _r(s, "sui:q")
    assert (ti.PRECS[s.prec[q]], s.start_ms[q], s.end_ms[q]) == ("quarter", w.ms("2027-01-01"),
                                                                 w.ms("2027-03-31"))
    g0, g1 = s.id_rows["sui:gone"]
    assert not s.tombstone[g0] and s.tombstone[g1] and s.known_ms[g1] == d2


def test_end_of_day_rule_hides_day_d_at_23_59_59_999_and_shows_it_at_d_plus_1_midnight(world):
    s = world
    k = s.id_rows["sui:a"][0]
    before, at = w.ms("2026-11-27T23:59:59Z") + 999, w.ms("2026-11-28T00:00:00Z")
    assert not s.known_ms[k] <= before and s.known_ms[k] <= at


def test_ingest_validation_stores_an_inverted_span_as_a_point_and_counts_it():
    rows = ti._Rows()
    rows.add(id="x", start=10, end=5, known=1, ann=None, kind="news", family="news", coin=0, prec="instant",
             basis=0, revised=False, tokens=float("nan"), rev_seq=0, tomb=False, tags=(0,), amount=None, detail=(),
             frag=b"{}")
    p = rows.freeze("k", (), ())
    assert (p.start_ms[0], p.end_ms[0], p.anomalies) == (10, 10, 1)
