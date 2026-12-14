"""AST branch-map adjacency guard and registry cross-check for daily pass stages (AC-A1, AC-A16, OD-A10)."""
from __future__ import annotations

import ast
import inspect
import textwrap

import pytest

from api.data.attention import llm_onboarding_record as rec_mod
from api.data.attention import llm_onboarding_run as run_mod
from api.data.attention.llm_onboarding_record import K
from api.data.attention.llm_onboarding_run import PassResult, Runner
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _env(monkeypatch, isolated_cache):
    deny_network(monkeypatch)


def _is_registry_arg(node: ast.AST) -> bool:
    """True when `node` is `K.<attr>` or `K.<builder>(...)`."""
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "K":
        return True
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        if isinstance(node.func.value, ast.Name) and node.func.value.id == "K":
            return True
    return False


def _is_key_call(node: ast.AST | None) -> bool:
    """True when `node` is `res.skip(K.x ...)`, `res.stop(K.x ...)` or `res.note_key(K.x ...)`."""
    if not isinstance(node, ast.Call):
        return False
    if not isinstance(node.func, ast.Attribute):
        return False
    if not isinstance(node.func.value, ast.Name) or node.func.value.id != "res":
        return False
    if node.func.attr not in ("skip", "stop", "note_key"):
        return False
    return bool(node.args) and _is_registry_arg(node.args[0])


def _stmt_is_key_call(stmt: ast.AST | None) -> bool:
    return isinstance(stmt, ast.Expr) and _is_key_call(stmt.value)


def _scan_block(stmts: list[ast.stmt], *, top_level: bool, fn_name: str, violations: list[str]) -> None:
    last_idx = len(stmts) - 1
    for idx, stmt in enumerate(stmts):
        prev = stmts[idx - 1] if idx > 0 else None
        if isinstance(stmt, ast.Continue):
            if not _stmt_is_key_call(prev):
                violations.append(f"{fn_name}:L{stmt.lineno}: continue without adjacent key call")
        elif isinstance(stmt, ast.Return):
            is_final_top = top_level and idx == last_idx
            if not is_final_top:
                if not (_is_key_call(stmt.value) or _stmt_is_key_call(prev)):
                    violations.append(f"{fn_name}:L{stmt.lineno}: early return without adjacent key call")
        # Recurse into nested compound statement bodies
        if isinstance(stmt, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith)):
            _scan_block(stmt.body, top_level=False, fn_name=fn_name, violations=violations)
            if hasattr(stmt, "orelse") and stmt.orelse:
                _scan_block(stmt.orelse, top_level=False, fn_name=fn_name, violations=violations)
        elif isinstance(stmt, ast.Try):
            _scan_block(stmt.body, top_level=False, fn_name=fn_name, violations=violations)
            for handler in stmt.handlers:
                _scan_block(handler.body, top_level=False, fn_name=fn_name, violations=violations)
            if stmt.orelse:
                _scan_block(stmt.orelse, top_level=False, fn_name=fn_name, violations=violations)
            if stmt.finalbody:
                _scan_block(stmt.finalbody, top_level=False, fn_name=fn_name, violations=violations)


def scan_function_source(source: str, fn_name: str) -> list[str]:
    tree = ast.parse(textwrap.dedent(source))
    fn_nodes = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    assert len(fn_nodes) == 1, f"expected one function in source for {fn_name}"
    violations: list[str] = []
    _scan_block(fn_nodes[0].body, top_level=True, fn_name=fn_name, violations=violations)
    return violations


def _stage_functions():
    return [(name, getattr(Runner, name)) for name in rec_mod.PASS_STAGES]


def test_every_continue_and_early_return_in_pass_stages_has_adjacent_key():
    all_violations: list[str] = []
    for name, fn in _stage_functions():
        src = inspect.getsource(fn)
        all_violations.extend(scan_function_source(src, name))
    assert all_violations == [], "\n".join(all_violations)


