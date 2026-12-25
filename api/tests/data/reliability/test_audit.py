"""Step R R1: `audit_batch` and the run scope (A1 to A5, A9, A14, A16, A18, A19). Fixtures only."""
from __future__ import annotations

import time

import numpy as np
import pandas as pd
import pytest

from api.data.reliability import audit
from api.tests.data.reliability._frames import RecordingStore, bars, series, walk

NOW_1H = pd.Timestamp("2026-11-20T00:30Z")


def _ctx(**kw) -> audit.AuditContext:
    base = dict(provider="binance", subsource_id="BTCUSDT/1h", now_utc=NOW_1H, timeframe="1h")
    base.update(kw)
    return audit.AuditContext(**base)


def _hourly(n_stored: int = 60, n_new: int = 5, seed: int = 1):
    """Stored bars, then a batch that re-reads the last 2 stored hours and brings closed new ones up to NOW_1H."""
    total = n_stored + n_new - 2
    start = NOW_1H.floor("h") - pd.Timedelta(hours=total - 1)
    frame = bars(start.isoformat(), walk(total, seed=seed))
    return frame.iloc[:n_stored].reset_index(drop=True), frame.iloc[n_stored - 2 :].reset_index(drop=True)


# ------------------------------------------------------------------ pass paths and the forming bar


def test_good_batch_passes_and_returns_the_input_frame_itself():
    history, new = _hourly()
    v = audit.audit_batch("screener_ohlcv", new, _ctx(history=history))
    assert v.verdict == "pass" and v.accepted is new and v.note is None


def test_forming_bar_is_kept_and_a_future_bar_is_refused():
    history, new = _hourly()
    assert new["timestamp"].iloc[-1] == NOW_1H.floor("h")  # still forming at NOW_1H
    v = audit.audit_batch("screener_ohlcv", new, _ctx(history=history))
    assert v.accepted is new
    future = pd.concat([new, new.tail(1).assign(timestamp=NOW_1H + pd.Timedelta(minutes=30))], ignore_index=True)
    v = audit.audit_batch("screener_ohlcv", future, _ctx(history=history))
    assert v.verdict == "refused_rows" and v.refused_rows == 1
    assert v.accepted["timestamp"].max() == NOW_1H.floor("h")


def test_closed_only_leaves_the_forming_bar_out():
    history, new = _hourly()
    v = audit.audit_batch("screener_ohlcv", new, _ctx(history=history, closed_only=True))
    assert v.accepted["timestamp"].max() == NOW_1H.floor("h") - pd.Timedelta(hours=1)


def test_missing_volume_on_crypto_is_no_fault():
    history, new = _hourly()
    new = new.copy()
    new.loc[1, "volume"] = np.nan
    assert audit.audit_batch("screener_ohlcv", new, _ctx(history=history)).verdict == "pass"


# ------------------------------------------------------------------ contract (A1, A14, P2)


def test_one_malformed_bar_not_the_newest_is_refused_alone_and_its_stored_value_stays():
    history, new = _hourly()
    bad = new.copy()
    stored_time = bad.loc[0, "timestamp"]  # re-read of a stored hour
    bad.loc[0, "high"] = bad.loc[0, "low"] * 0.5
    v = audit.audit_batch("screener_ohlcv", bad, _ctx(history=history))
    assert v.verdict == "refused_rows" and v.refused_rows == 1 and v.note == "audit:contract"
    row = v.accepted[v.accepted["timestamp"] == stored_time]
    assert len(row) == 1 and row["high"].iloc[0] == history[history["timestamp"] == stored_time]["high"].iloc[0]
    assert set(new["timestamp"].iloc[1:]) <= set(v.accepted["timestamp"])


