"""Telegram messages, buttons and update handling for LLM narrative onboarding (FR-8..FR-12, FR-19; AC-7..AC-9,
AC-12, AC-27..AC-31). Transport is `telegram_notifier.TelegramBotApi` (invariant 5); this module never builds a URL.

Button data: `nl:<action>:<proposal id>:<nonce>[:<arg>]`, at most 64 bytes (asserted). Actions: `a` approve, `r`
reject (opens the picker for a coin, the reason step otherwise); picker `t:<idx>` toggle, `pg:<n>` page, `c`
confirm, `b` back, `rx` reject without placing; primary step `pp:<idx>`, `pc`; reason step `rr:<code>`.
A new nonce is issued whenever the keyboard changes step; toggles and pages keep it. Only the allowlisted chat AND
user are served; anything else is ignored and counted without content.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from api.data.attention import llm_onboarding_store as st
from api.data.attention.onboarding_store import _UNSAFE
from api.data.telegram_notifier import TELEGRAM_MAX_MESSAGE_LEN, redact_secrets

logger = logging.getLogger(__name__)

PREFIX = "nl"
MAX_CALLBACK_BYTES = 64
MAX_TICKS = 3                           # V3: 1 primary + 2 secondaries
NOTE_WINDOW = timedelta(minutes=15)
NOTE_MAX = 200
COIN_REASONS = {"wn": "wrong narrative", "wt": "wrong Trends name", "wc": "wrong class", "sw": "stable or wrapped",
                "nr": "not a real project", "ot": "other"}
PAIR_REASONS = {"bm": "wrong market", "nn": "not needed", "ot": "other"}
TEXT_REASONS = {"wm": "wrong meaning", "tv": "too vague", "ot": "other"}
DEX_CONTRACTS_REASONS = {"wa": "wrong contract", "ll": "low liquidity", "po": "price off", "ot": "other"}
LIST_REASONS = {"wl": "wrong list entry", "tm": "terms problem", "dp": "duplicate",
                "xk": "project or exchange", "ot": "other"}
REASON_CODES = {"wn": "wrong-narrative", "wt": "wrong-trends-name", "wc": "wrong-class", "sw": "stable-or-wrapped",
                "nr": "not-a-real-project", "ot": "other", "wm": "wrong-meaning", "tv": "too-vague",
                "bm": "wrong-market", "nn": "not-needed", "wa": "wrong-contract", "ll": "low-liquidity",
                "po": "price-off", "wl": "wrong-list-entry", "tm": "terms-problem", "dp": "duplicate",
                "xk": "project-or-exchange"}
CB_RE = re.compile(r"nl:([a-z]{1,2}):([0-9a-f]{10}):([0-9a-f]{4})(?::([0-9a-z]{1,4}))?")


def callback_data(action: str, pid: str, nonce: str, arg: str | int | None = None) -> str:
    data = f"{PREFIX}:{action}:{pid}:{nonce}" + (f":{arg}" if arg is not None else "")
    assert len(data.encode("utf-8")) <= MAX_CALLBACK_BYTES, "callback_data over 64 bytes"
    return data


def _btn(text: str, data: str) -> dict:
    return {"text": text, "callback_data": data}


def clean(text) -> str:
    return " ".join(_UNSAFE.sub(" ", str(text)).split())


def _fit(lines: list[str], tail: list[str]) -> str:
    """Join, trimming evidence lines (marked by a leading '- ') until the message fits 4096 characters."""
    text = "\n".join(lines + tail)
    while len(text) > TELEGRAM_MAX_MESSAGE_LEN:
        idx = max((i for i, ln in enumerate(lines) if ln.startswith("- ")), default=None)
        if idx is None:
            return text[:TELEGRAM_MAX_MESSAGE_LEN]
        lines[idx] = lines[idx][: max(20, len(lines[idx]) - 200)] + "…" if len(lines[idx]) > 40 else ""
        lines = [ln for ln in lines if ln != ""]
        text = "\n".join(lines + tail)
    return text


def _shadow(rec) -> str:
    return "  [SHADOW]" if rec.get("mode_at_send") == "shadow" else ""


def _model(rec) -> str:
    model = (rec.get("model") or "?").rsplit("/", 1)[-1]
    provider = "Cloudflare Workers AI" if (rec.get("provider") or "").startswith("cloudflare") else (rec.get("provider") or "?")
    return f"Model: {model} ({provider}) | expires {(rec.get('expires_at') or '?')[:10]}"


def _quote_lines(label: str, evidence: list[dict]) -> list[str]:
    src = {"coingecko": "CoinGecko", "wikipedia": "Wikipedia", "hint": "rule hint"}
    return [f'- {label}: "{clean(e["quote"])}" [{src.get(e.get("source"), e.get("source"))}]' for e in evidence]


CLASS_CODES = {
    "st": ("stablecoin", "stable"),
    "wr": ("wrapped_staked", "wrapped"),
    "cm": ("commodity_backed", "commodity"),
    "tf": ("tokenized_fund", "fund"),
}


def class_exclude_keyboard(rec: dict, *, include_confirm: bool = False, include_back: bool = False) -> dict:
    pid, n = rec["id"], rec["telegram"]["nonce"]
    rows: list[list[dict]] = []
    if include_confirm:
        rows.append([
            _btn("Confirm normal", callback_data("cn", pid, n)),
            _btn("Exclude: stable", callback_data("cx", pid, n, "st")),
        ])
        rows.append([
            _btn("Exclude: wrapped", callback_data("cx", pid, n, "wr")),
            _btn("Exclude: commodity", callback_data("cx", pid, n, "cm")),
            _btn("Exclude: fund", callback_data("cx", pid, n, "tf")),
        ])
    else:
        rows.append([
            _btn("Exclude: stable", callback_data("cx", pid, n, "st")),
            _btn("Exclude: wrapped", callback_data("cx", pid, n, "wr")),
        ])
        rows.append([
            _btn("Exclude: commodity", callback_data("cx", pid, n, "cm")),
            _btn("Exclude: fund", callback_data("cx", pid, n, "tf")),
        ])
    if include_back:
        rows.append([_btn("◀ Back", callback_data("b", pid, n))])
    return {"inline_keyboard": rows}


def proposal_keyboard(rec) -> dict:
    n = rec["telegram"]["nonce"]
    pid = rec["id"]
    if rec.get("kind") == "coin":
        if rec.get("class_pending"):
            return class_exclude_keyboard(rec, include_confirm=True)
        return {"inline_keyboard": [
            [_btn("Approve All", callback_data("a", pid, n)),
             _btn("Edit Narrative", callback_data("en", pid, n))],
            [_btn("Approve Narrative Only", callback_data("an", pid, n)),
             _btn("Reject / Exclude", callback_data("r", pid, n))],
        ]}
    return {"inline_keyboard": [[_btn("Approve", callback_data("a", pid, n)),
                                 _btn("Reject…", callback_data("r", pid, n))]]}


def _market_lines(enr: dict | None, fallback_markets: list[dict] | None = None) -> list[str]:
    from api.data.pair_trading import collector
    mkts = (enr.get("markets") if isinstance(enr, dict) else None) or fallback_markets or []
    if not mkts:
        return ["- Markets: none proposed"]
    collected = collector.collected_sources()
    lines = ["- Markets:"]
    has_collected_verified = False
    for m in mkts:
        if not isinstance(m, dict):
            continue
        sid = str(m.get("source_id") or "?")
        mkt = str(m.get("market") or "?")
        ev = m.get("evidence") if isinstance(m.get("evidence"), dict) else {}
        method = str(ev.get("method") or m.get("status") or "?")
        diff = m.get("price_diff_pct")
        diff_txt = f" - {diff:+.2f}% vs CoinGecko" if isinstance(diff, (int, float)) else ""
        extra = " (no bars collected on this venue)" if sid == "hyperliquid-perp" else ""
        lines.append(f"- {sid} {mkt} - rule {method}{diff_txt}{extra}")
        if m.get("status") == "verified" and sid in collected:
            has_collected_verified = True
    if not has_collected_verified:
        lines.append("- Warning: no proposed market is on a collected bar venue")
    return lines


def _data_line(enr: dict | None) -> str:
    if not isinstance(enr, dict):
        return "- Data: no enrichment snapshot"
    slug = enr.get("defillama_slug") or "none"
    n_c = len(enr.get("contracts") or [])
    n_r = len(enr.get("repos") or [])
    return (f"- Data: DefiLlama slug {clean(slug)}; "
            f"{n_c} contracts (from CoinGecko, unverified); {n_r} repos (from CoinGecko, unverified)")


def _snapshot_volume(symbol: str) -> str:
    try:
        from api.data.attention import universe_store
        snap = universe_store.read_latest() or {}
        for r in snap.get("coins") or []:
            if isinstance(r, dict) and str(r.get("symbol", "")).upper() == symbol:
                v = r.get("volume_24h")
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    return f"${v:,.0f}"
    except Exception:  # noqa: BLE001
        pass
    return "n/a"


def render_proposal(rec: dict, runner) -> tuple[str, dict]:
    enr = rec.get("enrichment") if isinstance(rec.get("enrichment"), dict) else None
    if rec["kind"] == "pair":
        lines = [
            f"Pair identity proposal {rec['id']}{_shadow(rec)}",
            f"- Coin: {rec['symbol']} ({rec.get('coingecko_id', '')}), universe member since {rec.get('member_since') or '?'}",
        ]
        lines += _market_lines(enr, (rec.get("proposal") or {}).get("markets"))
        if enr is not None:
            lines.append(_data_line(enr))
        return _fit(lines, [f"Expires {(rec.get('expires_at') or '?')[:10]}"]), proposal_keyboard(rec)
    p, v = rec["proposal"], rec.get("validation") or {}
    names = runner.names()
    flags = v.get("flags", [])

    def nm(i):
        return f"{names.get(i, i)} ({i})"
    lines = [
        f"Narrative proposal {rec['id']}{_shadow(rec)}",
        f"- Coin: {rec['symbol']} ({rec.get('coingecko_id', '')}), universe member since {rec.get('member_since') or '?'}",
        f"- 24h volume: {_snapshot_volume(rec['symbol'])}",
        f"- Primary: {nm(p['primary_narrative']['id'])}",
        "- Secondary: " + (", ".join(nm(s["id"]) for s in p["secondary_narratives"]) or "none"),
    ]
    cls = p.get("coin_class")
    site_cls = "unknown" if rec.get("class_pending") else (enr.get("class") if enr else "automatic")
    lines.append(f"- Class: {cls['value']} ({'matches' if 'class-agrees' in flags else 'DIFFERS from'} {site_cls})"
                 if cls else f"- Class: {site_cls}")
    lines += _market_lines(enr)
    lines.append(_data_line(enr))
    gt = p.get("google_trends")
    if gt:
        q = " (common word, qualified per T160)" if gt.get("ambiguous_name") else ""
        t_state = v.get("trends_state")
        check = "unconfirmed (optional)" if t_state == "unconfirmed" else (v.get("trends_verdict") or "-")
        lines.append(f'- Google Trends: {gt["kind"]} "{clean(gt["value"])}"{q}, check: {check}')
    else:
        lines.append("- Google Trends: owner entry kept")
    lines.append(f"- Wikipedia: {clean(p['wikipedia_title'])}, check: ok" if p.get("wikipedia_title") else "- Wikipedia: none")
    lines.append(f"- Subreddit: r/{p['subreddit']} (info only, not applied)" if p.get("subreddit") else "- Subreddit: none")
    conf = p["confidence"] + (" (LOW CONFIDENCE)" if p["confidence"] == "low" else "")
    hint = next((f for f in flags if f.startswith("hint-")), None)
    lines.append(f"- Confidence: {conf}" + (f" | Rule-based hint: {hint[5:]}" if hint else ""))
    hid = runner.s.correspondence.get(p["primary_narrative"]["id"])
    lines.append(f"- /narrative history: {hid}" if hid else
                 f"- /narrative history: not tracked ({p['primary_narrative']['id']} has no history narrative)")
    other = [f for f in flags if f.startswith("normalized")] + list(v.get("dropped_parts", []))
    if other:
        lines.append("- Flags: " + "; ".join(clean(x) for x in other))
    lines.append("- Evidence:")
    lines += _quote_lines(p["primary_narrative"]["id"], p["primary_narrative"]["evidence"])
    for s in p["secondary_narratives"]:
        lines += _quote_lines(s["id"], s["evidence"])
    sugg = p.get("new_narrative_suggestion")
    lines.append(f"- New narrative idea (never applied): {clean(sugg['name'])}: {clean(sugg['definition'])}"
                 if sugg else "- New narrative idea (never applied): none")
    return _fit(lines, [_model(rec)]), proposal_keyboard(rec)


def render_definition(rec: dict, runner) -> tuple[str, dict]:
    p = rec["proposal"]
    nid = rec["narrative_id"]
    lines = [f"Definition for {runner.names().get(nid, nid)} ({nid}){_shadow(rec)}", f"Proposal {rec['id']}",
             f"Draft: {clean(p['definition'])}", "Evidence:"]
    lines += [f'- {e["symbol"]}: "{clean(e["quote"])}" [CoinGecko]' for e in p["evidence"]]
    if rec.get("redraft_count"):
        lines.append(f"Redraft {rec['redraft_count']} after an earlier reject.")
    return _fit(lines, [_model(rec)]), proposal_keyboard(rec)


def render_keyword(rec: dict, runner) -> tuple[str, dict]:
    p = rec["proposal"]
    lines = [f"Trends search words for /narrative {clean(rec.get('label') or rec['history_narrative_id'])}{_shadow(rec)}",
             f"Proposal {rec['id']}"]
    lines += [f'- {k["kind"]} "{clean(k["value"])}": check ok' for k in p["keywords"]]
    lines.append("The first approved word becomes the permanent history key.")
    return _fit(lines, [_model(rec)]), proposal_keyboard(rec)


def render_dex_contracts(rec: dict, runner) -> tuple[str, dict]:
    p = rec["proposal"]
    bid = rec.get("batch_id") or p.get("batch_id") or rec["id"]
    items = list(p.get("items") or [])
    header = [
        f"DEX contracts batch {clean(str(bid))} ({len(items)} items){_shadow(rec)}",
        f"Proposal {rec['id']} (deterministic; no model involved)",
    ]
    max_shown = 30
    body = [
        f"- {clean(str(it['symbol']))} {clean(str(it['chain']))} {clean(str(it['address']))[:14]}... "
        f"${int(it['liquidity_usd']):,} ({it['price_diff_pct']}%)"
        for it in items[:max_shown]
    ]
    if len(items) > max_shown:
        body.append(f"... and {len(items) - max_shown} more")
    return _fit(header + body, []), proposal_keyboard(rec)


class CardTooLargeError(ValueError):
    """Raised when a voice-list card exceeds Telegram's 4096-character limit (never silently truncated)."""


