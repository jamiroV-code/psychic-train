"""Headline collector jobs (Phase 05a Step I3; CR-P05-3). Appended to `collector_jobs.JOB_FACTORIES` (R-4).

Fetch jobs (05a: Bybit announcements 300 s, Bybit instruments diff 900 s, six status hosts 300 s each; 05b: the
`FEED_CADENCE_S` sources, 300-3600 s; Q9 floor 60 s) and one daily prune (`daily_at_s` 600). A run: fetch through
the adapter (gate, ledger, report), tag with the rules file, classify, cluster against recent stored items, append,
`record_run`, `ctx.record_status` with a `PAIR_TRADING_CLOSED_CODES` reason. A source whose body fails its format
check is switched off (`headline_store.disable`); the marker expires after 24 h, so a disabled source makes one
retry request a day (05b Q-B6). GDELT is asked hourly and backs off on a 429: 1 h, then 2, 4, 8, 16, at most 24 h while
it keeps refusing, back to hourly after an answer (owner 19-12-26; replaces the 24 h latch of 2026-12-09). Each job is separate, so one failing source never stops the
others. Tests inject fetchers through `ctx.fetchers[source_id]`.
"""
from __future__ import annotations

from datetime import datetime, timezone

from api.analytics.pair_trading import headline_dedupe, headline_tagging
from api.analytics.pair_trading.headlines import classify_announcement
from api.data.pair_trading import announcements_bybit as ab
from api.data.pair_trading import collector, headline_store
from api.data.pair_trading import headlines_feeds as hf
from api.data.pair_trading import headlines_json as hj
from api.data.pair_trading import status_incidents as si
from api.models.pair_trading.headlines import HeadlineItem, HeadlineTag

PRIORITY = 12                                       # after the bar sweeps and the CoinGecko rows
FEED_SOURCES = {**hf.FEEDS, **hj.SOURCES}           # 05b: XML feeds + JSON sources (lane, host, label)
FEED_CADENCE_S = {"sec-press": 300, "sec-filings": 600, "fed-press": 300, "fed-speeches": 300, "cftc-press": 600,
                  "bls-latest": 300, "ecb-press": 300, "rekt-news": 300, "github-releases": 900,
                  "gdelt-crypto": 3600, "github-advisories": 1800, "snapshot-governance": 300}   # 05b section 8
CADENCE_S = {ab.SOURCE_ID: 300, ab.DIFF_SOURCE_ID: 900, **{sid: 300 for sid in si.SOURCES}, **FEED_CADENCE_S}
PRUNE_DAILY_AT_S = 600
LABELS = {ab.SOURCE_ID: "Bybit announcements", ab.DIFF_SOURCE_ID: "Bybit instrument changes",
          "status-kraken": "Kraken status", "status-coinbase": "Coinbase status", "status-solana": "Solana status",
          "status-base": "Base status", "status-arbitrum": "Arbitrum status", "status-optimism": "Optimism status",
          **{sid: src.label for sid, src in FEED_SOURCES.items()}}
RECENT = 2 * headline_dedupe.EVENT_WINDOW
# Owner-PC probe 2026-12-09 (05b P-1): Optimism's `/v3/summary.json` carries `page` only, no notices or incidents
# (Q-B7); its row is `pending` and the job sends nothing. Arbitrum's notices shape is built (`summary-v3-notices`).
FORMAT_DISABLED = frozenset({"status-optimism"})
BACKOFF_ON_429 = frozenset({"gdelt-crypto"})        # owner 19-12-26: growing waits, not one 24 h latch
BACKOFF_FIRST_S = 3600
BACKOFF_MAX_S = 86400


# The marker is written seconds to minutes after its tick began (the price sweeps run first), so a full hour would
# still hold at the next hourly run and the source would be asked every second hour only.
BACKOFF_SLACK_S = 600


def backoff_s(strikes: int) -> int:
    """The wait after the `strikes`-th refusal in a row: 1 h, 2 h, 4 h, 8 h, 16 h, then 24 h."""
    return min(BACKOFF_FIRST_S * 2 ** (max(strikes, 1) - 1), BACKOFF_MAX_S)