@pytest.mark.parametrize("bad_first", [True, False])
def test_two_rows_with_one_time_the_good_one_is_written_in_either_order(bad_first):
    history, new = _hourly()
    dup = new.iloc[[-2]].copy()
    dup["close"] = -1.0
    frame = pd.concat([dup, new] if bad_first else [new, dup], ignore_index=True)
    v = audit.audit_batch("screener_ohlcv", frame, _ctx(history=history))
    assert v.verdict == "refused_rows"
    at = v.accepted[v.accepted["timestamp"] == dup["timestamp"].iloc[0]]
    assert len(at) == 1 and at["close"].iloc[0] > 0
    # As the writers do: keep="last" never finds the malformed row.
    assert (v.accepted.drop_duplicates("timestamp", keep="last")["close"] > 0).all()


def test_many_bad_rows_missing_columns_or_nothing_left_refuse_the_whole_batch():
    history, new = _hourly(n_new=100)
    many = new.copy()
    many.loc[:9, "close"] = -1.0  # 10 of 100: more than 3 and more than 5 %
    assert audit.audit_batch("screener_ohlcv", many, _ctx(history=history)).verdict == "quarantine"
    assert audit.audit_batch("screener_ohlcv", new.drop(columns=["low"]), _ctx(history=history)).verdict == "quarantine"
    v = audit.audit_batch("screener_ohlcv", new.head(2).assign(close=np.nan), _ctx(history=history))
    assert v.verdict == "quarantine" and v.accepted.empty and v.note == "audit:contract"


def test_feed_that_overwrites_its_file_refuses_a_malformed_newest_value():
    history = series("2026-10-01", np.linspace(6_600_000, 6_700_000, 40))
    new = series("2026-10-01", np.linspace(6_600_000, 6_700_000, 41))
    now = pd.Timestamp("2026-11-12T00:00Z")
    ctx = dict(provider="fred", subsource_id="WALCL", now_utc=now, history=history, time_column="date",
               series_classes={"value": "stock_macro"}, full_history=True)

    old_bad = new.copy()
    old_bad.loc[10, "value"] = -5.0
    v = audit.audit_batch("fred_liquidity", old_bad, audit.AuditContext(**ctx))
    assert v.verdict == "refused_rows"
    assert v.accepted.loc[v.accepted["date"] == new.loc[10, "date"], "value"].iloc[0] == history.loc[10, "value"]
    assert len(v.accepted) == 41

    newest_bad = new.copy()
    newest_bad.loc[40, "value"] = np.nan
    assert audit.audit_batch("fred_liquidity", newest_bad, audit.AuditContext(**ctx)).verdict == "quarantine"

    # A row dated after now does not count as the newest.
    ahead = pd.concat([new, pd.DataFrame({"date": [pd.Timestamp("2026-12-31")], "value": [-1.0]})], ignore_index=True)
    v = audit.audit_batch("fred_liquidity", ahead, audit.AuditContext(**ctx))
    assert v.verdict == "refused_rows" and len(v.accepted) == 41


def test_challenge_page_refuses_even_an_empty_parse():
    v = audit.audit_batch(
        "fred_liquidity",
        pd.DataFrame(columns=["date", "value"]),
        audit.AuditContext(provider="fred", subsource_id="WALCL", now_utc=NOW_1H, time_column="date",
                           payload_head="<title>Just a moment...</title>", full_history=True),
    )
    assert v.verdict == "quarantine" and v.note == "audit:soft-403"


def test_naive_iso_and_utc_times_are_read_alike():
    history, new = _hourly()
    naive = new.assign(timestamp=new["timestamp"].dt.tz_localize(None))
    iso = new.assign(timestamp=new["timestamp"].dt.strftime("%Y-%m-%dT%H:%M:%SZ"))
    for frame in (naive, iso):
        assert audit.audit_batch("screener_ohlcv", frame, _ctx(history=history)).verdict == "pass"


# ------------------------------------------------------------------ class-scoped checks (A2, A3)


@pytest.mark.parametrize("factor", [100.0, 1e-3, 1e6])
def test_unit_shift_on_price_level_is_shadow_then_quarantine_in_enforce(factor, monkeypatch):
    history, new = _hourly()
    shifted = new.copy()
    fresh = shifted["timestamp"] > history["timestamp"].max()
    for col in ("open", "high", "low", "close"):
        shifted.loc[fresh, col] *= factor
    v = audit.audit_batch("screener_ohlcv", shifted, _ctx(history=history))
    assert v.verdict == "shadow_fail" and "unit-shift" in v.reasons and v.accepted is shifted
    monkeypatch.setitem(audit.CHECK_MODES, "unit-shift", "enforce")
    v = audit.audit_batch("screener_ohlcv", shifted, _ctx(history=history))
    assert v.verdict == "quarantine" and v.note == "audit:unit-shift" and v.accepted.empty


