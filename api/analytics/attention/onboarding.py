"""Read-only onboarding view. All evidence comes from local files; no writes or provider calls."""
from __future__ import annotations

import json
from pathlib import Path

from api.data.attention import onboarding_resolver, onboarding_settings, onboarding_store as store
from api.data.attention import trends_keywords, web_queries
from api.models.discovery import OnboardingCoin, OnboardingResponse, OnboardingSource

WIKI_PATH = Path(__file__).resolve().parents[2] / "data" / "wiki_articles.json"


def _universe_view() -> tuple[set[str] | None, dict[str, tuple[str, str]], dict[str, int]]:
    """(symbols that pass the universe filter, out symbol -> (reason, detail), symbol -> rank); None when unknown."""
    try:
        from api.analytics.attention import discovery, universe
        rows, _ = universe.load_universe_rows()
        if not rows:
            return None, {}, {}
        u = discovery.eligibility(discovery.load_config(), rows)
    except Exception:
        return None, {}, {}
    ranks = {}
    for i, r in enumerate(rows, start=1):
        rk = r.get("rank")
        ranks[r["symbol"]] = rk if isinstance(rk, int) and not isinstance(rk, bool) else i
    return set(u.eligible), dict(u.out), ranks


def _telegram_state(symbol: str, ledger_state: str) -> str:
    """`pending` while the Telegram bot still has an open question on the coin (or a watching coin it has not
    asked about yet); `rated` once answered. Coins from before the bot count as rated (owner 20-12-26)."""
    try:
        from api.data.attention import llm_onboarding_store as llm
        recs = llm.records_for("coin", symbol)
    except Exception:
        recs = []
    if any(r.get("state") in (llm.OPEN - {"approved"}) for r in recs):
        return "pending"
    if recs:
        return "rated"
    return "pending" if ledger_state == "watching" else "rated"


def build() -> OnboardingResponse:
    settings, _ = onboarding_settings.safe_load()
    settings = settings or onboarding_settings.Settings()
    ledger, state = store.read_ledger()
    result = OnboardingResponse(mode=settings.mode, status="corrupt" if state == "corrupt" else "no-ledger",
                                probation_days=settings.probation_days, exit_band_rank=settings.exit_band_rank,
                                exit_days=settings.exit_days)
    if ledger is None:
        return result
    result.status, result.as_of = "ok", ledger.get("last_advanced_date")
    passing, out, ranks = _universe_view()
    result.universe_count = len(passing) if passing is not None else None
    pending_doc = store.read_json("pending.json") or {}
    proposal_doc = store.read_json("narrative_proposals.json") or {}
    pending_coins = pending_doc.get("coins", {})
    proposals = proposal_doc.get("coins", {})
    pending_coins = pending_coins if isinstance(pending_coins, dict) else {}
    proposals = proposals if isinstance(proposals, dict) else {}
    try:
        wiki_owner = json.loads(WIKI_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        wiki_owner = {}
    wiki, wiki_drops = onboarding_resolver.merge_wiki(wiki_owner, store.read_json("wiki_articles_auto.json"))
    keywords, _ = trends_keywords.safe_load_merged()
    symbols = [e["symbol"] for e in ledger["coins"].values()]
    try:
        # View only: expose valid proposed query names without adding them to the stream's placed set.
        queries = web_queries.merge_overlay(web_queries.load(), store.read_json(web_queries.OVERLAY_NAME), symbols)[0]
    except (OSError, ValueError):
        queries = None
    for entry in sorted(ledger["coins"].values(), key=lambda e: (e["state"] != "watching", e["symbol"])):
        symbol = entry["symbol"]
        pending = pending_coins.get(symbol, {})
        pending = pending if isinstance(pending, dict) else {}
        values = {"wikipedia": wiki.get(symbol), "trends": keywords.keyword_for(symbol) if keywords else None,
                  "reddit_x": queries.coins.get(symbol, {}).get("name") if queries else None}
        sources, items = {}, []
        for source, value in values.items():
            p = pending.get(source)
            p = p if isinstance(p, dict) else None
            outcome = entry.get("resolver", {}).get(source, {})
            if value:
                sources[source] = OnboardingSource(state="name", value=value)
            elif p:
                sources[source] = OnboardingSource(state="pending", reason=str(p.get("reason", "waiting for review")))
                items.append({"source": source, **p})
            else:
                sources[source] = OnboardingSource(state="none" if outcome.get("state") == "none" else "missing",
                                                   reason=outcome.get("reason") or "no name resolved")
        proposal = proposals.get(symbol, [])
        if passing is not None and symbol in passing:
            filt, freason = "approved", ""
        elif symbol in out:
            filt, freason = "rejected", str(out[symbol][1])
        else:
            filt, freason = "not-in-snapshot", "not in today's top list"
        member = entry["state"] == "member" and filt == "approved"
        days_in = max(1, int(entry["consecutive_top100"]) - settings.probation_days + 1) if member else None
        result.coins.append(OnboardingCoin(**store.sanitize({
            "filter": filt, "filter_reason": freason, "rank": ranks.get(symbol), "days_in_universe": days_in,
            "telegram": _telegram_state(symbol, entry["state"]),
            "symbol": symbol, "state": entry["state"], "days_in_top100": entry["consecutive_top100"],
            "class": entry["class"], "class_source": entry["class_source"],
            "class_evidence": entry["class_evidence"], "pending": items,
            "proposal": proposal if isinstance(proposal, list) else []}), sources=sources))
    return result
