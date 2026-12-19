"""A client that drops out while it connects must not stop the API from listening (19-12-26)."""
from __future__ import annotations

import asyncio
import sys
import time

import pytest

from api import accept_retry


class Conn:
    closed = False

    def close(self):
        self.closed = True


class Listener:
    def __init__(self, fd=5):
        self.fd = fd

    def fileno(self):
        return self.fd


def _gone(code=64):
    exc = OSError("client gone")
    exc.winerror = code
    return exc


def _run(answers, listener=None, then=None):
    """Runs the wrapped accept over scripted answers: an exception to raise, ("later", exc) or a result."""
    asked = []

    async def main():
        loop = asyncio.get_running_loop()
        left = list(answers)

        def accept(self, _listener):
            asked.append(1)
            a = left.pop(0)
            if isinstance(a, Exception):
                raise a
            f = loop.create_future()
            if a is not None:
                f.set_exception(a[1]) if a[0] == "later" else f.set_result(a)
            return f

        class Proactor:
            _loop = loop

        out = accept_retry.wrap(accept)(Proactor(), listener or Listener())
        if then:
            return await then(out)
        return await asyncio.wait_for(out, 2)

    return asyncio.run(main()), len(asked)


@pytest.mark.parametrize("code", sorted(accept_retry.CLIENT_GONE))
def test_a_dropped_client_is_skipped_and_the_next_one_is_accepted(code):
    good = (Conn(), ("127.0.0.1", 1))
    assert _run([("later", _gone(code)), _gone(code), good]) == (good, 3)


def test_many_failures_in_a_row_slow_down_and_are_logged_once(monkeypatch, caplog):
    monkeypatch.setattr(accept_retry, "IN_A_ROW", 3)
    good = (Conn(), ("127.0.0.1", 1))
    start = time.perf_counter()
    assert _run([("later", _gone())] * 5 + [good]) == (good, 6)
    assert time.perf_counter() - start >= accept_retry.PAUSE_S * 2
    assert len([r for r in caplog.records if r.name == accept_retry.log.name]) == 1


def test_another_error_and_a_closed_listener_still_surface():
    with pytest.raises(OSError):
        _run([("later", _gone(10022)), None])
    with pytest.raises(OSError):
        _run([("later", _gone()), None], Listener(-1))


def test_a_cancel_ends_the_waiting_accept():
    async def cancel(out):
        out.cancel()
        with pytest.raises(asyncio.CancelledError):
            await out
        return out.cancelled()

    assert _run([None], then=cancel) == (True, 1)


def test_install_is_done_once_on_windows_and_never_elsewhere():
    assert accept_retry.install() is (sys.platform == "win32")
    if sys.platform == "win32":
        first = asyncio.IocpProactor.accept
        accept_retry.install()
        assert asyncio.IocpProactor.accept is first and first.retries_client_drops
