"""A hand-run with SCREENER_DATA_ROOT but no SCREENER_CACHE_ROOT must refuse, not split its writes (21-12-26)."""

from __future__ import annotations

import pytest

from api.data import cache


@pytest.fixture
def default_cache_root(monkeypatch):
    monkeypatch.setattr(cache, "CACHE_ROOT", cache.DEFAULT_CACHE_ROOT)
    monkeypatch.delenv("SCREENER_CACHE_ROOT", raising=False)
    monkeypatch.delenv("SCREENER_DATA_ROOT", raising=False)


def test_only_data_root_is_a_split_and_refuses(default_cache_root, monkeypatch, tmp_path):
    monkeypatch.setenv("SCREENER_DATA_ROOT", str(tmp_path / "data"))
    assert cache.split_roots()
    with pytest.raises(SystemExit) as caught:
        cache.require_single_root()
    assert "SCREENER_CACHE_ROOT" in str(caught.value) and str(caught.value).startswith("REFUSING")


@pytest.mark.parametrize("env", [{}, {"SCREENER_CACHE_ROOT": "x"}, {"SCREENER_DATA_ROOT": "d", "SCREENER_CACHE_ROOT": "c"}])
def test_consistent_settings_pass(default_cache_root, monkeypatch, env):
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    assert not cache.split_roots()
    cache.require_single_root()


def test_redirected_cache_root_is_not_a_split(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "CACHE_ROOT", tmp_path / "cache")
    monkeypatch.delenv("SCREENER_CACHE_ROOT", raising=False)
    monkeypatch.setenv("SCREENER_DATA_ROOT", str(tmp_path))
    assert not cache.split_roots()


@pytest.mark.parametrize("module, argv", [
    ("api.scripts.backfill_oi_archive", ["--dry-run"]),
    ("api.scripts.refresh_attention", ["--dry-run"]),
    ("api.scripts.propose_list_change", ["--initial", "youtube"]),
])
def test_hand_run_writer_scripts_refuse_a_split(default_cache_root, monkeypatch, tmp_path, module, argv):
    import importlib
    monkeypatch.setenv("SCREENER_DATA_ROOT", str(tmp_path / "data"))
    mod = importlib.import_module(module)
    with pytest.raises(SystemExit) as caught:
        mod.main(argv)
    assert str(caught.value) == cache.SPLIT_ROOT_ERROR
    assert caught.value.code != 2   # 2 means "no series is ok yet" for refresh_attention (deploy/README)


def test_a_whitespace_only_root_counts_as_unset(default_cache_root, monkeypatch):
    monkeypatch.setenv("SCREENER_DATA_ROOT", "   ")
    monkeypatch.delenv("SCREENER_CACHE_ROOT", raising=False)
    assert cache.split_roots() is False
    monkeypatch.setenv("SCREENER_DATA_ROOT", "C:/data")
    monkeypatch.setenv("SCREENER_CACHE_ROOT", "  ")
    assert cache.split_roots() is True