def test_guard_has_no_allowlist():
    """The guard scanner itself holds no allowlist of function names, line numbers, or key strings."""
    scanner_src = "\n".join(
        inspect.getsource(fn)
        for fn in (_is_registry_arg, _is_key_call, _stmt_is_key_call, _scan_block, scan_function_source)
    )
    tree = ast.parse(textwrap.dedent(scanner_src))
    for node in ast.walk(tree):
        # No collection literal holding function names, line numbers, or key strings
        if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            for elt in node.elts:
                if isinstance(elt, ast.Constant) and isinstance(elt.value, int):
                    raise AssertionError(f"guard scanner contains int literal {elt.value} in collection")
                if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                    assert ":" not in elt.value, f"guard scanner contains key string {elt.value!r}"
                    assert elt.value not in rec_mod.PASS_STAGES, f"guard scanner names stage {elt.value!r}"
        if isinstance(node, ast.Dict):
            raise AssertionError("guard scanner contains a dict literal")
        if isinstance(node, ast.Compare):
            for comp in node.comparators:
                if isinstance(comp, ast.Constant) and isinstance(comp.value, str):
                    assert comp.value not in rec_mod.PASS_STAGES, f"guard compares against stage name {comp.value!r}"
                    assert ":" not in comp.value, f"guard compares against key string {comp.value!r}"


def test_registry_cross_check_every_used_key_is_declared_and_every_declared_stage_key_is_used():
    run_src = inspect.getsource(run_mod)
    tree = ast.parse(run_src)
    used_attrs: set[str] = set()
    used_builders: set[str] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "K":
            used_attrs.add(node.attr)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if isinstance(node.func.value, ast.Name) and node.func.value.id == "K":
                used_builders.add(node.func.attr)

    # Every K.<attr> referenced in llm_onboarding_run.py must exist on K
    for attr in used_attrs:
        assert hasattr(K, attr), f"K.{attr} is used in llm_onboarding_run.py but not declared on K"

    # Keys referenced indirectly via K.COIN_DELIVERY, K.PAIR_DELIVERY or K.STOP_REASONS count as used
    indirect_keys: set[str] = (
        set(K.COIN_DELIVERY.values()) | set(K.PAIR_DELIVERY.values()) | set(K.STOP_REASONS.values())
    )

    # Every declared string constant on K must be used either directly or via COIN_DELIVERY / STOP_REASONS
    for attr, val in K.__dict__.items():
        if attr.startswith("_") or not isinstance(val, str):
            continue
        assert attr in used_attrs or val in indirect_keys, (
            f"K.{attr} = {val!r} is declared in K but never used in llm_onboarding_run.py"
        )


def test_conservation_entries_equal_counts():
    res = PassResult()
    res.skip(K.coin_already_placed, symbol="BTC", stage="coin")
    res.skip(K.coin_already_placed, symbol="ETH", stage="coin")
    res.note_key(K.coin_no_enrichment, detail="UNK")
    res.note_key(K.deliver_new, rec_id="r1")
    res.stop(K.stop_budget, reason="budget-exhausted", stage="coin")

    skip_and_note_entries = [e for e in res.entries if e["kind"] in ("skip", "note")]
    stop_entries = [e for e in res.entries if e["kind"] == "stop"]
    assert sum(res.skip_counts.values()) == len(skip_and_note_entries)
    assert len(res.stops) == len(stop_entries)
    assert res.counts["checked"] == len(res.candidates)


def test_every_new_backlog_branch_has_an_adjacent_key():
    src = textwrap.dedent(inspect.getsource(Runner.backlog))
    assert scan_function_source(src, "backlog") == []


def test_mutation_removing_a_key_fails_the_guard():
    src = textwrap.dedent(inspect.getsource(Runner.eligible))
    target = "res.skip(K.coin_already_placed, symbol=sym, stage=\"coin\")"
    assert target in src
    mutated = src.replace(target, "pass", 1)
    violations = scan_function_source(mutated, "eligible")
    assert violations, "mutated source with removed key call must fail the guard"


def test_negative_fixture_silent_skip_fails():
    bad_fn = """
    def bad_stage(items, res):
        for item in items:
            if not item:
                continue
        return None
    """
    violations = scan_function_source(bad_fn, "bad_stage")
    assert len(violations) == 1
    assert "continue without adjacent key call" in violations[0]


def test_registry_cross_check_includes_stop_gate_closed():
    assert K.stop_gate_closed == "stop:gate_closed"
    assert K.is_valid("stop:gate_closed")

