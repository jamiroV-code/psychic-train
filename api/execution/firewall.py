"""The last look at an order, just before it leaves, with the prices and the account of this second. Pure.

The strategies and their limits have spoken; this asks what a replay cannot: is the price of now, does the exchange agree with the ledger, was there too
much already today. It can only say no. What closes or becomes smaller always passes, as long as there is any price to hold it against."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import NamedTuple

from api.analytics.strategies.book import SPOT
from api.execution.decide import Out
from api.execution.limits import Done
from api.execution.rules import RuleSet
from api.execution.state import State
from api.execution.world import Account, Price

HOUR, OLD_MS = 3_600_000, 60_000
OFF_USD, OFF_PART = 1.0, 0.001                                       # what a balance may differ from the ledger
PEG, SPOT_ORDERS = 0.01, 2
SAME = 1e-9
MOVED = 0.005                                                        # what a price may move between the decision and the order; never above the account itself


@dataclass(frozen=True)
class Now:
    """`owner_of`: which strategy holds a coin, from the ledger. `expected`: what the ledger says is there: coins per perpetual and per spot coin, and both
    balances. `tokens_right`: the exchange still gives the spot coins the fixed numbers that we know."""
    t_ms: int
    rules: RuleSet
    state: State
    account: Account
    prices: Mapping[str, Price]                                      # spot as `BTC-spot`
    done: Done
    owner_of: Mapping[str, str] = field(default_factory=dict)
    expected: Mapping[str, float] = field(default_factory=dict)
    tokens_right: bool = True


class Shocks(NamedTuple):
    crash: float
    rise: float
    one_coin: float                                                  # the worst of all coins

    @property
    def parts(self) -> dict[str, float]:
        return self._asdict()


def off(there: float, ledger: float) -> bool:
    return abs(there - ledger) > OFF_USD + OFF_PART * abs(ledger)


def unexplained(now: Now) -> tuple[str, ...]:
    """Where the exchange and the ledger disagree. Then nothing is opened anywhere, until it is explained."""
    a, e = now.account, now.expected
    out = [name for name, there in (("perps_usd", a.perps_usd), ("spot_usd", a.spot_usd)) if name not in e or off(there, e[name])]
    ours = {n: v for n, v in e.items() if n not in ("perps_usd", "spot_usd")}
    theirs = {c: p.size for c, p in a.positions.items()} | {f"{c}-spot": v for c, v in a.spot.items()}
    for name in sorted({*ours, *theirs}):
        gap = abs(theirs.get(name, 0.0) - ours.get(name, 0.0))
        price = now.prices.get(name)
        if gap and (price is None or not price.mark > 0 or now.t_ms - price.t_ms > OLD_MS or gap * price.mark > OFF_USD) and gap > OFF_PART * abs(ours.get(name, 0.0)):
            out.append(name)
    return tuple(out)


def may_arm(now: Now) -> str | None:
    """Why the program may not be switched on with this account."""
    if now.t_ms - now.account.t_ms > OLD_MS:
        return "price-too-old"
    if not now.account.separate:
        return "one-balance"
    if _shared(now):
        return "shared-margin"
    if SPOT in now.rules.strategies and not now.tokens_right:
        return "another-token"
    return "balance-unexplained" if unexplained(now) else None


def _shared(now: Now) -> bool:
    """One position with a shared margin stands surety with the whole account, whatever coin it is in."""
    return any(p.size and not p.isolated for p in now.account.positions.values())


def shocks(now: Now, change: Mapping[str, float]) -> Shocks:
    """What the three shocks would cost, as parts of the account, with the positions of now and `change` in coins on top. Stops are not counted."""
    book = {}
    for coin in {*now.account.positions, *change}:
        held = now.account.positions[coin].size if coin in now.account.positions else 0.0
        if (size := held + change.get(coin, 0.0)) and coin in now.prices:
            book[now.owner_of.get(coin, "?"), coin] = size * now.prices[coin].mark
    crash, rise, alone = now.rules.limits.shock.losses(book, now.rules.leverage)
    equity = now.account.perps_usd
    return Shocks(*(x / equity if equity > 0 else float("inf") for x in (crash, rise, max(alone.values(), default=0.0))))


def refused(o: Out, now: Now) -> str | None:
    """Why this order does not leave; None when it does."""
    name = o.coin if o.market == "perp" else f"{o.coin}-spot"
    price, larger = now.prices.get(name), o.purpose in ("open", "enlarge")
    if price is None or not price.mark > 0:
        return "no-price"
    if not (float(o.size) > 0 and float(o.limit) > 0):
        return "size-zero"                                           # the exchange reads a size of 0 as "close everything"
    if not larger:
        return _closing(o, now, price)
    rules, strategy = now.rules, now.rules.strategies.get(o.strategy)
    if strategy is None or (o.strategy == SPOT) is not (o.market == "spot") or o.reduce_only:
        return "not-of-this-strategy"
    limit, usd = float(o.limit), float(o.size) * price.mark
    if not now.state.may_open(o.strategy):
        return "not-now"
    if now.t_ms - price.t_ms > OLD_MS or now.t_ms - now.account.t_ms > OLD_MS:
        return "price-too-old"
    if unexplained(now):
        return "balance-unexplained"
    if not now.account.separate:
        return "one-balance"
    if o.market == "spot":
        return _buying_spot(o, now, price, limit, usd)
    if o.stop is None or not float(o.stop) > 0:
        return "without-a-stop"
    if price.oracle is None or not price.oracle > 0 or abs(price.mark / price.oracle - 1) > rules.band_open + SAME:
        return "mark-and-oracle-apart"
    if any(abs(limit / p - 1) > rules.band_open + SAME for p in (price.mark, price.oracle)):
        return "outside-the-band"
    held = now.account.positions.get(o.coin)
    if (float(o.stop) - price.mark) * (1 if o.buy else -1) >= 0:
        return "opened-past-its-stop"
    if _shared(now):
        return "shared-margin"
    if held is not None and held.size and (held.size > 0) is not o.buy:                            # the other half of a turn is not confirmed
        return "other-side-still-open"
    if now.owner_of.get(o.coin, o.strategy) != o.strategy:
        return "coin-taken"
    if now.done.opened.get(o.strategy, 0) >= strategy.orders_a_day:
        return "orders-of-the-day"
    if _too_much_turnover(o.strategy, usd, now):
        return "turnover-of-the-week"
    last = now.done.stopped.get((o.strategy, o.coin))
    if last is not None and now.t_ms - last < strategy.wait_hours * HOUR:
        return "waits-after-a-stop"
    after = (held.size if held else 0.0) + (1 if o.buy else -1) * float(o.size)
    if abs(after) * price.mark > strategy.largest * rules.perps_usd * (1 + MOVED):
        return "larger-than-signed"
    if any(c not in now.prices or not now.prices[c].mark > 0 or now.t_ms - now.prices[c].t_ms > OLD_MS for c, p in now.account.positions.items() if p.size):
        return "price-too-old"                                       # then nobody knows what the shocks would cost
    book = {c: p.size * now.prices[c].mark for c, p in now.account.positions.items() if c in now.prices} | {o.coin: after * price.mark}
    equity = now.account.perps_usd
    if sum(map(abs, book.values())) > min(rules.limits.gross * (1 + MOVED), 1.0) * equity * (1 + SAME):                       # never more than there is, also with a signature
        return "gross"
    if not o.buy and -sum(min(v, 0.0) for v in book.values()) > rules.limits.shorts * equity * (1 + MOVED):
        return "shorts"
    with_it = shocks(now, {o.coin: (1 if o.buy else -1) * float(o.size)})
    return "shock" if max(with_it) > rules.limits.shock.limit * (1 + MOVED) else None


def _closing(o: Out, now: Now, price: Price) -> str | None:
    """It makes smaller what is there, and nothing else. Its price is held against the mark or the best price of the other side, whichever lets it pass: a
    price that moved our way keeps nothing open. The oracle is not asked."""
    held = now.account.positions[o.coin].size if o.market == "perp" and o.coin in now.account.positions else now.account.spot.get(o.coin, 0.0) if o.market == "spot" else 0.0
    if not held or (held > 0) is o.buy or float(o.size) > abs(held) * (1 + SAME) or o.market == "perp" and not o.reduce_only:
        return "not-a-reduction"
    fresh = now.t_ms - price.t_ms <= OLD_MS
    best = (price.ask if o.buy else price.bid) if fresh else None
    at = (max if o.buy else min)(best or price.mark, price.mark)
    worse = float(o.limit) / at - 1 if o.buy else 1 - float(o.limit) / at
    return "outside-the-band" if worse > now.rules.band_close + SAME else None


def _too_much_turnover(strategy: str, usd: float, now: Now) -> bool:
    s = now.rules.strategies[strategy]
    money = s.share * (now.rules.spot_usd if strategy == SPOT else now.rules.perps_usd)
    return now.done.turnover.get(strategy, 0.0) + usd > s.turnover_a_week * money


def _buying_spot(o: Out, now: Now, price: Price, limit: float, usd: float) -> str | None:
    real, rules = now.prices.get(o.coin), now.rules
    if not o.buy:
        return "not-of-this-strategy"
    if not now.tokens_right:
        return "another-token"
    if real is None or not real.mark > 0 or now.t_ms - real.t_ms > OLD_MS or abs(price.mark / real.mark - 1) > PEG:
        return "not-worth-the-coin"
    if abs(limit / price.mark - 1) > now.rules.band_open + SAME:
        return "outside-the-band"
    if now.done.spot_orders.get(o.coin, 0) >= min(SPOT_ORDERS, rules.strategies[SPOT].orders_a_day):
        return "orders-of-the-day"
    if _too_much_turnover(SPOT, usd, now):
        return "turnover-of-the-week"
    there = {c: now.prices.get(f"{c}-spot") for c, n in now.account.spot.items() if n}
    if any(p is None or not p.mark > 0 or now.t_ms - p.t_ms > OLD_MS for p in there.values()):
        return "price-too-old"                                       # then nobody knows how much of the signed money is in use
    worth = {c: now.account.spot[c] * p.mark for c, p in there.items()}
    worth[o.coin] = worth.get(o.coin, 0.0) + usd
    if worth[o.coin] > rules.strategies[SPOT].largest * rules.spot_usd * (1 + MOVED) or sum(worth.values()) > rules.spot_usd * rules.strategies[SPOT].share * (1 + MOVED):
        return "larger-than-signed"
    return "not-enough-money" if float(o.size) * limit > now.account.spot_usd else None
