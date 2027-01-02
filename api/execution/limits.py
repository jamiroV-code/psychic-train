"""What was done already, counted from the events: orders of today, turnover of the week, and when a stop was hit last. Pure."""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

from api.execution.brakes import DAY, MICRO
from api.execution.types import Event

WEEK = 7 * DAY
A_DAY = DAY - 3_600_000                                              # an hour less: today's orders may go some seconds earlier than those of yesterday


@dataclass(frozen=True)
class Done:
    opened: Mapping[str, int] = field(default_factory=dict)          # strategy: orders of the last day that open or enlarge
    spot_orders: Mapping[str, int] = field(default_factory=dict)     # coin: spot orders of the last day
    turnover: Mapping[str, float] = field(default_factory=dict)      # strategy: dollars filled in seven days, and sent but not yet known
    stopped: Mapping[tuple[str, str], int] = field(default_factory=dict)                            # (strategy, coin): the newest stop


def count(events: Iterable[Event], now_ms: int) -> Done:
    """`sent` counts as soon as it is written, also when its answer never came: an order too many is worse than one too few."""
    opened, spot, turnover, stopped, sent = Counter(), Counter(), Counter(), {}, {}
    for e in events:
        b = e.body
        if e.kind == "sent":
            if e.t_ms > now_ms - A_DAY:                               # also one of "later": then the clock was put back
                opened[b["strategy"]] += b["purpose"] in ("open", "enlarge") and b["market"] == "perp"
                spot[b["coin"]] += b["market"] == "spot"
            if e.t_ms > now_ms - WEEK:
                sent[b["id"]] = (b["strategy"], b["usd_micro"] / MICRO)
        elif e.kind == "filled":
            key = (b["strategy"], b["coin"])
            if b["by"] != "order":                                   # a stop, or the exchange itself
                stopped[key] = max(stopped.get(key, 0), e.t_ms)
            if e.t_ms > now_ms - WEEK:
                usd = abs(float(b["size"])) * float(b["price"])
                turnover[b["strategy"]] += usd
                if b["order"] in sent:                               # the rest of it may still come
                    strategy, left = sent[b["order"]]
                    sent[b["order"]] = (strategy, max(left - usd, 0.0))
        elif e.kind == "answered":
            sent.pop(b["order"], None)
    for strategy, usd in sent.values():
        turnover[strategy] += usd
    return Done(dict(opened), dict(spot), dict(turnover), stopped)
