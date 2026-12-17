"""Owner-PC headline probe (Phase 05a Step K; PVL-05a-7, PVL-05a-9). Owner-PC only; run on a data copy.

One read-only request per 05a host, 8 in total: Bybit announcements (page 1), Bybit instruments-info (`linear`,
one page) and the six status pages, each through its adapter (source gate, `budget.acquire/report` on the ledger
of `--cache-root`). Prints per call: source, HTTP status, top-level body keys, whether the body has the recorded
format, and the record count. Nothing goes to a store: no item, snapshot or status file is written; the only writes
are the ledger files under the copy. A status host whose `format_ok` is false stays switched off (stop and ask).
`--phase 05b` (Phase 05b step 17): one request per 05b source instead (`PROBE_05B`, 12 calls); SEC, BLS and CFTC carry the
`SEC_EDGAR_USER_AGENT` value, which is never printed.

`SCREENER_CACHE_ROOT` is set to the copy before any data module is imported, so the ledger reads the copy.

    uv run --project api python -m api.scripts.pair_trading_probe_headlines --cache-root <data copy> [--phase 05b]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Callable

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


def _row(sid: str, res, count: int) -> dict:
    return {"source": sid, "status": res.status, "requests": res.requests, "reason": res.reason,
            "body_keys": list(res.body_keys), "format_ok": res.ok, "records": count}


def run(ctx, *, client_factory: Callable | None = None) -> list[dict]:
    from api.data.pair_trading import announcements_bybit as ab
    from api.data.pair_trading import status_incidents as si

    a = ab.fetch_announcements(ctx, client_factory=client_factory)
    out = [_row(ab.SOURCE_ID, a, len(a.records))]
    i = ab.fetch_instruments(ctx, "linear", client_factory=client_factory)
    out.append({**_row(f"{ab.DIFF_SOURCE_ID}:linear", i, len(i.snapshot)), "complete_page": i.complete})
    for sid in si.SOURCES:
        s = si.fetch(ctx, sid, client_factory=client_factory)
        out.append(_row(sid, s, len(s.records)))
    return out


PROBE_05B = ("sec-press", "sec-filings", "fed-press", "fed-speeches", "cftc-press", "bls-latest", "ecb-press",
             "rekt-news", "github-releases", "gdelt-crypto", "github-advisories", "snapshot-governance")


def run_05b(ctx, *, client_factory: Callable | None = None) -> list[dict]:
    """One request per 05b source (first url only: SEC 8-K Atom, first GitHub repo, first Snapshot space); no
    validators, cursor or items are written. The SEC/BLS/CFTC User-Agent value is never part of a row."""
    from api.data.pair_trading import headlines_feeds as hf
    from api.data.pair_trading import headlines_json as hj
    from api.data.pair_trading import headlines_xml as hx

    out = []
    for sid in PROBE_05B:
        if sid in hj.SOURCES:
            r = (hj.fetch_snapshot(ctx, hj.SPACES[:1], client_factory=client_factory) if sid == hj.SNAPSHOT_ID
                 else hj.fetch(ctx, sid, client_factory=client_factory))
            out.append({"source": sid, "status": r.status, "requests": r.requests, "reason": r.reason,
                        "cause": r.cause, "format_ok": r.ok, "records": len(r.records)})
            continue
        feed = hf.FEEDS[sid]
        got = hf.gated_fetch(ctx, sid, feed.host, feed.urls[0], client_factory=client_factory)
        count, cause = 0, got.cause
        if got.ok and got.body is not None:
            try:
                count = len(hx.parse(got.body))
            except hx.FeedRejected as exc:
                cause = exc.cause
        out.append({"source": sid, "status": got.status, "requests": got.requests, "reason": got.reason,
                    "cause": cause, "format_ok": got.ok and not cause, "records": count})
    return out


def _live_roots() -> set[Path]:
    roots = {(_REPO_ROOT / "api" / "data" / "cache").resolve()}
    if os.environ.get("SCREENER_CACHE_ROOT"):
        roots.add(Path(os.environ["SCREENER_CACHE_ROOT"]).resolve())
    if os.environ.get("SCREENER_DATA_ROOT"):
        roots.add((Path(os.environ["SCREENER_DATA_ROOT"]) / "cache").resolve())
    return roots


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cache-root", required=True, help="a copy of the data cache root (never the live one)")
    ap.add_argument("--phase", choices=("05a", "05b"), default="05a")
    args = ap.parse_args(argv)
    root = Path(args.cache_root).resolve()
    if root in _live_roots():
        sys.exit(f"REFUSING: {root} is a live cache root; probe a copy.")
    if not root.is_dir():
        sys.exit(f"REFUSING: {root} does not exist.")
    os.environ["SCREENER_CACHE_ROOT"] = str(root)
    os.environ.pop("SCREENER_DATA_ROOT", None)
    from api.data.pair_trading import collector

    ctx = collector.Context()
    print(json.dumps(run_05b(ctx) if args.phase == "05b" else run(ctx), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
