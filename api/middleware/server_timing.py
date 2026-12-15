"""`Server-Timing` as pure ASGI middleware (Timetable v2 Slice 1a, slice spec 4.11; CR-1a-7).

Each HTTP request gets a fresh mutable holder in a `ContextVar` before the app runs; handlers record phases into
it (a mutable holder, because a sync handler runs in a copied context where a plain `ContextVar.set` would not reach
back). On `http.response.start` the header is appended through `MutableHeaders(scope=message)`:

    Server-Timing: snap;dur=0.12;desc="g7", slice;dur=0.41, facets;dur=0.30, ser;dur=0.95, tot;dur=1.90

exactly these five names in this order when a handler recorded any of them (`desc` carries only the snapshot
generation). Other routes (PT-UI-2b1 D-P2b-7: the Screen routes' `read` and `compute`) print the phases they recorded
in recording order, then `tot`; `tot` alone when nothing was recorded. `Timing-Allow-Origin` echoes the request's
`Origin` only when it exactly matches a configured CORS origin, with `Vary: Origin`; never `*`, never the list. Added
last in `main.py`, so it is the outermost layer and sees CORS preflight responses too.
"""
from __future__ import annotations

import contextlib
import time
from collections.abc import Iterable, Iterator
from contextvars import ContextVar

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

PHASES = ("snap", "slice", "facets", "ser")


class Timing:
    """One request's phase durations (ms) and snapshot generation."""
    __slots__ = ("phases", "gen", "t0")

    def __init__(self) -> None:
        self.phases: dict[str, float] = {}
        self.gen: int | None = None
        self.t0 = time.perf_counter()

    def header(self) -> str:
        tot = f"tot;dur={(time.perf_counter() - self.t0) * 1000:.2f}"
        if not self.phases:
            return tot
        if not any(name in self.phases for name in PHASES):
            return ", ".join([*(f"{n};dur={d:.2f}" for n, d in self.phases.items()), tot])
        parts = []
        for name in PHASES:
            part = f"{name};dur={self.phases.get(name, 0.0):.2f}"
            if name == "snap" and self.gen is not None:
                part += f';desc="g{int(self.gen)}"'
            parts.append(part)
        return ", ".join([*parts, tot])


_HOLDER: ContextVar[Timing | None] = ContextVar("server_timing", default=None)


@contextlib.contextmanager
def phase(name: str) -> Iterator[None]:
    """Time one phase of the current request (a no-op outside a request)."""
    holder = _HOLDER.get()
    t = time.perf_counter()
    try:
        yield
    finally:
        if holder is not None:
            holder.phases[name] = holder.phases.get(name, 0.0) + (time.perf_counter() - t) * 1000


def recorder():
    """A `phase` bound to the current request's holder, for work handed to a worker thread."""
    holder = _HOLDER.get()

    @contextlib.contextmanager
    def bound(name: str) -> Iterator[None]:
        t = time.perf_counter()
        try:
            yield
        finally:
            if holder is not None:
                holder.phases[name] = holder.phases.get(name, 0.0) + (time.perf_counter() - t) * 1000
    return bound


def set_generation(gen: int) -> None:
    holder = _HOLDER.get()
    if holder is not None:
        holder.gen = gen


class ServerTimingMiddleware:
    def __init__(self, app: ASGIApp, origins: Iterable[str] = ()) -> None:
        self.app = app
        self.origins = frozenset(origins)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        timing = Timing()
        origin = Headers(scope=scope).get("origin")

        async def send_with_timing(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.append("Server-Timing", timing.header())
                if origin is not None and self.origins:
                    vary = [v.strip().lower() for v in headers.get("vary", "").split(",")]
                    if "origin" not in vary and "*" not in vary:
                        headers.add_vary_header("Origin")
                    if origin in self.origins:
                        headers["Timing-Allow-Origin"] = origin
            await send(message)

        token = _HOLDER.set(timing)
        try:
            await self.app(scope, receive, send_with_timing)
        finally:
            _HOLDER.reset(token)
