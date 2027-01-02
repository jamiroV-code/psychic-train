"""What may be imported where, and which operations exist (S2-G10, D-52)."""
from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import pytest

from api.analytics.transforms import pipeline, registry
from api.analytics.transforms.base import NonFeatureTransformError, Params, TransformError, TransformResult, TransformSpec
from api.tests.tooling_guards._common import API_DIR, REPO_ROOT, walk_py

TRANSFORMS_DIR = "api/analytics/transforms"
LOOKS_AHEAD = ("api.analytics.transforms.retrospective", "ruptures", "stumpy", "dcor", "numba", "statsmodels.tsa")
# folder or file -> modules it may not import
RULES = {
    f"{TRANSFORMS_DIR}/causal": LOOKS_AHEAD,
    "api/routers": ("api.analytics.transforms.retrospective",),
    "api/data/catalog_store.py": ("api.analytics",),
    TRANSFORMS_DIR: ("api.analytics.backtest",),
    "api/analytics/catalog": ("api.analytics.backtest",),
    "api/routers/catalog.py": ("api.analytics.backtest",),
}
# D-52: no operation returns what a strategy would have earned. A new operation is added here on purpose, with its review.
OPERATIONS = {
    "robust_z", "pct_rank", "fisher_corr", "kalman_beta", "page_hinkley", "adwin", "cusum", "vol_parkinson",
    "vol_garman_klass", "vol_yang_zhang", "drawdown",
    # Step 2 PR 2 (MF-3): price returns and comparisons between instruments; none of them holds a position
    "simple_return", "log_return", "px_to_high", "rolling_std_logret", "rolling_sum", "rolling_mean", "rolling_max",
    "daily_notional", "xs_rank_within", "xs_floor_pct", "xs_zscore_winsor", "xs_pct_rank", "xs_quantile_bin",
    # Step 5 PR 4: the parts of a basket's signal. `threshold_band` gives a side (-1, 0, +1) from a level, never what it earned
    "rolling_zscore", "rolling_beta", "spread", "threshold_band",
    # Step 2 PR 4: how a series moved around given moments; it holds no position either
    "event_composite",
    # Step 2 PR 5: how series hang together, seen afterwards; `regime_heatmap` gives price moves, no strategy
    "ccf_prewhitened", "regime_heatmap", "dependence", "pelt", "matrix_profile",
    # Step F F-3 PR 1: plain causal war-room indicators (no votes, no exposure, no strategy returns)
    "rsi", "ema", "atr", "channel_mid", "high_close_atr_offset", "expanding_share_below",
}


def imports(path: Path) -> set[str]:
    """Every module a file names, imports inside functions included."""
    out: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            out |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, f"{path}: relative import"
            out |= {node.module, *(f"{node.module}.{a.name}" for a in node.names)}
    return out


def broken_rules(root: Path) -> list[str]:
    found = []
    for place, refused in RULES.items():
        where = root / place
        for path in walk_py(where) if where.is_dir() else [where] if where.is_file() else []:
            found += [f"{path.relative_to(root).as_posix()}: {name}" for name in sorted(imports(path))
                      if any(name == r or name.startswith(r + ".") for r in refused)]
    return found


def unknown_operations() -> set[str]:
    return set(registry.TRANSFORMS) ^ OPERATIONS


def test_nothing_imports_what_it_may_not():
    assert broken_rules(REPO_ROOT) == []


@pytest.mark.parametrize("place, text", [
    (f"{TRANSFORMS_DIR}/causal/a.py", "from api.analytics.transforms import retrospective\n"),
    (f"{TRANSFORMS_DIR}/causal/a.py", "def f():\n    import stumpy\n"),
    (f"{TRANSFORMS_DIR}/causal/a.py", "from statsmodels.tsa.stattools import acf\n"),
    ("api/routers/a.py", "from api.analytics.transforms.retrospective.ccf import run\n"),
    ("api/data/catalog_store.py", "from api.analytics.transforms import base\n"),
    (f"{TRANSFORMS_DIR}/registry.py", "from api.analytics.backtest import returns\n"),
    ("api/routers/catalog.py", "import api.analytics.backtest.engine\n")])
def test_a_planted_import_is_found(tmp_path, place, text):
    path = tmp_path / place
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    assert broken_rules(tmp_path)


def test_no_strategy_returns(monkeypatch):
    assert unknown_operations() == set()
    monkeypatch.setitem(registry.TRANSFORMS, "strategy_return", registry.TRANSFORMS["drawdown"])
    assert unknown_operations() == {"strategy_return"}


def test_only_a_feature_may_feed_a_calculation(monkeypatch):
    for op in ("daily_notional", "xs_pct_rank"):
        with pytest.raises(NonFeatureTransformError):
            pipeline.feature_pipeline([pipeline.Step(op)])
    for op_class in ("study", "diagnostic"):
        monkeypatch.setitem(registry.TRANSFORMS, "planted", TransformSpec(
            "planted", 1, Params, lambda *_: TransformResult({}), ("v",), min_periods=lambda p: 1, warmup_points=lambda p: 0,
            op_class=op_class, causal=False))
        with pytest.raises(NonFeatureTransformError):
            pipeline.feature_pipeline([pipeline.Step("robust_z"), pipeline.Step("planted")])
        with pytest.raises(NonFeatureTransformError):                                        # before anything is read
            pipeline.as_of_transformed(["ohlcv:x:A:1h:close"], "2026-01-01T00:00:00Z", chain=[pipeline.Step("planted")])
    with pytest.raises(TransformError, match="also needs"):
        pipeline.as_of_transformed(["ohlcv:x:A:1h:close"], "2026-01-01T00:00:00Z", chain=[pipeline.Step("vol_parkinson")])


def test_the_api_starts_without_the_library():
    """`statsmodels` loads `polars` when it is installed (15 MB). Here it cannot, so any import of ours would fail."""
    code = ("import sys\nsys.modules['polars'] = None\nimport api.main\n"
            "print([m for m in ('river','numba','stumpy','dcor','ruptures','api.analytics.transforms') if m in sys.modules])")
    done = subprocess.run([sys.executable, "-c", code], cwd=REPO_ROOT, capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stderr[-2000:]
    assert done.stdout.strip().splitlines()[-1] == "[]"


def test_the_scan_reads_the_library():
    assert len(list(walk_py(API_DIR / "analytics" / "transforms"))) >= 10
