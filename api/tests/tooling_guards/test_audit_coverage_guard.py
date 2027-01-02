"""Step R R1, A17: every enabled dataset is audited before its provider data is written, or exempt with a reason; no
new module calls one of the audited write functions.

Stdlib + the registry only. The violation finders take a root, so the planted-mistake tests run them on a temp tree.
"""
from __future__ import annotations

import re
from pathlib import Path

from api.data.dataset_registry import REGISTRY
from api.tests.tooling_guards._common import API_DIR, walk_py

# dataset -> (module that audits it, the dataset id its `audit_batch` call names)
AUDITED: dict[str, tuple[str, str]] = {
    "screener_ohlcv": ("data/ccxt_adapter.py", "screener_ohlcv"),
    # btc_1d and eth_1d share the screener's files and its write site.
    "btc_1d": ("data/ccxt_adapter.py", "screener_ohlcv"),
    "eth_1d": ("data/ccxt_adapter.py", "screener_ohlcv"),
    "equities_bars": ("data/equities_hyperliquid.py", "equities_bars"),
    "fred_liquidity": ("data/fred_adapter.py", "fred_liquidity"),
    "defillama_stablecoins": ("data/defillama_adapter.py", "defillama_stablecoins"),
    "liqtide": ("data/liqtide_adapter.py", "liqtide"),
    "onchain_growth": ("scripts/snapshot_chain_growth.py", "onchain_growth"),
    # Writes through merge_series, the audited write site of the other chains.
    "onchain_bnb": ("scripts/snapshot_chain_growth.py", "onchain_growth"),
    "onchain_solana": ("scripts/snapshot_chain_growth.py", "onchain_growth"),
}
# The other equity and LiqTide write sites of the coverage table.
EXTRA_AUDIT_SITES: tuple[tuple[str, str], ...] = (
    ("data/lse_adapter.py", "equities_bars"),
    ("data/etf_flows_adapter.py", "liqtide"),
)

EXEMPT: dict[str, str] = {
    "htf_evidence": "own store that refuses bad values",
    "perp_positioning": "own store; refuses only non-finite values, R2 closes prices and open interest <= 0",
    "lake_hl_ctx_hourly": "raw copy; the lake audits on ingest (Step 1)",
    "lake_hl_funding_all": "raw copy; the lake audits on ingest (Step 1)",
    "lake_hl_perp_bars": "raw copy; the lake audits on ingest (Step 1)",
    "direction_option_marks": "raw copy; the lake audits on ingest (Step 1)",
    "portfolio_hl": "raw copy of the owner's own account",
    # Step 1 PR 2: the store's one writer audits every batch (`catalog_store.append_batch`).
    "lake_ohlcv_mirror": "audited by the store's writer",
    "lake_snapshot_archive": "audited by the store's writer",
    "lake_hl_universe": "audited by the store's writer",
    "lake_perp_mirror": "audited by the store's writer",
    "lake_fred_alfred": "audited by the store's writer",
    "lake_treasury_bills": "audited by the store's writer",
    "lake_kraken_history": "audited by the store's writer",
    "lake_maintenance": "writes no values",
    "lake_archive_ingest": "audited by the store's writer",
    "lake_hl_funding_backfill": "raw copy; `lake_archive_ingest` audits it",
    "lake_xv_binance_usdm": "audited by the store's writer",
    "lake_xv_binance_hourly": "audited by the store's writer",
    "narrative_proxies": "narrative thread (F10)",
    "pair_trading_collector": "own process, observe_only; joins with R2",
    "pair_trading_feeds": "own process, observe_only; joins with R2",
    "pair_trading_supply_archive": "own process, observe_only; joins with R2",
    "pairs_cointegration": "derived from audited bars",
    "regime_composite": "derived from audited series",
    "direction_workbench": "derived",
    "direction_state": "derived",
    "direction_sources": "derived",
}
EXEMPT_PREFIXES: dict[str, str] = {"attention_": "narrative thread (F10); no file under api/data/attention/ changes"}

