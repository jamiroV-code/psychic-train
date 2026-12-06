"""Secure filesystem rights and ordinary operating-system error contracts."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from api.data.perp import securefs


def test_safe_root_append_handle_flushes_and_stays_append_only(tmp_path):
    root = tmp_path
    target = root / "append.log"
    target.write_bytes(b"existing\n")

    with securefs.open_file(target, "ab", root=root) as stream:
        stream.seek(0)
        stream.write(b"appended\n")
        stream.flush()
        os.fsync(stream.fileno())

    assert target.read_bytes() == b"existing\nappended\n"


def test_replace_preserves_os_permission_error(tmp_path, monkeypatch):
    root = tmp_path
    source = root / "source.tmp"
    target = root / "target"
    source.write_bytes(b"new")
    target.write_bytes(b"old")

    def denied(*_args):
        raise PermissionError("sharing violation")

    monkeypatch.setattr(securefs.os, "replace", denied)
    with pytest.raises(PermissionError, match="sharing violation"):
        securefs.replace(source, target, root=root)


def test_unlink_preserves_os_permission_error(tmp_path, monkeypatch):
    root = tmp_path
    target = root / "lock"
    target.write_bytes(b"owned")

    def denied(*_args, **_kwargs):
        raise PermissionError("sharing violation")

    monkeypatch.setattr(Path, "unlink", denied)
    with pytest.raises(PermissionError, match="sharing violation"):
        securefs.unlink(target, root=root)
