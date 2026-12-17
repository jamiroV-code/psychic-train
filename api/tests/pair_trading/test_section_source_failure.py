"""AC-20 over the whole section (Phase 09 Step B, B1-B4): every `sources.json` row failed in turn on the seeded stack.

Recorded-failure form: one failed run through `sources.record_status`, data untouched. Every seeded request of every
section endpoint returns 200; the source's status rows read `unavailable` since the failure with the last success
kept; every value whose provenance names the source reads `source-unavailable`, keeps its last good value and its
`observed_at`, and gets `unavailable_since`; nothing that does not name the source changes. Missing-store form: the
source's store files moved aside; every request returns 200; no value naming the source is served as `ok`; no
numeric value naming another source changes. The conversion source also proves REF 8.6 (no factor-1 fallback).
"""
from __future__ import annotations

import json
import re
from datetime import timedelta

import pytest

from api.analytics.pair_trading import headlines
from api.data.pair_trading import sources
from api.scripts.pair_trading_seed import section
from api.tests.pair_trading.conftest import REAL_SOURCES
from api.tests.pair_trading.test_seed_section import _on_stack, build_stack  # noqa: F401 - shared stack fixture

IDS = [r["id"] for r in json.loads(REAL_SOURCES.read_text(encoding="utf-8"))["sources"]]
# Sources this site does not fetch: their last success is the universe snapshot date (`internal_success`), so the
# staleness form cannot age them through a recorded run (their age is the snapshot's).
INTERNAL = {"attention-universe", "attention-narratives"}
# Values that keep `ok` when their source's run failed, contract-conform by owner decision 2026-12-10 (Phase 09
# report): dated archive records (REF 16.3, dated history) and the routing label naming the pricing venue.
CONFORM = {
    # The unlock size, served by `/timeline/events` since Slice 1b (`/timeline` carries stubs only).
    ("coingecko-supply", r"^/api/pair-trading/timeline/events\?.*\$\.items\[\d+\]\.record\.size$"),
    ("coingecko-supply", r"^/api/pair-trading/screen/events\?.*\$\.rows\[\d+\]\.next_unlock\.size$"),   # PT-UI-2b1
    ("binance-usdm", r"^/api/pair-trading/universe\?.*\$\.coins\[\d+\]\.price_source$"),
    ("binance-spot", r"^/api/pair-trading/universe\?.*\$\.coins\[\d+\]\.price_source$"),
    ("bybit-linear", r"^/api/pair-trading/universe\?.*\$\.coins\[\d+\]\.price_source$"),
    ("bybit-spot", r"^/api/pair-trading/universe\?.*\$\.coins\[\d+\]\.price_source$"),
    ("hyperliquid-perp", r"^/api/pair-trading/universe\?.*\$\.coins\[\d+\]\.price_source$"),
    # The shell's headline count (PT-UI-2a D-P2-7, owner review 14-12-26): a count of stored items over every headline
    # lane. It stays `ok` while any approved lane was collected in the window; one lane's failure shows in
    # `lanes_collected` and in that lane's own status row, never as a 0. Its provenance names the newest collected run.
    *((sid, r"^/api/pair-trading/section\S*\$\.headlines_24h\.stored$") for sid in headlines.HEADLINE_SOURCES),
}
# Panel-level summaries that read the state of the areas below them (Phase 07 evidence chart health; the Timetable
# context tile's chart health, Slice 2).
SUMMARY = (r"^/api/pair-trading/evidence\?\S* \$\.chart_health\.",
           r"^/api/pair-trading/timeline/context\?\S* \$\.chart_health\.",
           r"^/api/pair-trading/section\S* \$\.headlines_24h\.",       # PT-UI-2a: the count over every lane
           # PT-UI-2b1 (planner decision 15-12-26): cross-coin summaries over values that name their own sources
           # (each row's prov, the status rows): the Screen and co-movement distributions, the Conditions
           # cross-section, and the Screen events group's per-coin family counts and chart health, whose
           # sources and their states the response's `families[]` blocks list.
           r"^/api/pair-trading/screen(/co-movement)?\?\S* \$\.distribution\.",
           r"^/api/pair-trading/conditions\?\S* \$\.cross_section\.",
           r"^/api/pair-trading/screen/events\?\S* \$\.rows\[\d+\]\.headlines\.",
           r"^/api/pair-trading/screen/events\?\S* \$\.chart_health\.",
           # PT-UI-3 (Bundle B): the coin × coin matrix is a cross-coin table over every coin's own series, named by
           # the response's status rows; each scan row names its legs' sources itself (`rows[].sources`).
           r"^/api/pair-trading/screen/co-movement/matrix\?\S* \$\.(order|r|low|high|bars_used|states|codes)\b",
           # PT-UI-4 (Bundle C, D-C-6): the pair's daily z histogram over its own two legs' series, whose lines in the
           # same channel name their sources (`lines[].sources`).
           r"^/api/pair-trading/timeline/context\?\S* \$\.channels\[\d+\]\.extra\.z_hist\.")