# Write function -> modules allowed to call it (outside tests). A new caller must audit first and be added here.
WRITERS: dict[str, frozenset[str]] = {
    "write_ohlcv": frozenset({"data/ccxt_adapter.py", "scripts/seed_e2e_cache.py"}),
    "write_liquidity_series": frozenset({"data/fred_adapter.py", "data/defillama_adapter.py", "scripts/seed_e2e_cache.py"}),
    "write_liqtide_payload": frozenset({"data/liqtide_adapter.py", "scripts/seed_e2e_cache.py"}),
    "merge_into_cache": frozenset({"data/etf_flows_adapter.py", "scripts/seed_e2e_cache.py"}),
    "merge_onchain_series": frozenset({
        "scripts/snapshot_chain_growth.py",
        "scripts/seed_e2e_cache.py",
        # gh_snapshot_sync: nothing calls it since D-36; keeps its two shape checks, retirement-ledger row.
        "data/supervisor_adapters.py",
    }),
    "_write_cache": frozenset({"data/lse_adapter.py", "data/equities_prices.py", "scripts/seed_e2e_equities.py"}),
}
# Seeders write committed fixtures, never provider data.


def _audit_call_re(dataset: str) -> re.Pattern[str]:
    return re.compile(r"audit_batch\(\s*\"" + re.escape(dataset) + r"\"")


def coverage_violations(enabled_ids: list[str], root: Path) -> list[str]:
    out: list[str] = []
    for ds in enabled_ids:
        exempt = ds in EXEMPT or any(ds.startswith(p) for p in EXEMPT_PREFIXES)
        if ds in AUDITED and exempt:
            out.append(f"{ds}: both audited and exempt")
        elif ds not in AUDITED and not exempt:
            out.append(f"{ds}: neither audited nor exempt")
    for module, literal in [*AUDITED.values(), *EXTRA_AUDIT_SITES]:
        path = root / module
        if not path.is_file() or not _audit_call_re(literal).search(path.read_text(encoding="utf-8")):
            out.append(f"{module}: no audit_batch(\"{literal}\", ...) call")
    return out


def writer_violations(root: Path) -> list[str]:
    out: list[str] = []
    calls = {name: re.compile(r"(?<![\w])" + re.escape(name) + r"\(") for name in WRITERS}
    for path in walk_py(root):
        rel = path.relative_to(root).as_posix()
        if rel.startswith("tests/"):
            continue
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            stripped = line.lstrip()
            if stripped.startswith(("def ", "#")):
                continue
            for name, pattern in calls.items():
                if pattern.search(line) and rel not in WRITERS[name]:
                    out.append(f"{rel}: calls {name}( without being an audited write site")
    return out


def _enabled_ids() -> list[str]:
    return [s.dataset_id for s in REGISTRY.all() if getattr(s, "enabled", True)]


def test_every_enabled_dataset_is_audited_or_exempt():
    assert coverage_violations(_enabled_ids(), API_DIR) == []


def test_no_stale_exemptions():
    ids = {s.dataset_id for s in REGISTRY.all()}
    assert set(EXEMPT) <= ids and set(AUDITED) <= ids


def test_only_audited_modules_call_the_write_functions():
    assert writer_violations(API_DIR) == []


def test_guard_catches_a_new_dataset_and_a_new_writer(tmp_path):
    for module, _ in [*AUDITED.values(), *EXTRA_AUDIT_SITES]:
        (tmp_path / module).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / module).write_text((API_DIR / module).read_text(encoding="utf-8"), encoding="utf-8")
    assert coverage_violations(_enabled_ids(), tmp_path) == []
    assert coverage_violations([*_enabled_ids(), "new_feed"], tmp_path) == ["new_feed: neither audited nor exempt"]

    (tmp_path / "data" / "fred_adapter.py").write_text("def fetch_series():\n    pass\n", encoding="utf-8")
    assert any("fred_adapter.py: no audit_batch" in v for v in coverage_violations(_enabled_ids(), tmp_path))

    (tmp_path / "data" / "new_adapter.py").write_text("cache.write_liquidity_series('X', df)\n", encoding="utf-8")
    assert writer_violations(tmp_path) == ["data/new_adapter.py: calls write_liquidity_series( without being an audited write site"]
