"""WP1 step 14: P1b pending rows in committed sources.json (FR-18, AC-18)."""

from __future__ import annotations

import re

import pytest

from api.data.pair_trading import sources
from api.tests.network_guard import deny_network

P1B_SOURCE_IDS = ("telegram-preview", "news-feeds", "discourse-forums", "hn-algolia")
KEBAB_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


@pytest.mark.parametrize("sid", P1B_SOURCE_IDS, ids=list(P1B_SOURCE_IDS))
def test_new_source_rows_are_pending_until_the_owner_approves(monkeypatch, sid):
    # OH-P1b-06: owner approved the four P1b rows for collect on 2026-12-16.
    monkeypatch.delenv("PAIR_TRADING_SOURCES_PATH", raising=False)
    rows = sources.load()
    assert sid in rows
    row = rows[sid]
    assert row.approval["status"] == "approved"
    assert row.approval["record_ref"] == "owner-switch-on-approval-p1b-16-12-26"
    assert sources.permits(sid, "collect", rows) is True
    for action in ("retain", "display", "retain_raw"):
        assert sources.permits(sid, action, rows) is False


def test_the_four_rows_name_the_right_hosts_and_families(monkeypatch):
    monkeypatch.delenv("PAIR_TRADING_SOURCES_PATH", raising=False)
    rows = sources.load()
    expected_hosts = {
        "telegram-preview": ("t.me",),
        "hn-algolia": ("hn.algolia.com",),
        "news-feeds": (),
        "discourse-forums": (),
    }
    for sid, hosts in expected_hosts.items():
        row = rows[sid]
        assert tuple(row.hosts) == hosts
        assert row.family == "voices"
        assert row.phase == "narrative-p1b"
        assert row.key_required is False
    assert rows["telegram-preview"].docs_url == "https://telegram.org/tos"
    assert rows["hn-algolia"].docs_url == "https://hn.algolia.com/api"
    assert rows["news-feeds"].docs_url is None
    assert rows["discourse-forums"].docs_url is None


def test_real_file_parses_and_ids_are_kebab_case(monkeypatch):
    monkeypatch.delenv("PAIR_TRADING_SOURCES_PATH", raising=False)
    rows = sources.load()
    for sid in P1B_SOURCE_IDS:
        assert KEBAB_RE.fullmatch(sid)
        assert sid in rows
