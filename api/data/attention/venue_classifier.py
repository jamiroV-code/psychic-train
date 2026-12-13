"""Table-driven venue answer classifier (SPEC B4, AC-A13)."""
from __future__ import annotations

import re

from api.data.attention.types import SourceSeries

# Answer classes
DATA = "data"
NOT_LISTED = "not_listed"
RATE_LIMITED = "rate_limited"
BLOCKED = "blocked"
SERVER_ERROR = "server_error"
NETWORK_ERROR = "network_error"

# Effects on the refresh loop
EFFECT_DATA = "data"
EFFECT_FACT = "fact"
EFFECT_COIN_FAILURE = "coin_failure"
EFFECT_VENUE_STOP = "venue_stop"

_FACT_REASONS = frozenset({"not listed", "no protocol", "empty response"})
_HTTP_STATUS_RE = re.compile(r"\bHTTP\s+(\d{3})\b")
_EXC_CLASS_RE = re.compile(r"^fetch-failed:\s*([A-Za-z0-9_]+)")
_NETWORK_CLASSES = frozenset({
    "ConnectTimeout",
    "ReadTimeout",
    "WriteTimeout",
    "PoolTimeout",
    "TimeoutException",
    "ConnectError",
    "NetworkError",
    "ReadError",
    "RemoteProtocolError",
})


def parse_http_status(reason: str) -> int | None:
    """Extract the 3-digit HTTP status code from a closed `fetch-failed:` reason."""
    m = _HTTP_STATUS_RE.search(str(reason or ""))
    return int(m.group(1)) if m else None


def parse_exc_class(reason: str) -> str | None:
    """Extract the exception class name from a closed `fetch-failed:` reason."""
    m = _EXC_CLASS_RE.match(str(reason or ""))
    return m.group(1) if m else None


def classify(venue: str, series: SourceSeries) -> tuple[str, str]:
    """Return `(answer_class, effect)` for a venue fetcher's `SourceSeries`."""
    if series.state in ("ok", "insufficient-history"):
        return DATA, EFFECT_DATA

    reason = str(series.reason or "")
    if reason in _FACT_REASONS:
        return NOT_LISTED, EFFECT_FACT

    if reason.startswith("rate-limited:"):
        return RATE_LIMITED, EFFECT_VENUE_STOP

    status = parse_http_status(reason)
    if status is not None:
        if venue == "defillama" and 400 <= status < 500:
            # SPEC B4: DefiLlama 4xx (429 included) counts as a fact for the run (SG-13)
            return NOT_LISTED, EFFECT_FACT
        if status in (429, 418):
            return RATE_LIMITED, EFFECT_VENUE_STOP
        if status == 451:
            return BLOCKED, EFFECT_VENUE_STOP
        if 500 <= status < 600:
            return SERVER_ERROR, EFFECT_COIN_FAILURE
        return NETWORK_ERROR, EFFECT_COIN_FAILURE

    exc_cls = parse_exc_class(reason)
    if exc_cls in _NETWORK_CLASSES:
        return NETWORK_ERROR, EFFECT_COIN_FAILURE

    return NETWORK_ERROR, EFFECT_COIN_FAILURE
