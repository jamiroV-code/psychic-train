"""Service-status incidents (Phase 05a Step I2; contracts REF 6, 9, 11.1; CR-P05-1, CR-P05-4, PVL-05a-7).

Six approved hosts, one source id each, two recorded shapes: Statuspage `GET /api/v2/incidents.json`
(`incidents[]`) and `GET /v3/summary.json` (`generalNotices[]`, the 05b owner-PC probe shape; Q-B7). Same
gate/ledger/report order as the Bybit adapter (`announcements_bybit.gated_get`). Allow-list: incident
name, link, created/updated times and the page's own status and impact words verbatim (`source_state`); update
bodies are never read. A body without the expected shape is `source_unavailable` with `format_failed`, and nothing
is written (the job switches the source off; PVL-05a-7).
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone

import httpx

from api.data.pair_trading import headlines_xml as hx
from api.data.pair_trading.announcements_bybit import FORMAT, REASONS, body_keys, gated_get


@dataclass(frozen=True)
class StatusSource:
    host: str
    shape: str                                  # statuspage-v2 | summary-v3
    coin_id: str | None                         # the chain's own coin; None = market-wide (no token)

    @property
    def url(self) -> str:
        path = "/api/v2/incidents.json" if self.shape == "statuspage-v2" else "/v3/summary.json"
        return f"https://{self.host}{path}"


SOURCES: dict[str, StatusSource] = {
    "status-kraken": StatusSource("status.kraken.com", "statuspage-v2", None),
    "status-coinbase": StatusSource("status.coinbase.com", "statuspage-v2", None),
    "status-solana": StatusSource("status.solana.com", "statuspage-v2", "solana"),
    "status-base": StatusSource("status.base.org", "statuspage-v2", None),
    "status-arbitrum": StatusSource("status.arbitrum.io", "summary-v3-notices", "arbitrum"),
    "status-optimism": StatusSource("status.optimism.io", "summary-v3-notices", "optimism"),   # off: page only
}
RECORD_FIELDS = ("title", "url", "published_at", "updated_at", "source_state")


@dataclass
class StatusResult:
    ok: bool
    reason: str
    requests: int
    records: list[dict] = field(default_factory=list)
    format_failed: bool = False
    status: int = 0                              # HTTP status (probe print)
    body_keys: tuple[str, ...] = ()              # top-level keys of the body (probe shape print)


def _iso(ts) -> str | None:
    if not isinstance(ts, str) or not ts.strip():
        return None
    try:
        t = datetime.fromisoformat(ts.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if t.tzinfo is None:
        return None
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _words(*parts) -> str | None:
    kept = [p.strip() for p in parts if isinstance(p, str) and p.strip()]
    return ", ".join(kept) or None


def _statuspage(body: dict) -> list[dict] | None:
    incs = body.get("incidents")
    if not isinstance(incs, list):
        return None
    page = body.get("page") if isinstance(body.get("page"), dict) else {}
    out = []
    for inc in incs:
        if not isinstance(inc, dict):
            return None
        name, created = inc.get("name"), _iso(inc.get("created_at"))
        url = inc.get("shortlink") or page.get("url")
        if not (isinstance(name, str) and name.strip() and created and isinstance(url, str) and url):
            return None
        out.append({"title": name, "url": url, "published_at": created, "updated_at": _iso(inc.get("updated_at")),
                    "source_state": _words(inc.get("status"), inc.get("impact"))})
    return out


def _summary_v3_notices(body: dict) -> list[dict] | None:
    """05b probe shape (Q-B7): `page{name,url,status}` + `generalNotices[{name,url,createdAt,updatedAt,...}]`; the
    notice `message` is never read; the page's own status word is each notice's `source_state`."""
    notes = body.get("generalNotices")
    if not isinstance(notes, list):
        return None
    page = body.get("page") if isinstance(body.get("page"), dict) else {}
    out = []
    for n in notes:
        if not isinstance(n, dict):
            return None
        name, created = n.get("name"), _iso(n.get("createdAt"))
        url = hx.http_url(n.get("url")) or hx.http_url(page.get("url"))
        if not (isinstance(name, str) and name.strip() and created and isinstance(url, str) and url):
            return None
        out.append({"title": name, "url": url, "published_at": created, "updated_at": _iso(n.get("updatedAt")),
                    "source_state": _words(page.get("status"))})
    return out


SHAPES = {"statuspage-v2": _statuspage, "summary-v3-notices": _summary_v3_notices}


def fetch(ctx, source_id: str, *, client_factory: Callable[[], httpx.Client] | None = None) -> StatusResult:
    src = SOURCES[source_id]
    got = gated_get(ctx, source_id, src.host, src.url, client_factory=client_factory)
    if not got.ok:
        return StatusResult(False, got.reason, got.requests, format_failed=got.reason == FORMAT, status=got.status)
    meta = {"status": got.status, "body_keys": body_keys(got.body)}
    records = SHAPES[src.shape](got.body)
    if records is None:
        return StatusResult(False, FORMAT, got.requests, format_failed=True, **meta)
    return StatusResult(True, "", got.requests, records, **meta)


__all__ = ["SOURCES", "REASONS", "RECORD_FIELDS", "StatusResult", "StatusSource", "fetch"]