def _iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _item(*, sid: str, lane: str, rec: dict, tags: list[HeadlineTag], event_type: str | None, scope: str,
          rules, seen: str) -> dict:
    iid = headline_dedupe.item_id(rec["url"], key=rec.get("event_key") or "")
    return HeadlineItem(
        id=iid, lane=lane, publisher_id=sid, publisher_label=LABELS[sid], title=rec["title"], summary=None,
        source_state=rec.get("source_state"), url=rec["url"], published_at=rec["published_at"], first_seen_at=seen,
        coins=tags, story_id=iid, other_source_count=0,
        is_roundup=headline_dedupe.is_roundup(tags, [c for c in [rec.get("category")] if c], rules),
        event_type=event_type, scope=scope, scheduled_for=rec.get("scheduled_for"), starts_at=rec.get("starts_at"),
        ends_at=rec.get("ends_at")).model_dump()


def announcement_items(sid: str, records: list[dict], rules, seen: str) -> list[dict]:
    out = []
    for rec in records:
        tags = headline_tagging.tag(rec["title"], rec.get("source_tags") or [], rules, source_id=sid)
        if sid == ab.DIFF_SOURCE_ID:
            event, scope = rec["category"], "market-wide" if len(tags) >= 2 else "coin"
        else:
            event, scope = classify_announcement(rec.get("category"), [t.coin_id for t in tags])
        out.append(_item(sid=sid, lane="exchange-announcement", rec=rec, tags=tags, event_type=event, scope=scope,
                         rules=rules, seen=seen))
    return out


def status_items(sid: str, records: list[dict], rules, seen: str) -> list[dict]:
    src = si.SOURCES[sid]
    coin = next((r for r in rules.coins if r.coin_id == src.coin_id), None)
    tags = [HeadlineTag(coin_id=coin.coin_id, symbol=coin.symbol, rule="source-tag",
                        matched_text=LABELS[sid])] if coin else []
    return [_item(sid=sid, lane="service-status", rec=rec, tags=tags, event_type=None,
                  scope="coin" if src.coin_id else "market-wide", rules=rules, seen=seen) for rec in records]


def store_items(items: list[dict], now: datetime, rules) -> int:
    """Cluster `items` against recent stored items, append, and write the tagging state; returns new items."""
    recent = headline_store.read(since=_iso(now - RECENT))
    batch = headline_dedupe.assign_stories(recent + items)
    new = headline_store.append(batch)
    headline_store.write_tagging_state(headline_tagging.rules_hash(rules),
                                       headline_tagging.collectable(rules, [r.coin_id for r in rules.coins]))
    return new


def _fail(ctx, sid: str, at: str, reason: str, requests: int, *, notice: bool = False) -> collector.JobResult:
    headline_store.record_run(sid, at, ok=False, reason=reason)
    ctx.record_status(sid, ok=False, at=at, reason=reason)
    return collector.JobResult(ok=False, detail=reason, requests=requests, notice=notice)


def _done(ctx, sid: str, at: str, new: int, requests: int, *, baseline: bool = False) -> collector.JobResult:
    headline_store.record_run(sid, at, ok=True, items=new, baseline=baseline)
    ctx.record_status(sid, ok=True, at=at)
    return collector.JobResult(ok=True, detail=f"{new} new item(s)" + (" (baseline)" if baseline else ""),
                               requests=requests)


def _announcements(ctx: collector.Context) -> collector.JobResult:
    now = ctx.now()
    at, sid = _iso(now), ab.SOURCE_ID
    res = ctx.fetchers.get(sid, lambda c: ab.fetch_announcements(c))(ctx)
    if not res.ok:
        return _fail(ctx, sid, at, res.reason, res.requests)
    rules = headline_tagging.load_rules()
    return _done(ctx, sid, at, store_items(announcement_items(sid, res.records, rules, at), now, rules),
                 res.requests)


def _instruments(ctx: collector.Context) -> collector.JobResult:
    now = ctx.now()
    at, sid = _iso(now), ab.DIFF_SOURCE_ID
    fetch = ctx.fetchers.get(sid, lambda c, category: ab.fetch_instruments(c, category))
    records, requests, failed, baseline = [], 0, "", False
    for category in ab.CATEGORIES:
        res = fetch(ctx, category)
        requests += res.requests
        if not res.ok:
            failed = failed or res.reason
            continue
        if not res.complete:                       # past the page cap: delistings unreadable, shown as a failure
            failed = failed or ab.FORMAT
        name = f"bybit-{category}"
        prev = headline_store.read_snapshot(name)
        prev_symbols = prev.get("symbols") if isinstance(prev, dict) else None
        baseline = baseline or prev_symbols is None
        records += ab.diff(prev_symbols, res.snapshot, category, at, complete=res.complete)
        headline_store.write_snapshot(name, {"at": at, "symbols": ab.merge_snapshot(prev_symbols, res.snapshot,
                                                                                    complete=res.complete)})
    rules = headline_tagging.load_rules()
    new = store_items(announcement_items(sid, records, rules, at), now, rules) if records else 0
    if failed:
        return _fail(ctx, sid, at, failed, requests)
    return _done(ctx, sid, at, new, requests, baseline=baseline)


