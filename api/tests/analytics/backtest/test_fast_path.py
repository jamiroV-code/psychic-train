"""One read for the whole replay gives what a read for every decision gives (G7), and the same question the same bytes (G15)."""
from __future__ import annotations

from functools import lru_cache, partial
import json
import random

import pandas as pd
import pytest

from api.analytics.backtest import compass, engine, run as runs, spec as specs
from api.analytics.direction_listed import LIST
from api.analytics.direction_state.start_model import START_MODEL
from api.data.direction_store import canonical
from api.models.direction import DirectionConfig
from api.scripts import made_up_store as made
from api.tests.analytics.backtest.conftest import copy_of, reading

FIRST, LAST = pd.Timestamp("2025-02-01", tz="UTC"), made.END
FRED = sorted(e.id for e in LIST)
NAMES = ["series_id", "event_ts_utc", "value", "quality_flag", "effective_ts"]
PRICES = sorted(specs.SOURCES - set(FRED))


def a_config(rng):
    """Any rules of the site: one to three inputs per lane, from every source a replay can read."""
    raw = START_MODEL.config.model_dump()
    raw["inputs"] = [{"id": f"{lane}{i}", "source_id": source, "lane": lane, "contribute": rng.random() < 0.9,
                      "weight": rng.choice([0.5, 1.0, 2.0]), "suggestion": {"lower": -1.0, "upper": rng.choice([0.0, 2.0]), "higher_is_positive": rng.random() < 0.7}}
                     for lane in ("cycle", "htf", "mtf", "ltf") for i, source in enumerate(rng.sample(PRICES, rng.randint(1, 2)) + rng.sample(FRED, rng.randint(0, 1)))]
    return DirectionConfig.model_validate(raw)


def without_tokens(reading_):
    return canonical([reading_.lanes, {k: {x: y for x, y in v.items() if x != "token"} for k, v in reading_.sources.items()}])


def moments(rng, n):
    """Any minute; and around each correction, the hour that never came, and the days that were stored live."""
    special = [pd.Timestamp(t) for t in ("2025-04-07T08:00Z", "2025-04-08T00:01Z", "2026-06-09T00:05:29Z", "2026-06-09T00:05:30Z", "2026-06-13T05:05:29Z",
                                         "2026-06-13T05:05:30Z", "2026-06-22T05:05:30Z", "2026-01-01T00:01Z", "2026-04-01T00:01Z", "2026-06-15T00:06Z")]
    minutes = int((LAST - FIRST) / pd.Timedelta(minutes=1))
    return special + [FIRST + pd.Timedelta(minutes=rng.randrange(minutes)) for _ in range(n - len(special))]


def test_200_rules_the_quick_compass_equals_the_slow_one(made_up, monkeypatch):
    rng = random.Random(11)
    times = moments(rng, 36)
    with reading(made_up):
        # Every question goes to the store once: 200 rules ask the same ones again and again.
        ask = lru_cache(maxsize=None)(lambda ids, t0, how: decision(ids, t0, ingest_cutoff=10**6, **dict(how)))
        decision = compass.decision_frame
        monkeypatch.setattr(compass, "decision_frame", lambda ids, t0, ingest_cutoff, **how: ask(tuple(ids), t0, tuple(how.items())))
        site = lru_cache(maxsize=None)(lambda t: compass.price_catalogue(t, partial(compass.decision_frame, ingest_cutoff=10**6)))
        monkeypatch.setattr(compass.Compass, "_prices", lambda self, t, read, known: read(compass.CLOSES.values(), t, start=compass.BARS_FROM,
                                                                                          availability="exchange_close") and None or site(t))
        real, once = compass.history, {}
        monkeypatch.setattr(compass, "history", lambda ids, until, **how: once.setdefault((*sorted(ids), until, *how.values()), None)
                            or once.__setitem__(key := (*sorted(ids), until, *how.values()), real(sorted(ids), until, **how)) or once[key])
        words = set()
        for _ in range(200):
            config = a_config(rng)
            slow = compass.Compass(config, ingest_cutoff=10**6)
            quick = compass.QuickCompass(config, ingest_cutoff=10**6, first=min(times), last=LAST)
            for t in rng.sample(times, 5):
                a, b = slow.at(t), quick.at(t)
                assert without_tokens(a) == without_tokens(b), (t, config)
                assert a.known == b.known <= t
                words |= {lane["word"] for lane in a.lanes.values() if lane}
    assert words >= {"calculated", "no data"}