def test_whole_history_in_another_unit_is_seen(monkeypatch):
    history = series("2026-09-01", np.linspace(6_600_000, 6_700_000, 60))
    new = history.assign(value=history["value"] / 1000.0)  # millions -> billions
    ctx = audit.AuditContext(provider="fred", subsource_id="WALCL", now_utc=pd.Timestamp("2026-11-01T00:00Z"),
                             history=history, time_column="date", series_classes={"value": "stock_macro"},
                             full_history=True)
    assert "unit-shift" in audit.audit_batch("fred_liquidity", new, ctx).reasons


def test_normal_market_data_passes():
    """A3: a 100x volume spike, a -45 % move, a negative ETF flow."""
    history, new = _hourly()
    spike = new.copy()
    spike.loc[spike.index[-2], "volume"] *= 100
    assert audit.audit_batch("screener_ohlcv", spike, _ctx(history=history)).reasons == ()

    daily_hist = bars("2026-09-01", walk(60, seed=9), freq="D")
    crash = bars("2026-10-30", [daily_hist["close"].iloc[-1] * 0.55], freq="D")
    v = audit.audit_batch("btc_1d", crash, _ctx(history=daily_hist, timeframe="1d", subsource_id="BTCUSDT/1d",
                                                 now_utc=pd.Timestamp("2026-10-30T12:00Z")))
    assert v.verdict == "pass"

    flows = pd.DataFrame({"date": pd.date_range("2026-11-01", periods=5), "net_flow_usd_m": [120.0, -540.5, 0.0, 33.0, -1.0]})
    v = audit.audit_batch("liqtide", flows, audit.AuditContext(provider="farside", subsource_id="farside/btc_spot",
                                                               now_utc=pd.Timestamp("2026-11-06T00:00Z"), time_column="date"))
    assert v.verdict == "pass"


def test_rrp_quarter_end_peak_passes_the_audit():
    history = series("2026-07-01", np.full(90, 0.4))
    peak = series("2026-07-01", np.concatenate([np.full(90, 0.4), [400.0]]))
    v = audit.audit_batch("fred_liquidity", peak, audit.AuditContext(
        provider="fred", subsource_id="RRPONTSYD", now_utc=pd.Timestamp("2026-10-01T00:00Z"), history=history,
        time_column="date", series_classes={"value": "stock_macro"}, full_history=True))
    assert v.verdict == "pass"
    over = peak.assign(value=peak["value"].where(peak.index < 90, 20_000.0))
    assert audit.audit_batch("fred_liquidity", over, audit.AuditContext(
        provider="fred", subsource_id="RRPONTSYD", now_utc=pd.Timestamp("2026-10-01T00:00Z"), history=history,
        time_column="date", full_history=True)).verdict == "quarantine"


def test_shrunk_full_history_is_counted_and_written():
    history = series("2026-01-01", np.linspace(1, 2, 200))
    store = RecordingStore()
    with audit.audit_run(store, "defillama_stablecoins", pd.Timestamp("2026-08-01T00:00Z")):
        v = audit.audit_batch("defillama_stablecoins", history.tail(100), audit.AuditContext(
            provider="defillama", subsource_id="stablecoin_supply", now_utc=pd.Timestamp("2026-08-01T00:00Z"),
            history=history, time_column="date", full_history=True))
    assert v.verdict == "shadow_fail" and len(v.accepted) == 100
    assert store.hits("shrunk", "shadow_fail") == 1


# ------------------------------------------------------------------ stuck (A5, A19)


