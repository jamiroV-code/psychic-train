"""Shared CoinGecko Demo-plan client (contracts REF 16, REF 9 order; Phase 06 Stage 1 S1-CG1; read by 04, 06, 08).

One entry point, `get(source_id, path, params, *, ctx, transport=None)`, in this order: the source gate
(`ctx.permits`, then `sources.gated_client`), the Demo key read at call time from `PAIR_TRADING_COINGECKO_DEMO_KEY`
(unset or empty: `Demo key missing`, no request, never keyless), the shared ledger (`ctx.ledger.acquire` on
`api.coingecko.com`), one request with the key only in the `x-cg-demo-api-key` header, and `ctx.ledger.report` in a
`finally`, so a 429 or 403 halts the host for every ledger caller. The key is never put in a URL, a log line, an
exception text or a returned value. No other module holds the key name, the header or the URL root.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass

import httpx

from api.data.pair_trading import budget, sources

KEY_ENV = "PAIR_TRADING_COINGECKO_DEMO_KEY"
KEY_HEADER = "x-cg-demo-api-key"
BASE_URL = "https://api.coingecko.com/api/v3"
HOST = "api.coingecko.com"
USER_AGENT = "justowling-pair-trading/1.0"
TIMEOUT_S = 20.0
ACQUIRE_TIMEOUT_S = 5.0

NOT_APPROVED = "source-not-approved"
KEY_MISSING = "Demo key missing"
KEY_REJECTED = "Demo key rejected"
RATE_LIMITED = "rate-limited"
MONTHLY = budget.MONTHLY_REASON                 # "monthly-budget-reached"
HALTED = "halted"
KEY_ERROR_CODES = {10002, 10010, 10011}         # missing key, invalid key, Demo key on the wrong root URL


@dataclass(frozen=True)
class CgResult:
    ok: bool
    status: int                                 # HTTP status; 0 when no answer
    body: bytes | None
    reason: str                                 # "" when ok; otherwise a REF 16.3 reason or "HTTP <n>"
    requests: int                               # 0 when nothing was sent

    @property
    def stop(self) -> bool:
        """The calling job ends its run (key problems, ledger refusals, 429)."""
        return not self.ok and self.reason in (NOT_APPROVED, KEY_MISSING, KEY_REJECTED, RATE_LIMITED, MONTHLY,
                                               HALTED)


def _new_client() -> httpx.Client:
    return httpx.Client(timeout=TIMEOUT_S, follow_redirects=False)


def _error_code(body: bytes) -> int | None:
    try:
        doc = json.loads(body)
    except ValueError:
        return None
    st = doc.get("status") if isinstance(doc, dict) else None
    code = st.get("error_code") if isinstance(st, dict) else (doc.get("error_code") if isinstance(doc, dict)
                                                              else None)
    return code if isinstance(code, int) else None


def _classify(status: int, body: bytes) -> str:
    if 200 <= status < 300:
        return ""
    if status == 401 or (status == 403 and _error_code(body) in KEY_ERROR_CODES):
        return KEY_REJECTED
    if status == 429:
        return RATE_LIMITED
    return f"HTTP {status}"


def get(source_id: str, path: str, params: dict, *, ctx, transport: httpx.Client | None = None) -> CgResult:
    if not ctx.permits(source_id, "collect"):
        return CgResult(False, 0, None, NOT_APPROVED, 0)
    key = (os.environ.get(KEY_ENV) or "").strip()
    if not key:
        return CgResult(False, 0, None, KEY_MISSING, 0)
    client = sources.gated_client(source_id, "collect", lambda: transport if transport is not None else _new_client())
    if client is None:
        return CgResult(False, 0, None, NOT_APPROVED, 0)
    grant = ctx.ledger.acquire(HOST, 1, caller=source_id, timeout_s=ACQUIRE_TIMEOUT_S, clock=ctx.clock,
                               sleep=ctx.sleep)
    if isinstance(grant, budget.Refused):
        if transport is None:
            client.close()
        reason = MONTHLY if grant.reason == MONTHLY else HALTED if grant.reason == "halted" else RATE_LIMITED
        return CgResult(False, 0, None, reason, 0)
    status, body = 0, b""
    try:
        resp = client.get(BASE_URL + path, params=params,
                          headers={KEY_HEADER: key, "User-Agent": USER_AGENT, "Accept": "application/json"})
        status, body = resp.status_code, resp.content
    except Exception as exc:  # noqa: BLE001 - the type only: a message may carry request details
        return CgResult(False, 0, None, f"request failed: {type(exc).__name__}", 1)
    finally:
        ctx.ledger.report(HOST, used_weight_header=None, status=status, clock=ctx.clock)
        if transport is None:
            client.close()
    reason = _classify(status, body)
    return CgResult(not reason, status, body if not reason else None, reason, 1)


def _pick(obj, parts: list[str]):
    if not isinstance(obj, dict) or parts[0] not in obj:
        return None, False
    if len(parts) == 1:
        return obj[parts[0]], True
    return _pick(obj[parts[0]], parts[1:])


def project(rows: list[dict], allowed: tuple[str, ...]) -> list[dict]:
    """Keep only the allowed (dotted) paths of each row; every other field is dropped (REF 13 excluded list)."""
    out = []
    for row in rows:
        kept: dict = {}
        for path in allowed:
            parts = path.split(".")
            value, found = _pick(row, parts)
            if not found:
                continue
            node = kept
            for p in parts[:-1]:
                node = node.setdefault(p, {})
            node[parts[-1]] = value
        out.append(kept)
    return out
