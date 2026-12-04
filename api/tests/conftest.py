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
os.environ.setdefault("SCREENER_REFRESH_WORKER", "0")
# No fallback provider unless a test sets one: the suite must never reach Gate.io, MEXC or KuCoin.
os.environ.setdefault("SCREENER_FALLBACK_PROVIDERS", "")
import pytest

from api.data import cache


@pytest.fixture(autouse=True)
def _clear_telegram_env(monkeypatch):
    """Ensure ambient Telegram credentials never leak into automated tests."""
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)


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
