"""The collector's job list (shared entry file, contracts REF 3; Phase 02 holds it first, Phase 04 next).

One explicit ordered list of job factories, read by `collector.py`. A later phase adds exactly one line for its own
job (Phase 04: CoinGecko rows 2 and 3, no venue activity job; the CoinGecko rows of REF 16.5 in their owning
phases) and never edits `collector.py`. No discovery mechanism. A job receives `collector.Context` (ledger, clock,
`sources.permits`, status recorder), so every job follows the same permit, acquire, request, report order.
"""
from __future__ import annotations

from api.data.pair_trading import collector
from api.data.pair_trading import coingecko_coin_profile, supply_inputs_coingecko
from api.data.pair_trading import activity_coingecko_derivatives, activity_coingecko_tickers
from api.data.pair_trading import coingecko_categories, coingecko_global, coingecko_market_chart
from api.data.pair_trading import supply_treasury_coingecko
from api.data.pair_trading import headlines_jobs                                    # Phase 05a

JOB_FACTORIES = [
    collector.bar_sweep_jobs,           # Phase 02: forward bar sweeps 1m, 15m, 1h, 1d
    collector.conversion_jobs,          # Phase 02: usdt-usd / usdc-usd conversion sweeps (Kraken, O-12)
    collector.backfill_jobs,            # Phase 02: backfill to the retention start, lowest priority
    collector.prune_jobs,               # Phase 02: retention (D-PT-4), daily
    collector.identity_probe_jobs,      # Phase 02: weekly identity probe, proposal only (O-10)
    supply_inputs_coingecko.collector_jobs,     # Phase 06 Stage 1: CoinGecko row 1, hourly (REF 16)
    coingecko_coin_profile.collector_jobs,      # Phase 06 Stage 1: CoinGecko row 4, hourly check (REF 16)
    activity_coingecko_tickers.collector_jobs,      # Phase 04: CoinGecko row 2, hourly check (REF 16)
    activity_coingecko_derivatives.collector_jobs,  # Phase 04: CoinGecko row 3, every 4 h (REF 16)
    coingecko_market_chart.collector_jobs,  # Phase 08: CoinGecko row 5, hourly check, at most 1 call (REF 16)
    coingecko_global.collector_jobs,        # Phase 08: CoinGecko row 6, hourly (REF 16)
    coingecko_categories.collector_jobs,    # Phase 08: CoinGecko row 7, daily by hourly check (REF 16)
    supply_treasury_coingecko.collector_jobs,  # Phase 06 Stage 2: CoinGecko row 8, daily by hourly check (REF 16)
    headlines_jobs.collector_jobs,          # Phase 05a: Bybit announcements/instruments diff, 6 status hosts, prune
]


def build() -> list[collector.Job]:
    return [job for factory in JOB_FACTORIES for job in factory()]