def _status(sid: str):
    def run(ctx: collector.Context) -> collector.JobResult:
        now = ctx.now()
        at = _iso(now)
        if sid in FORMAT_DISABLED or headline_store.disabled(sid, now=now):
            return _fail(ctx, sid, at, ab.FORMAT, 0, notice=True)
        res = ctx.fetchers.get(sid, lambda c: si.fetch(c, sid))(ctx)
        if not res.ok:
            if res.format_failed:
                headline_store.disable(sid, at, ab.FORMAT)
            return _fail(ctx, sid, at, res.reason, res.requests)
        rules = headline_tagging.load_rules()
        return _done(ctx, sid, at, store_items(status_items(sid, res.records, rules, at), now, rules), res.requests)
    return run


def _prune(ctx: collector.Context) -> collector.JobResult:
    dropped = headline_store.prune(ctx.now().astimezone(timezone.utc))
    return collector.JobResult(ok=True, detail=f"{dropped} item(s) past {headline_store.KEEP_DAYS} days dropped")


def feed_items(sid: str, records: list[dict], rules, seen: str) -> list[dict]:
    """05b sources: lane from the source table; an `official` item naming no universe coin is market-wide
    (CR-P05-10); a GDELT item is labelled by its publisher domain."""
    lane = FEED_SOURCES[sid].lane
    out = []
    for rec in records:
        tags = headline_tagging.tag(rec["title"], rec.get("source_tags") or [], rules, source_id=sid)
        scope = "market-wide" if lane == "official" and not tags else "coin"
        item = _item(sid=sid, lane=lane, rec=rec, tags=tags, event_type=None, scope=scope, rules=rules, seen=seen)
        if rec.get("domain"):
            item["publisher_label"] = f"{rec['domain']} via GDELT"
        out.append(item)
    return out


def _feed(sid: str):
    default = (lambda c: hj.fetch(c, sid)) if sid in hj.SOURCES else (lambda c: hf.fetch(c, sid))

    def run(ctx: collector.Context) -> collector.JobResult:
        now = ctx.now()
        at = _iso(now)
        marker = headline_store.disabled(sid, now=now)
        if marker:                                 # the latch keeps naming why: rate limit or a rejected body (S9)
            reason = marker.get("reason")
            return _fail(ctx, sid, at, reason if reason in ab.REASONS else hf.REJECTED, 0, notice=True)
        res = ctx.fetchers.get(sid, default)(ctx)
        new = 0
        if res.records:
            rules = headline_tagging.load_rules()
            new = store_items(feed_items(sid, res.records, rules, at), now, rules)
        if res.ok:
            if sid in BACKOFF_ON_429:
                headline_store.clear_disabled(sid)        # answered: the next refusal starts at 1 h again
            return _done(ctx, sid, at, new, res.requests)
        if res.format_failed and res.cause != hf.UA_MISSING:
            headline_store.disable(sid, at, res.cause or ab.FORMAT)
        elif sid in BACKOFF_ON_429 and res.reason == ab.RATE_LIMITED:
            last = headline_store.disabled(sid)           # the expired marker still counts the refusals in a row
            strikes = int((last or {}).get("strikes") or 0) + 1
            headline_store.disable(sid, at, res.reason, retry_s=backoff_s(strikes) - BACKOFF_SLACK_S, strikes=strikes)
        return _fail(ctx, sid, at, res.reason, res.requests)
    return run


def collector_jobs() -> list[collector.Job]:
    jobs = [collector.Job(ab.SOURCE_ID, ab.HOST, CADENCE_S[ab.SOURCE_ID], PRIORITY, _announcements),
            collector.Job(ab.DIFF_SOURCE_ID, ab.HOST, CADENCE_S[ab.DIFF_SOURCE_ID], PRIORITY, _instruments)]
    jobs += [collector.Job(sid, src.host, CADENCE_S[sid], PRIORITY, _status(sid)) for sid, src in si.SOURCES.items()]
    jobs += [collector.Job(sid, FEED_SOURCES[sid].host, cad, PRIORITY, _feed(sid))
             for sid, cad in FEED_CADENCE_S.items()]
    jobs.append(collector.Job("headlines-prune", None, 86400, PRIORITY, _prune, daily_at_s=PRUNE_DAILY_AT_S))
    return jobs
