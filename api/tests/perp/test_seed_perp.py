"""VA-41: the seeder refuses to wipe a root that holds unmarked perp data.

Pytest only, temp folders only. The autouse fixture in conftest.py points
every perp variable at the same temp root.
"""
from __future__ import annotations

import pytest

from api.scripts import seed_e2e_cache as seed


def _tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_main_refuses_unmarked_perp_data_and_changes_nothing(isolated_cache):
    snapshot = isolated_cache / "perp" / "hl_snapshot" / "BTC" / "2026-01.jsonl"
    snapshot.parent.mkdir(parents=True)
    snapshot.write_text('{"synthetic": 1}\n', encoding="utf-8")
    (isolated_cache / "unrelated.txt").write_text("keep", encoding="utf-8")
    before = _tree(isolated_cache)

    with pytest.raises(SystemExit) as exit_info:
        seed.main()

    assert exit_info.value.code not in (0, None)
    assert _tree(isolated_cache) == before


def test_empty_sub_folders_pass(isolated_cache):
    (isolated_cache / "perp" / "hl_snapshot" / "BTC").mkdir(parents=True)
    seed._refuse_unmarked_perp_data(isolated_cache)


def test_absent_perp_folder_passes(isolated_cache):
    seed._refuse_unmarked_perp_data(isolated_cache)


def test_marked_perp_tree_passes(isolated_cache):
    perp = isolated_cache / "perp"
    (perp / "hl_snapshot" / "BTC").mkdir(parents=True)
    (perp / "hl_snapshot" / "BTC" / "2026-01.jsonl").write_text("{}\n", encoding="utf-8")
    (perp / seed.SEED_MARKER).write_text("", encoding="utf-8")
    seed._refuse_unmarked_perp_data(isolated_cache)


def test_perp_root_named_elsewhere_inside_root_is_refused(isolated_cache, monkeypatch):
    elsewhere = isolated_cache / "other-perp"
    (elsewhere / "daily").mkdir(parents=True)
    (elsewhere / "daily" / "BTC.csv").write_text("2026-01-01,1\n", encoding="utf-8")
    monkeypatch.setenv("SCREENER_PERP_ROOT", str(elsewhere))
    before = _tree(isolated_cache)

    with pytest.raises(SystemExit) as exit_info:
        seed._refuse_unmarked_perp_data(isolated_cache)

    assert exit_info.value.code not in (0, None)
    assert _tree(isolated_cache) == before


@pytest.mark.parametrize("variable", ["SCREENER_PERP_ROOT", "SCREENER_PERP_LOG_PATH"])
@pytest.mark.parametrize("mode", ["outside", "unset", "linked"])
def test_paths_refused_before_wipe(isolated_cache, tmp_path_factory, monkeypatch, variable, mode):
    outside = tmp_path_factory.mktemp("perp-outside")
    assert not outside.resolve().is_relative_to(isolated_cache.resolve())
    (outside / "keep").write_bytes(b"outside")
    (isolated_cache / "keep").write_bytes(b"inside")
    target = outside
    if mode == "linked":
        target = isolated_cache / "link"
        try:
            target.symlink_to(outside, target_is_directory=True)
        except OSError:
            pytest.skip("directory symlinks unavailable")
    if mode == "unset":
        monkeypatch.delenv(variable)
    else:
        monkeypatch.setenv(variable, str(target / "history.jsonl" if variable.endswith("LOG_PATH") else target))
    before, external = _tree(isolated_cache), _tree(outside)
    with pytest.raises(SystemExit):
        seed.main()
    assert _tree(isolated_cache) == before
    assert _tree(outside) == external


@pytest.fixture
def seeded_models(monkeypatch):
    monkeypatch.setenv("SCREENER_PERP_MODEL_MODULES", "api.tests.perp.fixture_models")


