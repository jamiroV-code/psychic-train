"""Keeps the three answers every Screen page asks for first (`/conditions`, `/screen/co-movement`, `/screen` at their
defaults) computed, so a visitor rarely waits for them after an hour closes or after the API starts. While it runs, a bar write no longer
makes a visitor wait either (`screen.serve_stale`).

One daemon thread. A pass with nothing changed costs a few file-time reads; after a new hour or a bar write it computes
each answer once, one after the other. Store reads only: no provider call. Started by the API lifespan unless
`SCREENER_REFRESH_WORKER=0`.
"""
from __future__ import annotations

import logging
import threading
from datetime import datetime, timezone

from api.analytics.pair_trading import co_movement, conditions, screen

log = logging.getLogger(__name__)
EVERY_S = 30.0


def warm_once(now: datetime | None = None) -> int:
    """Asks for each default answer once; returns how many answered. One that fails never stops the others."""
    now = now or datetime.now(timezone.utc)
    done = 0
    for name, build in (("conditions", lambda: conditions.build_conditions(None, now)),
                        ("co-movement", lambda: co_movement.build_co_movement(None, None, [], None, now)),
                        ("screen", lambda: screen.build_screen(None, None, None, [], now))):
        try:
            build()
            done += 1
        except Exception:              # noqa: BLE001 - the request itself answers with the named state
            log.warning("pair trading warm-up: %s failed", name, exc_info=True)
    return done


class Warmer:
    def __init__(self, every_s: float = EVERY_S):
        self._every_s = every_s
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is None:
            screen.serve_stale(True)
            self._thread = threading.Thread(target=self._run, name="pair-trading-warm", daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        screen.serve_stale(False)

    def _run(self) -> None:
        while not self._stop.is_set():
            warm_once()
            self._stop.wait(self._every_s)
