"""Network denial for tests: `refuse_live_requests` for the whole suite, `deny_network` for real-ASGI tests."""
from __future__ import annotations

import ipaddress
import socket
import threading
from urllib.parse import urlsplit

import httpx
import requests

LOOPBACK = ("localhost", "127.0.0.1", "::1")


def refuse_live_requests(monkeypatch) -> list[str]:
    """Refuse every HTTP request that would leave this machine, and return the list the refused ones are written to.

    Our adapters send through httpx, ccxt through requests. The X reader's curl_cffi process is not covered: its
    tests talk to a local server of their own.
    """
    refused: list[str] = []
    real_sync, real_async = httpx.HTTPTransport.handle_request, httpx.AsyncHTTPTransport.handle_async_request
    real_send = requests.adapters.HTTPAdapter.send

    def refuse(method: str, host: str | None) -> str:
        refused.append(f"{method} {host}")
        return f"tests may not call {host}"

    def handle_request(self, request):
        if request.url.host in LOOPBACK:
            return real_sync(self, request)
        raise httpx.ConnectError(refuse(request.method, request.url.host), request=request)

    async def handle_async_request(self, request):
        if request.url.host in LOOPBACK:
            return await real_async(self, request)
        raise httpx.ConnectError(refuse(request.method, request.url.host), request=request)

    def send(self, request, *args, **kwargs):
        host = urlsplit(request.url).hostname
        if host in LOOPBACK:
            return real_send(self, request, *args, **kwargs)
        raise requests.exceptions.ConnectionError(refuse(request.method, host), request=request)

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle_request)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", handle_async_request)
    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", send)
    return refused


def deny_network(monkeypatch) -> None:
    """Permit numeric loopback connects only during socketpair on that thread.

    Windows asyncio's Proactor loop constructs its self-pipe through Python's
    socketpair fallback. Endpoint code still cannot connect, even to loopback.
    TestClient's in-process ASGI transport is deliberately left untouched.
    """
    plumbing = threading.local()
    original_pair = socket.socketpair
    original_connect = socket.socket.connect

    def refuse(*args, **kwargs):
        raise AssertionError("status must not resolve/connect/admit")

    async def refuse_async(*args, **kwargs):
        refuse()

    def guarded_connect(sock, address):
        if getattr(plumbing, "active", False) and isinstance(address, tuple):
            try:
                loopback = ipaddress.ip_address(address[0]).is_loopback
            except (ValueError, TypeError):
                loopback = False
            if loopback:
                return original_connect(sock, address)
        return refuse()

    def socketpair(*args, **kwargs):
        previous = getattr(plumbing, "active", False)
        plumbing.active = True
        try:
            return original_pair(*args, **kwargs)
        finally:
            plumbing.active = previous

    monkeypatch.setattr(socket, "socketpair", socketpair)
    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", refuse)
    monkeypatch.setattr(socket.socket, "sendto", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", refuse)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", refuse_async)
