"""OS dead-API watchdog probe (`AC14`, `AC19`).

Probes `GET /api/health` plus `supervisor_heartbeat` age in `supervisor.sqlite3`.
On failure past hysteresis, records an urgent `api_unreachable` fault via
`TelegramNotifier` (all Telegram URLs/secrets stay strictly inside Python)
and exits non-zero so `deploy/watch-api.ps1` can restart `mysite-api`.
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import datetime, timezone
from typing import Any

import httpx

from api.data.supervisor_store import SupervisorStore, default_store_path, parse_utc
from api.data.telegram_notifier import TelegramNotifier

logger = logging.getLogger(__name__)

ALERT_KEY = "system:api_unreachable"
DEFAULT_HEARTBEAT_THRESHOLD_SECONDS = 120.0
DEFAULT_HYSTERESIS = 2
DEFAULT_TIMEOUT_SECONDS = 5.0


def probe_once(
    *,
    base_url: str,
    store: SupervisorStore | None = None,
    notifier: TelegramNotifier | None = None,
    transport: httpx.BaseTransport | None = None,
    heartbeat_threshold_seconds: float = DEFAULT_HEARTBEAT_THRESHOLD_SECONDS,
    hysteresis_threshold: int = DEFAULT_HYSTERESIS,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Run one API + supervisor heartbeat health check."""
    now = now_utc or datetime.now(timezone.utc)
    if store is None:
        store = SupervisorStore() if default_store_path().parent.exists() or os.environ.get("SCREENER_DATA_ROOT") else SupervisorStore()
    if notifier is None:
        notifier = TelegramNotifier(store, hysteresis_threshold=hysteresis_threshold)

    health_url = f"{base_url.rstrip('/')}/api/health"
    client_kwargs: dict[str, Any] = {"follow_redirects": False, "timeout": timeout_seconds}
    if transport is not None:
        client_kwargs["transport"] = transport

    reason: str | None = None
    try:
        with httpx.Client(**client_kwargs) as client:
            resp = client.get(health_url)
        if resp.status_code != 200:
            reason = f"http_{resp.status_code}"
        else:
            doc = resp.json()
            if not isinstance(doc, dict) or doc.get("status") != "ok":
                reason = "invalid_health_payload"
    except httpx.TimeoutException:
        reason = "timeout"
    except httpx.HTTPError:
        reason = "network_error"
    except ValueError:
        reason = "invalid_health_payload"

    if reason is None and os.environ.get("SCREENER_REFRESH_WORKER") != "0":
        hb = store.get_heartbeat("freshness-supervisor")
        if hb is not None and hb.get("last_tick_utc"):
            try:
                age = (now - parse_utc(str(hb["last_tick_utc"]))).total_seconds()
                if age > heartbeat_threshold_seconds:
                    reason = "supervisor_heartbeat_expired"
            except Exception:
                reason = "supervisor_heartbeat_corrupt"

    if reason is None:
        rec = notifier.resolve_alert(ALERT_KEY, now_utc=now)
        return {"ok": True, "exit_code": 0, "reason": None, "alert": rec}

    fault = notifier.record_fault(
        ALERT_KEY,
        severity="urgent",
        reason=reason,
        action_required="restart-api",
        immediate=False,
        now_utc=now,
    )
    return {"ok": False, "exit_code": 1, "reason": reason, "alert": fault}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Probe my_site API health and escalate dead API via Telegram")
    parser.add_argument("--url", required=True, help="API base URL, e.g. http://100.x.y.z:8000")
    parser.add_argument("--heartbeat-threshold", type=float, default=DEFAULT_HEARTBEAT_THRESHOLD_SECONDS)
    parser.add_argument("--hysteresis", type=int, default=DEFAULT_HYSTERESIS)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_SECONDS)
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)sZ %(levelname)s %(message)s")
    result = probe_once(
        base_url=args.url,
        heartbeat_threshold_seconds=args.heartbeat_threshold,
        hysteresis_threshold=args.hysteresis,
        timeout_seconds=args.timeout,
    )
    if result["ok"]:
        print("api_health ok")
    else:
        print(f"api_health failed: reason={result['reason']}")
    return int(result["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
