"""`GET /api/pair-trading/export` (UI spec 8.6, PT-UI-5; UI-40, UI-53): every view and format; registered in the
section router, listed in `UTILITY_ROUTERS`, its manifest model clean under the no-verdict gate; deterministic
bytes and `content_sha256`; `view` and the lakehouse mapping in the manifest."""
from __future__ import annotations

import io
import json
import zipfile
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from api.analytics.pair_trading import pair_scan
from api.main import app
from api.models.pair_trading.export import ExportManifest
from api.routers.pair_trading import export as export_router
from api.routers.pair_trading import timeline as timeline_router
from api.tests.pair_trading import no_verdict as nv
from api.tests.tooling_guards.test_freshness_coverage_guards import UTILITY_ROUTERS

client = TestClient(app)
URL = "/api/pair-trading/export"
NOW = datetime(2026, 11, 16, 23, 0, tzinfo=timezone.utc)
VIEWS = {"screen": {}, "pairs": {"set": "SHIB,PEPE,MNT"}, "co-movement": {"set": "SHIB,PEPE,MNT"},
         "pair": {"long": "SHIB", "short": "PEPE"}, "timeline": {"start": "2026-11-01", "end": "2026-11-15"}}
TABLES = {"screen": ["rows", "distribution"], "pairs": ["pairs"], "co-movement": ["matrix"], "pair": ["context"],
          "timeline": ["bars", "context", "events", "footprints"]}


@pytest.fixture
def api(seeded, monkeypatch):
    monkeypatch.setattr(export_router, "_now", lambda: NOW)
    monkeypatch.setattr(timeline_router, "_now", lambda: NOW)


def _open(content: bytes) -> tuple[list[str], dict, dict[str, bytes]]:
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        names = z.namelist()
        return names, json.loads(z.read("manifest.json")), {n: z.read(n) for n in names if n != "manifest.json"}


@pytest.mark.parametrize("fmt", ["csv", "json", "parquet"])
@pytest.mark.parametrize("view", list(VIEWS))
def test_every_view_and_format_is_a_deterministic_zip_with_its_manifest(api, view, fmt):
    a = client.get(URL, params={"view": view, "format": fmt, **VIEWS[view]})
    assert a.status_code == 200, a.text
    assert a.headers["content-type"] == "application/zip"
    names, man, files = _open(a.content)
    assert names == [f"{t}.{fmt}" for t in TABLES[view]] + ["manifest.json"]
    ExportManifest.model_validate(man)
    assert man.get("view") == (None if view == "timeline" else view)      # /timeline/export stays as frozen
    assert man["lakehouse_mapping"]["note"] and man["content_sha256"] == a.headers["x-content-sha256"]
    b = client.get(URL, params={"view": view, "format": fmt, **VIEWS[view]})
    _, man_b, files_b = _open(b.content)
    assert files == files_b and man["content_sha256"] == man_b["content_sha256"]


def test_the_timeline_view_returns_the_timeline_export_bytes(api):
    params = {"format": "csv", **VIEWS["timeline"]}
    a = client.get(URL, params={"view": "timeline", **params})
    b = client.get("/api/pair-trading/timeline/export", params=params)
    assert _open(a.content)[2] == _open(b.content)[2]


def test_the_timeline_view_follows_the_view_settings(api):
    params = {"format": "csv", **VIEWS["timeline"], "long": "SHIB", "short": "PEPE", "align_by": "known_at",
              "orient": "event_leg_minus_other",
              "scope": "legs", "news": "all", "preset": "24h_72h", "tf": "4h", "hedge": "ols", "z_fit": "prior"}
    a = client.get(URL, params={"view": "timeline", "hash_only": "true", **params})
    b = client.get("/api/pair-trading/timeline/export", params=params)
    assert a.status_code == b.status_code == 200, (a.text[:300], b.text[:300])
    assert a.json()["content_sha256"] == b.headers["X-Content-SHA256"]
    plain = client.get(URL, params={"view": "timeline", "hash_only": "true", "format": "csv", **VIEWS["timeline"],
                                     "long": "SHIB", "short": "PEPE"})
    assert plain.json()["content_sha256"] != a.json()["content_sha256"]


