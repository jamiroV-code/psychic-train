"""From places to weights: who is held, how much of each, in seven parts that each move once a week (momentum spec 8.3 to 8.6)."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
import math
from typing import Any, NamedTuple

import numpy as np

from api.analytics.backtest.engine import Decide
from api.analytics.backtest.ledger import Account
from api.analytics.backtest.market import DAY
from api.analytics.backtest.spec import XsFactor
from api.analytics.backtest.xs_factor.panel import BETA_DAYS, FEWEST, Scores
from api.analytics.transforms.base import log_returns
from api.analytics.transforms.causal.pairs import beta_of

KEEP, TRANCHES, SATURDAY = 0.30, 7, 5
HEDGE = "BTC"


class Target(NamedTuple):
    """Parts of the money per coin, below zero for a short; `codes`: what was special."""
    weights: dict[str, float]
    table: dict[str, Any]


def members(before: Mapping[str, int], inside: np.ndarray, fifth: np.ndarray, share: np.ndarray, coins: Sequence[str], *, buffer: bool, shorts: bool) -> dict[str, int]:
    """The side of every coin that is held. First out, then in: a coin may go from long to short in one step. In only by its fifth."""
    out = {}
    for i, coin in enumerate(coins):
        if not inside[i]:
            continue
        side = before.get(coin, 0) if buffer else 0
        if side > 0 and share[i] < 1 - KEEP or side < 0 and share[i] > KEEP:
            side = 0
        if not side:
            side = 1 if fifth[i] == 5 else -1 if shorts and fifth[i] == 1 else 0
        if side:
            out[coin] = side
    return out


def inverse(vol: np.ndarray, most: float | None) -> tuple[np.ndarray, float | None]:
    """The calm coins weigh more; together 1. What lies above `most` is given to the others by their weight, at most once per coin. With too few
    coins for `most` they weigh the same; the limit that counted comes back."""
    w = 1 / vol
    w = w / w.sum()
    if most is None:
        return w, None
    limit = max(most, 1 / len(w))
    full = np.zeros(len(w), bool)
    for _ in range(len(w)):
        over = ~full & (w > limit)
        if not over.any():
            break
        full |= over
        rest = 1 - limit * full.sum()
        w[full] = limit
        if (~full).any():
            w[~full] *= max(rest, 0.0) / w[~full].sum()
    return w, limit


def _leg(names: Sequence[str], vol: Mapping[str, float], most: float | None) -> tuple[dict[str, float], float | None]:
    if not names:
        return {}, None
    w, limit = inverse(np.array([vol[n] for n in names]), most)
    return dict(zip(names, w.tolist())), limit


def due(spec: XsFactor, t_ms: int) -> int | None:
    """Which part moves at this decision; None when none does."""
    day = t_ms // DAY
    if spec.factor.rebalance == "tranches_7":
        return day % TRANCHES
    return 0 if (day + 3) % 7 == SATURDAY else None                  # 1 January 1970 was a Thursday


def targets(spec: XsFactor, moments: Sequence[int], scores: Scores) -> list[Target | None]:
    """What is wanted after every decision; None when nothing moves that day."""
    f, parts = spec.factor, TRANCHES if spec.factor.rebalance == "tranches_7" else 1
    sides: list[dict[str, int]] = [{} for _ in range(parts)]
    books: list[dict[str, float]] = [{} for _ in range(parts)]
    formed = [False] * parts
    most = f.most if f.weights == "inv_vol_capped" else None
    out: list[Target | None] = []
    for k, t in enumerate(moments):
        j = due(spec, int(t))
        if j is None:
            out.append(None)
            continue
        inside, n = scores.inside[k], int(scores.inside[k].sum())
        codes, before, limits, gaps = [], sides[j], [], None
        if n < FEWEST:
            codes.append("universe-too-small")
            sides[j], books[j] = {}, {}
        else:
            sides[j] = members(before, inside, scores.fifth[k], scores.share[k], scores.coins, buffer=f.hysteresis, shorts=f.short == "q1")
            vol = dict(zip(scores.coins, scores.vol[k].tolist()))
            long, short = ([c for c, side in sides[j].items() if side == s] for s in (1, -1))
            if f.hedge == "btc_beta":
                betas = _betas(scores, k, long)
                codes += ["no-beta"] * (len(betas) < len(long))
                long = list(betas)
                sides[j] = {c: 1 for c in long}
                w, limit = _leg(long, vol, most)
                b = sum(w[c] * betas[c] for c in long)
                whole = spec.sizing.gross_exposure / (1 + abs(b))
                books[j] = {c: whole * x for c, x in w.items()}
                if long:
                    books[j][HEDGE] = books[j].get(HEDGE, 0.0) - whole * b
                limits, gaps = [limit], b
            else:
                half = spec.sizing.gross_exposure / 2
                books[j] = {}
                for names, side in ((long, 1), (short, -1)):
                    w, limit = _leg(names, vol, most)
                    limits.append(limit)
                    books[j] |= {c: side * half * x for c, x in w.items()}
            if any(x is not None and most is not None and x > most for x in limits):
                codes.append("cap-relaxed")
        formed[j] = True
        betas = _betas(scores, k, list(books[j]))
        gap = sum(w * betas[c] for c, w in books[j].items() if c in betas) if books[j] and len(betas) == len(books[j]) else None
        held = {c for b in books for c in b}
        weights = {c: w for c in sorted(held) if (w := sum(b.get(c, 0.0) for b in books) / parts)}
        now = sides[j]
        out.append(Target(weights, {
            "part": j, "universe": n, "formed": sum(formed), "code": " ".join(codes) or None, "long": sum(s > 0 for s in now.values()), "short": sum(s < 0 for s in now.values()),
            "enter": sum(c not in before for c in now), "leave": sum(c not in now for c in before), "flip": sum(before.get(c, s) != s for c, s in now.items()),
            "in_band": sum(c in before and before[c] == s and scores.fifth[k][scores.coins.index(c)] != (5 if s > 0 else 1) for c, s in now.items()),
            "largest_weight": max((x for x in limits if x is not None), default=None), "beta": gaps, "beta_gap_btc": gap, "gross": sum(abs(w) for w in books[j].values()),
            "without_a_number": int(scores.nulls[k]), "not_known_yet": int(scores.late[k]), **_spread(scores.raw[k][inside])}))
    return out


def _betas(scores: Scores, k: int, names: Sequence[str]) -> dict[str, float]:
    """Against Bitcoin, over daily returns. Without the close of the last day there is none. A coin without one is not bought when there is a hedge,
    the others are (spec 8.9)."""
    if HEDGE not in scores.coins or not math.isfinite(scores.days[k][-1, scores.coins.index(HEDGE)]):
        return {}
    against = log_returns(scores.days[k][:, scores.coins.index(HEDGE)])[1:]
    names = [c for c in names if math.isfinite(scores.days[k][-1, scores.coins.index(c)])]
    found = {c: beta_of(log_returns(scores.days[k][:, scores.coins.index(c)])[1:], against, BETA_DAYS) for c in names}
    return {c: b for c, b in found.items() if math.isfinite(b)}


def _spread(raw: np.ndarray) -> dict[str, float | None]:
    names = ("lowest", "lower_quarter", "middle", "upper_quarter", "highest")
    return dict(zip(names, np.quantile(raw, [0, 0.25, 0.5, 0.75, 1]).tolist() if len(raw) else [None] * 5))


def decider(spec: XsFactor, wanted: Sequence[Target | None], scores: Scores, account: Account, notes: list[dict[str, float]] | None = None) -> Decide:
    """A new one for every run. The dead zone looks at what is really held, at the last known prices: a change below it is left, going out and coming
    in never is. `notes` gets per decision how much of the change was left."""
    fixed = spec.initial_equity if spec.sizing.mode == "fixed_notional" else None
    column = {c: i for i, c in enumerate(scores.coins)}

    def decide(k: int, equity: float) -> dict[str, float]:
        if wanted[k] is None:
            return {}
        money, goal = max(equity, 0.0) if fixed is None else fixed, wanted[k].weights
        held = {c: p.size * scores.close[k, column[c]] / money if money else 0.0 for c, p in account.positions.items() if p.size}
        out, left = {}, 0.0
        for coin in sorted({*goal, *held}):
            want, have = goal.get(coin, 0.0), held.get(coin, 0.0)
            if want and have and abs(want - have) < spec.factor.dead_zone:
                left += abs(want - have)
                continue
            out[coin] = want * money
        if notes is not None:
            notes.append({"k": k, "left_by_the_dead_zone": left})
        return out

    return decide