def test_fixture_outputs_and_repeat(isolated_cache, seeded_models):
    from api.analytics.perp import series, pending, handover
    from api.data import cache
    from api.data.perp import daily_store
    cache.bootstrap_cache_dirs()
    facts = seed.seed_perp()
    before = _tree(isolated_cache / "perp")
    assert seed.seed_perp() == facts
    assert _tree(isolated_cache / "perp") == before
    response = series.build_series_response("BTC", facts["grid_start"], facts["grid_end"])
    assert len(response.grid_dates) == 730
    lines = {(s.venue, s.id): s for s in response.series}
    premium = lines["Binance", "premium"]
    assert [p.date for p in premium.points if p.missing] == facts["gap"]["dates"]
    assert premium.points[-1].value == 0.02
    oi = lines["Bybit", "open_interest"].points
    assert response.history_from == facts["grid_start"]
    assert oi[0].value == oi[5].value == 80.0
    assert oi[4].missing and oi[6].missing
    assert oi[5].gap_before
    assert lines["Binance", "open_interest"].status == "stale"
    assert lines["Binance", "long_short_accounts"].status == "unavailable"
    assert lines["Binance", "funding"].points[-1].value == pytest.approx(0.0003)
    assert lines["Bybit", "funding"].points[-1].value == pytest.approx(0.0006)
    assert series.build_markers_response("BTC", "Binance", "premium", "percentile_high",
                                         facts["grid_start"], facts["grid_end"]).dates == [facts["closed_through"]]
    models = pending.build_models_response().models
    assert [m.suggestion.reading for m in models] == ["mora", "tavi"]
    assert all(m.state == "pending" and not m.approved and m.last_confirmed is None for m in models)
    assert handover.build_handover()["entries"] == []
    for sample in facts["readout_samples"]:
        import datetime as dt
        row = daily_store.read_daily(sample["venue"], "BTC", sample["series_id"]).rows[
            dt.date.fromisoformat(sample["date"])]
        assert row.number == sample["value"]


def test_empty_models_fail_closed(isolated_cache):
    with pytest.raises(SystemExit, match="two"):
        seed.seed_perp()


def test_interrupted_bootstrap_reruns(isolated_cache, monkeypatch, seeded_models):
    from api.data import cache
    original = cache.write_ohlcv
    def interrupted(*args, **kwargs):
        raise RuntimeError("stopped after bootstrap")
    monkeypatch.setattr(cache, "write_ohlcv", interrupted)
    with pytest.raises(RuntimeError, match="stopped"):
        seed.main()
    assert (isolated_cache / "perp" / seed.SEED_MARKER).is_file()
    monkeypatch.setattr(cache, "write_ohlcv", original)
    # Stop the unrelated fixtures after the existing root wipe and core writes.
    def stop():
        raise RuntimeError("core rebuilt")
    monkeypatch.setattr(seed, "seed_regime", stop)
    with pytest.raises(RuntimeError, match="core rebuilt"):
        seed.main()
    assert cache.ohlcv_path("BTC", "1d").is_file()


def test_clean_repeat_preserves_core_prices_and_manifest(isolated_cache, monkeypatch, seeded_models):
    import json
    import pandas as pd
    from api.data import cache
    # The other feature fixtures are outside this slice; keep their manifest
    # facts visible while exercising the real root wipe, bars and Perp writers.
    for name in ("regime", "narrative", "pairs", "onchain"):
        facts = {"regime": {"gap": {"expected_gap_date": "x"}},
                 "narrative": {"category_ids": [], "gap": {"gap_date": "x"}},
                 "pairs": {"pair_count": 0, "status_counts": {}},
                 "onchain": {"live_ids": [], "designed": {"chain": "x"}}}[name]
        monkeypatch.setattr(seed, f"seed_{name}", lambda facts=facts: facts)
    manifest = isolated_cache.parent / "manifest.json"
    monkeypatch.setattr(seed, "MANIFEST_PATH", manifest)
    monkeypatch.setenv("SCREENER_WATCHLIST_PATH", str(isolated_cache / "watchlist.json"))
    history = isolated_cache / "perp-local" / "confirmations.jsonl"
    monkeypatch.setenv("SCREENER_PERP_LOG_PATH", str(history))
    assert seed.main() == 0
    first = json.loads(manifest.read_text())
    core = {s: cache.ohlcv_path(s, "1d").read_bytes() for s in ("BTC", "ETH")}
    assert seed.seed_perp() == first["perp"]
    assert {s: cache.ohlcv_path(s, "1d").read_bytes() for s in core} == core
    history.parent.mkdir(parents=True, exist_ok=True)
    history.write_bytes(b"synthetic history inside a marked disposable fixture\n")
    assert seed.main() == 0
    assert not history.exists()
    second = json.loads(manifest.read_text())
    assert first["perp"] == second["perp"]
    assert first["btc_signals"] == second["btc_signals"]
    assert first["bars_written"] == second["bars_written"]
    expected, _ = seed._btc_signal_bars(seed._bars("1d", 500, 100.0))
    actual = pd.read_parquet(cache.ohlcv_path("BTC", "1d"))
    assert actual["close"].tolist() == expected["close"].tolist()


def test_selfcheck_rejects_wrong_designed_reading(isolated_cache, monkeypatch, seeded_models):
    from dataclasses import replace
    from api.tests.perp import fixture_models
    monkeypatch.setattr(fixture_models, "MODELS", (
        replace(fixture_models.MODELS[0], calculate=lambda frame: "outside-range"),
        fixture_models.MODELS[1],
    ))
    with pytest.raises(SystemExit, match="selfcheck"):
        seed.seed_perp()


