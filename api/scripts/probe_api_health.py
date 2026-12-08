"""OS multi-service watchdog probe (`AC14`, `AC19`).

Probes:
- `GET /api/health` plus `supervisor_heartbeat` age in `supervisor.sqlite3` (`system:api_unreachable`)
- optional `--web-url` `GET /` expecting HTTP 200 (`system:web_unreachable`)
- optional Pair Trading collector task/heartbeat (`--pair-cache-root`, `--pair-task-state`,
  `--pair-collector-down`; `system:pair_collector_down`)

On failure past hysteresis (default 1 = immediate escalation on first failure), records an urgent
fault via `TelegramNotifier` (all Telegram URLs/secrets stay strictly inside Python), prints
deterministic `DOWN: <target>` markers, and exits non-zero so `deploy/watch-api.ps1` can restart
only the unhealthy service(s).
"""
from __future__ import annotations

import argparse
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from api.data import logging_config
from api.data.pair_trading.budget import _pid_alive
from api.data.supervisor_store import SupervisorStore, default_store_path, parse_utc
from api.data.telegram_notifier import TelegramNotifier

logger = logging.getLogger(__name__)

ALERT_KEY = "system:api_unreachable"
WEB_ALERT_KEY = "system:web_unreachable"
PAIR_COLLECTOR_ALERT_KEY = "system:pair_collector_down"
DEFAULT_HEARTBEAT_THRESHOLD_SECONDS = 120.0
DEFAULT_PAIR_HEARTBEAT_THRESHOLD_SECONDS = 300.0
DEFAULT_HYSTERESIS = 1
DEFAULT_TIMEOUT_SECONDS = 8.0


def _probe_api(
    *,
    base_url: str,
    store: SupervisorStore,
    client_kwargs: dict[str, Any],
    heartbeat_threshold_seconds: float,
    now: datetime,
) -> str | None:
    health_url = f"{base_url.rstrip('/')}/api/health"
    reason: str | None = None
    for attempt in range(2):
        try:
            with httpx.Client(**client_kwargs) as client:
                resp = client.get(health_url)
            if resp.status_code != 200:
                reason = f"http_{resp.status_code}"
            else:
                doc = resp.json()
                if not isinstance(doc, dict) or doc.get("status") != "ok":
                    reason = "invalid_health_payload"
            break
        except httpx.TimeoutException:
            if attempt == 0:
                continue
            reason = "timeout"
        except httpx.HTTPError:
            reason = "network_error"
            break
        except ValueError:
            reason = "invalid_health_payload"
            break

    if reason is None and os.environ.get("SCREENER_REFRESH_WORKER") != "0":
        hb = store.get_heartbeat("freshness-supervisor")
        if hb is not None and hb.get("last_tick_utc"):
            try:
                age = (now - parse_utc(str(hb["last_tick_utc"]))).total_seconds()
                if age > heartbeat_threshold_seconds:
                    reason = "supervisor_heartbeat_expired"
            except Exception:
                reason = "supervisor_heartbeat_corrupt"
    return reason


def _probe_web(*, web_url: str, client_kwargs: dict[str, Any]) -> str | None:
    target_url = f"{web_url.rstrip('/')}/"
    try:
        with httpx.Client(**client_kwargs) as client:
            resp = client.get(target_url)
        if resp.status_code != 200:
            return f"http_{resp.status_code}"
        return None
    except httpx.TimeoutException:
        return "timeout"
    except httpx.HTTPError:
        return "network_error"


def _collector_heartbeat_ok(pair_cache_root, threshold_seconds: float, now: datetime) -> bool:
    # Fail-closed: any missing/corrupt/pid-less heartbeat is "not ok". A pid reused within the threshold window
    # could read as alive; the heartbeat goes stale after the threshold, so that window is short.
    if pair_cache_root is None or not str(pair_cache_root).strip():
        return False
    hb_path = Path(pair_cache_root) / "pair_trading" / "_collector" / "heartbeat.json"
    try:
        doc = json.loads(hb_path.read_text(encoding="utf-8"))
        if not isinstance(doc, dict) or doc.get("stopped_at") or not doc.get("last_tick"):
            return False
        if (now - parse_utc(str(doc["last_tick"]))).total_seconds() > threshold_seconds:
            return False
        pid = int(doc["pid"])
    except Exception:
        return False
    return pid > 0 and _pid_alive(pid)


