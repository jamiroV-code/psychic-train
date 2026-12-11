"""AC-20 staleness over the whole section (Phase 09 Step B5): per source family, the last success moved to just under
and just over the row's own `stale_after_seconds` (read from the registry, never typed here). Just under reads `ok`,
just over reads `stale` with the last success unchanged; values naming the family's sources keep their value and
date; nothing naming another source changes. One case: a stale source and a failed one keep their marks apart.
"""
from __future__ import annotations

import json
import re
from datetime import timedelta

import pytest

from api.data.pair_trading import sources
from api.scripts.pair_trading_seed import section
from api.tests.pair_trading.conftest import REAL_SOURCES
from api.tests.pair_trading.test_seed_section import _on_stack, build_stack  # noqa: F401 - shared stack fixture
from api.tests.pair_trading.test_section_source_failure import INTERNAL, SUMMARY, _names, _status_rows, sourced, walk

# Lane and coverage marks of a family (timeline lanes, coverage rows) carry no source id; only the stale mark itself
# may toggle there.
STALE_MARK = {"ok", "stale", "source_stale", None}
SUMMARY = SUMMARY + (r"^/api/pair-trading/timeline\?\S* \$\.chart_health\.",)
ROWS = json.loads(REAL_SOURCES.read_text(encoding="utf-8"))["sources"]
# Families with a threshold. Approval is read from the seeded file inside the test (the seed approves extra rows).
FAMILIES = sorted({r["family"] for r in ROWS if r.get("stale_after_seconds") and r["id"] not in INTERNAL})


@pytest.fixture(scope="module")
def stack(tmp_path_factory):
    s = build_stack(tmp_path_factory, "section-staleness")
    yield s
    s.mp.undo()


def _iso(t) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _members(family: str) -> list[str]:
    return [sid for sid, r in sources.load().items()
            if r.family == family and r.approval["status"] == "approved" and r.stale_after_seconds
            and sid not in INTERNAL]


def _rows_of(payloads: dict, sids: set[str]):
    for key, payload in payloads.items():
        for p, r in _status_rows(payload):
            if r["source_id"] in sids:
                yield key, p, r


def _foreign_changes(base: dict, after: dict, sids: set[str]) -> list[str]:
    out = []
    for key in base:
        b = {p: (v, o) for p, v, o in walk(base[key])}
        a = {p: (v, o) for p, v, o in walk(after[key])}
        for p in sorted(set(a) | set(b)):
            if a.get(p, (None,))[0] == b.get(p, (None,))[0]:
                continue
            owners = (a.get(p) or b.get(p))[1]
            pair = {a.get(p, (None,))[0], b.get(p, (None,))[0]}
            if re.search(r"\.(state|reason)$", p) and pair <= STALE_MARK:
                continue                                         # a lane or coverage stale mark toggling
            if any(re.search(rx, f"{key} {p}") for rx in SUMMARY):
                continue
            if not any(_names(o, s) for o in owners for s in sids):
                out.append(f"{key} {p}: {b.get(p, (None,))[0]!r} -> {a.get(p, (None,))[0]!r}")
    return out


def test_families_cover_every_thresholded_row(stack):
    assert FAMILIES
    with_threshold = {r.family for sid, r in sources.load().items()
                      if r.stale_after_seconds and r.approval["status"] == "approved" and sid not in INTERNAL}
    assert with_threshold <= set(FAMILIES)


@pytest.mark.parametrize("family", FAMILIES)
@pytest.mark.parametrize("side", ["under", "over"])
def test_family_aged_around_its_threshold(stack, family, side):
    members = _members(family)
    if not members:
        pytest.skip(f"no approved row in family {family} in the seeded registry")
    expect = {}
    for sid in members:
        limit = sources.get(sid).stale_after_seconds
        by = limit - 60 if side == "under" else limit + 60
        expect[sid] = _iso(stack.now - timedelta(seconds=by))
        section.age_source(sid, now=stack.now, by_seconds=by)
    after = stack.read()
    assert [k for k, v in after.items() if "_status_code" in v] == []
    rows = list(_rows_of(after, set(members)))
    assert rows
    for key, p, r in rows:
        assert r["state"] == ("ok" if side == "under" else "stale"), (key, p, r)
        assert r["last_success_at"] == expect[r["source_id"]] and r["unavailable_since"] is None, (key, p, r)
    problems = _foreign_changes(stack.baseline, after, set(members))
    assert problems == [], problems[:10]
    for key, payload in after.items():
        base_vals = dict(sourced(stack.baseline[key]))
        for p, v in sourced(payload):
            if any(_names(v, s) for s in members) and base_vals.get(p, {}).get("value") is not None:
                b = base_vals[p]
                assert v["value"] == b["value"], (key, p)
                assert (v["prov"] or {}).get("observed_at") == (b["prov"] or {}).get("observed_at"), (key, p)
                assert v["state"] in ("ok", "stale"), (key, p, v)


def test_a_stale_source_and_a_failed_source_keep_their_marks_apart(stack):
    stale, failed = "binance-spot", "coingecko-global"
    limit = sources.get(stale).stale_after_seconds
    section.age_source(stale, now=stack.now, by_seconds=limit + 60)
    since = stack.now - timedelta(hours=1)
    section.fail_source(failed, since=since)
    after = stack.read()
    seen = {stale: 0, failed: 0}
    for key, p, r in _rows_of(after, {stale, failed}):
        seen[r["source_id"]] += 1
        if r["source_id"] == stale:
            assert (r["state"], r["unavailable_since"]) == ("stale", None), (key, p, r)
        else:
            assert (r["state"], r["unavailable_since"]) == ("unavailable", _iso(since)), (key, p, r)
    assert all(seen.values()), seen
    for key, payload in after.items():
        for p, v in sourced(payload):
            if _names(v, failed) and v["value"] is not None:
                assert v["state"] == "source-unavailable", (key, p, v)
            elif _names(v, stale) and not _names(v, failed) and v["value"] is not None:
                assert v["state"] in ("ok", "stale"), (key, p, v)
