"""The providers of the daily chain-activity series, one row each.

A new provider is an adapter plus one entry in SOURCES; `chains.json` then names it per chain and metric. The snapshot job,
the API response and the page read everything else from here. A provider that cannot give its whole history in one request has
`fetch=None` and a dataset of its own, whose job fills the archive. The name becomes part of a series id in the data store
(`onchain:<name>:<chain>:1d:<metric>`), so it has only small letters, digits and hyphens.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Protocol

import httpx

from api.data import aws_bnb_activity, coinmetrics_adapter, growthepie_adapter


class Fetched(Protocol):
    status: str                         # "ok" or "unavailable"
    points: list[tuple[str, float]]     # (YYYY-MM-DD UTC, value), ascending
    reason: str | None


@dataclass(frozen=True)
class Source:
    fetch: Callable[[str, tuple[str, ...], httpx.Client], Mapping[str, Fetched]] | None  # (source_key, metrics, client) -> per metric
    all_metrics_in_one_request: bool
    attribution: str
    redistributable: bool
    methods: Mapping[str, str]                                   # metric -> what is counted
    notes: Mapping[str, str] = field(default_factory=dict)       # metric -> how it differs from the other chains
    dataset_id: str = "onchain_growth"                           # whose job fills the archive


def _growthepie(key: str, metrics: tuple[str, ...], client: httpx.Client) -> Mapping[str, Fetched]:
    return {m: growthepie_adapter.fetch_chain_metric(key, m, client=client) for m in metrics}


SOURCES: dict[str, Source] = {
    "growthepie": Source(
        fetch=_growthepie,
        all_metrics_in_one_request=False,
        attribution=growthepie_adapter.ATTRIBUTION,
        redistributable=growthepie_adapter.REDISTRIBUTABLE,
        methods={
            "active_addresses": "unique addresses active per UTC day (growthepie daa)",
            "transactions": "transactions per UTC day (growthepie txcount)",
        },
    ),
    "coinmetrics": Source(
        fetch=lambda key, metrics, client: coinmetrics_adapter.fetch_activity(key, metrics, client),
        all_metrics_in_one_request=True,
        attribution=coinmetrics_adapter.ATTRIBUTION,
        redistributable=True,
        methods={
            "active_addresses": "unique addresses that sent or received per UTC day (Coin Metrics AdrActCnt)",
            "transactions": "transactions per UTC day (Coin Metrics TxCnt)",
        },
        notes={
            "active_addresses": "Coin Metrics counts senders and receivers, so the level is not comparable with the other chains. "
                                "Compare the trend.",
        },
    ),
    "aws-bnb": Source(
        fetch=None,
        all_metrics_in_one_request=True,
        attribution=aws_bnb_activity.ATTRIBUTION,
        redistributable=True,
        methods={
            "active_addresses": "unique senders per UTC day, failed transactions included (counted from AWS Public Blockchain Data)",
            "transactions": "transactions per UTC day, failed ones included (counted from AWS Public Blockchain Data)",
        },
        notes={"active_addresses": "Counted here from the raw data: senders only, failed transactions included."},
        dataset_id="onchain_bnb",
    ),
    "solana-substreams": Source(
        fetch=None,
        all_metrics_in_one_request=True,
        attribution="Solana: counted here with Substreams at Pinax and The Graph Market",
        redistributable=False,
        methods={
            "active_addresses": "addresses that paid a fee per UTC day, votes left out (estimated from 1 in 16 addresses)",
            "transactions": "transactions per UTC day, failed ones included, votes left out",
        },
        notes={
            "active_addresses": "Estimated from 1 in 16 addresses, usually within 0.3%. Payers of a fee only, failed transactions included, votes left out.",
            "transactions": "Votes of the validators are left out. Failed transactions count.",
        },
        dataset_id="onchain_solana",
    ),
}
