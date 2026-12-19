"""Keeps the API listening on Windows after a client drops out while it connects.

asyncio's Proactor loop closes the LISTENING socket when one accept ends in an `OSError`: the process stays up and
every later visitor is refused, until the watchdog restarts it (seen live 19-12-26; reproduced in
`api/tests/test_accept_retry.py`). `install()` makes the accept step ask again after such a drop-out. Any other error,
and a closed listener, still reach asyncio unchanged. Nothing happens on other systems.
"""
from __future__ import annotations

import asyncio
import logging
import sys

log = logging.getLogger(__name__)

# The client's side of the connection is gone: 64 network name no longer available, 1236 aborted by the local system,
# 10053 aborted, 10054 reset, 10057 no longer connected.
CLIENT_GONE = frozenset({64, 1236, 10053, 10054, 10057})
PAUSE_S = 0.05                  # before asking again when the accept call itself fails, or after many failures in a row
IN_A_ROW = 100                  # failures without one connection: the network itself may be down, so slow down and say so


def _client_gone(exc: BaseException | None) -> bool:
    return isinstance(exc, OSError) and getattr(exc, "winerror", None) in CLIENT_GONE


def wrap(accept):
    """`IocpProactor.accept` whose future ends only with a connection, a cancel or an error of the listener itself."""

    def accept_retrying(self, listener):
        loop = self._loop
        outer = loop.create_future()
        inner: list = [None]
        failures = 0

        def ask():
            if outer.done():
                return
            try:
                inner[0] = accept(self, listener)
            except OSError as exc:
                if _client_gone(exc) and listener.fileno() != -1:
                    loop.call_later(PAUSE_S, ask)
                else:
                    outer.set_exception(exc)
                return
            inner[0].add_done_callback(answered)

        def answered(f):
            nonlocal failures
            if outer.done():                                   # cancelled while this answer was on its way
                if not f.cancelled() and f.exception() is None:
                    f.result()[0].close()
                return
            if f.cancelled():
                outer.cancel()
            elif f.exception() is None:
                outer.set_result(f.result())
            elif _client_gone(f.exception()) and listener.fileno() != -1:
                failures += 1
                if failures < IN_A_ROW:
                    ask()
                    return
                if failures == IN_A_ROW:
                    log.warning("%d connections in a row ended while connecting; still listening", failures)
                loop.call_later(PAUSE_S, ask)
            else:
                outer.set_exception(f.exception())

        def ended(f):
            if f.cancelled() and inner[0] is not None and not inner[0].done():
                inner[0].cancel()

        outer.add_done_callback(ended)
        ask()
        return outer

    accept_retrying.retries_client_drops = True
    return accept_retrying


def install() -> bool:
    """True when the running Python uses the Windows loop and the accept step now retries."""
    if sys.platform != "win32":
        return False
    proactor = asyncio.IocpProactor
    if not getattr(proactor.accept, "retries_client_drops", False):
        proactor.accept = wrap(proactor.accept)
    return True