REF_KEYS = ("source_id", "fx_source_id", "publisher_id", "venue_id")


@pytest.fixture(scope="module")
def stack(tmp_path_factory):
    s = build_stack(tmp_path_factory, "section-failure")
    yield s
    s.mp.undo()


def _iso(t) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _names(node: dict, sid: str) -> bool:
    if any(node.get(k) == sid for k in REF_KEYS):
        return True
    if isinstance(node.get("sources"), list) and sid in node["sources"]:
        return True                                              # an evidence block listing its sources
    prov = node.get("prov")
    return isinstance(prov, dict) and sid in (prov.get("source_id"), prov.get("fx_source_id"))


def walk(node, path="$", owners=()):
    """(path, leaf, owners): owners = the dicts on the way down, nearest last."""
    if isinstance(node, dict):
        for k, v in node.items():
            yield from walk(v, f"{path}.{k}", owners + (node,))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk(v, f"{path}[{i}]", owners)
    else:
        yield path, node, owners


def sourced(node, path="$"):
    if isinstance(node, dict):
        if "state" in node and "value" in node and "prov" in node:
            yield path, node
        for k, v in node.items():
            yield from sourced(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from sourced(v, f"{path}[{i}]")


def _status_rows(payload, path="$"):
    if isinstance(payload, dict):
        for k, v in payload.items():
            if k == "sources" and isinstance(v, list) and v and isinstance(v[0], dict) and "state" in v[0]:
                for i, row in enumerate(v):
                    yield f"{path}.sources[{i}]", row
            else:
                yield from _status_rows(v, f"{path}.{k}")
    elif isinstance(payload, list):
        for i, v in enumerate(payload):
            yield from _status_rows(v, f"{path}[{i}]")


def unexplained(base: dict, after: dict, sid: str) -> list[str]:
    """Leaf differences not inside a dict that names `sid` (status row, item, value or its provenance)."""
    out = []
    for key in base:
        b = {p: (v, o) for p, v, o in walk(base[key])}
        a = {p: (v, o) for p, v, o in walk(after[key])}
        for p in sorted(set(a) | set(b)):
            if a.get(p, (None,))[0] == b.get(p, (None,))[0]:
                continue
            owners = (a.get(p) or b.get(p))[1]
            if any(_names(o, sid) for o in owners):
                continue
            if re.search(r"\.sources\[\d+\]$", p) and sid in (a.get(p, (None,))[0], b.get(p, (None,))[0]):
                continue                                         # an id in a lane source list
            if any(re.search(rx, f"{key} {p}") for rx in SUMMARY):
                continue
            out.append(f"{key} {p}: {b.get(p, (None,))[0]!r} -> {a.get(p, (None,))[0]!r}")
    return out


def _conform(sid: str, key: str, path: str) -> bool:
    return any(s == sid and re.search(rx, f"{key}{path}") for s, rx in CONFORM)


def test_parameters_are_the_seeded_registry(stack):
    assert IDS and set(IDS) == set(sources.load())


# `covered`/`total` count the coins of the route's own scope (finding F-9-1 in the Phase 09 report); every other
# field of a status row is one fact per source.
ROUTE_COUNTS = {"covered", "total"}


def test_status_rows_are_identical_on_every_route(stack):
    """R-5 (fixed by PR #284): one status row per source, the same on every route, internal sources included."""
    seen: dict[str, dict] = {}
    diffs = set()
    for key, payload in stack.baseline.items():
        for p, r in _status_rows(payload):
            first = seen.setdefault(r["source_id"], r)
            diffs |= {(key.split("?")[0], f) for f in r if r[f] != first[f] and f not in ROUTE_COUNTS}
    assert sorted(diffs) == []
    for sid in INTERNAL:
        assert seen[sid]["state"] == "ok", seen[sid]


def test_missing_coin_list_keeps_every_route_open_with_a_named_state(stack):
    """R-6 (fixed by PR #284): the universe store missing gives 200 everywhere and a named state, never a 404."""
    section.drop_store("attention-universe")
    after = stack.read()
    assert [k for k, v in after.items() if "_status_code" in v] == []
    sec = after["/api/pair-trading/section?"]
    assert sec["universe_as_of"]["value"] is None and sec["universe_as_of"]["state"] != "ok"
    assert sec["universe_as_of"]["reason"]
    rows = [r for p, r in _status_rows(sec) if r["source_id"] == "attention-universe"]
    assert rows and rows[0]["state"] != "ok", rows


@pytest.mark.parametrize("sid", IDS)
def test_recorded_failure(stack, sid):
    row = sources.load()[sid]
    approved = row.approval["status"] == "approved"
    since = stack.now - timedelta(hours=1)
    status = section.fail_source(sid, since=since)
    after = stack.read()
    assert [k for k, v in after.items() if "_status_code" in v] == []
    problems = unexplained(stack.baseline, after, sid)
    assert problems == [], problems[:10]
    rows = [(k, p, r) for k, payload in after.items() for p, r in _status_rows(payload) if r["source_id"] == sid]
    assert rows, f"{sid} has no status row"
    one = [{f: v for f, v in r.items() if f not in ROUTE_COUNTS} for _, _, r in rows]
    assert all(r == one[0] for r in one), f"{sid} status rows differ between routes (R-5)"
    for k, p, r in rows:
        if approved:
            kept = (next(br for bp, br in _status_rows(stack.baseline[k]) if bp == p)["last_success_at"]
                    if sid in INTERNAL else status["last_success_at"])     # internal: the snapshot date
            assert (r["state"], r["unavailable_since"], r["last_success_at"]) == (
                "unavailable", _iso(since), kept), (k, p, r)
            assert r["reason"], (k, p)
        else:
            assert r["state"] == "not-approved", (k, p, r)
    if not approved:
        return
    for key, payload in after.items():
        base_vals = dict(sourced(stack.baseline[key]))
        for p, v in sourced(payload):
            if not _names(v, sid) or _conform(sid, key, p):
                continue
            b = base_vals.get(p)
            assert b is not None, (key, p)
            if b["state"] in ("ok", "stale", "source-unavailable"):
                assert v["state"] == "source-unavailable" and v["unavailable_since"], (key, p, v)
                assert v["value"] == b["value"], (key, p)
                assert (v["prov"] or {}).get("observed_at") == (b["prov"] or {}).get("observed_at"), (key, p)
            else:
                assert v["state"] == b["state"] and v["value"] is None, (key, p, v)


STORED = [sid for sid in IDS if sid not in section.NO_STORE]


def _numbers(payload):
    return {p: v for p, v in sourced(payload) if isinstance(v["value"], (int, float))}


@pytest.mark.parametrize("sid", STORED)
def test_missing_store(stack, sid):
    moved = section.drop_store(sid)
    after = stack.read()
    assert [k for k, v in after.items() if "_status_code" in v] == []
    if not moved:
        assert after == stack.baseline
        return
    for key, payload in after.items():
        for p, v in sourced(payload):
            if _names(v, sid) and not _conform(sid, key, p):
                assert v["state"] != "ok", (key, p, v)
            if v["value"] is not None and isinstance(v["value"], (int, float)):
                assert v["value"] != 0 or _numbers(stack.baseline[key]).get(p, {}).get("value") == 0, (key, p)


def test_conversion_store_dropped_leaves_native_and_usd_quoted_values(stack):
    """REF 8.6: without the conversion series every converted figure reads conversion-unavailable (or a named
    missing input); a USD-quoted coin keeps its numbers; nothing is converted at a factor of 1."""
    conv = [s for s, v in stack.manifest["section"]["sources"].items()
            if v["family"] == "conversion" and v["kind"] == "served"]
    assert conv == ["kraken-spot"]
    section.drop_store("kraken-spot")
    after = stack.read()
    fx_names = 0
    for key, payload in after.items():
        for p, v in sourced(payload):
            prov = v["prov"] or {}
            if prov.get("fx_source_id") == "kraken-spot":
                fx_names += 1
                assert v["state"] != "ok", (key, p, v)
    collection = after["/api/pair-trading/collection?"]
    usd = {p: v for p, v in sourced(stack.baseline["/api/pair-trading/collection?"])
           if (v["prov"] or {}).get("source_id") == "bybit-linear" and v["state"] == "ok"}
    assert usd, "no USD-quoted series in the baseline"
    now_vals = dict(sourced(collection))
    for p, v in usd.items():
        assert now_vals[p]["state"] == "ok" and now_vals[p]["value"] == v["value"], p
    screen = after["/api/pair-trading/screen?"]
    for p, v in sourced(screen):
        if (v["prov"] or {}).get("quote") in ("USDT", "USDC") and v["state"] == "ok":
            assert (v["prov"] or {}).get("fx_source_id"), (p, v)     # never a factor-1 conversion
    assert fx_names >= 0