def test_weekend_alt_bars_with_zero_volume_are_not_stuck():
    hist = bars("2026-10-01", walk(57, seed=10), freq="D")
    weekend = bars("2026-11-27", [hist["close"].iloc[-1]] * 3, freq="D", volume=0.0)  # Fri, Sat, Sun
    weekend[["open", "high", "low"]] = weekend["close"].iloc[0]
    v = audit.audit_batch("screener_ohlcv", weekend, _ctx(history=hist, timeframe="1d", subsource_id="ALT/1d",
                                                           now_utc=pd.Timestamp("2026-11-29T12:00Z")))
    assert v.verdict == "pass" and not v.stuck


def test_lse_on_sunday_and_weekly_fred_are_not_judged_for_stuck():
    friday = bars("2026-10-01", walk(41, seed=11), freq="B")
    v = audit.audit_batch("equities_bars", friday, audit.AuditContext(
        provider="lse", subsource_id="VOD/lse/1d", now_utc=pd.Timestamp("2026-11-29T20:00Z"), history=friday,
        timeframe="1d", full_history=True))
    assert not v.stuck
    weekly = series("2026-08-05", np.linspace(6.6e6, 6.7e6, 16), freq="7D")
    v = audit.audit_batch("fred_liquidity", weekly, audit.AuditContext(
        provider="fred", subsource_id="WALCL", now_utc=pd.Timestamp("2026-11-24T00:00Z"), history=weekly,
        time_column="date", full_history=True))
    assert not v.stuck


def test_refused_newest_bars_leave_a_stale_last_bar_stuck():
    """A19: every new daily bar refused, the stored one three days old: the note goes up and the pair fails."""
    hist = bars("2026-10-01", walk(40, seed=12), freq="D")
    new = bars("2026-11-10", walk(3, seed=13), freq="D").assign(close=-1.0)
    v = audit.audit_batch("btc_1d", pd.concat([hist.tail(20), new], ignore_index=True),
                          _ctx(history=hist, timeframe="1d", subsource_id="BTCUSDT/1d",
                               now_utc=pd.Timestamp("2026-11-12T12:00Z")))
    assert v.verdict == "refused_rows" and v.stuck and v.note == "audit:contract"


def test_one_refused_forming_bar_is_not_stuck():
    history, new = _hourly()
    bad = new.copy()
    bad.loc[bad.index[-1], "close"] = -1.0  # the forming bar
    v = audit.audit_batch("screener_ohlcv", bad, _ctx(history=history))
    assert v.verdict == "refused_rows" and not v.stuck


# ------------------------------------------------------------------ run scope (A4, A16, A18)


def _shift_ticker(store, provider, ticker, tf="1h", factor=100.0, n_stored=60, seed=1):
    history, new = _hourly(n_stored=n_stored, seed=seed)
    if factor != 1.0:
        fresh = new["timestamp"] > history["timestamp"].max()
        new = new.copy()
        for col in ("open", "high", "low", "close"):
            new.loc[fresh, col] *= factor
    audit.audit_batch("screener_ohlcv", new, _ctx(provider=provider, subsource_id=f"{ticker}/{tf}", history=history,
                                                  timeframe="1h"))


def test_shift_on_one_of_three_tickers_is_ticker_scope():
    store = RecordingStore()
    with audit.audit_run(store, "screener_ohlcv", NOW_1H):
        _shift_ticker(store, "binance", "AAA")
        _shift_ticker(store, "binance", "BBB", factor=1.0, seed=2)
        _shift_ticker(store, "binance", "CCC", factor=1.0, seed=3)
    assert store.hits("unit-shift-ticker", "shadow_fail") == 1
    assert store.hits("unit-shift-provider") == 0


def test_shift_on_every_judged_ticker_is_provider_scope_even_beside_a_new_coin():
    store = RecordingStore()
    with audit.audit_run(store, "screener_ohlcv", NOW_1H):
        for i, t in enumerate(("AAA", "BBB", "CCC")):
            _shift_ticker(store, "binance", t, seed=i)
        _shift_ticker(store, "binance", "NEW", n_stored=5, seed=9)  # too little history: not judged
    assert store.hits("unit-shift-provider", "shadow_fail") == 3
    assert store.hits("unit-shift-ticker") == 0


