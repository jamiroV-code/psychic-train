"""Install before importing the app. Synthetic SDK injection is explicit and audited."""
import json
import socket
from api.tests.comparison_fixture import root

_installed_root = None
_installed_factory = None


def install(synthetic_factory=None):
    global _installed_root, _installed_factory
    target = root()
    if _installed_root is not None:
        if target != _installed_root or synthetic_factory is not _installed_factory:
            raise RuntimeError("offline guard cannot change root or provider permission")
        return
    import ccxt
    import httpx
    import requests

    from api.tests.comparison_fixture import contained
    attempts = contained(target / "attempts.jsonl")
    synthetic_calls = contained(target / "synthetic-calls.jsonl")
    target.mkdir(parents=True, exist_ok=True)
    attempts.touch(exist_ok=True)

    def record(filename, kind):
        path = attempts if filename == "attempts.jsonl" else synthetic_calls
        with path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"attempt": kind}) + "\n")

    def deny(kind):
        def blocked(*args, **kwargs):
            record("attempts.jsonl", kind)
            raise RuntimeError("offline proof blocked: " + kind)
        return blocked

    ccxt.Exchange.__init__ = deny("exchange-construction")
    ccxt.Exchange.fetch = deny("ccxt-provider-request")
    if synthetic_factory is not None:
        def synthetic(*args, **kwargs):
            try:
                client = synthetic_factory(*args, **kwargs)
            except Exception:
                record("attempts.jsonl", "undeclared-fixture-construction")
                raise
            record("synthetic-calls.jsonl", "fixture-construction")
            return client
        ccxt.hyperliquid = synthetic
    httpx.Client.send = deny("http-provider-request")
    httpx.AsyncClient.send = deny("async-http-provider-request")
    requests.Session.request = deny("requests-provider-request")
    requests.Session.send = deny("requests-provider-send")
    original = socket.socket.connect

    def connect(sock, address):
        # The web server and Windows asyncio socketpair require loopback;
        # HTTP clients remain denied even when their destination is loopback.
        if isinstance(address, tuple) and address[0] in ("127.0.0.1", "::1"):
            return original(sock, address)
        return deny("outbound-socket")(sock, address)

    socket.socket.connect = connect
    socket.socket.connect_ex = deny("outbound-socket-connect-ex")
    socket.socket.sendto = deny("outbound-datagram")
    original_resolve = socket.getaddrinfo
    def resolve(host, *args, **kwargs):
        if host in ("127.0.0.1", "::1", "localhost", None):
            return original_resolve(host, *args, **kwargs)
        return deny("outbound-dns")(host, *args, **kwargs)
    socket.getaddrinfo = resolve
    _installed_root, _installed_factory = target, synthetic_factory
