"""Read-only onboarding gate report, weekly digest summary, and inactive exit digest line (AC-B14, AC-B3)."""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any

from api.analytics.attention import universe_classes
from api.data.attention import (
    coin_class,
    llm_onboarding_clock as clk,
    llm_onboarding_overlay as ov,
    onboarding_settings,
    onboarding_store,
    tradeable_markets,
)

UNCLASSIFIED_DAYS = 3
OWNER_ANSWERS: dict[str, str] = {"hyperliquid-perp": "OD-B14: stays pending"}
EXIT_CURSOR_NAME = "exit_digest_cursor.json"
_DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


@dataclass(frozen=True)
class GateResult:
    name: str
    passed: bool
    evidence: str


def _default_last_bar(coin_id: str, source_id: str, market: str):
    from api.data.pair_trading import bar_store

    for iv in ("1h", "1d", "15m", "1m"):
        ts = bar_store.last_bar(coin_id, source_id, market, iv)
        if ts is not None:
            return ts
    return None


def _entry_date(entry: dict[str, Any]) -> date | None:
    raw = entry.get("member_since") or entry.get("first_seen")
    if not isinstance(raw, str):
        return None
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        return None


def evaluate(
    *,
    ledger: dict[str, Any] | None = None,
    today: date | None = None,
    overlay_pair: dict[str, Any] | None = None,
    venues: dict[str, tradeable_markets.VenueList] | None = None,
    last_bar_fn: Callable[[str, str, str], Any] | None = None,
) -> list[GateResult]:
    """Evaluate the four enforce-readiness gates (pure over injected readers; never writes)."""
    day = today or datetime.now(timezone.utc).date()
    if ledger is None:
        ledger, _ = onboarding_store.read_ledger()
    if overlay_pair is None:
        overlay_pair = ov.read_approved(ov.PAIR_IDENTITY)
    if venues is None:
        venues = tradeable_markets.load_venues(day, [])
    check_bar = last_bar_fn or _default_last_bar

    # Gate 1: rolling rule live (ledger rule_version == 2)
    rv = int((ledger or {}).get("rule_version") or 0) if isinstance(ledger, dict) else 0
    g1 = GateResult("G1 rolling rule", rv == 2, f"rule_version={rv}")

    # Gate 2: overlay and class resolution live, no member unclassified > UNCLASSIFIED_DAYS
    ov_classes = coin_class.overlay_classes()
    stale_unknown: list[str] = []
    coins = (ledger or {}).get("coins") if isinstance(ledger, dict) else {}
    if isinstance(coins, dict):
        for entry in coins.values():
            if not isinstance(entry, dict) or entry.get("state") != "member":
                continue
            sym = str(entry.get("symbol") or "").upper()
            eff_cls = ov_classes.get(sym) or entry.get("class")
            if eff_cls != "unknown":
                continue
            since = _entry_date(entry)
            if since is not None and (day - since).days > UNCLASSIFIED_DAYS:
                stale_unknown.append(sym or "?")
    g2 = GateResult(
        "G2 classes",
        not stale_unknown,
        f"unclassified>{UNCLASSIFIED_DAYS}d: none"
        if not stale_unknown
        else f"unclassified>{UNCLASSIFIED_DAYS}d: {', '.join(sorted(stale_unknown))}",
    )

    # Gate 3: at least one approved overlay pair row has stored bars
    entries = (overlay_pair or {}).get("entries") if isinstance(overlay_pair, dict) else {}
    found_bar: str | None = None
    has_rows = False
    if isinstance(entries, dict):
        for cid, entry in entries.items():
            if not isinstance(entry, dict):
                continue
            sym = str(entry.get("symbol") or cid)
            for row in entry.get("markets") or []:
                if not isinstance(row, dict):
                    continue
                sid = str(row.get("source_id") or "")
                mkt = str(row.get("market") or "")
                if not sid or not mkt:
                    continue
                has_rows = True
                if check_bar(cid, sid, mkt) is not None:
                    found_bar = f"{sym}/{sid}/{mkt}"
                    break
            if found_bar:
                break
    if found_bar:
        g3 = GateResult("G3 overlay bars", True, f"bars stored for {found_bar}")
    elif has_rows:
        g3 = GateResult("G3 overlay bars", False, "no stored bars for approved overlay rows")
    else:
        g3 = GateResult("G3 overlay bars", False, "no approved overlay pair rows")

    # Gate 4: three tracked venue lists fresh + recorded OD-B14 owner answer
    venue_parts = []
    all_fresh = True
    for v in tradeable_markets.TRACKED_VENUES:
        vl = venues.get(v)
        st = vl.state if vl is not None else "missing"
        venue_parts.append(f"{v}:{st}")
        if st != "ok":
            all_fresh = False
    g4 = GateResult(
        "G4 venues",
        all_fresh,
        f"venues={','.join(venue_parts)}; {OWNER_ANSWERS['hyperliquid-perp']}",
    )
    return [g1, g2, g3, g4]


