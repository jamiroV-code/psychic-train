"""Shared test fixtures.

`isolated_cache` exists because the adapter's cache-first path writes to the
real `api/data/cache/` tree. Any test that drives `fetch_ohlcv` without it
merges fixture bars into the user's live Parquet files and overwrites them —
`write_ohlcv` replaces the whole series on every call.

This is the same defect class as the RFC-005 watchlist incident (parent plan
Deviations item #1), where a router test deleted BTC from the live watchlist
because a default argument bound the real path at import time. There the
cause was path binding; here it is an unredirected module-level constant.

Opt-in rather than autouse on purpose: making it autouse across the whole
suite would silently change what every existing cache-touching test reads,
and that change has not been run. Tests that drive `fetch_ohlcv` should
request it explicitly.
"""
from __future__ import annotations

import os
import zlib
os.environ.setdefault("SCREENER_REFRESH_WORKER", "0")
# No fallback provider unless a test sets one: the suite must never reach Gate.io, MEXC or KuCoin.
os.environ.setdefault("SCREENER_FALLBACK_PROVIDERS", "")
import pytest

from api.data import cache
from api.tests.network_guard import refuse_live_requests


def pytest_xdist_auto_num_workers(config):
    """How many workers `-n auto` (set in api/pyproject.toml addopts) starts.

    CI uses every core it has. Anywhere else the default is half the logical cores, because the owner's PC also
    serves the live site and its collectors and a test run must not starve them. `PYTEST_XDIST_AUTO_NUM_WORKERS`
    overrides both, and `-n 0` runs the suite in this one process (use it with `pdb` or to profile one test).
    """
    override = os.environ.get("PYTEST_XDIST_AUTO_NUM_WORKERS", "").strip()
    if override.isdigit():
        return int(override)
    cpus = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else (os.cpu_count() or 1)
    if os.environ.get("CI", "").lower() == "true":
        return cpus
    return max(1, cpus // 2)


def shard_of(nodeid: str, count: int) -> int:
    """1-based shard for a test id: a stable CRC32 of the id, so every process (each xdist worker collects on its
    own) and every CI machine agrees on the split without coordinating."""
    return zlib.crc32(nodeid.encode("utf-8")) % count + 1


def parse_shard(value: str) -> tuple[int, int] | None:
    """`API_TEST_SHARD="k/n"` -> (k, n); empty -> None (run everything). Anything else is a usage error."""
    value = value.strip()
    if not value:
        return None
    k, sep, n = value.partition("/")
    if not (sep and k.isdigit() and n.isdigit() and 1 <= int(k) <= int(n)):
        raise pytest.UsageError(f"API_TEST_SHARD must look like 'k/n' with 1 <= k <= n, got {value!r}")
    return int(k), int(n)


def pytest_collection_modifyitems(config, items):
    """CI splits the suite across machines (`.github/workflows/ci.yml` matrix sets API_TEST_SHARD). Locally the
    variable is unset and every test runs."""
    shard = parse_shard(os.environ.get("API_TEST_SHARD", ""))
    if shard is None:
        return
    k, n = shard
    keep, drop = [], []
    for item in items:
        (keep if shard_of(item.nodeid, n) == k else drop).append(item)
    if drop:
        config.hook.pytest_deselected(items=drop)
        items[:] = keep


@pytest.fixture(autouse=True)
def _clear_telegram_env(monkeypatch):
    """Ensure ambient Telegram/LLM credentials and the narrative-bot gate never leak into automated tests."""
    for name in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "TELEGRAM_OWNER_USER_ID", "CLOUDFLARE_AI_TOKEN",
                 "CLOUDFLARE_ACCOUNT_ID", "GROQ_API_KEY", "SCREENER_NARRATIVE_BOT"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def _no_live_requests(request, monkeypatch):
    """No test may call a real provider, except the opt-in `integration` tests.

    The refused calls are checked when the test ends: adapters catch every network error, so a refusal alone would
    pass unnoticed.
    """
    refused = [] if request.node.get_closest_marker("integration") else refuse_live_requests(monkeypatch)
    yield refused
    assert not refused, (f"live provider call from a test: {sorted(set(refused))}. "
                         "Give the code a fake transport or stub the adapter.")


@pytest.fixture(autouse=True)
def _isolated_llm_overlay_root(tmp_path_factory, monkeypatch):
    """Validate V-T1: every test reads an EMPTY approved-choices root, never the owner's real
    `<data root>/llm_onboarding/`. Tests that exercise the overlay set their own root on top."""
    from api.data.attention import llm_onboarding_overlay
    monkeypatch.setattr(llm_onboarding_overlay, "ROOT_OVERRIDE", tmp_path_factory.mktemp("llm_onboarding"))


@pytest.fixture
def isolated_cache(tmp_path, monkeypatch):
    """Redirect the Parquet cache root and SCREENER_DATA_ROOT at a throwaway directory.

    Sets `cache.CACHE_ROOT = tmp_path / "cache"` and `SCREENER_DATA_ROOT = str(tmp_path)`
    so sibling `{cache,htf,direction,perp,state,quarantine,logs}` directories stay
    strictly isolated inside `tmp_path`.
    """
    cache_dir = tmp_path / "cache"
    monkeypatch.setattr(cache, "CACHE_ROOT", cache_dir)
    monkeypatch.setenv("SCREENER_DATA_ROOT", str(tmp_path))
    cache.bootstrap_cache_dirs()
    return cache_dir
