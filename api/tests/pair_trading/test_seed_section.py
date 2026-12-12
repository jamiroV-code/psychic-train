"""Section failure-injection seed (Phase 09 Step A, A5): the inventory check, the live-root refusal of every helper,
and `restore()` bringing back byte-identical responses and store files. `seeded_stack` is shared with the section
failure, staleness and payload tests: the whole seeder chain once per module, every router clock fixed."""
from __future__ import annotations

import copy
import hashlib
import json
import shutil
import types
from datetime import datetime, timedelta, timezone

import pytest

from api.data import cache
from api.data.pair_trading import budget, coingecko_store, identity, sources
from api.scripts import seed_e2e_pair_trading as runner
from api.scripts.pair_trading_seed import conditions as conditions_seed
from api.scripts.pair_trading_seed import section
from api.scripts.pair_trading_seed import supply as supply_seed
from api.tests.pair_trading.cg_fakes import FakeCodec
from api.tests.pair_trading.conftest import REAL_IDENTITY, REAL_SOURCES

ROUTERS = ("conditions", "headlines", "pair", "screen", "supply", "timeline", "universe")


class Stack(types.SimpleNamespace):
    """root, base, now, client, manifest, baseline (responses), mp"""

    def point(self, monkeypatch) -> None:
        monkeypatch.setattr(cache, "CACHE_ROOT", self.root)
        monkeypatch.setenv("SCREENER_CACHE_ROOT", str(self.root))
        monkeypatch.setenv(identity.ENV, str(self.base / "identity.json"))
        monkeypatch.setenv(sources.ENV, str(self.base / "sources.json"))

    def read(self) -> dict:
        return section.read_all(self.client)


def _real_now():
    return datetime.now(timezone.utc)


def _unpin_clock(mp: pytest.MonkeyPatch) -> None:
    import importlib
    for m in ROUTERS:
        mp.setattr(importlib.import_module(f"api.routers.pair_trading.{m}"), "_now", _real_now)
    mp.setattr(importlib.import_module("api.routers.pair_trading.collection"), "collection_analytics",
               importlib.import_module("api.analytics.pair_trading.collection"))


def _fix_clock(mp: pytest.MonkeyPatch, now: datetime) -> None:
    import importlib
    for m in ROUTERS:
        mp.setattr(importlib.import_module(f"api.routers.pair_trading.{m}"), "_now", lambda: now)
    cr = importlib.import_module("api.routers.pair_trading.collection")
    real = importlib.import_module("api.analytics.pair_trading.collection")     # never an earlier stack's wrapper
    mp.setattr(cr, "collection_analytics", types.SimpleNamespace(build_collection=lambda: real.build_collection(now)))


def _fresh_at(now: datetime) -> None:
    """Every source the seeds left healthy gets its last success at the pinned clock, so no source is stale in the
    baseline by the time of day. The seeds stamp at their own clocks (headlines and timeline cap at 12:00 UTC, others
    use the real minute); with the pinned clock taken after the chain, a 900 s source turned stale whenever the run
    started after 12:15 UTC, and failing its merged partner (`bybit-instrument-changes`) then moved the shared
    announcement lane from ok to stale. Seeded failures (unavailable_since set) and never-collected rows stay."""
    at = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    for sid in sources.load():
        st = sources._read_status(sid)
        if st and st.get("last_success_at") and not st.get("unavailable_since"):
            sources.record_status(sid, ok=True, at=at, reason=st.get("reason") or "")


