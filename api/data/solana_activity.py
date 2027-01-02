"""Solana per UTC day: transactions (exact) and active addresses (from a sample of 1 in 16), counted at a provider of Substreams.

A day has 150 million transactions. Our program `solana/payers.wasm` runs at the provider, beside the blocks, and only its counts come here: 170
MB a day, of which 145 are what a provider wraps around every block. A transaction that only votes is left out (the providers already leave out
nearly all of them); failed ones count. An address is active when it paid the fee of one of the others.

The blocks are a chain: each one names the slot of the block before it. That, and not the numbers of the slots, says that none is missing: about 1
slot in 160 holds no block. A day is given only when the chain runs unbroken from a block before midnight to one after the next midnight.

The day is asked in parts of 20,000 slots. A part that is whole is kept in a file, so a run that breaks off goes on where it was, at the same
provider or at the other one. `grpcio` is loaded only when a provider is asked, so the API does not carry it.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import re
import time
from typing import NamedTuple

import httpx
import numpy as np

from api.data import cache

HERE = Path(__file__).with_name("solana")
OFFICIAL = "https://api.mainnet-beta.solana.com"
VOTE, BUDGET = "Vote111111111111111111111111111111111111111", "ComputeBudget111111111111111111111111111111"
SAMPLE = 16                                                          # one address in so many, chosen by its hash
WIDTH = 5                                                            # bytes of the hash that are sent
PART, STEP = 20_000, 1_000                                           # slots; the providers read in steps of 1,000
BACK = 3_000_000                                                     # slots, a good seven days: where the search for a midnight begins
TRIES = 5
TIMEOUT_S = 1_800                                                    # of one part


class DayProblem(Exception):
    """This day cannot be counted now; `str()` is the reason."""


class ProviderProblem(Exception):
    """This provider does not go on; `code` is `used-up`, `key`, `program` or `silent`."""

    def __init__(self, code: str, said: str = "") -> None:
        super().__init__(f"{code}: {said}" if said else code)
        self.code = code


@dataclass(frozen=True)
class Provider:
    id: str
    label: str
    host: str
    key_env: str


PROVIDERS = (Provider("pinax", "Pinax", "solana.substreams.pinax.network:443", "SOLANA_PINAX_KEY"),
             Provider("the-graph-market", "The Graph Market", "mainnet.sol.streamingfast.io:443", "SOLANA_MARKET_KEY"))


class Block(NamedTuple):
    slot: int
    parent: int
    seconds: int
    hashes: np.ndarray                                               # whole numbers, of the payers in the sample
    transactions: int
    failed: int
    votes: int


class Part(NamedTuple):
    """The blocks of one part, added up. Blocks outside the day stand in the chain and are not counted."""
    hashes: np.ndarray
    transactions: int
    failed: int
    votes: int
    blocks: int                                                      # of the day
    read: int                                                        # all of them: what the provider charges
    parent: int                                                      # of the first block; -1 when the part holds none
    first: int
    last: int
    first_s: int
    last_s: int
    received: int                                                    # bytes
    provider: str


@dataclass(frozen=True)
class DayCount:
    transactions: int
    failed: int
    votes: int
    active_addresses: int                                            # SAMPLE times the addresses in the sample
    blocks: int
    received: int
    read: Mapping[str, int]                                          # blocks per provider


# ---------------------------------------------------------------- protobuf: the few fields that are needed

def _varint(n: int) -> bytes:
    out = bytearray()
    while n > 127:
        out.append(n & 127 | 128)
        n >>= 7
    return bytes([*out, n])


def message(no: int, body: bytes | str) -> bytes:
    body = body.encode() if isinstance(body, str) else body
    return _varint(no << 3 | 2) + _varint(len(body)) + body


def number(no: int, value: int) -> bytes:
    return _varint(no << 3) + _varint(value)


def fields(raw: bytes) -> dict[int, list]:
    """Field number: its values, numbers as int and the rest as bytes. Fields of a fixed width are passed over."""
    out: dict[int, list] = defaultdict(list)
    at = 0

    def varint() -> int:
        nonlocal at
        value = shift = 0
        while True:
            byte = raw[at]
            value |= (byte & 127) << shift
            shift, at = shift + 7, at + 1
            if byte < 128:
                return value

    while at < len(raw):
        tag = varint()
        kind = tag & 7
        if kind == 0:
            out[tag >> 3].append(varint())
        elif kind == 2:
            size = varint()
            if at + size > len(raw):
                raise ValueError("a field runs past its message")
            out[tag >> 3].append(raw[at:at + size])
            at += size
        elif kind in (1, 5):
            at += 8 if kind == 1 else 4
        else:
            raise ValueError("unknown kind of field")
    return out


def program() -> bytes:
    """The program that is sent. Another file than the one that was tested is refused."""
    wasm = (HERE / "payers.wasm").read_bytes()
    if hashlib.sha256(wasm).hexdigest() != (HERE / "payers.sha256").read_text(encoding="ascii").strip():
        raise ProviderProblem("program", "payers.wasm is not the file of payers.sha256")
    return wasm


def request(start: int, count: int, wasm: bytes) -> bytes:
    """`sf.substreams.rpc.v2.Request`: the finished blocks of slots `start` up to and not including `start + count`."""
    kind = message(1, "proto:solana.payers.v1.Payers")
    module = (message(1, "map_payers") + message(2, kind) + message(5, "map_payers") + message(6, message(1, message(1, "sf.solana.type.v1.Block")))
              + message(7, kind) + number(8, start))
    modules = message(1, module) + message(2, message(1, "wasm/rust-v1") + message(2, wasm))
    return number(1, start) + number(3, start + count) + number(4, 1) + number(5, 1) + message(6, "map_payers") + message(7, modules) + number(12, count)


def _block(raw: bytes) -> Block:
    data = fields(raw)
    clock = fields(data[2][0])
    counts = fields(fields(fields(data[1][0])[2][0])[2][0])
    rows = np.frombuffer(b"".join(counts[1]), "u1").reshape(-1, WIDTH)
    wide = np.zeros((len(rows), 8), "u1")
    wide[:, :WIDTH] = rows
    return Block(clock[2][0], counts[5][0], fields(clock[3][0])[1][0], wide.view("<u8").ravel(), counts[2][0], counts[3][0], counts[4][0])


def blocks(answers: Iterable[bytes], hide: Callable[[str], str]) -> Iterator[Block]:
    for raw in answers:
        said = fields(raw)
        if said[5]:                                                  # the program stopped, or the provider refuses it
            error = fields(said[5][0])
            raise ProviderProblem("program", hide(b" ".join(error[2] + error[3]).decode("utf-8", "replace")))
        if said[3]:
            yield _block(said[3][0])


# ---------------------------------------------------------------- the provider

def hider(key: str) -> Callable[[str], str]:
    """The provider's own words, without anything that could be the key."""
    return lambda text: re.sub(r"\S*\*{3,}\S*|[A-Za-z0-9_\-.]{24,}", "<hidden>", text.replace(key, "<hidden>"))[:200]


