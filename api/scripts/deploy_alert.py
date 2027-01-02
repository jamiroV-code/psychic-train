"""One-shot deploy failure alert for the PC PowerShell launchers.

`deploy/_common.ps1` `Send-DeployAlert` calls this after a failed web build, swap, dependency
sync, API restart or PC attention refresh (fatal step or verifier). It records an urgent fault through `TelegramNotifier` (all Telegram URLs and
secrets stay in Python), so a repeated failure of the same kind is deduplicated: one message, not
a loop. A fault that is still failing is sent again once a day (REPEAT_AFTER_SECONDS), so one
lost message cannot hide a pinned stale build. `--resolve` clears the fault after a success.
"""
from __future__ import annotations

import argparse
import logging
from datetime import datetime
from typing import Any

from api.data import logging_config
from api.data.supervisor_store import SupervisorStore
from api.data.telegram_notifier import TelegramNotifier

KEYS = ("web_build_failed", "api_sync_failed", "attention_refresh_failed", "attention_voices_failed", "attention_social_keys_missing", "pair_collector_restart_failed")
REPEAT_AFTER_SECONDS = 24 * 3600.0
# These rounds run between 01:30 and 06:30: nobody is woken for them. What still fails at 07:00 is told then, and again every next morning.
CALM, CALM_REPEAT = ("attention_voices_failed",), 18 * 3600.0


def _alert_key(key: str) -> str:
    return f"system:{key}"


def raise_alert(
    *, key: str, reason: str, notifier: TelegramNotifier | None = None, now_utc: datetime | None = None
) -> dict[str, Any]:
    notifier = notifier or TelegramNotifier(SupervisorStore(), hysteresis_threshold=1)
    return notifier.record_fault(
        _alert_key(key),
        severity="warning" if key in CALM else "urgent",
        reason=reason,
        action_required="check-deploy-log",
        immediate=True,
        now_utc=now_utc,
        repeat_after_seconds=CALM_REPEAT if key in CALM else REPEAT_AFTER_SECONDS,
    )


def resolve(*, key: str, notifier: TelegramNotifier | None = None, now_utc: datetime | None = None) -> dict[str, Any]:
    notifier = notifier or TelegramNotifier(SupervisorStore(), hysteresis_threshold=1)
    return notifier.resolve_alert(_alert_key(key), now_utc=now_utc)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Record or resolve a deploy failure alert via Telegram")
    parser.add_argument("--key", required=True, choices=KEYS)
    parser.add_argument("--reason", default="unknown_error")
    parser.add_argument("--resolve", action="store_true")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)sZ %(levelname)s %(message)s")
    logging_config.configure_service_logging("deploy-alert")
    if args.resolve:
        resolve(key=args.key)
        print(f"deploy_alert resolved {args.key}")
    else:
        result = raise_alert(key=args.key, reason=args.reason)
        print(f"deploy_alert {args.key} action={result.get('action')} sent={result.get('sent')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