def _render_voice_list(rec: dict, _runner, title: str) -> tuple[str, dict]:
    from api.data.attention import voice_lists
    p = rec["proposal"]
    list_name = "telegram" if rec["kind"] == "channel-list" else "news"
    for ident, entry in (p.get("add") or {}).items():
        if isinstance(entry, dict) and entry.get("kind") in ("project", "exchange"):
            raise ValueError("xk: project-or-exchange")
        if list_name == "telegram" and ident in voice_lists.EXCLUDED_HANDLES:
            raise ValueError("xk: excluded-handle")
    header = [
        f"{title} {clean(p.get('batch_id', ''))} (proposal {rec['id']}){_shadow(rec)}",
        "approve = you reviewed the terms of every line",
    ]
    if p.get("update"):
        header.append("new address: check it is the same publisher")
    if p.get("remove"):
        header.append(
            f"after approval the list has {p.get('size_after', '?')} entries, "
            f"switch-on bar is {p.get('switch_on_bar', '?')}"
        )
    body = voice_lists.batch_lines(p)
    text = "\n".join(header + body)
    if len(text) > TELEGRAM_MAX_MESSAGE_LEN:
        raise CardTooLargeError("too-large")
    kb = proposal_keyboard(rec)
    offered = p.get("offered_kinds") if p.get("candidate") else None
    if isinstance(offered, list) and offered:
        n, pid = rec["telegram"]["nonce"], rec["id"]
        cur_kind = p.get("kind")
        kind_rows, row = [], []
        for idx, k in enumerate(offered):
            label = ("✅ " if k == cur_kind else "") + str(k)
            row.append(_btn(label, callback_data("kp", pid, n, idx)))
            if len(row) == 2:
                kind_rows.append(row)
                row = []
        if row:
            kind_rows.append(row)
        kb = {"inline_keyboard": kind_rows + kb["inline_keyboard"]}
    return text, kb


