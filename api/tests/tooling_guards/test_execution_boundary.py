"""X4: the walls around the order program (D-42). Five rules, and for each a planted mistake that must be seen."""
from __future__ import annotations

import ast
import os
from pathlib import Path
import subprocess
import sys

import pytest

from api.tests.tooling_guards._common import API_DIR, REPO_ROOT, walk_py
from api.tests.tooling_guards.test_transform_separation import imports

INSIDE = "api.execution"
NETWORK = {"httpx", "requests", "socket", "websockets", "urllib", "http", "ccxt", "aiohttp", "ssl", "ftplib", "smtplib", "asyncio"}
AI = {"openai", "anthropic", "groq"}
KEYS = ("cryptography.hazmat.primitives.asymmetric", "eth_account", "hyperliquid", "nautilus_trader")
PURE = {"canonical.py", "types.py", "state.py", "ticks.py", "rules.py", "inputs.py", "decide.py", "brakes.py", "limits.py", "firewall.py", "world.py", "books.py", "core.py", "exchange.py"}
CALCULATES = {"__future__", "collections", "dataclasses", "enum", "hashlib", "json", "math", "types", "typing", "pydantic", "api", "functools", "decimal", "numpy"}
OWNERS_TOOL = "owner_cli.py"


def _under(module: str, *roots: str) -> bool:
    return any(module == r or module.startswith(f"{r}.") for r in roots)


def broken(root: Path) -> list[str]:
    """`root`: the folder `api`."""
    out = []
    for path in sorted(walk_py(root)):
        rel = path.relative_to(root).as_posix()
        if rel.startswith("tests/"):
            continue
        inside, names = rel.startswith("execution/"), imports(path)
        if not inside:
            out += [f"1 {rel}: {m}" for m in names if _under(m, INSIDE)]                          # nobody outside reaches in
            if rel.startswith(("routers/", "analytics/", "models/", "data/")):
                out += [f"3 {rel}: {m}" for m in names if _under(m, *KEYS) or "load_pem_private_key" in m]             # and nobody there can sign
            continue
        for m in names:
            if m.split(".")[0] in NETWORK | AI or "llm" in m.lower():
                out.append(f"2 {rel}: {m}")
            if _under(m, "api") and m != "api" and not _under(m, INSIDE, "api.analytics.strategies") and m != "api.analytics":
                out.append(f"2 {rel}: {m}")                          # of the site only the rules of the strategies
            if _under(m, f"{INSIDE}.owner_cli"):
                out.append(f"3 {rel}: {m}")                          # the program never loads the tool that signs
            if rel != f"execution/{OWNERS_TOOL}" and ("PrivateKey" in m or "load_pem_private_key" in m):
                out.append(f"3 {rel}: {m}")
        tree = ast.parse(path.read_text(encoding="utf-8"))
        used = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} | {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        if rel != f"execution/{OWNERS_TOOL}" and used & {"load_pem_private_key", "Ed25519PrivateKey", "getpass"}:
            out.append(f"3 {rel}: a private key")
        if path.name in PURE:
            out += [f"4 {rel}: {m}" for m in names if m.split(".")[0] not in CALCULATES]
            out += [f"4 {rel}: {n.func.id}()" for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in {"open", "input", "print", "exec", "eval"}]
    return out


def test_the_walls_stand():
    assert broken(API_DIR) == []


@pytest.mark.parametrize(("rule", "file", "line"), [
    ("1", "routers/system.py", "from api.execution import ledger"), ("1", "scripts/x.py", "import api.execution.state"), ("1", "data/x.py", "def f():\n    from api import execution"),
    ("2", "execution/x.py", "import httpx"), ("2", "execution/x.py", "from urllib import request"), ("2", "execution/x.py", "from api.data import cache"),
    ("2", "execution/x.py", "from api.analytics.backtest import engine"), ("2", "execution/x.py", "from api.analytics import direction"), ("2", "execution/x.py", "import groq"),
    ("3", "routers/x.py", "from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey"), ("3", "analytics/x.py", "import eth_account"),
    ("3", "execution/x.py", "from api.execution import owner_cli"), ("3", "execution/x.py", "from cryptography.hazmat.primitives import serialization as s\ns.load_pem_private_key(b'', None)"),
    ("4", "execution/state.py", "import time"), ("4", "execution/state.py", "import sqlite3"), ("4", "execution/types.py", "def f():\n    return open('x')"),
])
def test_a_hole_in_a_wall_is_seen(tmp_path, rule, file, line):
    path = tmp_path / file
    path.parent.mkdir(parents=True)
    path.write_text(line + "\n", encoding="utf-8")
    assert [b for b in broken(tmp_path) if b.startswith(rule)]


def test_what_it_may_use_is_no_hole(tmp_path):
    (tmp_path / "execution").mkdir()
    (tmp_path / "execution" / "x.py").write_text("from api.analytics.strategies import book\nfrom api.execution.state import State\nimport numpy\n", encoding="utf-8")
    assert broken(tmp_path) == []


def _loaded(module: str) -> set[str]:
    code = f"import sys, {module}; print('\\n'.join(sys.modules))"
    got = subprocess.run([sys.executable, "-c", code], cwd=REPO_ROOT, capture_output=True, text=True, timeout=300, env={**os.environ, "SCREENER_REFRESH_WORKER": "0"})
    assert got.returncode == 0, got.stderr[-800:]
    return set(got.stdout.split())


def test_neither_loads_the_other():
    assert not [m for m in _loaded("api.main") if _under(m, INSIDE)]
    for module in ("ledger", "commands", "state"):
        names = _loaded(f"{INSIDE}.{module}")
        assert not [m for m in names if _under(m, "api") and not _under(m, INSIDE) and m != "api"], module
        assert not names & (AI | {"httpx", "requests", "websockets", "ccxt", "aiohttp"}) and f"{INSIDE}.owner_cli" not in names