def test_one_ticker_on_four_timeframes_is_never_provider_wide(monkeypatch):
    monkeypatch.setitem(audit.CHECK_MODES, "unit-shift", "enforce")
    store = RecordingStore()
    with audit.audit_run(store, "screener_ohlcv", NOW_1H):
        for tf in ("15m", "1h", "4h", "1d"):
            _shift_ticker(store, "binance", "AAA", tf=tf)
    assert store.hits("unit-shift-provider") == 0
    assert store.hits("unit-shift-ticker", "escalate") == 4


def test_forty_re_reads_of_one_jump_count_once():
    closes = walk(200, seed=14)
    closes[-1] = closes[-2] * 1.3
    start = NOW_1H.floor("h") - pd.Timedelta(hours=201)
    frame = bars(start.isoformat(), closes)
    store = RecordingStore()
    with audit.audit_run(store, "screener_ohlcv", NOW_1H):
        history = frame.iloc[:-1]
        for _ in range(40):
            audit.audit_batch("screener_ohlcv", frame.tail(3), _ctx(history=history))
            history = frame  # written after the first read
    assert store.hits("jump", "unverified-extreme") == 1


def test_six_refusals_of_one_bar_make_one_row_with_six_hits():
    history, new = _hourly()
    store = RecordingStore()
    with audit.audit_run(store, "screener_ohlcv", NOW_1H):
        for _ in range(6):
            audit.audit_batch("screener_ohlcv", new.drop(columns=["close"]), _ctx(history=history))
    rows = [r for r in store.rows if r["check_id"] == "contract" and r["verdict"] == "quarantine"]
    assert len(rows) == 1 and rows[0]["hits"] == 6


def test_internal_error_writes_the_data_and_is_counted(monkeypatch):
    history, new = _hourly()

    def boom(*a, **k):
        raise ZeroDivisionError("audit bug")

    monkeypatch.setattr(audit, "_audit", boom)
    store = RecordingStore()
    with audit.audit_run(store, "screener_ohlcv", NOW_1H):
        v = audit.audit_batch("screener_ohlcv", new, _ctx(history=history))
    assert v.verdict == "pass" and v.accepted is new and v.reasons == ("audit-internal-error",)
    assert store.hits("audit-internal-error") == 1


def test_failing_store_never_changes_the_verdict_or_raises():
    history, new = _hourly()
    store = RecordingStore(fail_counts=True, fail_exists=True)
    with audit.audit_run(store, "screener_ohlcv", NOW_1H):
        v = audit.audit_batch("screener_ohlcv", new.drop(columns=["close"]), _ctx(history=history))
    assert v.verdict == "quarantine"


def test_handler_exception_passes_through_the_run_unchanged():
    store = RecordingStore()
    with pytest.raises(KeyError, match="handler"):
        with audit.audit_run(store, "screener_ohlcv", NOW_1H):
            raise KeyError("handler")
    assert audit.current_run() is None


def test_outside_a_run_the_checks_work_the_same():
    history, new = _hourly()
    assert audit.current_run() is None
    v = audit.audit_batch("screener_ohlcv", new.drop(columns=["close"]), _ctx(history=history))
    assert v.verdict == "quarantine"


# ------------------------------------------------------------------ speed (A9)


def test_audit_of_1000_bars_against_1000_stored_is_fast(record_property):
    closes = walk(1500, seed=15)
    start = NOW_1H.floor("h") - pd.Timedelta(hours=1499)
    frame = bars(start.isoformat(), closes)
    history, new = frame.iloc[:1000], frame.iloc[500:]
    ctx = _ctx(history=history)
    audit.audit_batch("screener_ohlcv", new, ctx)  # warm-up
    best = float("inf")
    for _ in range(20):
        t0 = time.perf_counter()
        audit.audit_batch("screener_ohlcv", new, ctx)
        best = min(best, time.perf_counter() - t0)
    record_property("audit_best_ms", round(best * 1000, 2))
    print(f"audit_batch best of 20: {best * 1000:.2f} ms (target 10 ms)")
    assert best < 0.030
