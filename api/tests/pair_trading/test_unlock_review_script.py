"""`pair_trading_unlock_review.py` in process on tmp copies (Phase 06 Stage 1, S1-A4). No network."""
from __future__ import annotations

import hashlib
import io
import json
import shutil
import socket
from pathlib import Path

import pytest

from api.data.pair_trading import unlock_schedules as us
from api.scripts import pair_trading_unlock_review as review

FIX = Path(__file__).parent / "fixtures" / "supply" / "schedules" / "valid"


def _tree(root: Path) -> dict[str, str]:
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()} if root.exists() else {}


@pytest.fixture(scope="module", autouse=True)
def _committed_folder_untouched():
    before = _tree(us.DEFAULT_ROOT)
    yield
    assert _tree(us.DEFAULT_ROOT) == before, "a review-script test changed the committed curated folder"


@pytest.fixture
def root(tmp_path, monkeypatch):
    r = tmp_path / "schedules"
    shutil.copytree(FIX, r)
    monkeypatch.setattr(review, "_coin_ids", lambda: {"quartzine-fixture", "ferrolite-fixture"})
    return r


def run(*argv):
    buf = io.StringIO()
    code = review.main(list(argv), out=buf)
    return code, buf.getvalue()


def test_show_prints_every_event_field_and_opens_no_socket(root, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("socket opened")
    monkeypatch.setattr(socket, "socket", boom)
    code, text = run("show", "--batch", "B01", "--root", str(root))
    assert code == 0
    for key in us.EVENT_KEYS:
        assert f"{key}=" in text
    assert "Équipe et conseillers" in text and "validation: ok" in text
    assert "docs.quartzine.test, www.quartzine.test" in text
    assert run("show", "--batch", "B02", "--root", str(root))[0] == 1


def test_approve_writes_owner_review_and_hash_and_keeps_events(root):
    before = json.loads((root / "quartzine-fixture.json").read_text(encoding="utf-8"))
    code, text = run("approve", "--batch", "B01", "--coins", "quartzine-fixture", "--record-ref", "report#b01",
                     "--on", "2026-11-20", "--root", str(root))
    assert code == 0, text
    raw = (root / "quartzine-fixture.json").read_bytes()
    after = json.loads(raw)
    assert after["review"] == {"status": "approved", "batch": "B01", "approved_on": "2026-11-20",
                               "approved_by": "owner", "content_sha256": us.content_sha256(after),
                               "record_ref": "report#b01"}
    assert {k: v for k, v in after.items() if k != "review"} == {k: v for k, v in before.items() if k != "review"}
    assert raw == us.dump_entry(after) and b"\r\n" not in raw
    assert run("check", "--root", str(root))[0] == 0
    c = us.load_entry(root / "quartzine-fixture.json", coin_ids={"quartzine-fixture"}, today=us.date(2026, 11, 27))
    assert c.effective


@pytest.mark.parametrize("args,text", [
    (("--batch", "B02", "--coins", "quartzine-fixture"), "not in batch B02"),
    (("--batch", "B01", "--coins", "ghost-fixture"), "no readable entry"),
    (("--batch", "B01", "--coins", "quartzine-fixture", "--on-override", "2999-01-01"), "future"),
])
def test_approve_refusals(root, args, text):
    argv = ["approve", *[a for a in args if a != "--on-override" and a != "2999-01-01"], "--record-ref", "r",
            "--on", "2999-01-01" if "--on-override" in args else "2026-11-20", "--root", str(root)]
    before = (root / "quartzine-fixture.json").read_bytes()
    code, out = run(*argv)
    assert code != 0 and text in out
    assert (root / "quartzine-fixture.json").read_bytes() == before


def test_approve_refuses_an_invalid_entry(root):
    p = root / "quartzine-fixture.json"
    e = json.loads(p.read_text(encoding="utf-8"))
    e["events"][0]["tokens"] = "0"
    p.write_bytes(us.dump_entry(e))
    before = p.read_bytes()
    code, out = run("approve", "--batch", "B01", "--coins", "quartzine-fixture", "--record-ref", "r", "--on",
                    "2026-11-20", "--root", str(root))
    assert code == 2 and "invalid entry" in out and p.read_bytes() == before


def test_check_fails_on_a_planted_problem(root):
    assert run("check", "--root", str(root))[0] == 0
    (root / "planted.json").write_bytes(b'{"format": 1, "format": 2}')
    code, out = run("check", "--root", str(root))
    assert code == 1 and "planted: file: duplicate key" in out


def test_check_on_a_missing_folder_is_green(tmp_path, monkeypatch):
    monkeypatch.setattr(review, "_coin_ids", lambda: set())
    assert run("check", "--root", str(tmp_path / "none"))[0] == 0


def test_show_prints_rate_rows_and_their_rule(root, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("socket opened")
    monkeypatch.setattr(socket, "socket", boom)
    code, text = run("show", "--batch", "B01", "--root", str(root))
    assert code == 0 and "   rate " in text
    for key in us.RATE_EVENT_KEYS:
        assert f"{key}=" in text
    assert "Issuance began at 8% and falls by 15% each year until it reaches 1.5%." in text


def test_approve_keeps_the_rate_row_and_check_catches_a_bad_rate(root):
    before = json.loads((root / "ferrolite-fixture.json").read_text(encoding="utf-8"))
    code, out = run("approve", "--batch", "B01", "--coins", "ferrolite-fixture", "--record-ref", "r", "--on",
                    "2026-11-20", "--root", str(root))
    assert code == 0, out
    after = json.loads((root / "ferrolite-fixture.json").read_text(encoding="utf-8"))
    assert after["review"]["content_sha256"] == us.content_sha256(after)
    assert after["events"] == before["events"]
    after["events"][0]["rate_percent"] = "0"
    (root / "ferrolite-fixture.json").write_bytes(us.dump_entry(after))
    code, out = run("check", "--root", str(root))
    assert code == 1 and "rate_percent" in out
