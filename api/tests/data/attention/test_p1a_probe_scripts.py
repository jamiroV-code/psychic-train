"""WP0 Step 3: Tests for owner-run P-05 (DexScreener) and P-06 (Futures) probe scripts (AC-18)."""

from __future__ import annotations

import ast
import importlib.util
from pathlib import Path

import httpx
import pytest

from api.data.attention import tradeable_markets as tm
from api.tests.network_guard import deny_network

REPO = Path(__file__).resolve().parents[4]
TASK_DIR = REPO / "process" / "features" / "narrative-mindshare" / "active" / "narrative-zero-cost-pipeline_08-12-26"
P05_PATH = TASK_DIR / "p05_dexscreener_probe.py"
P06_PATH = TASK_DIR / "p06_futures_probe.py"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_probe_scripts_compile_and_define_main():
    for path, mod_name in ((P05_PATH, "_p05_probe"), (P06_PATH, "_p06_probe")):
        assert path.exists(), path
        text = path.read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
        compile(text, str(path), "exec")
        mod = _load_module(path, mod_name)
        assert callable(getattr(mod, "main", None))


def test_p06_alias_list_equals_tradeable_markets_aliases():
    text = P06_PATH.read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
    tree = ast.parse(text)
    found = None
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "ALIAS_KEYS":
                    found = ast.literal_eval(node.value)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == "ALIAS_KEYS":
            found = ast.literal_eval(node.value)
    assert found is not None, "ALIAS_KEYS missing in p06_futures_probe.py"
    assert tuple(found) == tuple(tm.ALIASES)


def test_probe_scripts_hold_no_secret_and_no_write_call():
    for path in (P05_PATH, P06_PATH):
        text = path.read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
        assert "write_text(" not in text
        assert "write_bytes(" not in text
        assert 'open(' not in text
        assert "Authorization" not in text
        assert "API_KEY" not in text


@pytest.mark.parametrize("status", [418, 429, 503])
def test_probe_stops_at_the_first_418_429_or_5xx(status: int, capsys):
    for path, mod_name in ((P05_PATH, "_p05_stop"), (P06_PATH, "_p06_stop")):
        mod = _load_module(path, mod_name)
        calls = 0
        sleeps: list[float] = []

        def handler(req: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            return httpx.Response(status) if calls == 1 else httpx.Response(200, json=[])

        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            rc = mod.main(client=client, sleep=sleeps.append)
        assert rc != 0
        assert calls == 1
        assert sleeps == []
        out = capsys.readouterr().out
        assert str(status) in out
