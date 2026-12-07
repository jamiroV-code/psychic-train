"""Test-only shared path contract. No application imports or owner-file mutations."""
from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile

EPOCH = "2026-11-27T17:30:00.000Z"
PATHS = {
    "SCREENER_WATCHLIST_PATH": "watchlist.json",
    "SCREENER_EQUITIES_PATH": "equities.json",
    "SCREENER_CHART_MARKERS_PATH": "chart-markers.json",
    "SCREENER_LAYOUT_PATH": "layout.json",
    "NARRATIVES_PATH": "narratives.json",
    "PAIRS_UNIVERSE_PATH": "pairs-universe.json",
    "E2E_FIXTURE_MANIFEST": "manifest.json",
    "PAIR_TRADING_IDENTITY_PATH": "pair_trading_identity.json",
    "PAIR_TRADING_SOURCES_PATH": "pair_trading_sources.json",
}


def root() -> Path:
    value = Path(os.environ["SCREENER_CACHE_ROOT"]).resolve()
    comparison = os.environ.get("COMPARISON_E2E") == "1"
    d18 = os.environ.get("D18_E2E") == "1"
    if comparison and d18:
        raise RuntimeError("comparison and D18 are mutually exclusive")
    if not comparison and not d18:
        raise RuntimeError("select exactly one offline fixture mode")
    prefix = "comparison-e2e-" if comparison else "d18-e2e-"
    if value.parent != Path(tempfile.gettempdir()).resolve() or not value.name.startswith(prefix) or len(value.name) < len(prefix) + 8:
        raise RuntimeError("fixture requires a unique prefixed directory directly beneath temp")
    return value


def contained(value: str | Path) -> Path:
    path = Path(value).resolve()
    if not path.is_relative_to(root()) or path == root():
        raise RuntimeError("fixture write escapes isolated root")
    return path


def configure() -> dict[str, str]:
    target = root()
    result = {key: str(contained(target / name)) for key, name in PATHS.items()}
    for key, value in result.items():
        if key in os.environ and Path(os.environ[key]).resolve() != Path(value):
            raise RuntimeError(f"inconsistent isolated path: {key}")
    os.environ.update(result)
    data_root = str(contained(target / "data-root"))
    if "SCREENER_DATA_ROOT" in os.environ and Path(os.environ["SCREENER_DATA_ROOT"]).resolve() != Path(data_root):
        raise RuntimeError("inconsistent isolated path: SCREENER_DATA_ROOT")
    os.environ["SCREENER_DATA_ROOT"] = data_root
    os.environ["SCREENER_REFRESH_WORKER"] = "0"
    os.environ["SCREENER_FALLBACK_PROVIDERS"] = ""
    os.environ["LSE_API_KEY"] = ""
    os.environ["PAIR_TRADING_COLLECTOR"] = "0"
    os.environ["E2E_EPOCH"] = EPOCH
    return result


def manifest_path() -> Path:
    return contained(os.environ["E2E_FIXTURE_MANIFEST"])


def write_manifest(data: dict) -> None:
    path = manifest_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
