"""Shared IPv4 HTTP client factory for spot-volume venue fetchers (AC-A11)."""
from __future__ import annotations

import httpx

from api.data.attention import spot_volume


def make_client(*, timeout: float = spot_volume.TIMEOUT, follow_redirects: bool = True) -> httpx.Client:
    """Build an httpx.Client bound to IPv4 (0.0.0.0) so proxy env vars are ignored."""
    transport = httpx.HTTPTransport(local_address="0.0.0.0")
    return httpx.Client(transport=transport, follow_redirects=follow_redirects, timeout=timeout)
