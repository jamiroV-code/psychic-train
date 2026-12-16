"""WP1 Steps 4 & 5: Pure `gh_parse` and impure `github_dev` GraphQL collector tests (D2-3, D2-4, D2-9)."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest

from api.data.attention import llm_onboarding_overlay as ov, registry, source_halt, store, web_evidence
from api.tests.network_guard import deny_network
from api.tests.p1b_support import FakeClock, approve_rows

TODAY = date(2026, 12, 16)
YESTERDAY = date(2026, 12, 15)
NOW = datetime(2026, 12, 16, 1, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _seed_repos(isolated_cache, tmp_path, monkeypatch, coin_repos: dict[str, list[str]]) -> None:
    root = tmp_path / "approved_ov"
    root.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(ov, "approved_dir", lambda: root)
    ov.reset_caches()
    doc = ov.empty("coin_metadata.json")
    doc["entries"] = {
        sym: {
            "coin_id": sym.lower(),
            "proposal_id": "p-1",
            "decided_at": "2026-12-15T00:00:00+00:00",
            "repos": [
                {"url": f"https://github.com/{slug}", "origin": "coingecko", "verified": False}
                for slug in repos
            ],
        }
        for sym, repos in coin_repos.items()
    }
    (root / "coin_metadata.json").write_text(json.dumps(doc), encoding="utf-8")


def _repo_node(commits: list[tuple[str, str | None]], *, is_fork: bool = False, is_archived: bool = False, has_next: bool = False, cursor: str | None = None) -> dict:
    return {
        "isFork": is_fork,
        "isArchived": is_archived,
        "defaultBranchRef": {
            "target": {
                "history": {
                    "pageInfo": {"hasNextPage": has_next, "endCursor": cursor},
                    "nodes": [
                        {
                            "committedDate": ts,
                            "author": {"user": {"login": login} if login is not None else None, "email": "a@example.com"},
                        }
                        for ts, login in commits
                    ],
                }
            }
        },
    }


def test_gh_parse_human_filter_and_28d_window():
    from api.data.attention import gh_parse

    assert gh_parse.is_human_login("vitalik") is True
    assert gh_parse.is_human_login("dependabot[bot]") is False
    assert gh_parse.is_human_login("renovate") is False
    assert gh_parse.is_human_login("github-actions") is False
    assert gh_parse.is_human_login(None) is False
    assert gh_parse.is_human_login("") is False

    query = gh_parse.build_batch_query([("ethereum", "go-ethereum", None)], since_day=date(2026, 11, 18), until_day=YESTERDAY)
    assert "rateLimit" in query
    assert "go-ethereum" in query

    counts = gh_parse.rolling_28d_authors(
        {
            date(2026, 11, 17): {"old_dev"},  # outside 28d window for 2026-12-15
            date(2026, 11, 18): {"alice"},
            date(2026, 12, 15): {"alice", "bob"},
        },
        [YESTERDAY],
    )
    assert counts[YESTERDAY] == 2


def test_no_token_returns_skipped_key_with_zero_requests(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import github_dev

    monkeypatch.delenv("NARRATIVE_GITHUB_TOKEN", raising=False)
    approve_rows(tmp_path, monkeypatch, ["github-graphql"])
    _seed_repos(isolated_cache, tmp_path, monkeypatch, {"ETH": ["ethereum/go-ethereum"]})
    seen: list[str] = []

    clock = FakeClock(NOW.timestamp())
    with httpx.Client(transport=httpx.MockTransport(lambda r: (seen.append(str(r.url)), httpx.Response(200))[1])) as client:
        line = github_dev.run(["ETH"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"ETH": 1})

    assert "skipped key" in line
    assert seen == []


def test_http_401_returns_skipped_key(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import github_dev

    monkeypatch.setenv("NARRATIVE_GITHUB_TOKEN", "fake-gh-tok-0001")
    approve_rows(tmp_path, monkeypatch, ["github-graphql"])
    _seed_repos(isolated_cache, tmp_path, monkeypatch, {"ETH": ["ethereum/go-ethereum"]})

    clock = FakeClock(NOW.timestamp())
    with httpx.Client(transport=httpx.MockTransport(lambda _r: httpx.Response(401))) as client:
        line = github_dev.run(["ETH"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"ETH": 1})

    assert "skipped key" in line
    assert "fake-gh-tok-0001" not in line


def test_secondary_rate_limit_403_halts_until_utc_midnight(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import github_dev

    monkeypatch.setenv("NARRATIVE_GITHUB_TOKEN", "fake-gh-tok-0002")
    approve_rows(tmp_path, monkeypatch, ["github-graphql"])
    _seed_repos(isolated_cache, tmp_path, monkeypatch, {"ETH": ["ethereum/go-ethereum"]})

    clock = FakeClock(NOW.timestamp())
    with httpx.Client(transport=httpx.MockTransport(lambda _r: httpx.Response(403, json={"message": "secondary rate limit"}))) as client:
        line = github_dev.run(["ETH"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"ETH": 1})

    assert "halted" in line or "http-403" in line
    halted, _ = source_halt.is_halted(github_dev.HALT_SOURCE, NOW)
    assert halted is True


def test_bot_excluded_fork_skipped_and_first_run_backfill_flagged(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import github_dev

    monkeypatch.setenv("NARRATIVE_GITHUB_TOKEN", "fake-gh-tok-0003")
    approve_rows(tmp_path, monkeypatch, ["github-graphql"])
    _seed_repos(
        isolated_cache,
        tmp_path,
        monkeypatch,
        {
            "ETH": ["ethereum/go-ethereum", "someone/forked-geth"],
            "NOREPO": [],
        },
    )

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "data": {
                    "rateLimit": {"cost": 1, "remaining": 4999, "resetAt": "2026-12-16T02:00:00Z"},
                    "r0": _repo_node([
                        ("2026-12-13T10:00:00Z", "alice"),
                        ("2026-12-15T12:00:00Z", "bob"),
                        ("2026-12-15T13:00:00Z", "dependabot[bot]"),
                        ("2026-12-15T14:00:00Z", None),
                    ]),
                    "r1": _repo_node([("2026-12-15T15:00:00Z", "charlie")], is_fork=True),
                }
            },
        )

    clock = FakeClock(NOW.timestamp())
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        line = github_dev.run(
            ["ETH", "NOREPO"], client, TODAY, clock.sleep, clock=clock, now=NOW,
            universe_counts={"ETH": 1, "NOREPO": 1},
        )

    assert "ok" in line
    pts = dict(store.read_points("github_dev_ev", "ETH"))
    assert pts[YESTERDAY] == 2.0  # alice + bob (dependabot[bot] & fork charlie excluded)
    assert pts[date(2026, 12, 13)] == 1.0
    rows = web_evidence.read_rows("github_dev_ev", "ETH")
    assert rows[YESTERDAY].backfilled is False
    assert rows[date(2026, 12, 13)].backfilled is True
    assert set(registry.clean_rows("github_dev_ev", "ETH")) == {YESTERDAY}
    # Coin with no approved repo is N/A (not written).
    assert store.read_points("github_dev_ev", "NOREPO") == []


def test_partial_pages_refuse_writing_that_coin(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import github_dev

    monkeypatch.setenv("NARRATIVE_GITHUB_TOKEN", "fake-gh-tok-0004")
    approve_rows(tmp_path, monkeypatch, ["github-graphql"])
    _seed_repos(isolated_cache, tmp_path, monkeypatch, {"ETH": ["ethereum/go-ethereum"]})
    # Seed an earlier day so this exercises steady-state MAX_PAGES=3.
    prior_day = date(2026, 12, 10)
    web_evidence.commit_point(
        "github_dev_ev", "ETH", prior_day, 5.0,
        now=NOW, method="github-graphql-28d", backfilled=False, provider="github", positive=True,
    )
    calls = 0

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            200,
            json={
                "data": {
                    "rateLimit": {"cost": 1, "remaining": 4990, "resetAt": "2026-12-16T02:00:00Z"},
                    "r0": _repo_node(
                        [("2026-12-15T12:00:00Z", f"dev{calls}")],
                        has_next=True,
                        cursor=f"c{calls}",
                    ),
                }
            },
        )

    clock = FakeClock(NOW.timestamp())
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        github_dev.run(["ETH"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"ETH": 1})

    assert calls == github_dev.MAX_PAGES
    assert dict(store.read_points("github_dev_ev", "ETH")) == {prior_day: 5.0}


def test_s1_busy_first_run_repo_falls_back_to_28d_and_writes_yesterday_only(
    isolated_cache, tmp_path, monkeypatch
):
    from api.data.attention import github_dev

    monkeypatch.setenv("NARRATIVE_GITHUB_TOKEN", "fake-gh-tok-s1")
    approve_rows(tmp_path, monkeypatch, ["github-graphql"])
    _seed_repos(isolated_cache, tmp_path, monkeypatch, {"ETH": ["ethereum/go-ethereum"]})
    assert github_dev.FIRST_RUN_MAX_PAGES == 10
    # Simulate a busy repo whose 54-day backfill needs > FIRST_RUN_MAX_PAGES pages,
    # but whose plain 28-day window finishes in 4 pages.
    monkeypatch.setattr(github_dev, "FIRST_RUN_MAX_PAGES", 3)
    plain_since = (YESTERDAY - timedelta(days=27)).isoformat()
    fb_pages = 0

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal fb_pages
        q = json.loads(req.content.decode("utf-8"))["query"]
        if f'since: "{plain_since}' in q:
            fb_pages += 1
            return httpx.Response(
                200,
                json={
                    "data": {
                        "rateLimit": {"cost": 1, "remaining": 4980, "resetAt": "2026-12-16T02:00:00Z"},
                        "r0": _repo_node(
                            [("2026-12-15T12:00:00Z", f"fbdev{fb_pages}")],
                            has_next=(fb_pages < 2),
                            cursor=f"fb{fb_pages}" if fb_pages < 2 else None,
                        ),
                    }
                },
            )
        # 54-day backfill pass always has more pages (incomplete).
        return httpx.Response(
            200,
            json={
                "data": {
                    "rateLimit": {"cost": 1, "remaining": 4990, "resetAt": "2026-12-16T02:00:00Z"},
                    "r0": _repo_node([("2026-12-15T12:00:00Z", "bfdev")], has_next=True, cursor="bf-next"),
                }
            },
        )

    clock = FakeClock(NOW.timestamp())
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        line = github_dev.run(["ETH"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"ETH": 1})

    assert "ok" in line
    pts = dict(store.read_points("github_dev_ev", "ETH"))
    assert list(pts.keys()) == [YESTERDAY]
    assert pts[YESTERDAY] == 2.0
    rows = web_evidence.read_rows("github_dev_ev", "ETH")
    assert set(rows) == {YESTERDAY}
    assert rows[YESTERDAY].backfilled is False
