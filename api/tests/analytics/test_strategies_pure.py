"""T4: the strategies are numbers in, numbers out, and no number of theirs stands in the code as a default."""
from __future__ import annotations

import ast
from dataclasses import MISSING, fields, is_dataclass
import importlib
from pathlib import Path

import pytest

from api.analytics import strategies

FOLDER = Path(strategies.__file__).parent
FILES = sorted(FOLDER.rglob("*.py"))
MAY = {"__future__", "collections.abc", "dataclasses", "math", "typing", "numpy"}
OURS = "api.analytics.strategies"
# What NumPy and Python themselves offer to read, write, guess or look at the clock.
NOT = {"open", "eval", "exec", "compile", "__import__", "input", "print", "load", "loadtxt", "genfromtxt", "fromfile", "memmap", "save", "savez", "savetxt",
       "savez_compressed", "tofile", "DataSource", "random", "datetime64", "ctypeslib", "f2py", "globals", "getattr"}
ALLOWED = {("book_rules.py", "getattr")}                             # by the names of its own settings


def found(name: str, source: str) -> list[str]:
    bad = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            bad += [a.name for a in node.names if a.name not in MAY and not (a.name + ".").startswith(OURS + ".")]
        elif isinstance(node, ast.ImportFrom):
            if node.level or not (node.module in MAY or node.module == OURS or node.module.startswith(OURS + ".")):
                bad.append(f"{'.' * node.level}{node.module}")
        elif isinstance(node, (ast.Name, ast.Attribute)):
            word = node.id if isinstance(node, ast.Name) else node.attr
            if word in NOT and (name, word) not in ALLOWED:
                bad.append(word)
        elif isinstance(node, ast.arguments):
            bad += ["a default" for d in (*node.defaults, *node.kw_defaults) if d is not None]
    return bad


def test_the_folder_is_pure():
    assert len(FILES) == 9
    assert {f.name: bad for f in FILES if (bad := found(f.name, f.read_text(encoding="utf-8")))} == {}


@pytest.mark.parametrize("line", [
    "from api.data import cache", "import api.analytics.backtest.engine", "from pathlib import Path", "import time", "from datetime import datetime",
    "import httpx", "from .rules import check", "x = open('a')", "import numpy as np\nnp.load('a')", "import numpy as np\nnp.random.rand()",
    "import numpy as np\nnp.datetime64('now')", "def f(days=20): ...", "def f(*, room=0.5): ...", "import api.analytics.strategies_other as x\nimport os",
])
def test_the_guard_is_red_on_a_planted_mistake(line):
    assert found("rules.py", line)


def test_every_setting_must_be_given():
    seen = 0
    for file in FILES:
        module = importlib.import_module(f"{OURS}.{file.stem}" if file.stem != "__init__" else OURS)
        for thing in vars(module).values():
            if is_dataclass(thing) and thing.__module__ == module.__name__:
                seen += 1
                assert all(f.default is MISSING and f.default_factory is MISSING for f in fields(thing)), thing
                with pytest.raises(TypeError):
                    thing()
    assert seen == 14