def would_leave(
    *,
    config: dict[str, Any] | None = None,
    rows: list[dict[str, Any]] | None = None,
    venues: dict[str, tradeable_markets.VenueList] | None = None,
    today: date | None = None,
    ledger: dict[str, Any] | None = None,
) -> list[tuple[str, str]]:
    """Symbols currently IN under shadow that would leave Discovery under enforce, with reasons."""
    day = today or datetime.now(timezone.utc).date()
    if config is None:
        from api.analytics.attention import discovery
        config = discovery.load_config()
    if rows is None:
        from api.data.attention import universe_store
        _, snap_rows = universe_store.read_latest()
        rows = snap_rows or []
    if ledger is None:
        ledger, _ = onboarding_store.read_ledger()
    s = onboarding_settings.load()
    rules = config.get("universe_rules") or {}
    ov_excl = {sym: cls for sym, cls in coin_class.overlay_classes().items() if cls != "normal"}

    u_shadow = universe_classes.build(
        rows, rules, venues=venues, today=day, ledger=ledger, mode="shadow",
        probation_days=s.probation_hits, probation_rank=s.probation_rank, overlay_excluded=ov_excl,
    )
    u_enforce = universe_classes.build(
        rows, rules, venues=venues, today=day, ledger=ledger, mode="enforce",
        probation_days=s.probation_hits, probation_rank=s.probation_rank, overlay_excluded=ov_excl,
    )
    enforce_in = set(u_enforce.eligible)
    out: list[tuple[str, str]] = []
    for sym in u_shadow.eligible:
        if sym not in enforce_in:
            why = u_enforce.out[sym][1] if sym in u_enforce.out else "excluded"
            out.append((sym, why))
    return out


def weekly_gate_line(now_utc: datetime) -> str | None:
    """Monday-only Brussels digest summary while universe mode is not enforce."""
    local_dt = now_utc.astimezone(clk.BRUSSELS_TZ)
    if local_dt.weekday() != 0:
        return None
    if onboarding_settings.load().mode == "enforce":
        return None
    res = evaluate(today=local_dt.date())
    passed_n = sum(1 for g in res if g.passed)
    summary = ", ".join(f"{g.name}={'ok' if g.passed else 'open'}" for g in res)
    return f"Onboarding gates: {passed_n}/{len(res)} passed ({summary})"


def exit_line(now_utc: datetime | None = None) -> tuple[str | None, str | None]:
    """Read daily onboarding logs newer than the exit cursor for newly inactive coins."""
    cur = onboarding_store.read_json(EXIT_CURSOR_NAME)
    last_day = cur.get("last_announced_day") if isinstance(cur, dict) else None
    log_dir = onboarding_store.root() / "log"
    if not log_dir.is_dir():
        return None, None
    days = sorted(
        p.stem for p in log_dir.glob("*.json")
        if _DAY_RE.fullmatch(p.stem) and (last_day is None or p.stem > str(last_day))
    )
    symbols: list[str] = []
    seen: set[str] = set()
    max_day: str | None = None
    for d in days:
        doc = onboarding_store.read_log(d)
        for entry in doc.get("entries") or []:
            if not isinstance(entry, dict):
                continue
            if entry.get("source") == "ledger" and entry.get("action") == "inactive":
                sym = str(entry.get("symbol") or "").upper()
                if sym and sym not in seen:
                    seen.add(sym)
                    symbols.append(sym)
                max_day = d
    if not symbols:
        return None, None
    return f"Left the universe (inactive, stored bars kept): {', '.join(symbols)}", max_day


def mark_exit_announced(day: str) -> None:
    """Advance the exit digest cursor after a successful Telegram send."""
    onboarding_store.write_json(EXIT_CURSOR_NAME, {"last_announced_day": str(day)})
