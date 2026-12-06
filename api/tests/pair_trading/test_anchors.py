"""Anchor resolution and baseline (Phase 03 Step A; contracts REF 8.2, 8.4 frozen grid and late-start rule)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from api.analytics.pair_trading import anchors
from api.data.pair_trading.bar_store import UsdBarSeries
from api.models.pair_trading.universe import Evidence, ListingStart, Market

NOW = datetime(2026, 11, 18, 12, 30, tzinfo=timezone.utc)          # a Wednesday


@pytest.fixture(autouse=True)
def _isolated(isolated_cache):
    yield


def T(s: str) -> pd.Timestamp:
    return pd.Timestamp(s, tz="UTC")


def r(anchor, tf="1h", now=NOW):
    return anchors.resolve_anchor(anchor, tf, now)


def test_anchor_grid_for_every_kind_and_tf():
    assert r("day").instant == T("2026-11-18T00:00")
    assert r("week").instant == T("2026-11-16T00:00") and T("2026-11-16").day_name() == "Monday"
    assert r("month").instant == T("2026-11-01T00:00")
    assert r("bars:6").instant == T("2026-11-18T06:00")               # newest completed 1h bar opens 11:00
    c = r("2026-11-17T09:20:00Z")
    assert c.instant == T("2026-11-17T10:00") and c.rounded and c.kind == "custom"
    on = r("2026-11-17T09:00:00Z")
    assert on.instant == T("2026-11-17T09:00") and not on.rounded
    assert r("2026-11-17T09:00Z").instant == T("2026-11-17T09:00")
    assert r("day", "4h").instant == T("2026-11-18T00:00") and r("day", "1d").instant == T("2026-11-18T00:00")
    assert r("bars:6", "4h").instant == T("2026-11-17T12:00")          # newest completed 4h bar opens 08:00
    assert r("bars:6", "1d").instant == T("2026-11-12T00:00")          # newest completed 1d bar opens 17 Nov
    assert r("2026-11-17T09:20:00Z", "4h").instant == T("2026-11-17T12:00")
    assert r("2026-11-17T09:20:00Z", "1d").instant == T("2026-11-18T00:00")
    monday = datetime(2026, 11, 16, 0, 0, tzinfo=timezone.utc)
    assert r("week", now=monday).instant == T("2026-11-16T00:00")
    for bad in ("2026-11-19T00:00:00Z", "bars:0", "yesterday", "2026-11-17 09:00", "bars:-1"):
        with pytest.raises(anchors.AnchorError) as e:
            r(bad)
        assert e.value.kind == "bad"
    with pytest.raises(anchors.AnchorError):
        r("day", "2h")


def test_defaults_bounds_span_and_retention():
    d = anchors.resolve_anchor(None, None, NOW)
    assert (d.kind, d.tf, d.instant, d.requested) == ("month", "1h", T("2026-11-01T00:00"), "month")
    for tf in ("1m", "5m", "15m", "1h", "4h", "1d"):
        assert anchors.check(anchors.resolve_anchor("bars:2000", tf, NOW), NOW) == 2000
        with pytest.raises(anchors.AnchorError) as e:                 # parsed, refused by the span check (L2)
            anchors.check(anchors.resolve_anchor("bars:2001", tf, NOW), NOW)
        assert e.value.kind == "span"
    assert anchors.span_bars(r("month", "15m"), NOW) == 17 * 96 + 50          # 1,682: allowed
    assert anchors.span_bars(r("month", "1m"), NOW) == 17 * 1440 + 750        # 25,230: refused
    at = datetime(2026, 11, 21, 20, 0, tzinfo=timezone.utc)
    assert anchors.span_bars(r("month", "15m", at), at) == 20 * 96 + 80 == 2000
    anchors.check(r("month", "15m", at), at)
    late = at + timedelta(minutes=15)
    with pytest.raises(anchors.AnchorError) as e:
        anchors.check(r("month", "15m", late), late)
    assert e.value.kind == "span"
    assert not anchors.retention_ok(r((NOW - timedelta(days=32)).strftime("%Y-%m-%dT%H:%MZ"), "1m"), NOW)
    assert not anchors.retention_ok(r((NOW - timedelta(days=91)).strftime("%Y-%m-%dT%H:%MZ"), "15m"), NOW)
    assert anchors.retention_ok(r("2024-11-19T00:00Z", "1h"), NOW)
    assert anchors.retention_ok(r("2020-01-01T00:00Z", "1d"), NOW)


def test_422_order_and_zero_span():
    with pytest.raises(anchors.AnchorError) as e:
        anchors.check(r((NOW - timedelta(days=32)).strftime("%Y-%m-%dT%H:%MZ"), "1m"), NOW)
    assert e.value.kind == "retention" and "1m bars are kept 31 days" in str(e.value)
    with pytest.raises(anchors.AnchorError) as e:
        anchors.check(r("day", "1d"), NOW)
    assert e.value.kind == "zero" and "no completed 1d bar since the anchor yet" in str(e.value)
    with pytest.raises(anchors.AnchorError) as e:
        anchors.check(r("month", "1m"), NOW)
    assert e.value.kind == "span" and "2,000" in str(e.value) and "25,230" in str(e.value)


def _market(date=None, at=None, basis="venue-onboard-field"):
    return Market(source_id="binance-spot", market="DDDUSD", kind="spot", quote="USD", multiplier=1,
                  status="verified", evidence=Evidence(method="venue-field", ref="x", checked_at="2026-11-17"),
                  listing_start=ListingStart(date=date, at=at, basis=basis if (date or at) else "unknown"))


def _series(first: str, n: int = 6, step_h: int = 1, missing_fx: set[int] = frozenset()) -> UsdBarSeries:
    t0 = T(first)
    ts = [t0 + pd.Timedelta(hours=step_h * i) for i in range(n)]
    opens = [2.0 + i for i in range(n)]
    frame = pd.DataFrame({"ts_open": ts, "open": opens, "close": [o + 0.5 for o in opens],
                          "open_usd": [None if i in missing_fx else o for i, o in enumerate(opens)],
                          "close_usd": [None if i in missing_fx else o + 0.5 for i, o in enumerate(opens)]})
    frame["open_usd"] = frame["open_usd"].astype("float64")
    return UsdBarSeries(frame=frame, state="ok", interval="1h", first_bar=t0)


WEEK = "week"
CASES = [
    # name, listing (date, at, basis), first bar, anchor, now, expected state, own start date
    ("late listing", ("2026-11-17", None, "venue-onboard-field"), "2026-11-17T08:00", WEEK, NOW, "own_start",
     "2026-11-17"),
    ("listing unknown", (None, None, "unknown"), "2026-11-17T08:00", WEEK, NOW, "anchor-not-covered", None),
    ("listed before anchor", ("2026-10-01", None, "venue-onboard-field"), "2026-11-17T08:00", WEEK, NOW,
     "anchor-not-covered", None),
    ("bars began > 1 day after listing", ("2026-11-17", None, "venue-onboard-field"), "2026-11-19T00:00", WEEK,
     datetime(2026, 11, 19, 12, 30, tzinfo=timezone.utc), "anchor-not-covered", None),
    ("same date, day anchor", ("2026-11-18", None, "venue-onboard-field"), "2026-11-18T08:00", "day", NOW,
     "own_start", "2026-11-18"),
    ("same date, mid-day custom, no at", ("2026-11-17", None, "venue-onboard-field"), "2026-11-17T12:00",
     "2026-11-17T10:00:00Z", NOW, "anchor-not-covered", None),
    ("same date, at after anchor", ("2026-11-17", "2026-11-17T11:30:00Z", "venue-onboard-field"),
     "2026-11-17T12:00", "2026-11-17T10:00:00Z", NOW, "own_start", "2026-11-17"),
    ("at before anchor", ("2026-11-17", "2026-11-17T09:00:00Z", "venue-onboard-field"), "2026-11-17T12:00",
     "2026-11-17T10:00:00Z", NOW, "anchor-not-covered", None),
]


@pytest.mark.parametrize("name,listing,first,anchor,now,state,own", CASES, ids=[c[0] for c in CASES])
def test_late_start_versus_anchor_not_covered_table(name, listing, first, anchor, now, state, own):
    date, at, basis = listing
    m = _market(date, at, basis) if basis != "unknown" else _market()
    b = anchors.baseline(_series(first), anchors.resolve_anchor(anchor, "1h", now), m)
    assert b.state == state, name
    assert b.own_start_date == own
    assert b.first_bar == T(first)
    if state == "own_start":
        assert b.p0 == 2.0 and b.at == T(first)                  # open_usd of its own first bar
    else:
        assert b.p0 is None


def test_baseline_ok_and_conversion_unavailable_at_the_anchor():
    a = anchors.resolve_anchor("2026-11-17T10:00:00Z", "1h", NOW)
    ok = anchors.baseline(_series("2026-11-17T08:00"), a, _market())
    assert (ok.state, ok.p0, ok.at) == ("ok", 4.0, T("2026-11-17T10:00"))
    cu = anchors.baseline(_series("2026-11-17T08:00", missing_fx={2}), a, _market())
    assert (cu.state, cu.p0) == ("conversion-unavailable", None)