def build_stack(tmp_path_factory, name: str) -> Stack:
    from fastapi.testclient import TestClient

    from api.main import app
    mp = pytest.MonkeyPatch()
    base = tmp_path_factory.mktemp(name)
    root = base / "cache"
    mp.setattr(cache, "CACHE_ROOT", root)
    cache.bootstrap_cache_dirs()
    shutil.copyfile(REAL_SOURCES, base / "sources.json")
    shutil.copyfile(REAL_IDENTITY, base / "identity.json")
    mp.setenv("SCREENER_CACHE_ROOT", str(root))
    mp.setenv("SCREENER_DATA_ROOT", str(base))
    mp.setenv(identity.ENV, str(base / "identity.json"))
    mp.setenv(sources.ENV, str(base / "sources.json"))
    mp.setattr(budget, "SHARES_PATH", budget.DEFAULT_SHARES_PATH)
    mp.setattr(coingecko_store, "DEFAULT_CODEC", FakeCodec())
    mp.setattr(supply_seed, "ON_WINDOWS", True)
    mp.setattr(conditions_seed, "ON_WINDOWS", True)
    mp.setattr(runner, "MANIFEST_PATH", base / "manifest.json")
    _unpin_clock(mp)                         # an earlier stack's pinned clock must not reach this seed's reads
    assert runner.main() == 0
    # The clock is fixed after the chain: seeds stamp rows at the real minute, which may be later than any instant
    # taken before them.
    now = datetime.now(timezone.utc).replace(microsecond=0)
    _fix_clock(mp, now)
    _fresh_at(now)
    section._clear_caches()                  # the seeders' reads cached results at their own clock
    stack = Stack(root=root, base=base, now=now, client=TestClient(app), mp=mp,
                  manifest=json.loads((base / "manifest.json").read_text(encoding="utf-8")))
    stack.baseline = stack.read()
    return stack


@pytest.fixture(scope="module")
def stack(tmp_path_factory):
    s = build_stack(tmp_path_factory, "section-seed")
    yield s
    s.mp.undo()


@pytest.fixture(autouse=True)
def _on_stack(_pair_trading_isolation, stack, monkeypatch):
    stack.point(monkeypatch)
    yield
    stack.point(monkeypatch)                 # a refusal case may have pointed at the real root
    section.restore()