def test_marker_directory_refused_without_changes(isolated_cache):
    perp = isolated_cache / "perp"
    (perp / seed.SEED_MARKER).mkdir(parents=True)
    (perp / "collector.csv").write_bytes(b"irreplaceable")
    before = _tree(isolated_cache)
    with pytest.raises(SystemExit, match="marker file"):
        seed.main()
    assert (perp / seed.SEED_MARKER).is_dir()
    assert _tree(isolated_cache) == before


@pytest.mark.parametrize("protected_kind", ["checkout", "cache", "history"])
def test_guard_refuses_protected_ancestors_without_changes(isolated_cache, monkeypatch, protected_kind):
    from api.data import cache
    # Protected locations are synthetic stand-ins, never real deletion probes.
    checkout = isolated_cache / "checkout"
    default = isolated_cache / "data" / "cache"
    history = default.parent / "local" / "perp"
    for path in (checkout, default, history):
        path.mkdir(parents=True)
        (path / "keep").write_bytes(b"protected")
    monkeypatch.setattr(seed, "_REPO_ROOT", checkout)
    monkeypatch.setattr(cache, "DEFAULT_CACHE_ROOT", default)
    selected = {"checkout": checkout, "cache": default, "history": history}[protected_kind]
    for root in (selected, selected.parent):
        monkeypatch.setenv("SCREENER_CACHE_ROOT", str(root))
        before = _tree(isolated_cache)
        with pytest.raises(SystemExit, match="protected"):
            seed.main()
        assert _tree(isolated_cache) == before


@pytest.mark.parametrize("git_marker", ["directory", "worktree-file"])
def test_guard_refuses_roots_inside_git_trees(isolated_cache, monkeypatch, git_marker):
    marker = isolated_cache / ".git"
    if git_marker == "directory":
        marker.mkdir()
    else:
        marker.write_text("gitdir: synthetic")
    root = isolated_cache / "disposable"
    root.mkdir()
    (root / "keep").write_bytes(b"preserve")
    monkeypatch.setenv("SCREENER_CACHE_ROOT", str(root))
    before = _tree(isolated_cache)
    with pytest.raises(SystemExit, match="Git"):
        seed.main()
    assert _tree(isolated_cache) == before


@pytest.mark.parametrize("kind", ["symlink", "junction"])
@pytest.mark.parametrize("linked_component", ["root", "ancestor"])
def test_guard_refuses_raw_cache_links(isolated_cache, tmp_path_factory, monkeypatch, kind, linked_component):
    import os
    import subprocess
    target = tmp_path_factory.mktemp("cache-link-target")
    (target / "keep").write_bytes(b"outside")
    (target / "child").mkdir()
    (target / "child" / "keep").write_bytes(b"child")
    link = isolated_cache / "linked"
    if kind == "junction":
        if os.name != "nt":
            pytest.skip("Windows directory junctions unavailable")
        result = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)],
                                capture_output=True, text=True)
        if result.returncode:
            pytest.skip(f"directory junction creation unavailable: {result.stderr}")
    else:
        try:
            link.symlink_to(target, target_is_directory=True)
        except OSError as exc:
            pytest.skip(f"directory symlink creation unavailable: {exc}")
    raw = link if linked_component == "root" else link / "child"
    monkeypatch.setenv("SCREENER_CACHE_ROOT", str(raw))
    before, outside = _tree(isolated_cache), _tree(target)
    with pytest.raises(SystemExit, match="unsafe cache-root"):
        seed.main()
    assert _tree(isolated_cache) == before
    assert _tree(target) == outside


@pytest.mark.parametrize("filename", [
    "confirmations.jsonl", "confirmations.damaged-2026-11-21.jsonl",
])
def test_unmarked_contained_confirmation_history_is_not_disposable(isolated_cache, monkeypatch, filename):
    log = isolated_cache / "perp-local" / "confirmations.jsonl"
    log.parent.mkdir()
    log.with_name(filename).write_bytes(b"irreplaceable synthetic owner history\n")
    monkeypatch.setenv("SCREENER_PERP_LOG_PATH", str(log))
    (isolated_cache / "unrelated.txt").write_bytes(b"keep")
    before = _tree(isolated_cache)

    with pytest.raises(SystemExit) as exit_info:
        seed._refuse_unmarked_perp_data(isolated_cache)

    assert exit_info.value.code not in (0, None)
    assert _tree(isolated_cache) == before
