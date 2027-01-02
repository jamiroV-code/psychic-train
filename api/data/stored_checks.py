"""Is what this source stored still there and readable? Asked once per source at a start of the API.

A source whose check passes may wait for its planned time instead of being fetched again (`FreshnessSupervisor.initialize`).
A source that is not in `CHECKS` is always fetched at a start. A check reads files only, and an error in it means "no".

`equities_bars` is left out on purpose: its page shows the last run, which is kept in memory only.
"""
from __future__ import annotations

from collections.abc import Callable

from api.data import cache, chain_growth_config, defillama_adapter, etf_flows_adapter, fred_adapter, htf_store, onchain_sources


def _onchain(dataset_id: str) -> bool:
    """Every series the chain list asks of this dataset has rows."""
    wanted = [(spec.source, chain.id, metric) for chain in chain_growth_config.load_chains() if chain.enabled
              for metric in chain_growth_config.METRICS if (spec := chain.metric(metric)) is not None
              and spec.source_key is not None and onchain_sources.SOURCES[spec.source].dataset_id == dataset_id]
    return bool(wanted) and all(len(cache.read_onchain_series(*key)) for key in wanted)


def _fred() -> bool:
    return all(len(cache.read_liquidity_series(s)) for s in (
        fred_adapter.WALCL, fred_adapter.TGA_WEDNESDAY, fred_adapter.TGA, fred_adapter.RRP, fred_adapter.BROAD_DOLLAR))


def _liqtide() -> bool:
    days = cache.list_liqtide_raw_dates()
    return (bool(days) and all(cache.read_liqtide_raw(d) for d in days)
            and len(cache.read_liqtide_history()) > 0 and len(etf_flows_adapter.read_cached()) > 0)


def _narrative() -> bool:
    root = cache.cache_root() / "narrative"
    series = [len(cache.read_exchange_series(p.stem) if p.parent.name == "exchange" else cache.read_narrative_series(p.parent.name, p.stem))
              for p in root.glob("*/*.parquet")]
    return bool(series) and all(series)


def _htf() -> bool:
    data = htf_store.load_dataset()
    return bool(data is not None and data.series and htf_store.read_evidence() and htf_store.read_history())


CHECKS: dict[str, Callable[[], bool]] = {
    "onchain_growth": lambda: _onchain("onchain_growth"),
    "onchain_bnb": lambda: _onchain("onchain_bnb"),
    "onchain_solana": lambda: _onchain("onchain_solana"),
    "narrative_proxies": _narrative,
    "fred_liquidity": _fred,
    "defillama_stablecoins": lambda: len(cache.read_liquidity_series(defillama_adapter.SERIES_ID)) > 0,
    "liqtide": _liqtide,
    "htf_evidence": _htf,
}
