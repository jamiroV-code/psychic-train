"""Trading-use policy for catalog series and direction sources (TS §4 Step 5 r15, Step F §5.2).

Single source of truth for whether a series or direction source may enter a trading rule or causal backtest.
Every known prefix (and every exchange provider under ohlcv/pt_bars/funding/perp/universe, closed with `:`)
has an explicit PolicyRule with its decision, reason, and where/when terms were checked.
Unknown identifiers and unchecked exchanges fail closed (``False``).
"""
from __future__ import annotations

from typing import NamedTuple


class PolicyRule(NamedTuple):
    prefix: str
    allowed: bool
    reason: str
    terms_ref: str


def _venue_rules(
    families: tuple[str, ...],
    providers: tuple[str, ...],
    *,
    allowed: bool,
    reason: str,
    terms_ref: str,
) -> tuple[PolicyRule, ...]:
    return tuple(
        PolicyRule(f"{fam}:{prov}:", allowed, reason, terms_ref)
        for fam in families
        for prov in providers
    )


_EXCHANGE_FAMILIES = ("ohlcv", "pt_bars", "funding", "perp", "universe")

# Evaluated in order (more specific / disallowed prefixes first). Every rule records why and where terms were checked.
POLICY: tuple[PolicyRule, ...] = (
    # --- Disallowed (non-commercial, historically revised, unverified licence, unchecked exchange, or personal display) ---
    PolicyRule("onchain:coinmetrics:", False, "CC BY-NC 4.0 non-commercial only", "CoinMetrics terms, checked 30-12-26 (Step F r6)"),
    PolicyRule("coinmetrics.", False, "CC BY-NC 4.0 non-commercial only", "CoinMetrics terms, checked 30-12-26 (Step F r6)"),
    PolicyRule("onchain:growthepie:", False, "CC BY-NC 4.0 non-commercial; commercial use needs written permission", "docs.growthepie.com Data And API Terms, updated 24-12-26"),
    PolicyRule("onchain_cmp:", False, "derived from on-chain comparison feeds including growthepie (CC BY-NC 4.0)", "docs.growthepie.com Data And API Terms, updated 24-12-26"),
    PolicyRule("onchain:ethbeat:", False, "source names no licence", "api/data/ethbeat_adapter.py, checked 31-12-26"),
    PolicyRule("onchain:l2beat:", False, "source names no licence for trading use", "l2beat adapter review, checked 31-12-26"),
    PolicyRule("stablecoins:defillama:", False, "terms not yet verified for trading use", "defillama_adapter.py, checked 31-12-26"),
    PolicyRule("regime:justowling:stablecoin_supply:", False, "derived from DefiLlama stablecoin supply (terms unverified)", "defillama_adapter.py, checked 31-12-26"),
    PolicyRule("htf:", False, "Bitview revises historical values; display/context only", "bitview.space CC BY 4.0 & revision audit, checked 30-12-26 (Step F r6)"),
    PolicyRule("htf.", False, "Bitview revises historical values; display/context only", "bitview.space CC BY 4.0 & revision audit, checked 30-12-26 (Step F r6)"),
    PolicyRule("justowling_htf_bottom_evidence", False, "Bitcoin Context HTF evidence uses CoinMetrics (CC BY-NC) and Bitview (revised history)", "Step F r6, checked 30-12-26"),
    PolicyRule("flows:farside:", False, "Farside all-rights-reserved personal display only (redistributable=False)", "farside.co.uk, RFC-003 checked 24-09-26"),
    PolicyRule("regime:justowling:etf_flows:", False, "derived from Farside personal-use display feed", "farside.co.uk, RFC-003 checked 24-09-26"),
    PolicyRule("liqtide.", False, "archived liquidity display-only feed", "liqtide_adapter.py, RFC-003 checked 24-09-26"),
    PolicyRule("perp:coingecko:", False, "open interest via CoinGecko, for looking at only", "CoinGecko API terms 5 Sept 2025, 6.2, checked 31-12-26"),
    PolicyRule("narrative:coingecko", False, "CoinGecko narrative proxy; display/context only", "api/data/pair_trading/sources.json, checked 31-12-26"),
    PolicyRule("narrative:pytrends", False, "Google Trends proxy; display/context only", "pytrends_adapter.py, checked 31-12-26"),
    *_venue_rules(
        _EXCHANGE_FAMILIES,
        ("gate-spot", "bigone-spot"),
        allowed=False,
        reason="terms not checked for trading use",
        terms_ref="live catalog audit, checked 31-12-26 (F-1 PR 1 r2)",
    ),

    # --- Allowed: checked primary exchanges (each provider closed with `:` so unknown exchanges fail closed) ---
    *_venue_rules(
        _EXCHANGE_FAMILIES,
        ("binance", "binance-spot", "binance-usdm", "binance-usdm-hourly", "binance-usdm-metrics"),
        allowed=True,
        reason="Binance primary exchange market data",
        terms_ref="Binance API Market Data Terms v1.0 (04-12-2026) & sources.json, checked 30-12-26",
    ),
    *_venue_rules(
        _EXCHANGE_FAMILIES,
        ("hyperliquid", "hyperliquid-perp", "hyperliquid-perp-all", "hyperliquid-xyz-all", "hyperliquid-ctx", "hyperliquid-xyz-ctx"),
        allowed=True,
        reason="Hyperliquid primary exchange market data",
        terms_ref="Hyperliquid terms & sources.json, checked 30-12-26",
    ),
    *_venue_rules(
        _EXCHANGE_FAMILIES,
        ("bybit", "bybit-spot", "bybit-linear"),
        allowed=True,
        reason="Bybit primary exchange market data",
        terms_ref="Bybit terms & sources.json, checked 30-12-26",
    ),
    *_venue_rules(
        _EXCHANGE_FAMILIES,
        ("kraken-spot", "kraken-spot-history"),
        allowed=True,
        reason="Kraken primary exchange market data (private use)",
        terms_ref="Kraken EEA Terms §11 (16-12-2026) & help page (02-11-2026), checked 30-12-26",
    ),

    # --- Allowed: derived primary exchange, direction fast/price, public-domain US macro, verified open on-chain ---
    PolicyRule("fast.", True, "direction fast-lane metrics computed from Binance perpetual bars & metrics", "Binance API Market Data Terms v1.0 (04-12-2026), checked 31-12-26"),
    PolicyRule("co_movement:", True, "derived from primary exchange spot bars", "sources.json, checked 30-12-26"),
    PolicyRule("btc.", True, "direction price source derived from primary exchange daily bars", "sources.json, checked 30-12-26"),
    PolicyRule("ethbtc.", True, "direction ratio derived from primary exchange daily bars", "sources.json, checked 30-12-26"),
    PolicyRule("macro:fred:", True, "US Federal Reserve FRED/ALFRED macro data", "FRED/ALFRED terms, checked 30-12-26"),
    PolicyRule("macro:ust:", True, "US Treasury Fiscal Data public-domain series", "fiscaldata.treasury.gov API docs, checked 30-12-26"),
    PolicyRule("macro.", True, "direction reviewed FRED/macro listed source", "FRED/ALFRED terms, checked 30-12-26"),
    PolicyRule("regime:justowling:net_liquidity:", True, "derived from US Federal Reserve FRED series", "FRED/ALFRED terms, checked 30-12-26"),
    PolicyRule("regime:justowling:broad_dollar:", True, "derived from US Federal Reserve FRED series", "FRED/ALFRED terms, checked 30-12-26"),
    PolicyRule("regime:justowling:rrp_release:", True, "derived from US Federal Reserve FRED series", "FRED/ALFRED terms, checked 30-12-26"),
    PolicyRule("onchain:aws-bnb:", True, "AWS Open Data BNB Chain public Parquet dataset", "onchain-sources-change-note, checked 27-12-26"),
    PolicyRule("onchain:solana-substreams:", False, "counted at Pinax, whose free part is for evaluation", "Pinax terms, section 26, checked 27-12-26"),
    PolicyRule("narrative:exchange:", True, "derived from primary exchange market listings", "exchange listing metadata, checked 31-12-26"),
)


def rule_for(identifier: str) -> PolicyRule | None:
    """Return the matching PolicyRule for `identifier`, or None if unclassified."""
    if not isinstance(identifier, str) or not identifier:
        return None
    low = identifier.casefold()
    for rule in POLICY:
        if low.startswith(rule.prefix):
            return rule
    return None


def trading_allowed(identifier: str) -> bool:
    """Return True iff `identifier` (a catalog `series_id` or direction `source_id`) is permitted in trading rules."""
    rule = rule_for(identifier)
    return rule.allowed if rule is not None else False
