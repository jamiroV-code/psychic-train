"""WP4 Step 13: Through-`main` tests for P2 keyed runners in `refresh_attention.py`."""

from __future__ import annotations

from datetime import date

import httpx
import pytest

from api.data.attention import universe_store
from api.scripts import refresh_attention
from api.tests.network_guard import deny_network
from api.tests.p1b_support import approve_rows, set_toggle

TODAY = date(2026, 12, 16)
P2_RUNNERS = (
    ("github_dev", "attention_github_dev", "github-graphql", "NARRATIVE_GITHUB_TOKEN"),
    ("youtube_channels", "attention_youtube_channels", "youtube-data-api", "NARRATIVE_YOUTUBE_KEY"),
    ("farcaster", "attention_farcaster", "neynar", "NARRATIVE_NEYNAR_KEY"),
    ("tiktok_rotated", "attention_tiktok_rotated", "monid", "NARRATIVE_MONID_KEY"),
)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _seed_universe(isolated_cache) -> None:
    universe_store.write_snapshot(
        TODAY.isoformat(),
        [{"id": "bitcoin", "symbol": "BTC", "rank": 1}, {"id": "ethereum", "symbol": "ETH", "rank": 2}],
    )


def test_p2_runners_registered_in_onboarding_and_no_coingecko_steps():
    for name, _, _, _ in P2_RUNNERS:
        assert name in refresh_attention.RUNNERS
        assert name in refresh_attention.ONBOARDING_STEPS
        assert name in refresh_attention.NO_COINGECKO_STEPS


@pytest.mark.parametrize(
    "runner,sys_id,src_id,env_key",
    P2_RUNNERS,
    ids=[r[0] for r in P2_RUNNERS],
)
def test_switch_off_makes_zero_requests_through_main(
    isolated_cache, tmp_path, monkeypatch, capsys, runner, sys_id, src_id, env_key
):
    _seed_universe(isolated_cache)
    approve_rows(tmp_path, monkeypatch, [src_id])
    set_toggle(tmp_path, monkeypatch, [])
    monkeypatch.setenv(env_key, "fake-key-for-main-test")
    seen: list[str] = []

    with httpx.Client(transport=httpx.MockTransport(lambda r: (seen.append(str(r.url)), httpx.Response(200))[1])) as client:
        rc = refresh_attention.main(["--sources", runner, "--symbols", "BTC"], client=client, today=TODAY, sleep=lambda _s: None)

    assert rc == 0
    assert seen == []
    out = capsys.readouterr().out
    assert f"{runner}: skipped disabled by owner" in out
    assert "fake-key-for-main-test" not in out


@pytest.mark.parametrize(
    "runner,sys_id,src_id,env_key",
    P2_RUNNERS,
    ids=[r[0] for r in P2_RUNNERS],
)
def test_missing_key_makes_zero_requests_through_main(
    isolated_cache, tmp_path, monkeypatch, capsys, runner, sys_id, src_id, env_key
):
    _seed_universe(isolated_cache)
    approve_rows(tmp_path, monkeypatch, [src_id])
    set_toggle(tmp_path, monkeypatch, [sys_id])
    monkeypatch.delenv(env_key, raising=False)
    seen: list[str] = []

    with httpx.Client(transport=httpx.MockTransport(lambda r: (seen.append(str(r.url)), httpx.Response(200))[1])) as client:
        rc = refresh_attention.main(["--sources", runner, "--symbols", "BTC"], client=client, today=TODAY, sleep=lambda _s: None)

    assert rc == 0
    assert seen == []
    out = capsys.readouterr().out
    assert f"{runner}: skipped key" in out


@pytest.mark.parametrize(
    "runner,sys_id,src_id,env_key",
    P2_RUNNERS,
    ids=[r[0] for r in P2_RUNNERS],
)
def test_missing_universe_snapshot_makes_zero_requests_through_main(
    isolated_cache, tmp_path, monkeypatch, capsys, runner, sys_id, src_id, env_key
):
    approve_rows(tmp_path, monkeypatch, [src_id])
    set_toggle(tmp_path, monkeypatch, [sys_id])
    monkeypatch.setenv(env_key, "fake-key-no-universe")
    seen: list[str] = []

    with httpx.Client(transport=httpx.MockTransport(lambda r: (seen.append(str(r.url)), httpx.Response(200))[1])) as client:
        rc = refresh_attention.main(["--sources", runner, "--symbols", "BTC"], client=client, today=TODAY, sleep=lambda _s: None)

    assert rc == 0
    assert seen == []
    out = capsys.readouterr().out
    assert f"{runner}: skipped no-universe" in out
    assert "fake-key-no-universe" not in out