def ask(provider: Provider, key: str, start: int, count: int, *, channel: Callable | None = None) -> Iterator[bytes]:
    """The raw answers for some slots. What goes wrong becomes a ProviderProblem, and the key is in none of it."""
    import grpc
    hide = hider(key)
    options = [("grpc.max_receive_message_length", 64 << 20)]
    try:
        with channel(provider.host, options) if channel else grpc.secure_channel(provider.host, grpc.ssl_channel_credentials(), options) as line:
            stream = line.unary_stream("/sf.substreams.rpc.v2.Stream/Blocks", request_serializer=lambda b: b, response_deserializer=lambda b: b)
            yield from stream(request(start, count, program()), metadata=[("x-api-key", key)], timeout=TIMEOUT_S)
    except grpc.RpcError as e:
        name = e.code().name
        code = {"RESOURCE_EXHAUSTED": "used-up", "UNAUTHENTICATED": "key", "PERMISSION_DENIED": "key", "INVALID_ARGUMENT": "program"}.get(name, "silent")
        said = f"{name} {hide(e.details() or '')}".strip()
    else:
        return
    raise ProviderProblem(code, said)                                # outside the handler: the error of gRPC holds the request with the key


def add_up(got: Iterable[tuple[Block, int]], lo: int, hi: int, provider: str) -> Part:
    """One part from its blocks and their sizes in bytes. A block that does not follow the one before it stops the part."""
    hashes, tx, failed, votes, day, read, received = [], 0, 0, 0, 0, 0, 0
    first: Block | None = None
    last: Block | None = None
    for b, size in got:
        if last and b.parent != last.slot:
            raise DayProblem(f"chain-broken: block {b.slot} follows {b.parent}, we have {last.slot}")
        first, last, read, received = first or b, b, read + 1, received + size
        if lo <= b.seconds < hi:
            hashes.append(b.hashes)
            tx, failed, votes, day = tx + b.transactions, failed + b.failed, votes + b.votes, day + 1
    unique = np.unique(np.concatenate(hashes)) if hashes else np.empty(0, "<u8")
    ends = (first.parent, first.slot, last.slot, first.seconds, last.seconds) if first and last else (-1, -1, -1, -1, -1)
    return Part(unique, tx, failed, votes, day, read, *ends, received, provider)


