"""F30 (E-1 #5) guard: E2E seeding and serving must be byte-identical across wall-clock instants.

Discovers every GET route without a path parameter from `app.openapi()`, excludes only the
explicitly documented `EXCLUDED_GET_ROUTES` (routes that require query parameters or return
binary downloads), seeds and queries two independent `comparison_e2e` instances and two
independent non-cycle `collector_status_e2e` instances at different real wall-clock instants,
and asserts:
  1. Every non-listed field (outside `e2e_determinism_ignored_fields.json`, which permits ONLY
     the 3 Step Q spec L534 field kinds: pid, log file size, file write timestamps/mtimes) is
     byte-identical across the two runs.
  2. No response leaks the real current UTC date (`datetime.now(UTC).date().isoformat()` when
     different from `E2E_EPOCH`'s date `2026-11-27`).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
ALLOWLIST_PATH = Path(__file__).with_name("e2e_determinism_ignored_fields.json")
ALLOWED_KINDS = {"pid", "log_file_size", "file_write_timestamp"}
E2E_EPOCH_DATE = "2026-11-27"

# Explicit allowlist of GET routes without path parameters that cannot be queried bare for JSON 200.
# Every entry must exist in `app.openapi()` and state a non-empty reason; any new GET route without
# path parameters is automatically tested unless explicitly listed here.
EXCLUDED_GET_ROUTES: dict[str, str] = {
    "/api/narrative/discovery/history": "requires exactly one of query parameters: symbol or category",
    "/api/narrative/discovery/price": "requires query parameter: symbol",
    "/api/pair-trading/evidence": "requires query parameters: long, short",
    "/api/pair-trading/export": "requires query parameter: view (returns binary zip)",
    "/api/pair-trading/identity": "requires query parameter: symbol",
    "/api/pair-trading/pair": "requires query parameters: long, short",
    "/api/pair-trading/pair/activity": "requires query parameters: long, short",
    "/api/pair-trading/pair/context": "requires query parameters: long, short",
    "/api/pair-trading/screen/co-movement/grid": "requires query parameter: symbol",
    "/api/pair-trading/screen/events": "requires query parameters: start, end",
    "/api/pair-trading/screen/pairs": "requires query parameter: set",
    "/api/war-room/flows": "requires query parameters: series, window",
    "/api/pair-trading/supply/evidence": "requires query parameter: coin",
    "/api/pair-trading/supply/unlocks": "requires query parameter: coin",
    "/api/pair-trading/supply/unlocks/revisions": "requires query parameter: coin",
    "/api/pair-trading/timeline/context": "requires query parameters: channels, tf, tile",
    "/api/pair-trading/timeline/events": "requires query parameter: ids",
    "/api/pair-trading/timeline/export": "returns binary zip download (non-JSON; zip headers embed timestamps)",
    "/api/perp/markers": "requires query parameters: symbol, venue, series_id, rule",
    "/api/perp/series": "requires query parameter: symbol",
    "/api/symbols/suggest": "requires query parameter: kind",
}

B2_ENDPOINTS = (
    "/api/narrative/sources",
    "/api/health",
)


def load_ignored_fields() -> set[str]:
    doc = json.loads(ALLOWLIST_PATH.read_text(encoding="utf-8"))
    kinds = {entry["kind"] for entry in doc["kinds"]}
    assert kinds == ALLOWED_KINDS, f"allowlist kinds drifted: {kinds} != {ALLOWED_KINDS}"
    fields: set[str] = set()
    for entry in doc["kinds"]:
        for name in entry["fields"]:
            assert isinstance(name, str) and name.strip()
            fields.add(name)
    return fields


def discover_comparison_get_routes() -> list[str]:
    from api.main import app

    schema = app.openapi()
    all_no_path_param_gets = sorted(
        path
        for path, methods in schema["paths"].items()
        if "get" in methods and "{" not in path
    )
    all_set = set(all_no_path_param_gets)
    for route, reason in EXCLUDED_GET_ROUTES.items():
        assert route in all_set, f"stale EXCLUDED_GET_ROUTES entry: {route}"
        assert isinstance(reason, str) and reason.strip(), f"empty reason for {route}"
    return [r for r in all_no_path_param_gets if r not in EXCLUDED_GET_ROUTES]


def strip_ignored(value, ignored: set[str]):
    if isinstance(value, dict):
        return {k: strip_ignored(v, ignored) for k, v in value.items() if k not in ignored}
    if isinstance(value, list):
        return [strip_ignored(item, ignored) for item in value]
    return value


def assert_no_real_date_leak(payload: dict, ignored: set[str], real_today: str | None = None) -> None:
    today = real_today or datetime.now(timezone.utc).date().isoformat()
    if today == E2E_EPOCH_DATE:
        return
    cleaned = strip_ignored(payload, ignored)
    for ep, body in cleaned.items():
        serialized = json.dumps(body, sort_keys=True, separators=(",", ":"))
        assert today not in serialized, (
            f"real current UTC date {today!r} leaked into frozen E2E response for {ep}: "
            f"{serialized[:600]}"
        )


def assert_deterministic_payloads(
    first: dict, second: dict, ignored: set[str], real_today: str | None = None
) -> None:
    assert set(first.keys()) == set(second.keys()), f"route sets differed: {set(first) ^ set(second)}"
    for ep in sorted(first.keys()):
        a = json.dumps(strip_ignored(first[ep], ignored), sort_keys=True, separators=(",", ":"))
        b = json.dumps(strip_ignored(second[ep], ignored), sort_keys=True, separators=(",", ":"))
        assert a == b, f"non-deterministic E2E response on {ep} outside ignored fields:\nrun1={a[:1200]}\nrun2={b[:1200]}"
    assert_no_real_date_leak(first, ignored, real_today=real_today)
    assert_no_real_date_leak(second, ignored, real_today=real_today)


def _run_py(code: str, env: dict[str, str]) -> str:
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(
            f"subprocess failed (rc={proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc.stdout


def _comparison_env(root: Path) -> dict[str, str]:
    root.mkdir(parents=True, exist_ok=True)
    data_root = root / "data-root"
    data_root.mkdir(parents=True, exist_ok=True)
    base_env = {
        **os.environ,
        "COMPARISON_E2E": "1",
        "E2E_CACHE_ROOT": str(root),
        "SCREENER_CACHE_ROOT": str(root),
        "SCREENER_DATA_ROOT": str(data_root),
    }
    base_env.pop("D18_E2E", None)
    base_env.pop("B2_E2E", None)
    base_env.pop("CYCLE_E2E_ROOT", None)
    cfg = json.loads(
        _run_py(
            "import sys; sys.argv=['comparison_e2e','config']; import runpy; "
            "runpy.run_module('api.tests.comparison_e2e', run_name='__main__')",
            base_env,
        )
    )
    return {**base_env, **{k: str(v) for k, v in cfg.items()}}


def _seed_and_query_comparison(root: Path, routes: list[str]) -> dict:
    env = _comparison_env(root)
    _run_py(
        "from api.tests import comparison_e2e; comparison_e2e.seed()",
        env,
    )
    query_script = f"""
