"""S3 trust-boundary guards: local history cannot become a committed fixture or default model."""
from __future__ import annotations

import ast
import json
from pathlib import Path
import re
import subprocess

from api.analytics.perp import registry

ROOT = Path(__file__).resolve().parents[3]
FIXTURE_MODULE = "api.tests.perp." + "fixture_models"
MODULE_ENV = "SCREENER_PERP_MODEL_" + "MODULES"
EVENTS = {"confirm", "reject", "approve", "withdraw"}
HEX = re.compile(r"[0-9a-fA-F]{64}\Z")


def git(*args):
    result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return result.stdout


def record_files(paths):
    hits = []
    for path in paths:
        try:
            lines = path.read_text(encoding="utf-8", errors="ignore").split("\n")
        except (OSError, ValueError):
            continue
        for line in lines:
            try:
                row = json.loads(line)
            except (ValueError, RecursionError):
                continue
            if (isinstance(row, dict) and isinstance(row.get("event"), str) and row["event"] in EVENTS
                    and all(isinstance(row.get(key), str) and HEX.fullmatch(row[key]) for key in ("prev", "hash"))):
                hits.append(path)
                break
    return hits


def _is_test(path):
    return (path.startswith("api/tests/") or path.startswith("web/e2e/")
            or "/__tests__/" in path or ".test." in path)


def fixture_offenders(paths):
    hits = []
    for path in paths:
        relative = path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.name
        if _is_test(relative) or relative.startswith(("process/", ".github/")):
            continue
        if "/" in relative and not relative.startswith(("api/", "web/", "deploy/")):
            continue
        if relative == "web/playwright.config.ts":
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        imported = False
        if path.suffix == ".py":
            try:
                nodes = ast.walk(ast.parse(text))
                imported = any(
                    (isinstance(node, ast.Import) and any(alias.name == FIXTURE_MODULE for alias in node.names))
                    or (isinstance(node, ast.ImportFrom)
                        and (node.module == FIXTURE_MODULE
                             or (node.module == "api.tests.perp" and any(alias.name == "fixture_models" for alias in node.names))))
                    for node in nodes
                )
            except SyntaxError:
                imported = False
        if imported or FIXTURE_MODULE in text:
            hits.append(path)
    return hits


def test_confirmation_history_is_ignored_untracked_and_unstaged():
    assert git("ls-files", "api/data/local").strip() == ""
    assert not any(path.startswith("api/data/local/") for path in git("diff", "--cached", "--name-only").splitlines())
    assert git("check-ignore", "api/data/local/perp/confirmations.jsonl").strip()


def test_no_tracked_confirmation_record_and_planted_record_is_detected(tmp_path):
    tracked = [ROOT / path for path in git("ls-files", "-z").split("\0") if path]
    assert record_files(tracked) == []
    planted = tmp_path / "planted.txt"
    planted.write_text(json.dumps({"event": "confirm", "prev": "0" * 64, "hash": "a" * 64}) + "\n")
    assert record_files([planted]) == [planted]
    planted.write_text(json.dumps({"event": "confirm", "prev": "not-a-digest", "hash": "a" * 64}) + "\n")
    assert record_files([planted]) == []
    for separator in ("\u2028", "\u2029", "\u0085"):
        record = {"event": "confirm", "prev": "0" * 64, "hash": "a" * 64,
                  "model_name": "before" + separator + "after"}
        planted.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
        assert record_files([planted]) == [planted]
    for value in ([], {}, None, 3):
        planted.write_text(json.dumps({"event": value, "prev": "0" * 64, "hash": "a" * 64}) + "\n")
        assert record_files([planted]) == []


def test_fixture_modules_are_not_activated_outside_test_surfaces():
    tracked = [ROOT / path for path in git("ls-files", "-z").split("\0") if path]
    assert fixture_offenders(tracked) == []
    forbidden_roots = [ROOT / "deploy", ROOT / ".github"]
    forbidden = [path for folder in forbidden_roots for path in folder.rglob("*") if path.is_file()]
    forbidden.extend(path for path in ROOT.glob("*env*example*") if path.is_file())
    forbidden.extend(path for path in ROOT.glob(".env*example*") if path.is_file())
    assert not [path for path in forbidden if MODULE_ENV in path.read_text(encoding="utf-8", errors="ignore")]


def test_fixture_guard_detects_import_and_non_import_mentions(tmp_path):
    planted = tmp_path / "production.py"
    planted.write_text("from api.tests.perp import fixture_models\n")
    assert fixture_offenders([planted]) == [planted]
    planted.write_text("configured = " + repr(FIXTURE_MODULE) + "\n")
    assert fixture_offenders([planted]) == [planted]
    planted.write_text("configured = ()\n")
    assert fixture_offenders([planted]) == []


def test_default_model_registry_is_empty(monkeypatch):
    monkeypatch.delenv(MODULE_ENV, raising=False)
    assert registry.load_models() == ()
