"""Perp path resolution (call-time root) and synthetic fixture shape."""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path
import pytest

from api.data import cache
from api.data.perp import paths, securefs

FIXTURE = Path(__file__).parent / "fixtures" / "hl_snapshot.json"


def test_perp_root_follows_env_at_call_time(tmp_path, monkeypatch):
    root = tmp_path / "elsewhere"
    root.mkdir()
    sentinel = root / "sentinel.json"
    sentinel.write_bytes(b"external sentinel\n")
    monkeypatch.setenv("SCREENER_PERP_ROOT", str(root))
    assert paths.perp_root() == root
    assert sentinel.read_bytes() == b"external sentinel\n"


def test_perp_root_defaults_under_cache_root(tmp_path, monkeypatch):
    monkeypatch.delenv("SCREENER_PERP_ROOT", raising=False)
    monkeypatch.setattr(cache, "CACHE_ROOT", tmp_path)
    assert paths.perp_root() == tmp_path / "perp"


def test_perp_root_accepts_canonical_checkout_cache_default(monkeypatch):
    monkeypatch.delenv("SCREENER_PERP_ROOT", raising=False)
    monkeypatch.delenv("SCREENER_DATA_ROOT", raising=False)
    monkeypatch.delenv("SCREENER_CACHE_ROOT", raising=False)
    monkeypatch.setattr(cache, "CACHE_ROOT", cache.DEFAULT_CACHE_ROOT)
    assert paths.perp_root() == cache.DEFAULT_CACHE_ROOT / "perp"


def test_perp_root_rejects_arbitrary_in_checkout_override_without_changes(
    tmp_path, monkeypatch,
):
    checkout = Path(paths.__file__).resolve().parents[3]
    root = checkout / "api" / "tests" / "perp" / ".rejected-root"
    outside = tmp_path / "outside.json"
    outside.write_bytes(b"outside sentinel\n")
    outside_before = outside.read_bytes()
    monkeypatch.setenv("SCREENER_PERP_ROOT", str(root))

    with pytest.raises(ValueError, match="inside repository checkout"):
        paths.perp_root()

    assert not root.exists()
    assert outside.read_bytes() == outside_before


def test_hl_snapshot_path_is_coin_and_month_scoped(tmp_path, monkeypatch):
    monkeypatch.setenv("SCREENER_PERP_ROOT", str(tmp_path))
    assert paths.hl_snapshot_path("btc", "2026-01") == tmp_path / "hl_snapshot" / "BTC" / "2026-01.jsonl"


def test_fixture_is_synthetic_list_of_two_with_btc_and_eth():
    wrapper = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert wrapper["_synthetic"] is True
    for key in ("response", "response_eth_null"):
        meta, contexts = wrapper[key]
        names = [a["name"] for a in meta["universe"]]
        assert names.index("BTC") == 1 and names.index("ETH") == 2
        assert len(contexts) == len(names)
    eth_null = wrapper["response_eth_null"][1][2]
    assert eth_null["premium"] is None and eth_null["midPx"] is None and eth_null["impactPxs"] is None


def test_root_confined_atomic_write_cleans_temp_after_interruption(tmp_path, monkeypatch):
    root = Path(tempfile.mkdtemp(prefix="perp-", dir=tmp_path))
    target_dir = root / "sidecars"
    target_dir.mkdir()
    target = target_dir / "run.json"
    outside = tmp_path / "outside.json"
    outside.write_bytes(b"outside sentinel\n")
    securefs.atomic_write_bytes(target, b"original\n", root=root)
    before = target.read_bytes()
    outside_before = outside.read_bytes()

    def interrupt(_fd):
        raise OSError("injected fsync failure")

    monkeypatch.setattr(securefs.os, "fsync", interrupt)
    with pytest.raises(OSError):
        securefs.atomic_write_bytes(target, b"replacement\n", root=root)

    assert target.read_bytes() == before
    assert outside.read_bytes() == outside_before
    assert list(target_dir.glob(f".{target.name}.*.tmp")) == []


