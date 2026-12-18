"""WP5 Step 41: One-time initial voice-list seeding script tests (Q10)."""
from __future__ import annotations

import ast
from pathlib import Path
from types import SimpleNamespace

import pytest

from api.data.attention import llm_onboarding_settings, llm_onboarding_store as st
from api.scripts import propose_list_change
from api.tests.network_guard import deny_network
from api.tests.p1b_support import p1b_env  # noqa: F401


@pytest.fixture(autouse=True)
def _no_net(monkeypatch, p1b_env):
    deny_network(monkeypatch)


def _set_mode(monkeypatch, mode: str) -> None:
    monkeypatch.setattr(llm_onboarding_settings, "current", lambda: (SimpleNamespace(mode=mode), False))


def test_initial_both_creates_the_batch_records_through_the_real_store_and_prints_the_ids_and_the_telegram_hint(
    monkeypatch, capsys
):
    _set_mode(monkeypatch, "live")
    rc = propose_list_change.main(["--initial", "both"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Telegram" in out
    tg_recs = [r for r in st.all_records() if r["kind"] == "channel-list"]
    nf_recs = [r for r in st.all_records() if r["kind"] == "feed-list"]
    assert len(tg_recs) == 1
    assert len(nf_recs) == 2
    assert tg_recs[0]["mode_at_send"] == "live"
    assert tg_recs[0]["batch_id"] in out
    assert nf_recs[0]["batch_id"] in out


def test_a_second_call_while_a_record_is_open_is_refused_with_exit_2(monkeypatch, capsys):
    _set_mode(monkeypatch, "live")
    assert propose_list_change.main(["--initial", "telegram"]) == 0
    rc2 = propose_list_change.main(["--initial", "telegram"])
    assert rc2 == 2
    assert "open-record" in capsys.readouterr().out


def test_the_script_has_only_the_initial_option_and_no_add_remove_or_list_mode():
    parser = propose_list_change.build_parser()
    opt_strings = [opt for action in parser._actions for opt in action.option_strings]
    assert "--initial" in opt_strings
    for forbidden in ("--add", "--remove", "--update", "--list"):
        assert forbidden not in opt_strings


@pytest.mark.parametrize("mode", ["off", "shadow"])
def test_refuses_with_exit_2_unless_the_llm_bot_mode_is_live(monkeypatch, capsys, mode):
    _set_mode(monkeypatch, mode)
    rc = propose_list_change.main(["--initial", "both"])
    assert rc == 2
    assert "not-live" in capsys.readouterr().out
    assert st.all_records() == []


def test_the_resolved_data_root_must_be_outside_the_repository(monkeypatch, capsys):
    from api.data import cache
    _set_mode(monkeypatch, "live")
    repo_root = Path(propose_list_change.__file__).resolve().parents[2]
    monkeypatch.setattr(cache, "data_root", lambda: repo_root / "data_inside_repo")
    rc = propose_list_change.main(["--initial", "telegram"])
    assert rc == 2
    assert "data-root" in capsys.readouterr().out
    assert st.all_records() == []


def test_the_script_never_approves_or_writes_an_overlay():
    src = Path(propose_list_change.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            assert node.attr not in {"apply_all", "apply_decision"}
        if isinstance(node, ast.Name):
            assert node.id not in {"apply_all", "apply_decision", "onboarding_settings"}


def test_output_is_the_batch_ids_and_counts_only(monkeypatch, capsys):
    _set_mode(monkeypatch, "live")
    rc = propose_list_change.main(["--initial", "telegram"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "37" in out
    assert "cointelegraph" not in out
    assert "wublockchainenglish" not in out


@pytest.mark.parametrize("name", ["youtube", "farcaster"], ids=["youtube", "farcaster"])
def test_initial_accepts_youtube_and_farcaster(name):
    assert propose_list_change.build_parser().parse_args(["--initial", name]).initial == name