def _read(provider: Provider, key: str, start: int, count: int, lo: int, hi: int, asked: Callable[..., Iterable[bytes]]) -> Part:
    size = 0

    def counted() -> Iterator[bytes]:
        nonlocal size
        for raw in asked(provider, key, start, count):
            size = len(raw)
            yield raw

    return add_up(((b, size) for b in blocks(counted(), hider(key))), lo, hi, provider.id)


# ---------------------------------------------------------------- the first and the last slot of a day, from Solana's own public node

class Node:
    def __init__(self, client: httpx.Client, *, sleep: Callable[[float], None] = time.sleep) -> None:
        self._client, self._sleep = client, sleep

    def _ask(self, method: str, *params: object) -> dict:
        for wait in (0, 2, 5, 15, 30):
            self._sleep(wait)
            try:
                got = self._client.post(OFFICIAL, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, timeout=30.0)
                if got.status_code == 200:
                    return got.json()
            except (httpx.HTTPError, ValueError):
                continue
        raise DayProblem("official-node-silent")

    def newest(self) -> int:
        return self._ask("getSlot", {"commitment": "finalized"})["result"]

    def seconds(self, slot: int) -> int:
        """The time of a slot, or of the first one after it that holds a block."""
        for s in range(slot, slot + 200):
            if t := self._ask("getBlockTime", s).get("result"):
                return t
        raise DayProblem("no-block-in-200-slots")

    def block(self, slot: int) -> tuple[int, int]:
        """The transactions of one block without the votes, and how many of them failed. About 8 MB."""
        got = self._ask("getBlock", slot, {"encoding": "json", "transactionDetails": "full", "maxSupportedTransactionVersion": 1, "rewards": False})["result"]
        counted = []
        for row in got["transactions"]:
            sent = row["transaction"]["message"]
            loaded = row["meta"].get("loadedAddresses") or {}
            accounts = [*sent["accountKeys"], *loaded.get("writable", ()), *loaded.get("readonly", ())]
            programs = {accounts[i["programIdIndex"]] for i in sent["instructions"] if i["programIdIndex"] < len(accounts)}
            if not (VOTE in programs and programs <= {VOTE, BUDGET}):
                counted.append(row["meta"]["err"] is not None)
        return len(counted), sum(counted)

    def before(self, at: int, lo: int, hi: int) -> int:
        """A slot before a moment, at most 500 slots of it."""
        while hi - lo > 500:
            middle = (lo + hi) // 2
            lo, hi = (middle, hi) if self.seconds(middle) < at else (lo, middle)
        return lo


def slots_of(day: date, node: Node) -> tuple[int, int]:
    """The slots to ask, in whole steps, from before the first midnight to after the second."""
    lo = _midnight(day)
    head = node.newest()
    if node.seconds(head - 1_000) < lo + 86_400:
        raise DayProblem("day-not-over")
    start = node.before(lo, head - BACK, head)
    if start == head - BACK:
        raise DayProblem("day-too-long-ago")
    end = node.before(lo + 86_400, start, head) + 501                # the slot at the other end of the search included
    return start // STEP * STEP, -(-end // STEP) * STEP


def _midnight(day: date) -> int:
    return int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp())


# ---------------------------------------------------------------- one day

def folder(day: date) -> Path:
    return cache.cache_root() / "onchain" / "solana" / day.isoformat()


