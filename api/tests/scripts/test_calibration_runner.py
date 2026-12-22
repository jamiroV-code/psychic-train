"""P5 Steps 9 & 10: calibration runner through refresh_attention.main (D5-7) and Telegram note (D5-8, T-23)."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, date, datetime

import pytest

from api.analytics.attention import discovery
from api.analytics.attention.calibration import register, report
from api.data import cache
from api.scripts import refresh_attention
from api.tests.network_guard import deny_network

FORBIDDEN_NOTE_RE = re.compile(r"\b(alpha|buy|signal|triggered|confirmed)\b", re.IGNORECASE)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _config_hashes() -> dict[str, str]:
    paths = [
        discovery.CONFIG_PATH,
        discovery.V4_CONFIG_PATH,
        *sorted(discovery.SHADOW_CONFIG_DIR.glob("*.json")),
    ]
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def test_calibration_runner_sunday_rule_force_first_write_wins_and_configs_untouched(
    isolated_cache, tmp_path, monkeypatch, capsys
):
    monkeypatch.setattr(cache, "data_root", lambda: tmp_path)
    before_hashes = _config_hashes()

    # 1. Friday (2026-12-18) without --force -> skipped
    friday = date(2026, 12, 18)
    rc_skip = refresh_attention.main(["--sources", "calibration"], today=friday)
    assert rc_skip == 0
    out_skip = capsys.readouterr().out
    assert "calibration: skipped (not-sunday)" in out_skip
    assert not report.report_path(friday).exists()

    # 2. Friday with --force -> writes the report; every horizon fails Gate 1 on an empty store, so no trial is
    #    registered (M rule)
    rc_force = refresh_attention.main(["--sources", "calibration", "--force"], today=friday)
    assert rc_force == 0
    out_force = capsys.readouterr().out
    assert "calibration: diagnostics-only" in out_force
    rp = report.report_path(friday)
    assert rp.exists()
    first_bytes = rp.read_bytes()
    assert register.count_records() == 0
    assert register.verify_register().ok is True

    # 3. Re-run same day -> first write wins (exists, bytes unchanged)
    rc_again = refresh_attention.main(["--sources", "calibration", "--force"], today=friday)
    assert rc_again == 0
    assert "calibration: exists" in capsys.readouterr().out
    assert rp.read_bytes() == first_bytes

    # 4. Sunday (2026-12-20) runs without --force
    sunday = date(2026, 12, 20)
    rc_sun = refresh_attention.main(["--sources", "calibration"], today=sunday)
    assert rc_sun == 0
    assert report.report_path(sunday).exists()

    # 5. Live configs untouched (AC-15)
    assert _config_hashes() == before_hashes


def test_t23_telegram_note_quiet_hours_hold_single_send_and_no_verdict_words(isolated_cache, tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "data_root", lambda: tmp_path)
    sent: list[str] = []

    # Quiet hours in Brussels: 23:30 UTC == 00:30 CET (inside 23:00..07:00 Brussels)
    quiet_now = datetime(2026, 12, 20, 23, 30, tzinfo=UTC)
    doc_quiet = report.run_calibration(
        date(2026, 12, 20),
        force=True,
        now_utc=quiet_now,
        send_note=True,
        telegram_sender=sent.append,
    )
    assert doc_quiet["telegram_note"]["sent"] is False
    assert doc_quiet["telegram_note"]["action"] == "held_quiet_hours"
    assert sent == []
    assert FORBIDDEN_NOTE_RE.findall(doc_quiet["telegram_note"]["text"]) == []

    # Outside quiet hours: 10:00 UTC == 11:00 CET -> exactly 1 note sent
    day_now = datetime(2026, 12, 27, 10, 0, tzinfo=UTC)
    doc_day = report.run_calibration(
        date(2026, 12, 27),
        force=True,
        now_utc=day_now,
        send_note=True,
        telegram_sender=sent.append,
    )
    assert doc_day["telegram_note"]["sent"] is True
    assert len(sent) == 1
    assert FORBIDDEN_NOTE_RE.findall(sent[0]) == []
