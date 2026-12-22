"""Discovery universe classes (T115 U2): why a top-100 coin is OUT, from a closed reason list.

Order per coin: `force_include` wins over a class and over `not-tradeable`; then the class (stablecoin,
wrapped-staked, commodity-backed, tokenized fund = `no-market`), then `not_tradeable` (config), then the venue lists
(`tradeable_markets`, T189). Owner 21-12-26 (A-VEN-1, card "Include all, show where to trade"): a coin with no market
on the tracked venues is no longer cut; it stays IN as `not_listed` and `listed_on` names the venues that list it.
`not_tradeable` (config) still excludes. A venue list that failed, is stale or is not built is `unknown`: the coin stays IN as
`unverified`, never cut. If the no-market rule would cut more than `MAX_NO_MARKET_SHARE` of the coins that
reach the venue check, the lists are suspect: it cuts none and `data_suspect` is set. Otherwise volume never excludes; under `thin_volume_label_below_usd` it only labels the
coin `thin_volume`.

Baskets does not read this module: it keeps `universe.load_reference` (Q-V1).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from api.data.attention import tradeable_markets

# Closed list for `excluded_coins` / `excluded_counts`. `unassigned`, `hidden-narrative` and `no-source-data` are not
# exclusions: an IN coin that is not shown (no narrative, only hidden narratives, no usable source until U5), so
# shown + sum(counts) = universe. T223: `watching`, `inactive`, `unclassified` come from the onboarding ledger and
# apply only under `mode == "enforce"`.
REASONS = ("stablecoin", "wrapped-staked", "commodity-backed", "no-market", "not-tradeable-config", "not-tradeable",
           "unassigned", "hidden-narrative", "no-source-data", "watching", "inactive", "unclassified")
LEDGER_REASONS = ("watching", "inactive", "unclassified")
CLASS_REASON = {"stablecoin": ("stablecoin", "stablecoin"), "wrapped_staked": ("wrapped-staked", "wrapped or staked"),
                "commodity_backed": ("commodity-backed", "gold or commodity backed"),
                "tokenized_fund": ("no-market", "tokenized fund")}
THIN_VOLUME_DEFAULT_USD = 20_000_000
SYMBOL_PATTERN = r"^[A-Z0-9_\-]{1,24}$"
# Removed by U2: a stale local config fails loudly instead of being half-read.
REMOVED_KEYS = {"min_volume_24h_usd": "no volume cut; volume only sets thin_volume (universe_rules)",
                "exclude": "use universe_rules.classes or universe_rules.not_tradeable",
                "exclude_category_ids": "no category exclusion; exchange tokens are IN",
                "include_despite_category": "no category exclusion; use universe_rules.force_include"}


@dataclass
class Universe:
    """The Discovery universe after classes and tradeability; `rows` keep snapshot (cap) order."""
    rows: list[dict]
    eligible: list[str] = field(default_factory=list)                   # IN, universe order
    out: dict[str, tuple[str, str]] = field(default_factory=dict)       # symbol -> (reason, detail)
    tradeability: dict[str, str] = field(default_factory=dict)          # IN symbol -> tradeable | unverified | not_listed
    listed_on: dict[str, list[str]] = field(default_factory=dict)       # IN symbol -> tracked venues that list it
    volume: dict[str, float | None] = field(default_factory=dict)
    thin: dict[str, bool] = field(default_factory=dict)
    venues: dict[str, tradeable_markets.VenueList] = field(default_factory=dict)   # the lists the answer used
    data_suspect: bool = False      # the no-market rule hit more than MAX_NO_MARKET_SHARE: it excluded none


def _symbols(value, name: str) -> set[str]:
    if not isinstance(value, list) or not all(isinstance(s, str) and re.match(SYMBOL_PATTERN, s) for s in value):
        raise ValueError(f"discovery config: universe_rules.{name} must be a list of upper-case symbols")
    return set(value)


def validate_rules(cfg: dict) -> None:
    for key, why in REMOVED_KEYS.items():
        if key in cfg:
            raise ValueError(f"discovery config: {key} is no longer read ({why})")
    rules = cfg["universe_rules"]
    thin = rules.get("thin_volume_label_below_usd", THIN_VOLUME_DEFAULT_USD)
    if isinstance(thin, bool) or not isinstance(thin, (int, float)) or thin < 0:
        raise ValueError("discovery config: universe_rules.thin_volume_label_below_usd must be a number >= 0")
    if "backup_floor_usd" in rules:
        raise ValueError("discovery config: universe_rules.backup_floor_usd is not allowed (no volume cut)")
    classes = rules.get("classes", {})
    if not isinstance(classes, dict) or set(classes) - set(CLASS_REASON):
        raise ValueError(f"discovery config: universe_rules.classes keys must be in {', '.join(CLASS_REASON)}")
    seen: dict[str, str] = {}
    for name, syms in classes.items():
        for s in _symbols(syms, f"classes.{name}"):
            if s in seen:
                raise ValueError(f"discovery config: {s} is in classes {seen[s]} and {name}")
            seen[s] = name
    nt = rules.get("not_tradeable", {})
    if not isinstance(nt, dict) or not all(isinstance(v, str) and v for v in nt.values()):
        raise ValueError("discovery config: universe_rules.not_tradeable must map symbol -> reason text")
    _symbols(list(nt), "not_tradeable")
    both = _symbols(rules.get("force_include", []), "force_include") & set(nt)
    if both:
        raise ValueError(f"discovery config: {', '.join(sorted(both))} in both force_include and not_tradeable")


def classify(symbol: str, rules: dict) -> str:
    """`stablecoin`, `wrapped_staked`, `commodity_backed`, `tokenized_fund` or `normal`."""
    for name, syms in rules.get("classes", {}).items():
        if symbol in syms:
            return name
    return "normal"


def ledger_reason(entry: dict, probation_days: int, rank: int = 105) -> tuple[str, str] | None:
    """T223/Slice B: why the onboarding ledger keeps a coin OUT under `enforce`, or None. State first, then the class
    (the owner's `confirmed_classes` and overlay classes are already merged into the entry by the caller)."""
    if entry.get("state") == "watching":
        from api.data.attention import coin_ledger
        rec = coin_ledger.recent_of(entry)
        if rec:
            hits = sum(1 for x in rec if x["r"] is not None and x["r"] <= rank)
            return ("watching", f"in probation, {hits} of the last {len(rec)} days at rank {rank} or better")
        return ("watching", f"in probation, {entry.get('consecutive_top100', 0)} of {probation_days} days at rank {rank} or better")
    if entry.get("state") == "inactive":
        return ("inactive", "left the exit band")
    cls = entry.get("class")
    if cls in CLASS_REASON:
        return CLASS_REASON[cls]
    if cls != "normal":
        return ("unclassified", "class not known yet")
    return None


def build(rows: list[dict], rules: dict, venues: dict[str, tradeable_markets.VenueList] | None = None,
          today=None, *, ledger: dict | None = None, mode: str = "shadow", probation_days: int = 14,
          probation_rank: int = 105, overlay_excluded: dict[str, str] | None = None) -> Universe:
    """`venues` None: the stored lists, point in time at `today` (None = the UTC date).

    T223: with `mode == "enforce"` and a `ledger`, the order is force_include, then the owner class lists and
    `not_tradeable`, then the ledger (matched by coin `id`; a row without an id is never gated), then the venue
    check. Ledger exclusions are not counted in the no-market safety share."""
    gated = (ledger or {}).get("coins") if mode == "enforce" else None
    if venues is None:
        venues = tradeable_markets.load_venues(today, [str(r["symbol"]) for r in rows])
    force = set(rules.get("force_include", []))
    nt = rules.get("not_tradeable", {})
    thin_below = float(rules.get("thin_volume_label_below_usd", THIN_VOLUME_DEFAULT_USD))
    u = Universe(rows=rows, venues=venues)
    decided, seen, checked, no_market = [], set(), 0, 0
    for r in rows:
        s = str(r["symbol"]).upper()
        if s in seen:
            continue
        seen.add(s)
        vol = r.get("volume_24h")
        vol = float(vol) if isinstance(vol, (int, float)) and not isinstance(vol, bool) else None
        cls = classify(s, rules)
        t = tradeable_markets.tradeability(s, venues, vol)
        out = None
        if s in force:
            pass
        elif cls != "normal":
            out = CLASS_REASON[cls]
        elif overlay_excluded and s in overlay_excluded and overlay_excluded[s] in CLASS_REASON:
            out = CLASS_REASON[overlay_excluded[s]]
        elif s in nt:
            out = ("not-tradeable-config", nt[s])
        elif gated and isinstance(r.get("id"), str) and isinstance(gated.get(r["id"]), dict) and (
                why := ledger_reason(gated[r["id"]], probation_days, probation_rank)):
            out = why
        else:
            checked += 1
            if t.status == "not_tradeable":            # A-VEN-1: tagged, never cut
                no_market += t.detail == tradeable_markets.NO_MARKET
        decided.append((s, vol, t, out))
    u.data_suspect = no_market > tradeable_markets.MAX_NO_MARKET_SHARE * checked
    for s, vol, t, out in decided:
        if out is not None:
            u.out[s] = out
            continue
        u.eligible.append(s)
        u.tradeability[s] = ("tradeable" if t.status == "tradeable"
                             else "not_listed" if t.status == "not_tradeable" and not u.data_suspect else "unverified")
        u.listed_on[s] = tradeable_markets.listed_on(s, venues)
        u.volume[s] = vol
        u.thin[s] = vol is not None and vol < thin_below
    return u