import asyncio, json
from urllib.parse import urlsplit
from api.tests import comparison_e2e

async def asgi_get(app, url):
    parts = urlsplit(url)
    scope = {{
        "type": "http", "asgi": {{"version": "3.0"}}, "http_version": "1.1",
        "method": "GET", "scheme": "http", "path": parts.path,
        "raw_path": parts.path.encode(), "query_string": parts.query.encode(),
        "headers": [(b"host", b"127.0.0.1")], "client": ("127.0.0.1", 0), "server": ("127.0.0.1", 8003),
    }}
    status = 0
    chunks = []
    async def receive():
        return {{"type": "http.request", "body": b"", "more_body": False}}
    async def send(msg):
        nonlocal status
        if msg["type"] == "http.response.start":
            status = msg["status"]
        elif msg["type"] == "http.response.body":
            chunks.append(msg.get("body", b""))
    await app(scope, receive, send)
    return status, b"".join(chunks).decode("utf-8")

traveler = comparison_e2e.prepare_server()
try:
    from api.main import app
    async def run_all():
        out = {{}}
        for ep in {routes!r}:
            st, body = await asgi_get(app, ep)
            assert st == 200, (ep, st, body[:300])
            out[ep] = json.loads(body)
        return out
    print(json.dumps(asyncio.run(run_all())))
finally:
    if traveler is not None:
        traveler.stop()