# --- whole replays --------------------------------------------------------------------------------------------------------

def a_spec(cutoff, **change):
    base = dict(v=1, kind="direction_single", period=dict(start="2026-06-10", end="2026-06-24"), venue="hyperliquid", decision_time="00:10:00",
                execution=dict(mode="next_open", latency_bars=0), margin=dict(mode="isolated", leverage=2), sizing=dict(gross_exposure=1.5, mode="compounding"),
                initial_equity=10_000, ingest_cutoff=cutoff, instrument="BTC", direction_config=START_MODEL.config.model_dump(mode="json"), signal_lane="ltf",
                short_policy="short", degraded_policy="flat")
    return specs.parse(json.dumps(base | change))


CASES = {"as it is": {}, "in parts, later, ETH": dict(instrument="ETH", execution=dict(mode="twap", twap_bars=5, latency_bars=3), degraded_policy="hold"),
         "fixed size, middle lane": dict(sizing=dict(gross_exposure=0.7, mode="fixed_notional"), signal_lane="mtf", decision_time="05:05:30", after_liquidation="by_the_exchange")}


def files(folder):
    return {p.name: p.read_bytes() for p in sorted(folder.iterdir())}


@pytest.mark.parametrize("change", CASES.values(), ids=CASES)
def test_a_whole_replay_is_the_same_bytes_on_both_paths(made_up, tmp_path, change):
    with reading(made_up):
        spec = a_spec(runs.data.newest_run(), **change)
        got = runs.run(spec, tmp_path / "quick")
        runs.run(spec, tmp_path / "slow", walk=compass.Compass)
        runs.run(spec, tmp_path / "again")
    assert files(tmp_path / "quick") == files(tmp_path / "slow") == files(tmp_path / "again")
    assert got["results"]["taker-1x"]["fills"] > 5 and len(files(tmp_path / "quick")) == 14
    net = {k: v["change"] for k, v in got["results"].items()}
    assert net["taker-1x"] > net["taker-1.5x"] > net["taker-2x"] and net["maker-1x"] == net["maker-2x"] > net["taker-1x"]
    assert got["label"] == "hypothetical"


def test_the_digest_names_everything_that_decides(made_up, tmp_path, monkeypatch):
    with reading(made_up):
        cutoff = runs.data.newest_run()
    one, other = a_spec(cutoff), a_spec(cutoff - 1)
    seen = {runs.run_digest(one, "a"), runs.run_digest(one, "b"), runs.run_digest(other, "a")}
    assert runs.run_digest(one, "a") in seen and len(seen) == 3
    table = tmp_path / "tiers.json"
    table.write_bytes(runs.margin.PATH.read_bytes() + b" ")
    with monkeypatch.context() as mp:
        mp.setattr(runs.margin, "PATH", table)
        seen.add(runs.run_digest(one, "a"))
    with monkeypatch.context() as mp:
        mp.setattr(runs.np, "__version__", "0")
        seen.add(runs.run_digest(one, "a"))
    assert len(seen) == 5


def test_what_is_refused_reads_no_price(made_up, tmp_path, monkeypatch):
    """Each code of the store and of the rules, before one bar is read (G2)."""
    with reading(made_up):
        newest = runs.data.newest_run()
        monkeypatch.setattr(runs.market, "outcome_frame", lambda *a, **k: pytest.fail("a price was read"))
        for change, code in (({"ingest_cutoff": newest + 1}, "ingest-cutoff-required"), ({"margin": dict(mode="isolated", leverage=100)}, "leverage-exceeds-tier"),
                             ({"instrument": "DOGE", "margin": dict(mode="isolated", leverage=1.5)}, "no-hl-perp"),
                             ({"period": dict(start="2020-01-02", end="2020-01-04")}, "no-causal-history")):
            with pytest.raises(specs.SpecError) as e:
                runs.run(a_spec(newest, **change), tmp_path / "x")
            assert e.value.code == code
    assert not (tmp_path / "x").exists()


def test_a_hole_that_only_a_yardstick_meets(made_up, tmp_path):
    """The strategy never holds SOL, always-long does: over the hour that never came."""
    config = START_MODEL.config.model_dump(mode="json")
    config["inputs"][-1]["suggestion"] = {"lower": -1e9, "upper": 1e9, "higher_is_positive": True}
    with reading(made_up):
        got = runs.run(a_spec(runs.data.newest_run(), instrument="SOL", direction_config=config), tmp_path / "x")
    assert got["results"]["taker-1x"]["fills"] == 0 and got["yardsticks"]["constant-mix"]["fills"] == 0
    assert got["yardsticks"]["always-long"] == {"not_possible": "execution-bars-gap: SOL, 1 hours, 2026-06-12T09"}


