"""PT-UI-4 step 10 (UI spec 7.7; UI-32, D-C-6): `z_hist`, the pair's daily z over the trailing 365 days in 18 fixed bins
(−4 to +4 by 0.5, plus two open tails), served in the `spread-standardized` channel's `extra` of `/timeline/context`."""
from __future__ import annotations

import math

import numpy as np
import pytest

from api.analytics.pair_trading import timeline_context as tc
from api.models.pair_trading.timeline import ZHist

EDGES = [-4.0 + 0.5 * k for k in range(17)]


def test_golden_bins_edges_tails_n_and_missing():
    z = np.full(365, np.nan)
    z[:6] = [-9.0, -4.0, -3.999, 0.0, 3.999, 4.0]       # tail, first bin's left edge, its inside, centre, last, tail
    z[6:10] = [0.25, 0.49, 0.5, -0.01]                  # bins 9, 9, 10, 8
    z[-1] = 1.2                                           # today: bin 11
    h = tc.z_histogram(z)
    want = [0] * 18
    for b in (0, 1, 1, 9, 16, 17, 9, 9, 10, 8, 11):
        want[b] += 1
    assert h == {"edges": EDGES, "counts": want, "today_bin": 11, "n": 11, "missing": 354, "window_days": 365}
    ZHist.model_validate(h)


def test_today_missing_is_null_and_the_bins_still_count():
    z = np.array([0.1, -0.1, np.nan])
    h = tc.z_histogram(z, window_days=3)
    assert h["today_bin"] is None and h["n"] == 2 and h["missing"] == 1 and sum(h["counts"]) == 2


def test_an_empty_history_has_zero_counts_and_every_day_missing():
    h = tc.z_histogram(np.full(365, np.nan))
    assert h["counts"] == [0] * 18 and h["n"] == 0 and h["missing"] == 365 and h["today_bin"] is None


@pytest.mark.parametrize("v", [math.inf, -math.inf])
def test_a_non_finite_value_counts_as_missing(v):
    h = tc.z_histogram(np.array([0.0, v, 0.0]), window_days=3)
    assert h["n"] == 2 and h["missing"] == 1


def test_daily_z_is_rolling_spread_on_1d_bars_at_the_request_settings():
    """The served z values come from `rolling_spread` on daily ln closes over z_l days (one z definition, 5.1)."""
    rng = np.random.default_rng(7)
    a = np.log(100 * np.exp(np.cumsum(rng.normal(0, 0.02, 500))))
    b = np.log(50 * np.exp(np.cumsum(rng.normal(0, 0.02, 500))))
    want = tc.rolling_spread(a, b, 60, "ols", "prior")[0][-365:]
    got = tc.daily_z(a, b, 60, "ols", "prior")
    np.testing.assert_array_equal(got, want)
    assert tc.z_histogram(got)["n"] == int(np.isfinite(want).sum())


# --- the route: one home for z (UI-29), z_hist in the tile that holds the newest close --------------------------------

from datetime import datetime, timezone  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

from api.main import app  # noqa: E402
from api.routers.pair_trading import timeline as router_mod  # noqa: E402

client = TestClient(app)
NOW = datetime(2026, 11, 16, 23, 0, tzinfo=timezone.utc)
URL = "/api/pair-trading/timeline/context"


@pytest.fixture
def api(seeded, monkeypatch):
    monkeypatch.setattr(router_mod, "_now", lambda: NOW)
    tc.TILES.clear(); tc.BARS.clear()
    yield
    tc.TILES.clear(); tc.BARS.clear()


def _spread(**params):
    r = client.get(URL, params={"channels": "spread-standardized", "long": "SHIB", "short": "PEPE", **params})
    assert r.status_code == 200, r.text
    return r.json()["channels"][0]["extra"]


def test_the_newest_tile_carries_z_hist_and_older_tiles_do_not(api):
    h = _spread(tf="1h", tile="2026-W47")                       # holds 2026-11-16 23:00
    assert "z_hist" not in _spread(tf="1h", tile="2026-W46")
    ZHist.model_validate(h["z_hist"])
    z = h["z_hist"]
    assert z["edges"] == EDGES and len(z["counts"]) == 18 and z["window_days"] == 365
    assert sum(z["counts"]) == z["n"] and z["n"] + z["missing"] == 365
    assert z["today_bin"] is None or 0 <= z["today_bin"] < 18

