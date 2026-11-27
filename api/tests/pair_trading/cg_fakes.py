"""Shared fakes for the Phase 06 Stage 1 CoinGecko tests: a recording ledger, a fake codec, approved rows."""
from __future__ import annotations

import base64
import json
import os

import httpx

from api.data.pair_trading import budget, collector

FAKE_KEY = "CG-planted-fake-key-0000000"


class Ledger:
    def __init__(self, refuse: str | None = None):
        self.refuse, self.acquired, self.reports = refuse, [], []

    def acquire(self, host, weight, *, caller, timeout_s, clock, sleep):
        if self.refuse:
            return budget.Refused(host, self.refuse, None)
        self.acquired.append((host, weight, caller, timeout_s))
        return budget.Grant(host, weight, caller, clock())

    def report(self, host, *, used_weight_header, status, clock=None):
        self.reports.append((host, status))

    def snapshot(self, *, clock):
        return {}


class FakeCodec:
    """Reversible and visibly not plain JSON on disk."""
    PREFIX = b"FAKECODEC1:"

    def encode(self, data: bytes) -> bytes:
        return self.PREFIX + base64.b64encode(data[::-1])

    def decode(self, data: bytes) -> bytes:
        if not data.startswith(self.PREFIX):
            raise OSError("fake codec: not ours")
        return base64.b64decode(data[len(self.PREFIX):], validate=True)[::-1]


class RaisingCodec(FakeCodec):
    def decode(self, data: bytes) -> bytes:
        raise OSError("decrypt failed")


def approve(*ids: str) -> None:
    """Approve rows (collect, retain) in the test's tmp copy of the source registry."""
    p = os.environ["PAIR_TRADING_SOURCES_PATH"]
    doc = json.loads(open(p, encoding="utf-8").read())
    known = {r["id"] for r in doc["sources"]}
    for sid in ids:
        if sid not in known:
            doc["sources"].append({"id": sid, "label": sid, "family": "supply-inputs", "hosts": [],
                                   "docs_url": None, "key_required": False, "phase": "06",
                                   "approval": {}, "stale_after_seconds": None})
    for r in doc["sources"]:
        if r["id"] in ids:
            r["approval"] = {"status": "approved", "date": "2026-11-19", "record_ref": "test",
                             "scope": {"collect": True, "retain": True, "display": False, "retain_raw": False}}
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(doc, fh)


def set_pending(*ids: str) -> None:
    """Put rows back to `pending` in the test's tmp copy of the source registry."""
    p = os.environ["PAIR_TRADING_SOURCES_PATH"]
    doc = json.loads(open(p, encoding="utf-8").read())
    for r in doc["sources"]:
        if r["id"] in ids:
            r["approval"] = {"status": "pending", "date": None, "record_ref": None,
                             "scope": {"collect": False, "retain": False, "display": False, "retain_raw": False}}
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(doc, fh)


def client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def ctx(clock, ledger=None, *, permits=None, fetchers=None) -> collector.Context:
    from api.data.pair_trading import sources
    return collector.Context(clock=clock, sleep=lambda s: None, ledger=ledger or Ledger(),
                             permits=permits or sources.permits, record_status=sources.record_status,
                             fetchers=fetchers or {})