def _probe_pair_collector(
    *,
    pair_cache_root: str | Path | None,
    pair_collector_down: bool,
    pair_task_state: str | None,
    pair_heartbeat_threshold_seconds: float,
    now: datetime,
) -> str | None:
    if pair_collector_down:
        return "collector_down"

    if pair_task_state is not None and pair_task_state.strip():
        norm_state = pair_task_state.strip().lower()
        if norm_state == "disabled":
            return None
        if norm_state != "running":
            # A live collector (fresh heartbeat + alive pid) is healthy even when the Scheduled Task no longer
            # tracks it (orphaned process): restarting the task only fails with "another collector running".
            if _collector_heartbeat_ok(pair_cache_root, pair_heartbeat_threshold_seconds, now):
                return None
            return f"task_{norm_state}"

    if pair_cache_root is None or not str(pair_cache_root).strip():
        return None

    hb_path = Path(pair_cache_root) / "pair_trading" / "_collector" / "heartbeat.json"
    if not hb_path.is_file():
        return "heartbeat_missing"
    try:
        doc = json.loads(hb_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "heartbeat_corrupt"
    if not isinstance(doc, dict):
        return "heartbeat_corrupt"
    if doc.get("stopped_at"):
        return "collector_stopped"
    tick = doc.get("last_tick")
    if not tick:
        return "heartbeat_corrupt"
    try:
        age = (now - parse_utc(str(tick))).total_seconds()
    except Exception:
        return "heartbeat_corrupt"
    if age > pair_heartbeat_threshold_seconds:
        return "heartbeat_expired"
    if "pid" in doc and doc["pid"] is not None:
        try:
            pid_int = int(doc["pid"])
        except (TypeError, ValueError):
            return "heartbeat_corrupt"
        if pid_int <= 0 or not _pid_alive(pid_int):
            return "collector_pid_dead"
    return None


def probe_once(
    *,
    base_url: str,
    web_url: str | None = None,
    pair_cache_root: str | Path | None = None,
    pair_collector_down: bool = False,
    pair_task_state: str | None = None,
    pair_heartbeat_threshold_seconds: float = DEFAULT_PAIR_HEARTBEAT_THRESHOLD_SECONDS,
    store: SupervisorStore | None = None,
    notifier: TelegramNotifier | None = None,
    transport: httpx.BaseTransport | None = None,
    heartbeat_threshold_seconds: float = DEFAULT_HEARTBEAT_THRESHOLD_SECONDS,
    hysteresis_threshold: int = DEFAULT_HYSTERESIS,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Run one multi-service health check (API + optional Web + optional Pair Collector)."""
    now = now_utc or datetime.now(timezone.utc)
    if store is None:
        store = SupervisorStore() if default_store_path().parent.exists() or os.environ.get("SCREENER_DATA_ROOT") else SupervisorStore()
    if notifier is None:
        notifier = TelegramNotifier(store, hysteresis_threshold=hysteresis_threshold)

    immediate = int(hysteresis_threshold) <= 1
    client_kwargs: dict[str, Any] = {"follow_redirects": False, "timeout": timeout_seconds}
    if transport is not None:
        client_kwargs["transport"] = transport

    api_reason = _probe_api(
        base_url=base_url,
        store=store,
        client_kwargs=client_kwargs,
        heartbeat_threshold_seconds=heartbeat_threshold_seconds,
        now=now,
    )
    if api_reason is None:
        api_alert = notifier.resolve_alert(ALERT_KEY, now_utc=now)
    else:
        api_alert = notifier.record_fault(
            ALERT_KEY,
            severity="urgent",
            reason=api_reason,
            action_required="restart-api",
            immediate=immediate,
            now_utc=now,
        )

    web_probed = web_url is not None and bool(str(web_url).strip())
    web_reason: str | None = None
    web_alert: dict[str, Any] | None = None
    if web_probed:
        web_reason = _probe_web(web_url=str(web_url), client_kwargs=client_kwargs)
        if web_reason is None:
            web_alert = notifier.resolve_alert(WEB_ALERT_KEY, now_utc=now)
        else:
            web_alert = notifier.record_fault(
                WEB_ALERT_KEY,
                severity="urgent",
                reason=web_reason,
                action_required="restart-web",
                immediate=immediate,
                now_utc=now,
            )

    pair_task_norm = pair_task_state.strip().lower() if pair_task_state is not None else ""
    pair_probed = bool(
        pair_collector_down
        or (pair_cache_root is not None and bool(str(pair_cache_root).strip()))
        or (bool(pair_task_norm) and pair_task_norm != "disabled")
    )
    if pair_task_norm == "disabled" and not pair_collector_down:
        pair_probed = False

    pair_reason: str | None = None
    pair_alert: dict[str, Any] | None = None
    if pair_probed:
        pair_reason = _probe_pair_collector(
            pair_cache_root=pair_cache_root,
            pair_collector_down=pair_collector_down,
            pair_task_state=pair_task_state,
            pair_heartbeat_threshold_seconds=pair_heartbeat_threshold_seconds,
            now=now,
        )
        if pair_reason is None:
            pair_alert = notifier.resolve_alert(PAIR_COLLECTOR_ALERT_KEY, now_utc=now)
        else:
            pair_alert = notifier.record_fault(
                PAIR_COLLECTOR_ALERT_KEY,
                severity="urgent",
                reason=pair_reason,
                action_required="restart-pair-collector",
                immediate=immediate,
                now_utc=now,
            )

    down_targets: list[str] = []
    if api_reason is not None:
        down_targets.append("api")
    if web_probed and web_reason is not None:
        down_targets.append("web")
    if pair_probed and pair_reason is not None:
        down_targets.append("pair_collector")

    overall_ok = len(down_targets) == 0
    first_reason = api_reason or web_reason or pair_reason
    return {
        "ok": overall_ok,
        "exit_code": 0 if overall_ok else 1,
        "reason": first_reason,
        "alert": api_alert,
        "api_ok": api_reason is None,
        "api_reason": api_reason,
        "web_ok": (web_reason is None) if web_probed else None,
        "web_reason": web_reason,
        "pair_collector_ok": (pair_reason is None) if pair_probed else None,
        "pair_collector_reason": pair_reason,
        "down_targets": down_targets,
        "alerts": {"api": api_alert, "web": web_alert, "pair_collector": pair_alert},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Probe my_site API, Web, and Pair Collector health via Telegram")
    parser.add_argument("--url", required=True, help="API base URL, e.g. http://100.x.y.z:8000")
    parser.add_argument("--web-url", default=None, help="Optional Web base URL, e.g. http://100.x.y.z:3000")
    parser.add_argument("--pair-cache-root", default=None, help="Optional Pair Trading cache root containing pair_trading/_collector/heartbeat.json")
    parser.add_argument("--pair-task-state", default=None, help="Optional Scheduled Task state for mysite-pair-collector (e.g. Running, Ready, Disabled)")
    parser.add_argument("--pair-collector-down", action="store_true", help="Explicitly mark Pair Trading collector down")
    parser.add_argument("--pair-heartbeat-threshold", type=float, default=DEFAULT_PAIR_HEARTBEAT_THRESHOLD_SECONDS)
    parser.add_argument("--heartbeat-threshold", type=float, default=DEFAULT_HEARTBEAT_THRESHOLD_SECONDS)
    parser.add_argument("--hysteresis", type=int, default=DEFAULT_HYSTERESIS)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_SECONDS)
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)sZ %(levelname)s %(message)s")
    logging_config.configure_service_logging("watch-api")
    result = probe_once(
        base_url=args.url,
        web_url=args.web_url,
        pair_cache_root=args.pair_cache_root,
        pair_collector_down=args.pair_collector_down,
        pair_task_state=args.pair_task_state,
        pair_heartbeat_threshold_seconds=args.pair_heartbeat_threshold,
        heartbeat_threshold_seconds=args.heartbeat_threshold,
        hysteresis_threshold=args.hysteresis,
        timeout_seconds=args.timeout,
    )
    if result["ok"]:
        print("api_health ok")
    else:
        print(f"api_health failed: reason={result['reason']}")
        for target in result["down_targets"]:
            print(f"DOWN: {target}")
    return int(result["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