def render_channel_list(rec: dict, runner) -> tuple[str, dict]:
    return _render_voice_list(rec, runner, "Telegram channel list")


def render_feed_list(rec: dict, runner) -> tuple[str, dict]:
    return _render_voice_list(rec, runner, "News & forums list")


def render(rec: dict, runner) -> tuple[str, dict]:
    return {"coin": render_proposal, "pair": render_proposal, "definition": render_definition,
            "narrative-keyword": render_keyword, "dex-contracts": render_dex_contracts,
            "channel-list": render_channel_list, "feed-list": render_feed_list}[rec["kind"]](rec, runner)


def render_picker(rec: dict, runner) -> tuple[str, dict]:
    pk, n, pid = rec["picking"], rec["telegram"]["nonce"], rec["id"]
    offered, ticked = pk["offered"], pk["ticked"]
    names = dict(runner.offered()) | runner.names()
    size = runner.s.picker_page_size
    pages = max(1, -(-len(offered) // size))
    page = min(pk.get("page", 0), pages - 1)
    p = rec["proposal"]
    bot = " + ".join(names.get(i, i) for i in [p["primary_narrative"]["id"], *[s["id"] for s in p["secondary_narratives"]]])
    text = "\n".join([f"Pick narratives for {rec['symbol']} (proposal {pid}){_shadow(rec)}",
                      f"Bot suggested (rejected): {bot}", f"Ticked: {len(ticked)} | page {page + 1}/{pages}"])
    rows, row = [], []
    for idx in range(page * size, min(len(offered), (page + 1) * size)):
        nid = offered[idx]
        row.append(_btn(("✅ " if nid in ticked else "") + names.get(nid, nid), callback_data("t", pid, n, idx)))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    nav = []
    if page > 0:
        nav.append(_btn("◀ Prev", callback_data("pg", pid, n, page - 1)))
    if page < pages - 1:
        nav.append(_btn("Next ▶", callback_data("pg", pid, n, page + 1)))
    if nav:
        rows.append(nav)
    rows.append([_btn(f"Confirm ({len(ticked)})", callback_data("c", pid, n)), _btn("Back", callback_data("b", pid, n)),
                 _btn("Reject without placing", callback_data("rx", pid, n))])
    return text, {"inline_keyboard": rows}


def render_primary_step(rec: dict, runner) -> tuple[str, dict]:
    pk, n, pid = rec["picking"], rec["telegram"]["nonce"], rec["id"]
    names = runner.names()
    row = [_btn(("✅ " if nid == pk["primary"] else "") + names.get(nid, nid) + (" (primary)" if nid == pk["primary"] else ""),
                callback_data("pp", pid, n, pk["offered"].index(nid))) for nid in pk["ticked"]]
    return (f"Which is the primary narrative for {rec['symbol']}?{_shadow(rec)}",
            {"inline_keyboard": [row, [_btn("Confirm", callback_data("pc", pid, n)), _btn("Back", callback_data("b", pid, n))]]})


def _reasons_for(kind: str) -> dict[str, str]:
    if kind == "coin":
        return COIN_REASONS
    if kind == "pair":
        return PAIR_REASONS
    if kind == "dex-contracts":
        return DEX_CONTRACTS_REASONS
    if kind in ("channel-list", "feed-list"):
        return LIST_REASONS
    return TEXT_REASONS


def render_reason_step(rec: dict) -> tuple[str, dict]:
    n, pid = rec["telegram"]["nonce"], rec["id"]
    reasons = _reasons_for(rec["kind"])
    rows = [[_btn(label, callback_data("rr", pid, n, code))] for code, label in reasons.items()]
    return (f"Reject proposal {pid}: pick a reason (you can then reply with a short note).", {"inline_keyboard": rows})


def render_class_step(rec: dict) -> tuple[str, dict]:
    return (
        f"Exclude {rec['symbol']} (proposal {rec['id']}): pick the coin class.",
        class_exclude_keyboard(rec, include_confirm=False, include_back=True),
    )


# --- update handling ---------------------------------------------------------------------------------------------

@dataclass
class Ctx:
    runner: object
    api: object
    chat_id: str
    owner_user_id: str
    stats: dict = field(default_factory=lambda: {"ignored": 0, "handled": 0})


def _allowed(ctx: Ctx, chat, user) -> bool:
    return str(chat) == str(ctx.chat_id) and str(user) == str(ctx.owner_user_id)


def _answer(ctx: Ctx, cq_id: str, text: str | None = None, alert: bool = False) -> None:
    try:
        ctx.api.answer_callback_query(cq_id, text, alert)
    except Exception:  # noqa: BLE001
        logger.warning("llm onboarding: answerCallbackQuery failed")


def _edit(ctx: Ctx, rec: dict, view: tuple[str, dict]) -> None:
    try:
        ctx.api.edit_message_text(ctx.chat_id, rec["telegram"]["message_id"], view[0], view[1])
    except Exception:  # noqa: BLE001
        logger.warning("llm onboarding: edit failed")


def _note_target_path():
    return st.ov.state_dir() / "note_target.json"


def _set_note_target(pid: str | None, now: datetime) -> None:
    import json
    st.ov._write_bytes(json.dumps({"pid": pid, "at": st.now_iso(now)}).encode("utf-8"), _note_target_path())


def _note_target(now: datetime) -> str | None:
    import json
    try:
        doc = json.loads(_note_target_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    at = st.parse_iso(doc.get("at"))
    return doc.get("pid") if at and now - at <= NOTE_WINDOW else None


def handle_update(update: dict, ctx: Ctx) -> str:
    """Handle one update; returns a short outcome token (for tests and logs, never content)."""
    runner = ctx.runner
    if "callback_query" in update:
        cq = update["callback_query"]
        msg = cq.get("message") or {}
        if not _allowed(ctx, (msg.get("chat") or {}).get("id"), (cq.get("from") or {}).get("id")):
            ctx.stats["ignored"] += 1
            logger.info("llm onboarding: ignored a callback from outside the allowlist")
            return "ignored"
        ctx.stats["handled"] += 1
        return _callback(cq, ctx)
    if "message" in update:
        m = update["message"]
        if m.get("forward_origin") or m.get("forward_from") or m.get("forward_date") or \
                not _allowed(ctx, (m.get("chat") or {}).get("id"), (m.get("from") or {}).get("id")):
            ctx.stats["ignored"] += 1
            logger.info("llm onboarding: ignored a message from outside the allowlist")
            return "ignored"
        ctx.stats["handled"] += 1
        return _command(m.get("text") or "", ctx)
    ctx.stats["ignored"] += 1
    return "ignored"


def _callback(cq: dict, ctx: Ctx) -> str:
    runner, now = ctx.runner, ctx.runner.now()
    m = CB_RE.fullmatch(str(cq.get("data") or ""))
    if not m:
        _answer(ctx, cq["id"], "Unknown button.")
        return "unknown"
    action, pid, nonce, arg = m.groups()
    if runner.s.mode == "off":
        _answer(ctx, cq["id"], "The narrative onboarding feature is off.")
        return "off"
    rec = st.load(pid)
    if rec is None or rec["state"] not in ("sent", "picking"):
        _answer(ctx, cq["id"], "This proposal is no longer open.")
        return "closed"
    exp = st.parse_iso(rec.get("expires_at"))
    if exp and now >= exp:
        st.transition(rec, "expired", actor="system", reason="no decision in time", now=now)
        runner.edit_outcome(rec, f"Proposal {pid}: expired.")
        _answer(ctx, cq["id"], "This proposal is no longer open.")
        return "expired"
    if nonce != rec["telegram"]["nonce"]:
        _answer(ctx, cq["id"], "This keyboard changed, use the latest message.")
        return "stale"
    step = (rec.get("picking") or {}).get("step")
    if rec["state"] == "sent" and step not in ("reason", "class"):
        if rec["kind"] == "coin" and rec.get("class_pending"):
            if action == "cn":
                return _class_confirm(rec, ctx, cq)
            if action == "cx" and arg in CLASS_CODES:
                return _class_exclude(rec, ctx, cq, arg, "wrong-class")
        else:
            if action == "a":
                return _approve(rec, ctx, cq)
            if action == "an" and rec["kind"] == "coin":
                return _approve_narrative(rec, ctx, cq)
            if action == "en" and rec["kind"] == "coin":
                return _open_picker(rec, ctx, cq)
            if action == "r":
                return _open_reject(rec, ctx, cq)
            if action == "kp" and rec["kind"] in ("channel-list", "feed-list"):
                offered = (rec.get("proposal") or {}).get("offered_kinds")
                if arg is not None and arg.isdigit() and isinstance(offered, list) and int(arg) < len(offered):
                    picked_kind = offered[int(arg)]
                    new_prop = {**rec["proposal"], "kind": picked_kind}
                    st.update(rec, proposal=new_prop, telegram=_rotate(rec))
                    _edit(ctx, rec, render(rec, runner))
                    _answer(ctx, cq["id"], f"Kind: {picked_kind}")
                    return "kind-picked"
    elif rec["state"] == "sent" and step == "reason":
        if action == "rr" and arg in _reasons_for(rec["kind"]):
            if rec["kind"] == "coin" and arg in ("wc", "sw"):
                st.update(rec, picking={"step": "class", "reason_code": REASON_CODES[arg]}, telegram=_rotate(rec))
                _edit(ctx, rec, render_class_step(rec))
                _answer(ctx, cq["id"])
                return "class-step"
            return _reject(rec, ctx, cq, arg)
    elif rec["state"] == "sent" and step == "class":
        if action == "cx" and arg in CLASS_CODES:
            rc = (rec.get("picking") or {}).get("reason_code") or "wrong-class"
            return _class_exclude(rec, ctx, cq, arg, rc)
        if action == "b":
            st.update(rec, picking={"step": "reason"}, telegram=_rotate(rec))
            _edit(ctx, rec, render_reason_step(rec))
            _answer(ctx, cq["id"])
            return "reason"
    elif rec["state"] == "picking":
        return _picker(rec, ctx, cq, action, arg)
    _answer(ctx, cq["id"], "This keyboard changed, use the latest message.")
    return "stale"


def _rotate(rec: dict, **fields) -> dict:
    return {**rec["telegram"], "nonce": st.new_nonce()}


def _approve(rec: dict, ctx: Ctx, cq: dict) -> str:
    runner, now = ctx.runner, ctx.runner.now()
    act = "approve_all" if rec["kind"] == "coin" else "approve"
    st.transition(rec, "approved", actor="owner", reason=act, now=now, telegram=_rotate(rec),
                  decision={"action": act, "at": st.now_iso(now), "reason_code": None, "reason_text": None,
                            "rejected_choice": None, "picked": None})
    _answer(ctx, cq["id"], "Approved.")
    runner.apply_safely(rec)
    return "approved"


def _approve_narrative(rec: dict, ctx: Ctx, cq: dict) -> str:
    runner, now = ctx.runner, ctx.runner.now()
    st.transition(rec, "approved", actor="owner", reason="approve_narrative", now=now, telegram=_rotate(rec),
                  decision={"action": "approve_narrative", "at": st.now_iso(now), "reason_code": None,
                            "reason_text": None, "rejected_choice": None, "picked": None})
    _answer(ctx, cq["id"], "Narrative approved.")
    runner.apply_safely(rec)
    return "approved"


def _class_confirm(rec: dict, ctx: Ctx, cq: dict) -> str:
    runner = ctx.runner
    ok = runner.apply_class(rec, "normal", "confirmed")
    if not ok:
        _answer(ctx, cq["id"], "Class confirmation failed.", True)
        return "failed"
    st.update(rec, class_pending=False, telegram=_rotate(rec))
    _edit(ctx, rec, render(rec, runner))
    _answer(ctx, cq["id"], "Class confirmed.")
    return "class-confirmed"


def _class_exclude(rec: dict, ctx: Ctx, cq: dict, code: str, reason_code: str) -> str:
    runner, now = ctx.runner, ctx.runner.now()
    cls_val, _ = CLASS_CODES[code]
    st.transition(rec, "approved", actor="owner", reason=f"exclude:{cls_val}", now=now, telegram=_rotate(rec),
                  picking=None,
                  decision={"action": "exclude", "at": st.now_iso(now), "reason_code": reason_code,
                            "class_value": cls_val, "reason_text": None, "rejected_choice": None, "picked": None})
    _answer(ctx, cq["id"], f"Excluded ({cls_val}).")
    runner.apply_safely(rec)
    return "excluded"


def _open_picker(rec: dict, ctx: Ctx, cq: dict) -> str:
    runner, now = ctx.runner, ctx.runner.now()
    offered = [i for i, _ in runner.offered()]
    st.transition(rec, "picking", actor="owner", reason="edit narrative: picker opened", now=now,
                  telegram=_rotate(rec),
                  picking={"step": "list", "offered": offered, "ticked": [], "page": 0, "primary": None})
    _edit(ctx, rec, render_picker(rec, runner))
    _answer(ctx, cq["id"])
    return "picker"


def _open_reject(rec: dict, ctx: Ctx, cq: dict) -> str:
    st.update(rec, picking={"step": "reason"}, telegram=_rotate(rec))
    _edit(ctx, rec, render_reason_step(rec))
    _answer(ctx, cq["id"])
    return "reason"


def _reject(rec: dict, ctx: Ctx, cq: dict, code: str) -> str:
    runner, now = ctx.runner, ctx.runner.now()
    decision = {"action": "reject", "at": st.now_iso(now), "reason_code": REASON_CODES[code], "reason_text": None,
                "rejected_choice": None, "picked": None}
    if rec["kind"] == "coin":
        p = rec["proposal"]
        decision["rejected_choice"] = {"primary": p["primary_narrative"]["id"],
                                       "secondaries": [s["id"] for s in p["secondary_narratives"]]}
    st.transition(rec, "rejected", actor="owner", reason=REASON_CODES[code], now=now, telegram=_rotate(rec),
                  decision=decision, picking=None)
    _set_note_target(rec["id"], now)
    runner.edit_outcome(rec, f"Proposal {rec['id']}: rejected ({REASON_CODES[code]}). Nothing changed on the site. "
                             f"Reply within 15 minutes to add a note.")
    _answer(ctx, cq["id"], "Rejected.")
    return "rejected"


def _picker(rec: dict, ctx: Ctx, cq: dict, action: str, arg: str | None) -> str:
    runner, now = ctx.runner, ctx.runner.now()
    pk = dict(rec["picking"])
    step = pk.get("step")
    if step == "reason":
        if action == "rr" and arg in COIN_REASONS:
            if arg in ("wc", "sw"):
                st.transition(rec, "picking", actor="owner", reason="class step", now=now, telegram=_rotate(rec),
                              picking={**pk, "step": "class", "reason_code": REASON_CODES[arg]})
                _edit(ctx, rec, render_class_step(rec))
                _answer(ctx, cq["id"])
                return "class-step"
            return _reject(rec, ctx, cq, arg)
        _answer(ctx, cq["id"], "This keyboard changed, use the latest message.")
        return "stale"
    if step == "class":
        if action == "cx" and arg in CLASS_CODES:
            return _class_exclude(rec, ctx, cq, arg, pk.get("reason_code") or "wrong-class")
        if action == "b":
            st.transition(rec, "picking", actor="owner", reason="back to reason", now=now, telegram=_rotate(rec),
                          picking={**pk, "step": "reason"})
            _edit(ctx, rec, render_reason_step(rec))
            _answer(ctx, cq["id"])
            return "reason"
        _answer(ctx, cq["id"], "This keyboard changed, use the latest message.")
        return "stale"
    if step == "list":
        if action == "t" and arg is not None and arg.isdigit() and int(arg) < len(pk["offered"]):
            nid = pk["offered"][int(arg)]
            ticked = list(pk["ticked"])
            if nid in ticked:
                ticked.remove(nid)
            elif len(ticked) >= MAX_TICKS:
                _answer(ctx, cq["id"], f"At most {MAX_TICKS} narratives (1 primary + 2 secondary).", True)
                return "cap"
            else:
                ticked.append(nid)
            # Rotate the nonce: a redelivered toggle (crash before the offset write) is then stale, never re-inverted.
            st.transition(rec, "picking", actor="owner", reason="toggle", now=now, telegram=_rotate(rec),
                          picking={**pk, "ticked": ticked})
            _edit(ctx, rec, render_picker(rec, runner))
            _answer(ctx, cq["id"])
            return "toggled"
        if action == "pg" and arg is not None and arg.isdigit():
            st.update(rec, telegram=_rotate(rec), picking={**pk, "page": int(arg)})
            _edit(ctx, rec, render_picker(rec, runner))
            _answer(ctx, cq["id"])
            return "paged"
        if action == "c":
            if not pk["ticked"]:
                _answer(ctx, cq["id"], "Pick at least one narrative", True)
                return "empty"
            if len(pk["ticked"]) == 1:
                return _finalize(rec, ctx, cq, pk["ticked"][0], [])
            st.transition(rec, "picking", actor="owner", reason="primary step", now=now, telegram=_rotate(rec),
                          picking={**pk, "step": "primary", "primary": pk["ticked"][0]})
            _edit(ctx, rec, render_primary_step(rec, runner))
            _answer(ctx, cq["id"])
            return "primary-step"
        if action == "b":
            st.transition(rec, "sent", actor="owner", reason="back to proposal", now=now, telegram=_rotate(rec),
                          picking=None)
            _edit(ctx, rec, render(rec, runner))
            _answer(ctx, cq["id"])
            return "back"
        if action == "rx":
            st.transition(rec, "picking", actor="owner", reason="reason step", now=now, telegram=_rotate(rec),
                          picking={**pk, "step": "reason"})
            _edit(ctx, rec, render_reason_step(rec))
            _answer(ctx, cq["id"])
            return "reason"
    if step == "primary":
        if action == "pp" and arg is not None and arg.isdigit() and int(arg) < len(pk["offered"]) \
                and pk["offered"][int(arg)] in pk["ticked"]:
            st.update(rec, picking={**pk, "primary": pk["offered"][int(arg)]})
            _edit(ctx, rec, render_primary_step(rec, runner))
            _answer(ctx, cq["id"])
            return "primary-moved"
        if action == "pc":
            prim = pk["primary"]
            return _finalize(rec, ctx, cq, prim, [t for t in pk["ticked"] if t != prim])
        if action == "b":
            st.transition(rec, "picking", actor="owner", reason="back to list", now=now, telegram=_rotate(rec),
                          picking={**pk, "step": "list"})
            _edit(ctx, rec, render_picker(rec, runner))
            _answer(ctx, cq["id"])
            return "back-to-list"
    _answer(ctx, cq["id"], "This keyboard changed, use the latest message.")
    return "stale"


def _finalize(rec: dict, ctx: Ctx, cq: dict, primary: str, secondaries: list[str]) -> str:
    """FR-11 final Confirm: re-run V3/V12 on the owner's narratives, keep coin-level fields, then approve or hold."""
    from api.data.attention import llm_onboarding_validate as va
    runner, now = ctx.runner, ctx.runner.now()
    allowed = set(runner.allowed_ids())
    picked = [primary, *secondaries]
    gone = [n for n in picked if n not in allowed]
    if gone:
        pk = rec["picking"]
        st.transition(rec, "picking", actor="system", reason="picked narrative no longer allowed", now=now,
                      telegram=_rotate(rec), picking={**pk, "step": "list", "offered": [i for i, _ in runner.offered()],
                                                      "ticked": [t for t in pk["ticked"] if t in allowed]})
        _edit(ctx, rec, render_picker(rec, runner))
        _answer(ctx, cq["id"], "A picked narrative is no longer available; pick again.", True)
        return "refused"
    p = rec["proposal"]
    decision = {"action": "pick", "at": st.now_iso(now), "reason_code": "wrong-narrative", "reason_text": None,
                "rejected_choice": {"primary": p["primary_narrative"]["id"],
                                    "secondaries": [s["id"] for s in p["secondary_narratives"]]},
                "picked": {"primary": primary, "secondaries": secondaries}}
    st.transition(rec, "approved", actor="owner", reason="owner pick", now=now, telegram=_rotate(rec),
                  decision=decision)
    _answer(ctx, cq["id"], "Pick confirmed.")
    runner.apply_safely(rec)
    return "picked"


def _command(text: str, ctx: Ctx) -> str:
    runner, now = ctx.runner, ctx.runner.now()
    words = clean(text).split()
    cmd = words[0].lower().lstrip("/") if words else ""
    if cmd == "status":
        from api.data.attention import llm_onboarding_status as status_mod
        msg = status_mod.build_status_for_runner(runner)
        _say(ctx, msg)
        return "status"
    if cmd in ("pause", "resume"):
        st.set_paused(cmd == "pause", now)
        _say(ctx, f"LLM onboarding {'paused' if cmd == 'pause' else 'resumed'}.")
        return cmd
    if cmd == "requeue" and len(words) == 2:
        target = words[1]
        doc = st.requeued()
        if target.startswith("def:") and re.fullmatch(r"[a-z0-9-]{1,40}", target[4:]):
            nid = target[4:]
            for r in st.records_for("definition", nid):
                if "requeued" in st.TRANSITIONS.get(r["state"], ()):
                    st.close_requeued(r, now, actor="owner")
            doc.setdefault("definition", {})[nid] = st.now_iso(now)
        elif re.fullmatch(r"[A-Z0-9_]{1,24}", target.upper()):
            sym = target.upper()
            for kind_name in ("coin", "pair"):
                for r in st.records_for(kind_name, sym):
                    if "requeued" in st.TRANSITIONS.get(r["state"], ()):
                        st.close_requeued(r, now, actor="owner")
                doc.setdefault(kind_name, {})[sym] = st.now_iso(now)
        else:
            _say(ctx, "Usage: requeue <SYMBOL> or requeue def:<narrative-id>")
            return "usage"
        st.set_requeued(doc)
        _say(ctx, f"Requeued {target}.")
        return "requeue"
    pid = _note_target(now)
    if pid and words:
        rec = st.load(pid)
        if rec and rec["state"] == "rejected" and rec.get("decision"):
            note = clean(text)[:NOTE_MAX]
            st.update(rec, decision={**rec["decision"], "reason_text": note})
            _set_note_target(None, now)
            _say(ctx, "Note stored.")
            return "note"
    return "unknown"


def _say(ctx: Ctx, text: str) -> None:
    try:
        ctx.api.send_message(ctx.chat_id, redact_secrets(text), None)
    except Exception:  # noqa: BLE001
        logger.warning("llm onboarding: reply failed")
