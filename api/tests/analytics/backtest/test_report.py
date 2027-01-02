"""The numbers of a replay equal sums by hand (Step 5 T13, the part without strategies)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from api.analytics.backtest import report
from api.analytics.backtest.engine import Fill, Run
from api.analytics.backtest.ledger import Account

H = 3_600_000
START = int(pd.Timestamp("2026-01-30", tz="UTC").value // 1_000_000)


def a_run(*entries, fills=(), held=0):
    account = Account(1_000)
    for hour, kind, dollars in entries:
        account._book(START + hour * H, "X", kind, dollars)
    return Run(account, list(fills), frozenset(), held, 0.5, False)


def test_days_months_and_the_deepest_fall():
    """1,000 rises to 1,200, falls to 900 in the night of 31 January, ends at 990."""
    run = a_run((5, "price", 200), (24, "funding_hl", -10), (25, "price", -200), (48, "fee", -90), (49, "price", 80), (72, "slippage", 10),
                fills=[Fill(START + H, "X", 2.0, 500.0), Fill(START + 72 * H, "X", -2.0, 495.0)], held=71)
    rows = report.ledger(run)
    days = report.by_day(rows, START, 3, run.account.start)
    assert days["price"].tolist() == [200_000_000, -200_000_000, 80_000_000]
    assert days["funding"].tolist() == [-10_000_000, 0, 0]                                   # 24:00 still belongs to the day
    assert days["costs"].tolist() == [0, -90_000_000, 10_000_000]
    assert days["account"].tolist() == [1_190_000_000, 900_000_000, 990_000_000]
    run.account.liquidated = [START + 24 * H, START + 25 * H, START + 26 * H]                # midnight still belongs to the day
    got = report.summary(run, rows, days, 72, exact=True)
    assert got["liquidated_on"] == [str(days["day"][0].date()), str(days["day"][1].date())]
    assert got["deepest_fall"] == pytest.approx(300 / 1_200)
    assert got["worst_month"] == {"month": "2026-01", "change": pytest.approx(-0.1)}
    assert (got["account_end"], got["change"], got["price"], got["funding"], got["costs"]) == (990, pytest.approx(-0.01), 80, -10, -80)
    assert got["traded"] == 1_990 and got["turnover_a_year"] == pytest.approx(1.99 / (3 / 365.25))
    assert got["breakeven_bps"] == pytest.approx(10_000 * 70 / (1_990 / 2)) and got["breakeven_is"] == "exact"
    assert got["growth_a_year"] == pytest.approx(0.99 ** (365.25 / 3) - 1) and got["time_in_market"] == 71 / 72


def test_an_account_that_never_traded():
    run = a_run()
    rows = report.ledger(run)
    got = report.summary(run, rows, report.by_day(rows, START, 2, run.account.start), 48, exact=False)
    assert (got["change"], got["deepest_fall"], got["breakeven_bps"], got["worst_month"]["change"], got["counts"]) == (0, 0, None, 0, {})


def test_the_deepest_fall_counts_from_any_high():
    assert report.deepest_fall(np.array([10, 8, 12, 6, 11, 12.5, 12])) == 0.5
