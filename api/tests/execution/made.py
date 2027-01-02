"""A rule set, and inputs for one decision, made up. Nothing here is a number that will be signed."""
from __future__ import annotations

import copy
import json
from typing import Any

from api.execution.inputs import CoinIn, Fact, Inputs, LegIn, Reading, SpotIn
from api.execution.rules import RuleSet, read

V, SPEC = "c" * 64, "d" * 64
DAY, AT = 86_400_000, 1_799_971_200_000 + 50 * 60_000                # 2027-01-15, 00:50
TREND = dict(history_days=12, entry_days=5, exit=dict(kind="channels", lengths=[5], trail=None), return_days=None, stop=dict(days=5, times=3.0), funding=None, places=2, most_legs=2,
             size=0.5, most=1.0, risk=None)
WEAK = dict(history_days=12, weekday=3, each_side=1, long=0.5, short=0.5, stop=dict(days=5, times=3.0))
SEASON = dict(weights=dict(BTC=0.5, ETH=0.5), keep=0.5, up=["up"], down=["down"], max_age_hours=8.0)


def _strategy(rule: dict, share: float, largest: float = 1.0) -> dict[str, Any]:
    return dict(what=dict(spec_sha256=SPEC, rule=rule, grade=dict(kind="none", report_sha256=None)), share=share, largest=largest, warn=0.2, pause=0.3, orders_a_day=4, turnover_a_week=3.0, wait_hours=24.0)


RULES: dict[str, Any] = dict(
    v=1, decision_time="00:50", perps_usd=1000.0, spot_usd=500.0, order=["trend_legs", "strong_weak"],
    strategies=dict(trend_legs=_strategy(TREND, 0.5), strong_weak=_strategy(WEAK, 0.5), spot_season=_strategy(SEASON, 1.0)),
    selection=dict(median_days=3, min_usd_a_day=0.0, largest=None, history_days=10, max_age_hours=2.0, leverage_above=3.0, lookback_days=5, skip_days=0, vol_days=5, vol_floor=0.001),
    room=dict(table=dict(up=[1.0, 0.5], down=[0.5, 1.0]), max_age_hours=8.0), reductions=dict(up=1.0, down=1.0),
    limits=dict(one_side=True, one_strategy=True, gross=1.0, shorts=0.5, funding=dict(long=0.5, short=0.25),
                shock=dict(limit=0.9, crash=dict(BTC=0.2), crash_others=0.3, shorts_that_stay=0.5, rise=dict(BTC=0.1), rise_others=0.3, one_coin=0.5, not_alone=["BTC"]),
                change_usd=15.0, change_part=0.1, order_usd=10.0),
    funding_hours=24, leverage=1.0, fall=dict(on=0.15, off=0.075, room=0.5), lose_usd=650.0, closes_at_fall=0.3, day_nothing_new=0.5, day_closes=0.6, band_open=0.02, band_close=0.08,
    outage_locks_s=300, compass_version=V, compass_age_hours=8.0, required_feeds=[])


def rules(**change: Any) -> RuleSet:
    """`limits__gross=0.5` changes a field that lies deeper. With less money the loss that is signed is at most all of it."""
    if "lose_usd" not in change and 0 <= change.get("perps_usd", 1e9) < RULES["lose_usd"]:
        change["lose_usd"] = change["perps_usd"]
    raw = copy.deepcopy(RULES)
    for path, value in change.items():
        *way, last = path.split("__")
        at = raw
        for name in way:
            at = at[name]
        at[last] = value
    return read(json.dumps(raw).encode())


def coin(step: float, *, days: int = 13, price: float = 100.0, usd: float = 1e7, rate: float = 0.0, **fact: Any) -> CoinIn:
    """Rises by `step` a day, up to `price` yesterday."""
    close = [price * (1 + step) ** (k - days + 1) for k in range(days)]
    return CoinIn(fact=Fact(**(dict(size_decimals=2, leverage=((0, 10.0),)) | fact)), mark=price, high=[c * 1.001 for c in close], low=[c * 0.999 for c in close], close=close,
                  volume=[usd / c for c in close], rate=[rate] * 49)


def inputs(**change: Any) -> Inputs:
    """Two that rise and two that fall, nothing held, the compass up."""
    some = dict(AAA=coin(0.05), BBB=coin(0.04, price=20.0), CCC=coin(-0.05), DDD=coin(-0.04, price=3.0))
    spot = {c: SpotIn(fact=Fact(size_decimals=5, leverage=()), mark=p, close=p, amount=0.0, kept=0.0) for c, p in (("BTC", 60_000.0), ("ETH", 3_000.0))}
    base = dict(t_ms=AT, code="abc", rules=rules(), compass=Reading(state="up", t_ms=AT - 3_600_000, version=V, allowed=True), coins=some, spot=spot, legs=[], last=[], equity=1000.0, spot_cash=500.0,
                spot_equity=500.0, braking=False, paused=[])
    return Inputs(**(base | change))


def leg(strategy: str, name: str, held: float, **change: Any) -> LegIn:
    side = 1 if held > 0 else -1
    return LegIn(**(dict(strategy=strategy, coin=name, side=side, size=0.5, share=1.0, room=1.0, stop=50.0 if side > 0 else 200.0, since_ms=AT - 5 * DAY, best=100.0, held=held) | change))
