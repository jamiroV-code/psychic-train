"""Whole-section failure injection for the Pair Trading proof (Phase 09 Step A; AC-19, AC-20). Runs last in the chain.

`seed(today, facts)` writes nothing: it reads every seeded request of every section endpoint through the real API
and records the inventory (per `sources.json` row: family, approval, stale threshold, the endpoints whose values
name it, its store files) into the manifest. `check(facts)` names every approved source with no served value that
is not in `STATUS_ONLY`, an entry of `STATUS_ONLY` that now has a served value, a served source with no known store,
and a conversion source with no converted value.

Helpers used by the section tests and the E2E spec (CLI below); each refuses a live cache root and the committed
identity and source files, and journals what it changes under `<cache root>/_section_aside/` so `restore()` puts the
seeded state back byte for byte:
  - `fail_source(id, since=)`: one failed run through `sources.record_status` (data untouched). A source whose seeded
    status is already failed first gets one success, so the failure is a change (snapshot, GitHub rows).
  - `drop_store(id)`: moves that source's store files aside; headline rows of that publisher are taken out of the
    shared month files.
  - `age_source(id, by_seconds=)`: the source's last success moved back by `by_seconds` through `record_status`.
  - `restore()` / `baseline()`.

    python -m api.scripts.pair_trading_seed.section --fail <id> | --drop <id> | --age <id> [--by S] | --restore
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from api.data import cache
from api.data.pair_trading import identity, sources

CONVERSION_FAMILY = "conversion"
# Approved rows the section serves no value for (owner 2026-12-10, Phase 09 report): their failure is proven on the
# status rows only. Identity probe rows are reviewed into identity.json; the others have no served field yet.
STATUS_ONLY: dict[str, str] = {
    "coingecko-coin-detail": "identity probe row; reviewed into identity.json, not served",
    "binance-spot-instruments": "identity probe row; reviewed into identity.json, not served",
    "binance-usdm-instruments": "identity probe row; reviewed into identity.json, not served",
    "bybit-instruments": "identity probe row; reviewed into identity.json, not served",
    "hyperliquid-meta": "identity probe row; reviewed into identity.json, not served",
    "coingecko-coin-profile": "no served field in the seeded section",
    "coingecko-tickers": "no served field in the seeded section",
    "unlock-page-watch": "metadata only, display not approved",
    "xrpl-escrow": "evidence check only, display not approved",
    "bitstamp-spot": "conversion fallback; the seed converts through kraken-spot",
    "sec-submissions": "row only; no job until the owner names CIKs",
    "bybit-activity": "narrative perp_oi open interest only; collect approved, display not approved",
    "okx-activity": "narrative perp_oi open interest only; collect approved, display not approved",
}
# Rows named only in an `/evidence` lane source list, with no seeded item or value (Phase 09 report, S2 finding).
STATUS_ONLY |= {sid: "named only in the evidence lane source list; no seeded item" for sid in (
    "coingecko-treasury", "sec-filings", "fed-press", "cftc-press", "bls-latest", "ecb-press")}
# `github-advisories` left this list in Timetable Slice 4: its security advisories are served on the timetable (TT-40).
# Narrative P1b voice sources (collect-only in attention/voices, not served in the Pair Trading section).
STATUS_ONLY |= {sid: "narrative P1b voice source; collect-only, not served in pair-trading" for sid in (
    "telegram-preview", "news-feeds", "discourse-forums", "hn-algolia")}
# Narrative P1c sources (collect-only: OI archive backfill + DEX volume context, not served in the Pair Trading section).
STATUS_ONLY |= {sid: "narrative P1c source; collect-only, not served in pair-trading" for sid in (
    "binance-vision-archive", "defillama-dex-volume")}
# Narrative v4 sources approved 2026-12-20 (collect-only in attention, not served in the Pair Trading section).
STATUS_ONLY |= {sid: "narrative v4 source; collect-only, not served in pair-trading" for sid in (
    "binance-usdm-activity", "hyperliquid-activity", "dexscreener-pairs", "github-graphql", "youtube-data-api",
    "neynar", "monid")}
# Step V V-0a source (owner 2026-12-25): collect-only archive of option marks, not served in the Pair Trading section.
STATUS_ONLY["binance-option-marks"] = "Step V V-0a source; collect-only archive, not served in pair-trading"
# Stores outside `cache/pair_trading/`. `attention-narratives` reads a committed config file, so it has no store
# this helper may move.
EXTERNAL_STORES = {"attention-universe": ("attention", "universe.json")}
NO_STORE = {"attention-narratives": "committed narratives config file, not a cache store"}
COINGECKO_HOST = "api.coingecko.com"
REF_KEYS = ("source_id", "fx_source_id", "publisher_id", "venue_id")
ASIDE = "_section_aside"
DEFAULT_AGE_S = 3 * 86400


class SectionGuardError(RuntimeError):
    """A helper was pointed at a live root or a committed registry."""


def _live_roots() -> list[Path]:
    """The checkout default, the OS default data root and, unless an explicit fixture `SCREENER_CACHE_ROOT` is set,
    `SCREENER_DATA_ROOT`: the seeded stack sets both to its own folder (`comparison_e2e config`), so the data root
    counts as live only when no fixture cache root names the tree."""
    roots = [cache.DEFAULT_CACHE_ROOT]
    if os.environ.get("SCREENER_DATA_ROOT") and not os.environ.get("SCREENER_CACHE_ROOT"):
        roots.append(Path(os.environ["SCREENER_DATA_ROOT"]) / "cache")
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA")
        roots.append((Path(base) if base else Path.home() / ".local" / "share") / "my_site" / "data" / "cache")
    else:
        roots += [Path("/var/lib/my_site/cache"), Path.home() / ".local" / "share" / "my_site" / "data" / "cache"]
    return [Path(r).resolve() for r in roots]


def _guard() -> Path:
    from api.scripts.pair_trading_headline_sample import inside
    root = Path(cache.cache_root()).resolve()
    for live in _live_roots():
        if inside(root, live):
            raise SectionGuardError(f"REFUSING: the cache root is a live root or inside one ({root} in {live})")
    for current, real in ((identity.path(), identity.DEFAULT_PATH), (sources.path(), sources.DEFAULT_PATH)):
        if Path(current).resolve() == real.resolve():
            raise SectionGuardError(f"REFUSING: {real.name} is the committed file ({real})")
    return root


def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --- inventory --------------------------------------------------------------------------------------------------------

def store_files(source_id: str) -> list[Path]:
    root = cache.cache_root()
    if source_id in EXTERNAL_STORES:
        p = root.joinpath(*EXTERNAL_STORES[source_id])
        return [p] if p.exists() else []
    pt = root / "pair_trading"
    if not pt.exists():
        return []
    return sorted(p for p in pt.rglob("*") if p.is_file() and source_id in p.relative_to(pt).parts
                  and p.relative_to(pt).parts[0] != "_status")


def _headline_files() -> list[Path]:
    return sorted((cache.cache_root() / "pair_trading" / "headlines").glob("items-????-??.json"))


def headline_rows(source_id: str) -> int:
    n = 0
    for p in _headline_files():
        doc = json.loads(p.read_text(encoding="utf-8"))
        n += sum(1 for it in doc.get("items", []) if it.get("publisher_id") == source_id)
    return n


def _refs(node, endpoint: str, out: dict[str, set[str]], path: str = "$") -> None:
    if isinstance(node, dict):
        for k, v in node.items():
            if k in REF_KEYS and isinstance(v, str) and ".sources" not in path:
                out.setdefault(v, set()).add(endpoint)
            _refs(v, endpoint, out, f"{path}.{k}")
    elif isinstance(node, list):
        for v in node:
            _refs(v, endpoint, out, path)


def served(responses: dict[str, object]) -> dict[str, list[str]]:
    """source id -> endpoints whose values (not the status lists) name it."""
    out: dict[str, set[str]] = {}
    for endpoint, payload in responses.items():
        _refs(payload, endpoint, out)
    return {k: sorted(v) for k, v in out.items()}


class _Reply:
    def __init__(self, status_code: int, body: bytes) -> None:
        self.status_code, self._body = status_code, body

    def json(self):
        return json.loads(self._body)


class AsgiClient:
    """GET through the app's ASGI callable in process, with no HTTP client: the E2E seed runs under the offline
    guard, which blocks every httpx send (TestClient included)."""

    def __init__(self, app) -> None:
        self.app = app

    def get(self, path: str, params: dict | None = None) -> _Reply:
        import asyncio
        from urllib.parse import urlencode
        scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "GET",
                 "scheme": "http", "path": path, "raw_path": path.encode(), "root_path": "",
                 "query_string": urlencode(params or {}).encode(), "headers": [(b"host", b"localhost")],
                 "client": ("127.0.0.1", 0), "server": ("localhost", 80)}
        status, chunks = [500], []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            if message["type"] == "http.response.start":
                status[0] = message["status"]
            elif message["type"] == "http.response.body":
                chunks.append(message.get("body", b""))

        asyncio.run(self.app(scope, receive, send))
        return _Reply(status[0], b"".join(chunks))


def read_all(client=None) -> dict[str, object]:
    """Every seeded request through the real app; key `path?query`."""
    from urllib.parse import urlencode

    from api.tests.pair_trading.no_verdict import SEEDED_REQUESTS
    if client is None:
        from api.main import app
        client = AsgiClient(app)
    out = {}
    for path, params in SEEDED_REQUESTS:
        r = client.get(path, params=params)
        out[f"{path}?{urlencode(sorted(params.items()))}"] = r.json() if r.status_code == 200 else {
            "_status_code": r.status_code}
    return out


def inventory(responses: dict[str, object]) -> dict:
    feeds = served(responses)
    rows = sources.load()
    out = {}
    for sid, row in rows.items():
        files = store_files(sid)
        hl = headline_rows(sid)
        approved = row.approval["status"] == "approved"
        kind = ("served" if feeds.get(sid) else "status-only") if approved else "never-collected"
        out[sid] = {"family": row.family, "approval": row.approval["status"], "hosts": list(row.hosts),
                    "stale_after_seconds": row.stale_after_seconds, "kind": kind,
                    "endpoints": sorted({e.split("?")[0] for e in feeds.get(sid, [])}),
                    "store": [str(p.relative_to(cache.cache_root())).replace("\\", "/") for p in files],
                    "headline_rows": hl}
    return out


def _coingecko_skipped(facts: dict) -> bool:
    """Off Windows (no DPAPI) the earlier seeds skip every encrypted CoinGecko copy, never writing it in clear text
    (pair and conditions report `coingecko_seeded`, supply follows its `ON_WINDOWS`); those rows then serve no value
    by design."""
    from api.scripts.pair_trading_seed import supply
    return (not supply.ON_WINDOWS
            or any((facts.get(k) or {}).get("coingecko_seeded") is False for k in ("pair", "conditions")))


def seed(today, facts: dict) -> dict:
    _guard()
    responses = read_all()
    return {"sources": inventory(responses), "coingecko_skipped": _coingecko_skipped(facts),
            "non_200": sorted(k for k, v in responses.items() if isinstance(v, dict) and "_status_code" in v),
            "requests": sorted(responses)}


def check(facts: dict) -> list[str]:
    inv = facts.get("sources") or {}
    problems = [f"request did not return 200: {k}" for k in facts.get("non_200", [])]
    if not inv:
        return problems + ["no source inventory"]
    for sid, s in inv.items():
        skipped = facts.get("coingecko_skipped") and COINGECKO_HOST in s.get("hosts", ())
        if s["kind"] == "status-only" and sid not in STATUS_ONLY and not skipped:
            problems.append(f"approved source with no served value: {sid}")
        if s["kind"] == "served" and sid in STATUS_ONLY:
            problems.append(f"STATUS_ONLY source now served (remove it from the list): {sid}")
        if s["kind"] == "served" and not s["store"] and not s["headline_rows"] and sid not in NO_STORE:
            problems.append(f"served source with no known store: {sid}")
    for sid in STATUS_ONLY:
        if sid not in inv:
            problems.append(f"STATUS_ONLY source not in the registry: {sid}")
    conv = [sid for sid, s in inv.items() if s["family"] == CONVERSION_FAMILY and s["kind"] == "served"]
    if not conv:
        problems.append("no conversion source with a converted value")
    return problems


# --- injection helpers ------------------------------------------------------------------------------------------------

def _aside() -> Path:
    return _guard() / ASIDE


def _journal() -> dict:
    p = _aside() / "journal.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"status": {}, "moved": [], "rewritten": []}


def _save(j: dict) -> None:
    a = _aside()
    a.mkdir(parents=True, exist_ok=True)
    (a / "journal.json").write_text(json.dumps(j), encoding="utf-8")


def _clear_caches() -> None:
    from api.analytics.pair_trading import screen
    from api.data.pair_trading import supply_archive
    screen.clear_cache()
    supply_archive.clear_cache()


def _keep_status(j: dict, source_id: str) -> dict | None:
    p = sources.status_path(source_id)
    if source_id not in j["status"]:
        j["status"][source_id] = p.read_text(encoding="utf-8") if p.exists() else None
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def fail_source(source_id: str, *, since: datetime, reason: str = "timeout") -> dict:
    """Returns the status file after the failure."""
    sources.get(source_id)
    j = _journal()
    cur = _keep_status(j, source_id)
    _save(j)
    if cur and cur.get("unavailable_since"):
        sources.record_status(source_id, ok=True, at=_iso(since - timedelta(minutes=1)))
    sources.record_status(source_id, ok=False, at=_iso(since), reason=reason)
    _clear_caches()
    return json.loads(sources.status_path(source_id).read_text(encoding="utf-8"))


def age_source(source_id: str, *, now: datetime, by_seconds: int) -> dict:
    sources.get(source_id)
    j = _journal()
    _keep_status(j, source_id)
    _save(j)
    sources.record_status(source_id, ok=True, at=_iso(now - timedelta(seconds=by_seconds)))
    _clear_caches()
    return json.loads(sources.status_path(source_id).read_text(encoding="utf-8"))


def drop_store(source_id: str) -> list[str]:
    """Moves the source's store aside; returns the moved paths (relative to the cache root)."""
    sources.get(source_id)
    root = _guard()
    j = _journal()
    a = _aside() / "files"
    moved = []
    for p in store_files(source_id):
        rel = p.relative_to(root)
        dest = a / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(p), str(dest))
        j["moved"].append(str(rel))
        moved.append(str(rel).replace("\\", "/"))
    for p in _headline_files():
        doc = json.loads(p.read_text(encoding="utf-8"))
        keep = [it for it in doc.get("items", []) if it.get("publisher_id") != source_id]
        if len(keep) == len(doc.get("items", [])):
            continue
        rel = p.relative_to(root)
        copy = _aside() / "rewritten" / rel
        if not copy.exists():
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, copy)
            j["rewritten"].append(str(rel))
        cache._atomic_write_json({**doc, "items": keep}, p)
        moved.append(f"{str(rel).replace(chr(92), '/')} (rows of {source_id})")
    _save(j)
    _clear_caches()
    return moved


