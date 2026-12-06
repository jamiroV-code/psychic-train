"""Immutable supply archive (Phase 06 Stage 1, S1-B2; decision 2, D3). Isolation from the Pair Trading conftest."""
from __future__ import annotations

import hashlib
import json
import os
from datetime import date

import pytest

from api.data import cache
from api.data.pair_trading import supply_archive as sa

D1, D2, D4 = date(2026, 11, 27), date(2026, 11, 28), date(2026, 11, 30)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_write_then_read_back_across_the_file_boundary():
    r = sa.write_member("curated-unlock-schedules", D1, "schedules/x-coin.json", b'{"a": "1"}\n',
                        {"read_at": "2026-11-27T12:00:00Z"}, run_date=D1)
    assert r.outcome == "written" and r.sha256 == hashlib.sha256(b'{"a": "1"}\n').hexdigest()
    p = sa.archive_root() / "curated-unlock-schedules" / "2026-11-27" / "schedules" / "x-coin.json"
    assert p.is_relative_to(cache.CACHE_ROOT) and p.read_bytes() == b'{"a": "1"}\n'
    day = sa.read_day("curated-unlock-schedules", D1)
    assert day.members == {"schedules/x-coin.json": b'{"a": "1"}\n'} and day.runs == []
    assert sa.dates("curated-unlock-schedules") == [D1] == [sa.latest("curated-unlock-schedules")]
    assert sa.first_date("curated-unlock-schedules") == D1


def test_second_write_is_refused_and_bytes_unchanged():
    sa.write_member("xrpl-escrow", D1, "escrows.json", b"first", {}, run_date=D1)
    p = sa.archive_root() / "xrpl-escrow" / "2026-11-27" / "escrows.json"
    before = sha(p)
    r = sa.write_member("xrpl-escrow", D1, "escrows.json", b"second", {}, run_date=D1)
    assert r.outcome == "already-present" and sha(p) == before


def test_same_day_rerun_adds_only_the_missing_member():
    sa.write_member("xrpl-escrow", D1, "escrows.json", b"e", {}, run_date=D1)
    out = [sa.write_member("xrpl-escrow", D1, m, b"x", {}, run_date=D1).outcome
           for m in ("escrows.json", "check.json")]
    assert out == ["already-present", "written"]


def test_write_to_another_date_is_refused():
    with pytest.raises(sa.ArchiveRefused):
        sa.write_member("xrpl-escrow", D1, "escrows.json", b"e", {}, run_date=D2)
    assert not (sa.archive_root() / "xrpl-escrow" / "2026-11-27").exists()


def test_skipped_date_is_a_gap():
    for d in (D1, D2, D4):
        sa.write_member("xrpl-escrow", d, "escrows.json", b"e", {}, run_date=d)
    assert sa.gaps("xrpl-escrow", D4) == [date(2026, 11, 29)]
    assert sa.gaps("xrpl-escrow", date(2026, 12, 1)) == [date(2026, 11, 29), date(2026, 12, 1)]
    assert sa.gaps("never-run", D4) == []


def test_interrupted_write_leaves_nothing(monkeypatch):
    def fail(fd):
        raise OSError("power cut")
    monkeypatch.setattr(sa.os, "fsync", fail)
    with pytest.raises(OSError):
        sa.write_member("xrpl-escrow", D1, "escrows.json", b"e", {}, run_date=D1)
    day = sa.archive_root() / "xrpl-escrow" / "2026-11-27"
    assert not day.exists() or not any(day.rglob("*"))
    assert sa.dates("xrpl-escrow") == []
    assert not any((sa.archive_root() / "xrpl-escrow" / ".staging").glob("*"))


def test_link_failure_is_a_write_failure_and_writes_nothing(monkeypatch):
    def nolink(src, dst):
        raise OSError(1, "hard links not supported")
    monkeypatch.setattr(sa.os, "link", nolink)
    r = sa.write_member("xrpl-escrow", D1, "escrows.json", b"e", {}, run_date=D1)
    assert r.outcome == "write-failed" and "link failed" in r.reason
    assert not (sa.archive_root() / "xrpl-escrow" / "2026-11-27" / "escrows.json").exists()
    assert sa.dates("xrpl-escrow") == []


def test_members_are_read_only_and_readers_ignore_staging():
    sa.write_member("xrpl-escrow", D1, "escrows.json", b"e", {}, run_date=D1)
    p = sa.archive_root() / "xrpl-escrow" / "2026-11-27" / "escrows.json"
    assert not os.access(p, os.W_OK)
    stale = sa.archive_root() / "xrpl-escrow" / ".staging" / "left.tmp"
    stale.parent.mkdir(parents=True, exist_ok=True)
    stale.write_bytes(b"stale")
    assert set(sa.read_day("xrpl-escrow", D1).members) == {"escrows.json"}
    assert sa.dates("xrpl-escrow") == [D1]


def test_run_files_carry_format_and_never_replace(tmp_path):
    run = {"run_at": "2026-11-27T12:00:00Z", "outcomes": {"escrows.json": "written"}}
    p = sa.write_run("xrpl-escrow", D1, run, run_date=D1)
    doc = json.loads(p.read_bytes())
    assert doc["format"] == sa.FORMAT and doc["outcomes"] == {"escrows.json": "written"}
    p2 = sa.write_run("xrpl-escrow", D1, run, run_date=D1)          # same second: a new file, never a replace
    assert p2 != p and sa.read_day("xrpl-escrow", D1).runs[0]["run_at"] == "2026-11-27T12:00:00Z"
    assert len(sa.read_day("xrpl-escrow", D1).runs) == 2
    assert sa.dates("xrpl-escrow") == []                             # a run file alone is not a member


@pytest.mark.parametrize("member", ["../x.json", "runs/x.json", ".staging/x", "/abs.json", ""])
def test_member_names_stay_inside_the_day(member):
    with pytest.raises(sa.ArchiveRefused):
        sa.write_member("xrpl-escrow", D1, member, b"e", {}, run_date=D1)


def test_json_member_helper_adds_format():
    b = sa.json_bytes({"x": "1"})
    assert json.loads(b) == {"format": sa.FORMAT, "x": "1"} and b.endswith(b"\n")


def test_no_raw_body_member_for_a_network_source():
    with pytest.raises(sa.ArchiveRefused):
        sa.write_member("unlock-page-watch", D1, "raw/page.html", b"<html>", {}, run_date=D1)