@pytest.mark.parametrize("link_at_root", [True, False])
def test_path_operations_reject_root_and_intermediate_symlinks_without_outside_change(
    tmp_path, link_at_root,
):
    outside = tmp_path / "outside"
    outside.mkdir()
    sentinel = outside / "state.json"
    sentinel.write_bytes(b"outside sentinel\n")
    root = tmp_path / "perp"
    try:
        if link_at_root:
            root.symlink_to(outside, target_is_directory=True)
            target = root / sentinel.name
        else:
            root.mkdir()
            (root / "linked").symlink_to(outside, target_is_directory=True)
            target = root / "linked" / sentinel.name
    except (OSError, NotImplementedError):
        pytest.skip("directory symlinks are unavailable")
    temporary = root / "temporary"
    temporary.write_bytes(b"temporary\n")
    before = sentinel.read_bytes()

    with pytest.raises(securefs.PathIntegrityError):
        securefs.open_file(target, "rb", root=root)
    with pytest.raises(securefs.PathIntegrityError):
        securefs.mkdirs(target.parent / "created", root=root)
    with pytest.raises(securefs.PathIntegrityError):
        list(securefs.iterdir(target.parent, root=root))
    with pytest.raises(securefs.PathIntegrityError):
        securefs.replace(temporary, target, root=root)
    with pytest.raises(securefs.PathIntegrityError):
        securefs.unlink(target, root=root)
    with pytest.raises(securefs.PathIntegrityError):
        securefs.atomic_write_bytes(target, b"replacement\n", root=root)

    assert sentinel.read_bytes() == before
    assert temporary.read_bytes() == b"temporary\n"
def test_final_file_symlink_operations_leave_external_target_unchanged(tmp_path):
    root = Path(tempfile.mkdtemp(prefix="perp-", dir=tmp_path))
    outside = tmp_path / "outside"
    outside.mkdir()
    sentinel = outside / "state.json"
    sentinel.write_bytes(b"outside sentinel\n")
    target = root / "state.json"
    try:
        target.symlink_to(sentinel)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"file symlink capability unavailable: {exc}")

    temporary = root / "temporary"
    temporary.write_bytes(b"temporary\n")
    before = sentinel.read_bytes()
    for operation in (
        lambda: securefs.open_file(target, "rb", root=root),
        lambda: securefs.open_file(target, "wb", root=root),
        lambda: securefs.mkdirs(target, root=root),
        lambda: list(securefs.iterdir(root, root=root)),
        lambda: securefs.replace(temporary, target, root=root),
        lambda: securefs.unlink(target, root=root),
        lambda: securefs.atomic_write_bytes(target, b"replacement\n", root=root),
    ):
        with pytest.raises(securefs.PathIntegrityError):
            operation()

    assert sentinel.read_bytes() == before
    assert sorted(path.name for path in outside.iterdir()) == ["state.json"]
    assert temporary.read_bytes() == b"temporary\n"


@pytest.mark.skipif(os.name != "nt", reason="Windows junction capability applies only on Windows")
def test_windows_junction_operations_leave_external_target_unchanged(tmp_path):
    root = Path(tempfile.mkdtemp(prefix="perp-", dir=tmp_path))
    outside = tmp_path / "outside"
    outside.mkdir()
    sentinel = outside / "state.json"
    sentinel.write_bytes(b"outside sentinel\n")
    junction = root / "linked"
    result = subprocess.run(
        ["cmd.exe", "/c", "mklink", "/J", os.fspath(junction), os.fspath(outside)],
        capture_output=True, text=True, check=False,
    )
    if result.returncode:
        reason = (result.stderr or result.stdout).strip() or f"mklink exited {result.returncode}"
        pytest.skip(f"Windows directory-junction capability unavailable: {reason}")

    target = junction / sentinel.name
    temporary = root / "temporary"
    temporary.write_bytes(b"temporary\n")
    before = sentinel.read_bytes()
    try:
        for operation in (
            lambda: securefs.open_file(target, "rb", root=root),
            lambda: securefs.open_file(target, "wb", root=root),
            lambda: securefs.mkdirs(junction / "created", root=root),
            lambda: list(securefs.iterdir(root, root=root)),
            lambda: securefs.replace(temporary, target, root=root),
            lambda: securefs.unlink(target, root=root),
            lambda: securefs.atomic_write_bytes(target, b"replacement\n", root=root),
        ):
            with pytest.raises(securefs.PathIntegrityError):
                operation()
        assert sentinel.read_bytes() == before
        assert sorted(path.name for path in outside.iterdir()) == ["state.json"]
        assert temporary.read_bytes() == b"temporary\n"
    finally:
        junction.rmdir()