def _save(part: Part, path: Path) -> None:
    body = io.BytesIO()
    np.savez_compressed(body, hashes=part.hashes, rest=np.array(json.dumps(part._replace(hashes=None)._asdict())))
    path.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_write_bytes(body.getvalue(), path)


def _load(path: Path) -> Part | None:
    if not path.is_file():
        return None
    with np.load(path, allow_pickle=False) as file:
        return Part(**{**json.loads(str(file["rest"])), "hashes": file["hashes"]})


def _edges(day: date, node: Node) -> tuple[int, int]:
    """Kept with the parts, so that a second run asks the same ones."""
    path = folder(day) / "slots.json"
    if path.is_file():
        first, end = json.loads(path.read_text(encoding="utf-8"))
        return first, end
    edges = slots_of(day, node)
    path.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_write_json(list(edges), path)
    return edges


def count_day(day: date, node: Node, keys: Mapping[str, str], *, providers: Sequence[Provider] = PROVIDERS, asked: Callable[..., Iterable[bytes]] = ask,
              sleep: Callable[[float], None] = time.sleep, say: Callable[[str], None] = lambda _: None) -> DayCount:
    """The day, or a DayProblem. `keys` goes by the name of the variable; a provider without a key is passed over."""
    ready = [p for p in providers if keys.get(p.key_env)]
    if not ready:
        raise DayProblem("no-key")
    lo = _midnight(day)
    first, end = _edges(day, node)
    parts: list[Part] = []
    for start in range(first, end, PART):
        path = folder(day) / f"{start}.npz"
        part = _load(path)
        if part is None:
            part = _from_any(ready, keys, start, min(PART, end - start), lo, asked, sleep, say)
            _save(part, path)
        parts.append(part)
        say(f"{start - first + min(PART, end - start)} of {end - first} slots, {part.provider}")
    try:
        return _whole(parts, lo)
    except DayProblem:
        forget(day)                                                  # what was kept is wrong somewhere: the next run begins anew
        raise


def _from_any(ready: list[Provider], keys: Mapping[str, str], start: int, count: int, lo: int, asked: Callable[..., Iterable[bytes]],
              sleep: Callable[[float], None], say: Callable[[str], None]) -> Part:
    """One part from the first provider that gives it. One that is used up or silent is not asked again in this run; a wrong key or a
    program that stops is ours to repair, and stops the day."""
    why = ""
    while ready:
        provider = ready[0]
        for attempt in range(TRIES):
            try:
                return _read(provider, keys[provider.key_env], start, count, lo, lo + 86_400, asked)
            except (ProviderProblem, DayProblem, ValueError, IndexError) as e:
                if isinstance(e, ProviderProblem) and e.code in ("key", "program"):
                    raise DayProblem(f"{provider.id}: {e}") from None
                why = f"{provider.id}: {e if isinstance(e, (ProviderProblem, DayProblem)) else 'answer-not-understood'}"
                say(why)
                if isinstance(e, ProviderProblem) and e.code == "used-up":
                    break
                sleep(10 * (attempt + 1))
        ready.pop(0)
    raise DayProblem(why or "no-provider-left")


def _whole(parts: Sequence[Part], lo: int) -> DayCount:
    """The parts as one day, when they are one chain that begins before it and ends after it."""
    full = [p for p in parts if p.read]
    if not full or not full[0].first_s < lo:
        raise DayProblem("begin-not-seen")
    if not full[-1].last_s >= lo + 86_400:
        raise DayProblem("end-not-seen")
    for a, b in zip(full, full[1:]):
        if b.parent != a.last:
            raise DayProblem(f"chain-broken: block {b.first} follows {b.parent}, we have {a.last}")
    read: dict[str, int] = defaultdict(int)
    for p in full:
        read[p.provider] += p.read
    return DayCount(sum(p.transactions for p in full), sum(p.failed for p in full), sum(p.votes for p in full),
                    SAMPLE * len(np.unique(np.concatenate([p.hashes for p in full]))), sum(p.blocks for p in full), sum(p.received for p in full), dict(read))


def forget(day: date) -> None:
    """Takes the parts of a day away."""
    if (at := folder(day)).is_dir():
        for file in at.iterdir():
            file.unlink()
        at.rmdir()