def _leaves(node, path="$"):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _leaves(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _leaves(v, f"{path}[{i}]")
    else:
        yield path, node


def _leaf_diff(base: dict, after: dict) -> list[str]:
    out = []
    for key in sorted(set(base) | set(after)):
        b, a = dict(_leaves(base.get(key))), dict(_leaves(after.get(key)))
        out += [f"{key} {p}: {b.get(p)!r} -> {a.get(p)!r}" for p in sorted(set(a) | set(b)) if a.get(p) != b.get(p)]
    return out


def _tree(root) -> dict[str, str]:
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


def test_runner_calls_the_section_seed_last_and_its_check_passes(stack):
    facts = stack.manifest["section"]
    assert list(stack.manifest)[-1] == "section"
    assert section.check(facts) == []
    assert set(facts["sources"]) == set(sources.load())
    assert facts["non_200"] == []
    conv = [s for s, v in facts["sources"].items() if v["family"] == "conversion" and v["kind"] == "served"]
    assert conv == ["kraken-spot"]


def test_check_names_a_source_that_lost_its_served_value(stack):
    facts = copy.deepcopy(stack.manifest["section"])
    facts["sources"]["binance-usdm"]["kind"] = "status-only"
    facts["sources"]["kraken-spot"]["kind"] = "status-only"
    some = next(iter(section.STATUS_ONLY))
    facts["sources"][some]["kind"] = "served"
    facts["sources"][some]["store"] = ["x"]
    problems = section.check(facts)
    assert "approved source with no served value: binance-usdm" in problems
    assert f"STATUS_ONLY source now served (remove it from the list): {some}" in problems
    assert "no conversion source with a converted value" in problems


def test_check_names_a_served_source_without_a_store(stack):
    facts = copy.deepcopy(stack.manifest["section"])
    facts["sources"]["coingecko-global"]["store"] = []
    assert section.check(facts) == ["served source with no known store: coingecko-global"]


@pytest.mark.parametrize("call", [
    lambda now: section.fail_source("binance-usdm", since=now),
    lambda now: section.drop_store("binance-usdm"),
    lambda now: section.age_source("binance-usdm", now=now, by_seconds=60),
    lambda now: section.restore(),
], ids=["fail", "drop", "age", "restore"])
def test_every_helper_refuses_the_real_cache_root(stack, monkeypatch, call):
    monkeypatch.setattr(cache, "CACHE_ROOT", cache.DEFAULT_CACHE_ROOT)
    monkeypatch.delenv("SCREENER_CACHE_ROOT", raising=False)
    monkeypatch.delenv("SCREENER_DATA_ROOT", raising=False)
    with pytest.raises(section.SectionGuardError, match="live root"):
        call(stack.now)


@pytest.mark.parametrize("env,real", [(sources.ENV, sources.DEFAULT_PATH), (identity.ENV, identity.DEFAULT_PATH)])
def test_every_helper_refuses_the_committed_registries(stack, monkeypatch, env, real):
    before = _tree(stack.root)
    monkeypatch.setenv(env, str(real))
    with pytest.raises(section.SectionGuardError, match="committed"):
        section.drop_store("binance-usdm")
    assert _tree(stack.root) == before


def test_restore_brings_back_identical_responses_and_files(stack):
    files = _tree(stack.root)
    section.fail_source("kraken-spot", since=stack.now - timedelta(hours=1))
    section.fail_source("snapshot-governance", since=stack.now - timedelta(hours=1))
    section.drop_store("coingecko-global")
    section.drop_store("gdelt-crypto")
    section.age_source("binance-spot", now=stack.now, by_seconds=10 * 86400)
    assert stack.read() != stack.baseline
    section.restore()
    assert _tree(stack.root) == files
    after = stack.read()
    assert _leaf_diff(stack.baseline, after) == []


def test_failing_an_already_failed_source_is_a_change(stack):
    before = json.loads(sources.status_path("snapshot-governance").read_text(encoding="utf-8"))
    assert before["unavailable_since"] is not None
    since = stack.now - timedelta(minutes=30)
    after = section.fail_source("snapshot-governance", since=since)
    assert after["unavailable_since"] == since.strftime("%Y-%m-%dT%H:%M:%SZ")
    assert after["last_success_at"] == (since - timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ")


def test_cli_refuses_without_a_fixture_root(monkeypatch):
    monkeypatch.delenv("SCREENER_CACHE_ROOT", raising=False)
    with pytest.raises(SystemExit, match="REFUSING"):
        section.main(["--restore"])


def test_off_windows_the_skipped_coingecko_rows_are_named_not_failed(stack):
    """No DPAPI off Windows: the seeds skip the encrypted CoinGecko copies, so those rows serve nothing there; the
    check accepts exactly the CoinGecko-host rows then, and still names any other row without a served value."""
    facts = copy.deepcopy(stack.manifest["section"])
    assert facts["coingecko_skipped"] is False
    for sid in ("coingecko-global", "binance-usdm"):
        facts["sources"][sid]["kind"] = "status-only"
    facts["coingecko_skipped"] = True
    assert section.check(facts) == ["approved source with no served value: binance-usdm"]
    facts["coingecko_skipped"] = False
    assert "approved source with no served value: coingecko-global" in section.check(facts)


def test_a_cache_root_inside_a_live_root_is_refused(stack, monkeypatch):
    monkeypatch.setattr(cache, "CACHE_ROOT", cache.DEFAULT_CACHE_ROOT / "nested" / "fixture")
    with pytest.raises(section.SectionGuardError, match="inside"):
        section.restore()


def test_the_data_root_counts_as_live_without_a_fixture_cache_root(stack, monkeypatch, tmp_path):
    live = tmp_path / "data"
    monkeypatch.setenv("SCREENER_DATA_ROOT", str(live))
    monkeypatch.delenv("SCREENER_CACHE_ROOT", raising=False)
    monkeypatch.setattr(cache, "CACHE_ROOT", live / "cache")
    with pytest.raises(section.SectionGuardError, match="live root"):
        section.drop_store("binance-usdm")


@pytest.fixture(scope="module")
def late_stack(tmp_path_factory):
    """The stack with its pinned clock 20 minutes after the seeds stamped (CI after 12:15 UTC: the seeds cap at
    12:00): a 900 s source is past its threshold unless the baseline is made fresh at the pinned clock."""
    real = globals()["datetime"]

    class Late(real):
        @classmethod
        def now(cls, tz=None):
            return real.now(tz) + timedelta(minutes=20)

    globals()["datetime"] = Late
    try:
        s = build_stack(tmp_path_factory, "section-late")
    finally:
        globals()["datetime"] = real
    yield s
    s.mp.undo()


def test_the_failure_walk_does_not_depend_on_the_time_of_day(stack, late_stack, monkeypatch):
    from api.tests.pair_trading.test_section_source_failure import unexplained
    late_stack.point(monkeypatch)
    assert late_stack.read() == late_stack.baseline
    section.fail_source("bybit-instrument-changes", since=late_stack.now - timedelta(hours=1))
    assert unexplained(late_stack.baseline, late_stack.read(), "bybit-instrument-changes") == []
    section.restore()
