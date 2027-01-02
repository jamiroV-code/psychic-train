"""The tables of what was known, held against one simple question per decision: the newest version that had come, and nothing of later."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from api.analytics.backtest import known

DAY, MINUTE = pd.Timedelta(days=1), pd.Timedelta(minutes=1)
START = pd.Timestamp("2026-04-01", tz="UTC")
TIMES = [START + k * DAY + 10 * MINUTE for k in range(3, 20)]
AT = np.array([int(t.value // 1_000_000) for t in TIMES], "int64")


def _rows():
    """Two series. Of `b`: one day that came three days late, one corrected twice, one taken back, one that came within a millisecond after a
    decision, and one of which two versions were there in time."""
    rows = [(s, START + d * DAY, 100.0 * (s == "b") + d, START + (d + 1) * DAY + MINUTE, "ok") for s in "ab" for d in range(20) if not (s == "b" and d in (6, 11))]
    b = lambda d, value, known_at, flag="ok": ("b", START + d * DAY, value, known_at, flag)
    rows += [b(6, 1.0, START + 10 * DAY), b(8, 2.0, START + 11 * DAY), b(8, 3.0, START + 13 * DAY + 5 * MINUTE), b(9, np.nan, START + 12 * DAY, "absent"),
             b(11, 4.0, TIMES[9] + pd.Timedelta(microseconds=300)), b(12, 5.0, START + 13 * DAY + 2 * MINUTE), b(13, np.nan, START + 14 * DAY + 3 * MINUTE, "absent")]
    return pd.DataFrame(rows, columns=["series_id", "event_ts_utc", "value", "effective_ts", "quality_flag"])


@pytest.fixture
def table(monkeypatch):
    rows = _rows()

    def history(names, until, *, ingest_cutoff, start, availability):
        part = rows[rows["series_id"].isin(names) & (rows["effective_ts"] <= until) & (rows["event_ts_utc"] >= start)]
        return type("History", (), {"rows": part.sample(frac=1, random_state=3)})
    monkeypatch.setattr(known, "history", history)
    return known.Table(["a", "b"], int(START.value // 1_000_000), 86_400_000, AT).read(ingest_cutoff=1)


def test_every_window_is_what_one_question_says(table):
    rows = _rows()
    for k, t in enumerate(TIMES):
        size, last = min(k + 3, 8), table.closed(k)
        days = pd.DatetimeIndex([START + d * DAY for d in range(last - size + 1, last + 1)])
        there = rows[(rows["effective_ts"] <= t) & rows["event_ts_utc"].isin(days)].sort_values("effective_ts")
        newest = there.groupby(["series_id", "event_ts_utc"]).tail(1)
        for s in "ab":
            want = newest[newest["series_id"] == s].set_index("event_ts_utc")["value"].reindex(days).to_numpy()
            np.testing.assert_array_equal(table.window(s, k, last, size), want, err_msg=f"{s} at {t}")
        used = newest[newest["quality_flag"] != "absent"]["effective_ts"].max()
        assert int(used.value // 1_000_000) <= table.known(k, last, size) <= AT[k]


def test_what_was_taken_back_in_time_was_never_known(table):
    k = next(k for k in range(len(TIMES)) if table.closed(k) == 13)
    assert np.isnan(table.window("b", k, 13, 1)[0])
    only_b = known.Table(["b"], table.start, table.step, AT)
    rows = _rows()
    only_b._put("b", rows[(rows["series_id"] == "b") & (rows["event_ts_utc"] == START + 13 * DAY)])
    only_b._arrays = None
    assert only_b.known(k, 13, 1) is None


def test_nobody_changes_what_another_decision_reads_and_nobody_looks_ahead(table):
    with pytest.raises(ValueError, match="read-only"):
        table.window("a", 5, table.closed(5), 3)[0] = 1.0
    with pytest.raises(ValueError, match="not all over"):
        table.window("a", 5, table.closed(5) + 1, 3)
    with pytest.raises(ValueError, match="not all over"):
        table.window("a", 0, 1, 3)
    assert np.isnan(table.window("nowhere", 5, table.closed(5), 3)).all()


def test_a_row_between_two_places_is_refused(table):
    with pytest.raises(ValueError, match="between two places"):
        table._put("a", _rows().head(1).assign(event_ts_utc=START + pd.Timedelta(hours=5)))
