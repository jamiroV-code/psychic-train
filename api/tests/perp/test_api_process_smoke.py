"""Loopback-only API process smoke with isolated roots and outbound socket guard."""
from __future__ import annotations

import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]


def _port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def _port_was_taken(exit_code: int | None, port: int, log: str) -> bool:
    """uvicorn stops with the same exit code for a taken port and for a failed start; only its log tells them apart.
    The API itself must have started well, and the only error may be uvicorn's own line about this port."""
    errors = [line for line in log.splitlines() if line.startswith(("ERROR", "CRITICAL", "Traceback"))]
    bind = rf"ERROR: +\[Errno (98|10048)\] error while attempting to bind on address \('127\.0\.0\.1', {port}\): "
    return exit_code == 3 and "Application startup complete." in log and len(errors) == 1 and re.match(bind, errors[0]) is not None


def _said(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _loopback_get(url: str, timeout: float = 1.0):
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return response.status, response.read()


def _stop_process_tree(process: subprocess.Popen) -> None:
    if process.poll() is None and os.name == "nt":
        taskkill = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "taskkill.exe"
        subprocess.run(
            [str(taskkill), "/PID", str(process.pid), "/T", "/F"],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5,
        )
    elif process.poll() is None:
        process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def _wait_for_log_release(path: Path) -> None:
    # Uvicorn's child may keep inherited stdout open briefly after tree termination.
    deadline = time.monotonic() + 5.0
    while True:
        try:
            path.unlink()
            return
        except FileNotFoundError:
            return
        except PermissionError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.05)


def test_api_starts_and_serves_perp_on_loopback_only(tmp_path):
    with tempfile.TemporaryDirectory(prefix="perp-process-", dir=tmp_path) as raw_root:
        root = Path(raw_root)
        guard = root / "guard"
        guard.mkdir()
        (guard / "sitecustomize.py").write_text(
            "import socket\n"
            "_connect = socket.socket.connect\n"
            "def _guarded_connect(self, address):\n"
            "    host = address[0] if isinstance(address, tuple) else address\n"
            "    if host not in ('127.0.0.1', '::1'):\n"
            "        raise OSError('outbound network disabled in smoke test')\n"
            "    return _connect(self, address)\n"
            "socket.socket.connect = _guarded_connect\n"
            "_getaddrinfo = socket.getaddrinfo\n"
            "def _guarded_getaddrinfo(host, *args, **kwargs):\n"
            "    if host not in ('127.0.0.1', '::1'):\n"
            "        raise OSError('outbound DNS disabled in smoke test')\n"
            "    return _getaddrinfo(host, *args, **kwargs)\n"
            "socket.getaddrinfo = _guarded_getaddrinfo\n",
            encoding="utf-8",
        )
        env = os.environ.copy()
        env.update({
            "SCREENER_CACHE_ROOT": str(root / "cache"),
            "SCREENER_PERP_ROOT": str(root / "perp"),
            "SCREENER_REFRESH_WORKER": "0",
            "SCREENER_ATTENTION_PC_WORKER": "0",
            "WEB_CONCURRENCY": "4",
            "PYTHONPATH": os.pathsep.join((str(guard), str(REPO_ROOT))),
            "PYTHONDONTWRITEBYTECODE": "1",
        })
        process = None
        for attempt in range(3):
            port, log_path = _port(), root / f"api-{attempt}.log"
            with log_path.open("wb") as log:
                process = subprocess.Popen(
                    [sys.executable, "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1",
                     "--port", str(port), "--workers", "1"],
                    cwd=REPO_ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                )
                try:
                    deadline = time.monotonic() + 20
                    while time.monotonic() < deadline:
                        if process.poll() is not None:
                            break
                        try:
                            status, _ = _loopback_get(f"http://127.0.0.1:{port}/api/health")
                            if status == 200:
                                break
                        except (OSError, urllib.error.URLError, TimeoutError):
                            time.sleep(0.1)
                    else:
                        pytest.fail(f"API process did not become healthy on 127.0.0.1 in 20 seconds:\n{_said(log_path)[-4000:]}")
                    if process.poll() is not None:
                        said = _said(log_path)
                        if attempt < 2 and _port_was_taken(process.returncode, port, said):        # another test took it between `_port` and the start
                            continue
                        pytest.fail(f"the API stopped at its start with exit code {process.returncode}:\n{said[-4000:]}")
                    status, body = _loopback_get(
                        f"http://127.0.0.1:{port}/api/perp/series?symbol=BTC&start=2026-01-01&end=2026-01-01",
                        timeout=5.0,
                    )
                    assert status == 200 and b'"history_from":null' in body
                    assert process.poll() is None and f"Uvicorn running on http://127.0.0.1:{port}" in _said(log_path), "another process answered on this port"
                    break
                finally:
                    _stop_process_tree(process)
        assert process is not None and process.poll() is not None
        _wait_for_log_release(log_path)
    assert not root.exists()


STARTED = "INFO:     Waiting for application startup.\nINFO:     Application startup complete.\n"
TAKEN = "ERROR:    [Errno 98] error while attempting to bind on address ('127.0.0.1', 4242): address already in use\n"


@pytest.mark.parametrize(("code", "log", "again"), [
    (3, STARTED + TAKEN, True),
    (3, STARTED + TAKEN.replace("98", "10048").replace("address already in use", "[winerror 10048] only one usage"), True),
    (1, STARTED + TAKEN, False),
    (3, TAKEN, False),                                                      # the API had not started yet: something else of ours wants that port
    (3, STARTED + TAKEN.replace("4242", "8000"), False),
    (3, STARTED + "ERROR:    a worker failed: address already in use\n", False),
    (3, STARTED + "Traceback (most recent call last):\n" + TAKEN, False),
    (3, "ERROR:    Application startup failed. Exiting.\n", False),
])
def test_only_a_taken_port_gets_another_try(code, log, again):
    assert _port_was_taken(code, 4242, log) is again
