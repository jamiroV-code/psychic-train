"""Pacer adapter backed by the cross-process pair-trading budget ledger."""

from __future__ import annotations

import time
from collections.abc import Callable

import httpx

from api.data.pair_trading import budget


class LedgerRefused(Exception):
    """Raised when the budget ledger refuses an attention request."""

    def __init__(self, key: str, reason: str, retry_at: float | None = None) -> None:
        self.key = key
        self.reason = reason
        self.retry_at = retry_at
        super().__init__(f"{key} refused ({reason}, retry_at={retry_at})")


class LedgerPacer:
    """Adapter presenting http_retry's Pacer interface over budget.acquire/report."""

    def __init__(
        self,
        key: str,
        weight: int = 1,
        caller: str = "attention",
        timeout_s: float = 30.0,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.key = key
        self.weight = weight
        self.caller = caller
        self.timeout_s = timeout_s
        self.clock = clock

    def wait(self, sleep: Callable[[float], None] = time.sleep) -> budget.Grant:
        """Acquire a budget grant, waiting via ``sleep`` or raising ``LedgerRefused``."""
        res = budget.acquire(
            self.key,
            self.weight,
            caller=self.caller,
            timeout_s=self.timeout_s,
            clock=self.clock,
            sleep=sleep,
        )
        if isinstance(res, budget.Refused):
            raise LedgerRefused(res.host, res.reason, res.retry_at)
        return res

    def record_429(self) -> None:
        """No-op: 429 status is recorded via ``report(resp)``."""

    def record_ok(self) -> None:
        """No-op: 2xx status is recorded via ``report(resp)``."""

    def report(self, resp: httpx.Response) -> None:
        """Report an HTTP response's status and Binance used-weight header to the ledger."""
        raw = resp.headers.get("x-mbx-used-weight-1m")
        used_weight: int | None = None
        if raw is not None:
            try:
                used_weight = int(raw)
            except (TypeError, ValueError):
                used_weight = None
        budget.report(
            self.key,
            used_weight_header=used_weight,
            status=resp.status_code,
            clock=self.clock,
        )

    def report_remote(self, remaining: int, reset_at: float) -> None:
        """Report remote remaining-quota headers (e.g. GitHub) to the ledger without altering HTTP halt state."""
        budget.report(
            self.key,
            used_weight_header=None,
            status=None,
            clock=self.clock,
            remaining=remaining,
            reset_at=reset_at,
        )
