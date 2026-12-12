"""Isolation for every Pair Trading test module (Phase 01 D6, P2).

One autouse fixture: the cache root is a throwaway directory (`isolated_cache`), the watchlist is redirected, the
identity and source registries are tmp copies reached through their env overrides, and any non-loopback connect fails.
A module fixture snapshots the real `cache/pair_trading/**` tree (size + mtime) and sha256 of the real watchlist,
identity and source files before each test module and asserts nothing changed after it. The window is one module
and the tree is this section's own, so writers outside Pair Trading (API, collectors) cannot trip it.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import socket
from pathlib import Path

import pytest
from hypothesis import HealthCheck, settings

from api.data import cache
from api.data import watchlist as watchlist_store
from api.tests.trends_fixtures import tree_snapshot

# Timetable v2 Slice 1a (slice spec 6): `ci` is derandomized with no deadline and prints a reproducible blob on
# failure; `dev` runs more examples locally (`HYPOTHESIS_PROFILE=dev`). The example database is never written.
settings.register_profile("ci", derandomize=True, deadline=None, max_examples=200, print_blob=True, database=None,
                          suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture])
settings.register_profile("dev", deadline=None, max_examples=1000, print_blob=True, database=None,
                          suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture])
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "ci"))

API_DATA = Path(__file__).resolve().parents[2] / "data"
REAL_IDENTITY = API_DATA / "pair_trading" / "identity.json"
REAL_SOURCES = API_DATA / "pair_trading" / "sources.json"
REAL_WATCHLIST = API_DATA / "watchlist.json"
REAL_FILES = (REAL_IDENTITY, REAL_SOURCES, REAL_WATCHLIST)


def _sha(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


_LOOPBACK = ("127.0.0.1", "::1", "localhost")


def _block_external_network(monkeypatch) -> None:
    """Any connect to a non-loopback address fails loudly (the `block_network` pattern of
    `api/tests/trends_fixtures.py`, narrowed so Windows' asyncio self-pipe, a loopback socketpair, still works)."""
    real_connect, real_connect_ex = socket.socket.connect, socket.socket.connect_ex

    def _host(address):
        return address[0] if isinstance(address, tuple) else address

    def _connect(self, address):
        if _host(address) not in _LOOPBACK:
            raise AssertionError(f"network access attempted in a Pair Trading test: {address!r}")
        return real_connect(self, address)

    def _connect_ex(self, address):
        if _host(address) not in _LOOPBACK:
            raise AssertionError(f"network access attempted in a Pair Trading test: {address!r}")
        return real_connect_ex(self, address)

    def _create_connection(address, *_a, **_k):
        raise AssertionError(f"network access attempted in a Pair Trading test: {address!r}")

    monkeypatch.setattr(socket.socket, "connect", _connect)
    monkeypatch.setattr(socket.socket, "connect_ex", _connect_ex)
    monkeypatch.setattr(socket, "create_connection", _create_connection)


def real_state() -> dict:
    root = cache.DEFAULT_CACHE_ROOT / "pair_trading"
    return {"cache": tree_snapshot(root) if root.exists() else {},
            "files": {str(p): _sha(p) for p in REAL_FILES}}


@pytest.fixture(scope="module", autouse=True)
def _real_files_untouched():
    before = real_state()
    yield before
    after = real_state()
    assert after["files"] == before["files"], "a Pair Trading test changed a real registry or watchlist file"
    changed = sorted(k for k in set(before["cache"]) | set(after["cache"])
                     if before["cache"].get(k) != after["cache"].get(k))
    assert not changed, f"a Pair Trading test touched the real cache/pair_trading tree: {changed[:5]}"


@pytest.fixture(scope="session", autouse=True)
def _seed_stack_clears_the_timeline_snapshot():
    """The seeded-stack tests write store and status files and read every route at once, clearing the section's
    caches through `section._clear_caches` after each change. The Timetable v2 routes serve an in-memory snapshot
    refreshed in the background (slice spec 4.4, CR-1a-3: up to the check interval plus the build behind the files),
    so that hook also drops the snapshot: the next request builds from the files as they now are."""
    from api.analytics.pair_trading import timeline_index
    from api.scripts.pair_trading_seed import section
    mp = pytest.MonkeyPatch()
    real = section._clear_caches

    def clear() -> None:
        real()
        timeline_index.reset_manager(None)
    mp.setattr(section, "_clear_caches", clear)
    yield
    mp.undo()


@pytest.fixture(autouse=True)
def _pair_trading_isolation(isolated_cache, tmp_path, monkeypatch, request):
    monkeypatch.setattr(watchlist_store, "DEFAULT_WATCHLIST_PATH", tmp_path / "watchlist.json")
    from api.analytics.pair_trading import timeline_index
    timeline_index.reset_manager(None)                       # each test gets its own Timetable v2 snapshot,
    request.addfinalizer(lambda: timeline_index.reset_manager(None))   # and its writer thread stops after it
    reg = tmp_path / "_registries"
    reg.mkdir()
    for real, env in ((REAL_IDENTITY, "PAIR_TRADING_IDENTITY_PATH"), (REAL_SOURCES, "PAIR_TRADING_SOURCES_PATH")):
        copy = reg / real.name
        if real.exists():
            shutil.copyfile(real, copy)
        monkeypatch.setenv(env, str(copy))
    if request.node.get_closest_marker("integration") is None:   # opt-in `-m integration` shape pins only
        _block_external_network(monkeypatch)
    return isolated_cache


SNAPSHOT_DATE = "2026-11-16"
FIXTURE_IDENTITY = Path(__file__).parent / "fixtures" / "identity" / "identity.json"
# Coins chosen so the real discovery.json class rules keep them and the real narratives file gives three visible
# members in two narratives plus one Unassigned coin. A stablecoin and a coin with zero volume are OUT.
ROWS = [
    {"id": "shiba-inu", "symbol": "SHIB", "name": "Shiba Inu", "market_cap": 9e9, "volume_24h": 3e8, "rank": 11},
    {"id": "usd-coin", "symbol": "USDC", "name": "USDC", "market_cap": 8e9, "volume_24h": 9e9, "rank": 12},
    {"id": "pepe", "symbol": "PEPE", "name": "Pepe", "market_cap": 7e9, "volume_24h": 2e8, "rank": 14},
    {"id": "mantle", "symbol": "MNT", "name": "Mantle", "market_cap": 6e9, "volume_24h": 1e8, "rank": 15},
    {"id": "polygon-ecosystem-token", "symbol": "POL", "name": "POL (ex-MATIC)", "market_cap": 5e9,
     "volume_24h": 1e8, "rank": 17},
    {"id": "pump-fun", "symbol": "PUMP", "name": "Pump.fun", "market_cap": 4e9, "volume_24h": 1e8, "rank": 19},
    {"id": "blockstack", "symbol": "STX", "name": "Stacks", "market_cap": 3e9, "volume_24h": 5e7},
    {"id": "sky", "symbol": "SKY", "name": "Sky", "market_cap": 2.5e9, "volume_24h": 5e7, "rank": 22},
    {"id": "quartzine-fixture", "symbol": "QZX", "name": "Quartzine", "market_cap": 2e9, "volume_24h": 4e7,
     "rank": 25},
    {"id": "idle-fixture", "symbol": "IDLX", "name": "Idle", "market_cap": 1e9, "volume_24h": 0, "rank": 30},
]


@pytest.fixture
def seeded(tmp_path, monkeypatch):
    """Snapshot ROWS in the isolated cache, the fixture identity file, and the four bar sources approved in a tmp
    copy of the source registry. Returns a writer for a different snapshot."""
    import json
    from datetime import date, datetime, time, timezone

    from api.data.attention import universe_store
    from api.routers.pair_trading import pair as pair_router, screen as screen_router

    fixed_now = datetime.combine(date.fromisoformat(SNAPSHOT_DATE), time(23, 0), tzinfo=timezone.utc)
    monkeypatch.setattr(screen_router, "_now", lambda: fixed_now)
    monkeypatch.setattr(pair_router, "_now", lambda: fixed_now)

    universe_store.write_snapshot(SNAPSHOT_DATE, ROWS)
    ident = tmp_path / "identity-seeded.json"
    shutil.copyfile(FIXTURE_IDENTITY, ident)
    monkeypatch.setenv("PAIR_TRADING_IDENTITY_PATH", str(ident))
    doc = json.loads(REAL_SOURCES.read_text())
    for r in doc["sources"]:
        if r["id"] in ("binance-usdm", "binance-spot", "bybit-linear"):
            r["approval"] = {"status": "approved", "date": "2026-11-17",
                             "scope": {"collect": True, "retain": True, "display": True, "retain_raw": False},
                             "record_ref": "test fixture"}
    src = tmp_path / "sources-seeded.json"
    src.write_text(json.dumps(doc))
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(src))
    return universe_store.write_snapshot
