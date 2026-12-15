"""WP1 step 17: P1b per-source owner switches in social_gate.py (AC-16, AC-18, A-02)."""

from __future__ import annotations

import json

import pytest

from api.data.pair_trading import sources
from api.scripts import social_gate
from api.tests.network_guard import deny_network
from api.tests.p1b_support import approve_rows, p1b_env, set_toggle  # noqa: F401

pytestmark = pytest.mark.usefixtures("p1b_env")

P1B_SOURCE_IDS = ("telegram-preview", "news-feeds", "discourse-forums", "hn-algolia")


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_off_by_default_exit_3_and_one_line(capsys):
    for sys_id in ("attention_telegram_channels", "attention_news_gov"):
        rc = social_gate.main(["--system", sys_id])
        out = capsys.readouterr().out
        assert rc == social_gate.DISABLED_EXIT == 3
        assert len(out.strip().splitlines()) == 1


def test_toggle_on_with_pending_rows_stays_off(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, P1B_SOURCE_IDS, status="pending", collect=False)
    toggles = set_toggle(tmp_path, monkeypatch, ["attention_telegram_channels", "attention_news_gov"])
    assert social_gate.source_enabled("attention_telegram_channels", toggles_path=toggles)[0] is False
    assert social_gate.source_enabled("attention_news_gov", toggles_path=toggles)[0] is False


def test_a_pending_temp_copy_leaves_the_four_rows_non_permitting(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, P1B_SOURCE_IDS, status="pending", collect=False)
    rows = sources.load()
    for sid in P1B_SOURCE_IDS:
        assert sources.permits(sid, "collect", rows) is False


def test_toggle_on_with_approved_rows_exits_0(tmp_path, monkeypatch, capsys):
    approve_rows(tmp_path, monkeypatch, P1B_SOURCE_IDS, status="approved", collect=True)
    set_toggle(tmp_path, monkeypatch, ["attention_telegram_channels", "attention_news_gov"])
    assert social_gate.main(["--system", "attention_telegram_channels"]) == 0
    assert social_gate.main(["--system", "attention_news_gov"]) == 0
    capsys.readouterr()


def test_news_stays_off_when_only_two_of_three_rows_are_approved(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["news-feeds", "discourse-forums"], status="approved", collect=True)
    toggles = set_toggle(tmp_path, monkeypatch, "attention_news_gov")
    assert social_gate.source_enabled("attention_news_gov", toggles_path=toggles)[0] is False


def test_an_approved_row_with_collect_scope_false_stays_off(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["telegram-preview"], status="approved", collect=False)
    toggles = set_toggle(tmp_path, monkeypatch, "attention_telegram_channels")
    assert social_gate.source_enabled("attention_telegram_channels", toggles_path=toggles)[0] is False


def test_one_source_does_not_enable_another(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, P1B_SOURCE_IDS, status="approved", collect=True)
    toggles = set_toggle(tmp_path, monkeypatch, "attention_telegram_channels")
    assert social_gate.source_enabled("attention_telegram_channels", toggles_path=toggles)[0] is True
    assert social_gate.source_enabled("attention_news_gov", toggles_path=toggles)[0] is False
    assert social_gate.source_enabled("attention_perp_oi", toggles_path=toggles)[0] is False
    assert social_gate.source_enabled("attention_dex_activity", toggles_path=toggles)[0] is False


def test_unknown_system_exits_3(capsys):
    assert social_gate.main(["--system", "unknown_voice_system"]) == 3
    capsys.readouterr()


def test_mysite_collector_and_p1a_systems_unchanged(capsys):
    assert social_gate.main([]) == 3
    assert "social steps:" in capsys.readouterr().out
    assert social_gate.main(["--system", "attention_perp_oi"]) == 3
    assert social_gate.main(["--system", "attention_dex_activity"]) == 3
    capsys.readouterr()


def test_output_never_prints_a_value(monkeypatch, capsys):
    secret = "SUPER_SECRET_P1B_TOKEN"
    monkeypatch.setenv("X_BEARER_TOKEN", secret)
    social_gate.main(["--system", "attention_telegram_channels"])
    assert secret not in capsys.readouterr().out