def test_the_pairs_view_exports_every_pair_of_the_set(api, monkeypatch):
    """More pairs than one page: the export carries all n(n-1)/2, sorted by pair. The seeded universe has 8 coins
    (28 pairs), so the page is cut to 5 rows here: six pages, the same path a 30-coin set takes with pages of 100."""
    monkeypatch.setattr(pair_scan, "PAGE_SIZE", 5)
    symbols = sorted({c["symbol"] for c in client.get("/api/pair-trading/universe").json()["coins"]})[:30]
    n = len(symbols)
    assert n * (n - 1) // 2 > 2 * pair_scan.PAGE_SIZE, symbols
    r = client.get(URL, params={"view": "pairs", "format": "json", "set": ",".join(symbols)})
    assert r.status_code == 200, r.text[:300]
    _, man, files = _open(r.content)
    rows = json.loads(files["pairs.json"])
    rows = rows["rows"] if isinstance(rows, dict) else rows
    assert len(rows) == n * (n - 1) // 2 and man["row_counts"]["pairs"] == n * (n - 1) // 2
    keys = [(x["long"], x["short"]) for x in rows]
    assert keys == sorted(keys) and len(set(keys)) == len(keys)


def test_a_pinned_timeline_view_keeps_its_hash_when_the_clock_moves(api, monkeypatch):
    """UI-39: a journal entry's link names its window and `asof`, so "Check again" two days later hashes the same
    data (the server's default range moves with the clock; a pinned one does not)."""
    params = {"view": "timeline", "hash_only": "true", "format": "csv", "long": "SHIB", "short": "PEPE",
              "start": "2026-11-01", "end": "2026-11-15", "asof": "2026-11-16T00:00:00Z"}
    first = client.get(URL, params=params)
    for mod in (export_router, timeline_router):
        monkeypatch.setattr(mod, "_now", lambda: NOW + timedelta(days=2))
    later = client.get(URL, params=params)
    assert first.status_code == later.status_code == 200, (first.text[:200], later.text[:200])
    assert later.json()["content_sha256"] == first.json()["content_sha256"]


@pytest.mark.parametrize("bad", [{"tf": "2h"}, {"hedge": "x"}, {"z_fit": "later"}, {"align_by": "x"}])
def test_the_timeline_view_refuses_unknown_settings(api, bad):
    assert client.get(URL, params={"view": "timeline", **VIEWS["timeline"], **bad}).status_code == 422


@pytest.mark.parametrize("params", [{"view": "pairs"}, {"view": "pair", "long": "SHIB"}, {"view": "nope"},
                                    {"view": "screen", "format": "xlsx"}])
def test_missing_or_bad_parameters_are_422(api, params):
    assert client.get(URL, params=params).status_code == 422


def test_registration_utility_listing_and_gate():
    assert URL in app.openapi()["paths"]                                # main.py unchanged: via the section router
    assert "pair_trading/export.py" in UTILITY_ROUTERS and URL in nv.UTILITY_PATHS
    schemas = nv.schemas_of([ExportManifest])
    assert nv.schema_problems(schemas) == [] and nv.comove_schema_problems(schemas) == []


def test_manifest_values_of_a_seeded_export_are_clean(api):
    r = client.get(URL, params={"view": "co-movement", "format": "json", **VIEWS["co-movement"]})
    _, man, _ = _open(r.content)
    columns = [c for cols in man["columns"].values() for c in cols]
    assert nv.payload_problems(columns, "ExportColumn", nv.schemas_of([ExportManifest])) == []
    assert nv.comove_payload_problems(columns) == []


def test_hash_only_answers_the_content_hash_of_the_same_export(api):
    """UI 8.5 "Check again": the hash the zip's manifest carries, without the zip; it changes when a bar changes."""
    for view, params in (("timeline", VIEWS["timeline"]), ("co-movement", VIEWS["co-movement"])):
        z = client.get(URL, params={"view": view, "format": "csv", **params})
        h = client.get(URL, params={"view": view, "format": "csv", "hash_only": "true", **params})
        assert h.status_code == 200 and h.headers["content-type"].startswith("application/json")
        assert h.json() == {"view": view, "content_sha256": _open(z.content)[1]["content_sha256"]}