def test_a_hole_in_the_store_is_named(made_up, tmp_path):
    """SOL has no bar at 09:00 on 12 June."""
    config = START_MODEL.config.model_dump(mode="json")
    config["inputs"][-1]["suggestion"] = {"lower": -1e9, "upper": -1e8, "higher_is_positive": True}
    with reading(made_up), pytest.raises(engine.DataGap, match="execution-bars-gap: SOL, 1 hours, 2026-06-12T09"):
        runs.run(a_spec(runs.data.newest_run(), instrument="SOL", direction_config=config), tmp_path / "x")


def test_later_rows_change_no_earlier_entry(made_up, tmp_path):
    """G8 on the whole road: every row about a later hour is changed in the store itself."""
    from api.data import catalog_store as cs

    t = pd.Timestamp("2026-06-18T07:00Z")
    changed = copy_of(made_up, tmp_path / "copy")
    with made.opened(changed), cs._writer() as con:
        for table in cs.OBS_TABLES.values():
            con.execute(f"UPDATE lake.{table} SET value = value * 1.7 WHERE event_ts_utc >= TIMESTAMPTZ '{t.isoformat()}'")
    ledgers = []
    for folder, name in ((made_up, "one"), (changed, "two")):
        with reading(folder):
            runs.run(a_spec(runs.data.newest_run()), tmp_path / name)
        rows = pd.read_parquet(tmp_path / name / "ledger.parquet")
        ledgers.append((rows[rows["t_ms"] < t.value // 1_000_000], len(rows)))
    pd.testing.assert_frame_equal(ledgers[0][0], ledgers[1][0])
    assert len(ledgers[0][0]) > 100 and ledgers[0][1] > len(ledgers[0][0])


def test_the_daily_bars_of_any_moment_whatever_came_in_late():
    """Hours that arrive days later, are corrected, withdrawn and given again: at every moment the bars that the site would make
    from what was known. No store: 12 made-up histories of ten weeks."""
    from api.analytics.direction_replay import days_of
    from api.analytics.direction_sources import closed_bars

    last_hour = pd.DataFrame([("x", FIRST, 100.0, "ok", FIRST + pd.Timedelta(hours=1)), ("x", FIRST, None, "absent", FIRST + pd.Timedelta(hours=5))], columns=NAMES)
    assert compass._Days(last_hour).known(FIRST + pd.Timedelta(hours=4)) == FIRST + pd.Timedelta(hours=1)
    assert compass._Days(last_hour).known(FIRST + pd.Timedelta(hours=5)) is None
    late_days = 0
    for seed in range(12):
        rng = random.Random(seed)
        out = []
        for hour in pd.date_range("2026-01-05", periods=70 * 24, freq="h", tz="UTC"):
            known = hour + pd.Timedelta(minutes=61 if rng.random() > 0.004 else rng.randrange(61, 6 * 1440))
            versions = [(known, 100 + rng.random(), "backfill")]
            while rng.random() < (0.2 if hour.hour == 22 else 0.003):      # often one of the newest hours
                known += pd.Timedelta(minutes=rng.randrange(1, 8 * 1440))
                versions.append((known, None, "absent") if rng.random() < 0.4 else (known, 100 + rng.random(), "ok"))
            out += [("x", hour, value, flag, k) for k, value, flag in versions]
        rows = pd.DataFrame(out, columns=NAMES)
        days = compass._Days(rows)
        late_days += int(days._late.sum())
        for t in sorted(pd.Timestamp("2026-01-20", tz="UTC") + pd.Timedelta(minutes=rng.randrange(55 * 1440)) for _ in range(25)):
            now = rows[rows["effective_ts"] <= t].drop_duplicates("event_ts_utc", keep="last")
            assert days.known(t) == now.loc[now["quality_flag"] != "absent", "effective_ts"].max(), (seed, t)
            now = days_of(now.set_index("event_ts_utc")["value"].astype("float64").dropna())
            now = now[now["timestamp"] < t.normalize()].reset_index(drop=True)
            for period in ("1d", "1w", "1m"):
                want, got = closed_bars(now, period, t.normalize()), days.at(t).closed(period)
                assert want.to_dict("list") == got.to_dict("list"), (seed, t, period)
    assert late_days > 15
