"""Durable marker authority: rejection must never rewrite user state."""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import pytest

from api.data import chart_markers as store
from api.models.chart_markers import ChartMarkerCreate


def create(revision=0, **kwargs):
    return ChartMarkerCreate(revision=revision, wall_time="2026-11-27T12:00:00.123", zone="UTC", **kwargs)


def test_missing_and_last_delete(tmp_path):
    path = tmp_path / "markers.json"
    assert store.read_chart_markers(path).model_dump() == {"revision": 0, "markers": []}
    assert not path.exists()
    first = store.create_chart_marker(create(label="🙂" * 128), path)
    assert first.markers[0].timestamp == "2026-11-27T12:00:00.123Z"
    empty = store.remove_chart_marker(first.markers[0].id, 1, path)
    assert empty.revision == 2 and empty.markers == []
    assert store.read_chart_markers(path) == empty


def test_fold_gap_and_precision():
    with pytest.raises(store.MarkerError) as ambiguous:
        store.resolve_timestamp(ChartMarkerCreate(revision=0, wall_time="2026-10-25T02:30", zone="Europe/Brussels"))
    assert ambiguous.value.code == "ambiguous-local-time"
    assert [c["timestamp"] for c in ambiguous.value.choices] == ["2026-10-25T00:30:00.000Z", "2026-10-25T01:30:00.000Z"]
    for fold in (0, 1):
        assert store.resolve_timestamp(ChartMarkerCreate(revision=0, wall_time="2026-10-25T02:30", zone="Europe/Brussels", fold=fold)) == ambiguous.value.choices[fold]["timestamp"]
    with pytest.raises(store.MarkerError, match="does not exist"):
        store.resolve_timestamp(ChartMarkerCreate(revision=0, wall_time="2026-03-29T02:30", zone="Europe/Brussels"))
    with pytest.raises(ValueError):
        ChartMarkerCreate(revision=0, wall_time="2026-01-01T00:00:00.0001", zone="UTC")


def test_stale_before_missing_id_and_failed_replace(tmp_path, monkeypatch):
    path = tmp_path / "markers.json"
    first = store.create_chart_marker(create(), path)
    before = path.read_bytes()
    unrelated = tmp_path / ".markers.json.owner.tmp"
    unrelated.write_bytes(b"unrelated retained state")
    with pytest.raises(store.MarkerError) as stale:
        store.remove_chart_marker("missing", 0, path)
    assert stale.value.code == "revision-conflict" and stale.value.current == first
    def fail(*args):
        raise OSError("disk full")
    monkeypatch.setattr(store.os, "replace", fail)
    with pytest.raises(store.MarkerError) as failure:
        store.create_chart_marker(create(1), path)
    assert failure.value.code == "storage-unavailable"
    assert path.read_bytes() == before
    assert store.read_chart_markers(path) == first
    assert unrelated.read_bytes() == b"unrelated retained state"
    assert set(tmp_path.iterdir()) == {path, unrelated}


def test_failed_flush_cleans_only_owned_temporary(tmp_path, monkeypatch):
    path = tmp_path / "markers.json"
    first = store.create_chart_marker(create(), path)
    before = path.read_bytes()
    unrelated = tmp_path / ".markers.json.owner.tmp"
    unrelated.write_bytes(b"keep")
    def fail(*args):
        raise OSError("fsync failed")
    monkeypatch.setattr(store.os, "fsync", fail)
    with pytest.raises(store.MarkerError) as failure:
        store.create_chart_marker(create(1), path)
    assert failure.value.code == "storage-unavailable"
    assert path.read_bytes() == before
    assert store.read_chart_markers(path) == first
    assert unrelated.read_bytes() == b"keep"
    assert set(tmp_path.iterdir()) == {path, unrelated}


def test_corruption_is_never_recovered(tmp_path):
    path = tmp_path / "markers.json"
    for raw in (b"{", b'{"version":2,"revision":0,"markers":[]}', b'{"version":1,"revision":true,"markers":[]}'):
        path.write_bytes(raw)
        with pytest.raises(store.MarkerError):
            store.create_chart_marker(create(), path)
        assert path.read_bytes() == raw


def test_final_slot_race_and_explicit_deletion(tmp_path):
    path = tmp_path / "markers.json"
    for revision in range(127):
        store.create_chart_marker(create(revision), path)
    def submit(_):
        try:
            return store.create_chart_marker(create(127), path)
        except store.MarkerError as exc:
            return exc.code
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(submit, range(2)))
    assert sum(not isinstance(x, str) for x in results) == 1
    assert "revision-conflict" in results
    before = path.read_bytes()
    with pytest.raises(store.MarkerError) as full:
        store.create_chart_marker(create(128), path)
    assert full.value.code == "marker-limit" and path.read_bytes() == before
    authority = store.read_chart_markers(path)
    store.remove_chart_marker(authority.markers[0].id, 128, path)
    assert len(store.create_chart_marker(create(129), path).markers) == 128


def test_fresh_process_reads_identical_authority(tmp_path):
    path = tmp_path / "markers.json"
    authority = store.create_chart_marker(create(label="persist"), path)
    env = dict(os.environ, SCREENER_CHART_MARKERS_PATH=str(path))
    output = subprocess.check_output([sys.executable, "-c", "from fastapi import FastAPI; from fastapi.testclient import TestClient; from api.routers.chart_markers import router; app=FastAPI(); app.include_router(router); client=TestClient(app); response=client.get('/api/chart-markers'); response.raise_for_status(); print(response.text)"], env=env, text=True)
    assert authority.model_validate_json(output) == authority