def restore() -> None:
    root = _guard()
    a = root / ASIDE
    if not (a / "journal.json").exists():
        return
    j = json.loads((a / "journal.json").read_text(encoding="utf-8"))
    for sid, text in j["status"].items():
        p = sources.status_path(sid)
        if text is None:
            p.unlink(missing_ok=True)
        else:
            p.write_text(text, encoding="utf-8")
    for rel in j["moved"]:
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(a / "files" / rel), str(dest))
    for rel in j["rewritten"]:
        shutil.copy2(a / "rewritten" / rel, root / rel)
    shutil.rmtree(a)
    _clear_caches()


def baseline() -> None:
    restore()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Pair Trading section failure injection (E2E fixture only)")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--fail")
    g.add_argument("--drop")
    g.add_argument("--age")
    g.add_argument("--restore", action="store_true")
    ap.add_argument("--by", type=int, default=DEFAULT_AGE_S)
    args = ap.parse_args(argv)
    if not os.environ.get("SCREENER_CACHE_ROOT"):
        raise SystemExit("REFUSING: SCREENER_CACHE_ROOT is not set.")
    now = datetime.now(timezone.utc)
    try:
        if args.fail:
            print(json.dumps(fail_source(args.fail, since=now - timedelta(hours=1))))
        elif args.drop:
            print(json.dumps(drop_store(args.drop)))
        elif args.age:
            print(json.dumps(age_source(args.age, now=now, by_seconds=args.by)))
        else:
            restore()
    except SectionGuardError as exc:
        raise SystemExit(str(exc)) from exc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
