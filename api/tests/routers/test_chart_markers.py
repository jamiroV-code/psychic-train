"""Exercise actual ASGI body bounds and structured marker authority errors."""
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.routers.chart_markers import router


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SCREENER_CHART_MARKERS_PATH", str(tmp_path / "markers.json"))
    app = FastAPI()
    app.include_router(router)
    with TestClient(app) as value:
        yield value


def body(**changes):
    return {"revision": 0, "wall_time": "2026-11-27T12:00:00.123", "zone": "UTC", **changes}


def test_crud_conflict_and_targeted_delete(client):
    assert client.get("/api/chart-markers").json() == {"revision": 0, "markers": []}
    first = client.post("/api/chart-markers", json=body(label="<plain>🙂")).json()
    assert first["revision"] == 1
    assert first["markers"][0]["label"] == "<plain>🙂"
    stale = client.delete("/api/chart-markers/unknown?revision=0")
    assert stale.status_code == 409
    assert stale.json()["detail"]["current"] == first
    missing = client.delete("/api/chart-markers/unknown?revision=1")
    assert missing.status_code == 404
    marker_id = first["markers"][0]["id"]
    assert client.delete(f"/api/chart-markers/{marker_id}?revision=1").json() == {"revision": 2, "markers": []}


@pytest.mark.parametrize("revision", [True, -1, 0.0, "0", None])
def test_strict_revision(client, revision):
    assert client.post("/api/chart-markers", json=body(revision=revision)).status_code == 422
    assert client.get("/api/chart-markers").json()["revision"] == 0


@pytest.mark.parametrize("query", ["00", "+0", "-0", "1.0", "true", "9007199254740992", "0&revision=0"])
def test_canonical_delete_revision(client, query):
    assert client.delete(f"/api/chart-markers/unknown?revision={query}").status_code == 422


def test_bounds_actual_bytes_and_extras(client):
    accepted = body(label="🙂" * 128)
    assert client.post("/api/chart-markers", json=accepted).status_code == 200
    assert client.post("/api/chart-markers", json=body(revision=1, label="🙂" * 129)).status_code == 422
    assert client.post("/api/chart-markers", json=body(revision=1, extra="no")).status_code == 422
    raw = json.dumps(body(revision=1), ensure_ascii=False).encode("utf-8")
    exact = raw + b" " * (4096 - len(raw))
    assert client.post("/api/chart-markers", content=exact).status_code == 200
    before = client.get("/api/chart-markers").json()
    for raw in (exact + b" ", json.dumps(body(extra="🙂" * 1100), ensure_ascii=False).encode("utf-8")):
        response = client.post("/api/chart-markers", content=raw, headers={"Content-Length": "1"})
        assert response.status_code == 413
    assert client.get("/api/chart-markers").json() == before


def test_chunked_oversize_and_malformed(client):
    def chunks():
        yield b" " * 2048
        yield b" " * 2049
    assert client.post("/api/chart-markers", content=chunks()).status_code == 413
    for raw in (b"{", b"null", b"[]", b"\xff"):
        assert client.post("/api/chart-markers", content=raw).status_code == 422


def test_structured_fold_gap_and_corruption(client, tmp_path):
    ambiguous = client.post("/api/chart-markers", json=body(wall_time="2026-10-25T02:30", zone="Europe/Brussels"))
    assert ambiguous.status_code == 422
    assert ambiguous.json()["detail"]["code"] == "ambiguous-local-time"
    assert len(ambiguous.json()["detail"]["choices"]) == 2
    gap = client.post("/api/chart-markers", json=body(wall_time="2026-03-29T02:30", zone="Europe/Brussels"))
    assert gap.json()["detail"]["code"] == "nonexistent-local-time"
    path = tmp_path / "markers.json"
    path.write_bytes(b"corrupt")
    response = client.get("/api/chart-markers")
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "storage-unavailable"
    assert path.read_bytes() == b"corrupt"


def test_actual_app_mounts_marker_resource_and_persists_authority(tmp_path, monkeypatch):
    from api.main import app
    path = tmp_path / "global-markers.json"
    monkeypatch.setenv("SCREENER_CHART_MARKERS_PATH", str(path))
    monkeypatch.setenv("SCREENER_REFRESH_WORKER", "0")
    with TestClient(app) as actual:
        assert actual.get("/api/chart-markers").json() == {"revision": 0, "markers": []}
        response = actual.post("/api/chart-markers", json=body(label="actual app"))
        assert response.status_code == 200
        authority = response.json()
        assert authority["markers"][0]["timestamp"] == "2026-11-27T12:00:00.123Z"
        assert path.exists()
        assert actual.get("/api/chart-markers").json() == authority
        removed = actual.delete(f"/api/chart-markers/{authority['markers'][0]['id']}?revision=1")
        assert removed.json() == {"revision": 2, "markers": []}