"""
    return json.loads(_run_py(query_script, env))


def _seed_and_query_b2(root: Path) -> dict:
    root.mkdir(parents=True, exist_ok=True)
    env = {
        **os.environ,
        "B2_E2E": "1",
        "E2E_CACHE_ROOT": str(root),
        "SCREENER_CACHE_ROOT": str(root),
    }
    env.pop("COMPARISON_E2E", None)
    env.pop("D18_E2E", None)
    env.pop("CYCLE_E2E_ROOT", None)
    _run_py(
        "from api.tests import collector_status_e2e; collector_status_e2e.seed()",
        env,
    )
    query_script = f"""
import asyncio, json
from urllib.parse import urlsplit
from api.tests import collector_status_e2e

async def asgi_get(app, url):
    parts = urlsplit(url)
    scope = {{
        "type": "http", "asgi": {{"version": "3.0"}}, "http_version": "1.1",
        "method": "GET", "scheme": "http", "path": parts.path,
        "raw_path": parts.path.encode(), "query_string": parts.query.encode(),
        "headers": [(b"host", b"127.0.0.1")], "client": ("127.0.0.1", 0), "server": ("127.0.0.1", 8005),
    }}
    status = 0
    chunks = []
    async def receive():
        return {{"type": "http.request", "body": b"", "more_body": False}}
    async def send(msg):
        nonlocal status
        if msg["type"] == "http.response.start":
            status = msg["status"]
        elif msg["type"] == "http.response.body":
            chunks.append(msg.get("body", b""))
    await app(scope, receive, send)
    return status, b"".join(chunks).decode("utf-8")

traveler = collector_status_e2e.prepare_server()
try:
    from api.main import app
    async def run_all():
        out = {{}}
        for ep in {B2_ENDPOINTS!r}:
            st, body = await asgi_get(app, ep)
            assert st == 200, (ep, st, body[:300])
            out[ep] = json.loads(body)
        return out
    print(json.dumps(asyncio.run(run_all())))
finally:
    if traveler is not None:
        traveler.stop()
"""
    return json.loads(_run_py(query_script, env))


def test_ignored_fields_allowlist_and_planted_drift():
    ignored = load_ignored_fields()
    # Allowed pid/mtime differences pass
    assert_deterministic_payloads(
        {"/api/health": {"pid": 1001, "mtime": 1.0, "epoch": "2026-11-27T17:30:00Z"}},
        {"/api/health": {"pid": 2002, "mtime": 2.0, "epoch": "2026-11-27T17:30:00Z"}},
        ignored,
        real_today="2026-12-26",
    )
    # Planted unlisted changing field MUST fail
    with pytest.raises(AssertionError, match="non-deterministic E2E response"):
        assert_deterministic_payloads(
            {"/api/health": {"epoch": "2026-11-27T17:30:00Z", "unexpected_now": "2026-11-27T17:30:01Z"}},
            {"/api/health": {"epoch": "2026-11-27T17:30:00Z", "unexpected_now": "2026-11-27T17:30:02Z"}},
            ignored,
            real_today="2026-12-26",
        )
    # Planted real-today date leak MUST fail even when identical across both runs
    with pytest.raises(AssertionError, match="real current UTC date"):
        assert_deterministic_payloads(
            {"/api/health": {"day": "2026-12-26"}},
            {"/api/health": {"day": "2026-12-26"}},
            ignored,
            real_today="2026-12-26",
        )


def test_openapi_get_route_coverage():
    routes = discover_comparison_get_routes()
    assert "/api/system/status" in routes
    assert len(routes) >= 50


def test_b2_non_cycle_seed_and_serve_are_deterministic(tmp_path: Path):
    ignored = load_ignored_fields()
    first = _seed_and_query_b2(tmp_path / "b2_run1")
    time.sleep(1.1)
    second = _seed_and_query_b2(tmp_path / "b2_run2")
    assert_deterministic_payloads(first, second, ignored)


def test_comparison_seed_and_serve_are_deterministic():
    ignored = load_ignored_fields()
    routes = discover_comparison_get_routes()
    tmp_base = Path(tempfile.gettempdir())
    root1 = tmp_base / f"comparison-e2e-det1-{uuid.uuid4().hex[:8]}"
    root2 = tmp_base / f"comparison-e2e-det2-{uuid.uuid4().hex[:8]}"
    try:
        first = _seed_and_query_comparison(root1, routes)
        time.sleep(1.1)
        second = _seed_and_query_comparison(root2, routes)
        assert_deterministic_payloads(first, second, ignored)
    finally:
        shutil.rmtree(root1, ignore_errors=True)
        shutil.rmtree(root2, ignore_errors=True)
