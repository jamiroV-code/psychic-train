"""Pure read-only renderer for the Telegram /status command (AC-A3)."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta
from typing import Any

from api.data.attention import llm_onboarding_clock as clk
from api.data.attention import llm_onboarding_overlay as ov
from api.data.attention import llm_onboarding_record as rec_mod
from api.data.attention import llm_onboarding_store as st
from api.data.attention import onboarding_store

MAX_CHARS = 4096
VENUE_STALE_HOURS = 36
TOP_SKIPS_LIMIT = 5
STUCK_STATES = ("held", "needs_naming", "failed")


def _clean_reason(rec: dict[str, Any]) -> str:
    hist = rec.get("history") or []
    reason = hist[-1].get("reason", "") if hist and isinstance(hist[-1], dict) else ""
    return str(reason or "-")[:80]


def _render_venues(venue_summary: dict[str, Any] | None, now: datetime) -> str:
    if not isinstance(venue_summary, dict):
        return "Venues: unknown"
    written_at = st.parse_iso(venue_summary.get("written_at"))
    if written_at is None or (now - written_at) > timedelta(hours=VENUE_STALE_HOURS):
        return "Venues: unknown"
    venues = venue_summary.get("venues")
    if not isinstance(venues, dict) or not venues:
        return "Venues: unknown"
    parts = []
    for name in sorted(venues):
        info = venues[name] if isinstance(venues[name], dict) else {}
        ok_n = int(info.get("ok") or 0)
        fail_n = int(info.get("failed") or 0)
        flag = " stopped" if info.get("stopped") else ""
        parts.append(f"{name}: ok={ok_n} failed={fail_n}{flag}")
    return "Venues: " + "; ".join(parts)


def render_status(
    *,
    mode: str,
    paused: bool,
    now: datetime,
    fallback: str,
    record: dict[str, Any] | None,
    day_state: dict[str, Any] | None,
    ledger_day: str | None,
    records: list[dict[str, Any]],
    ledger: dict[str, Any] | None,
    budget: dict[str, Any],
    call_budget: int,
    neuron_cap: int,
    venue_summary: dict[str, Any] | None = None,
    gates: list[Any] | None = None,
    would_leave: list[tuple[str, str]] | None = None,
) -> str:
    """Render plain-text /status output (<= 4096 chars, read-only, no verdict words)."""
    today_bxl = clk.brussels_day(now)
    lines: list[str] = []

    # 1. Mode and pause
    lines.append(f"LLM onboarding: mode {mode}{' (paused)' if paused else ''}")

    # 2. Last pass (clock waiting state takes precedence before today's pass runs)
    dec = clk.due(now, day_state, ledger_day, fallback=fallback)
    last = (record or {}).get("last") if isinstance(record, dict) else None
    has_today_state = isinstance(day_state, dict) and day_state.get("day") == today_bxl and day_state.get("state") in ("done", "error", "closed")
    if not has_today_state and dec.reason in ("wait_earliest", "wait_ledger"):
        lines.append(f"Last pass: waiting for today's ledger (ledger day: {ledger_day or 'none'})")
    elif isinstance(last, dict):
        when = last.get("started_at") or last.get("day") or "?"
        stale_tag = " (stale)" if last.get("ledger_stale") else ""
        cnt = last.get("counts") or {}
        lines.append(
            f"Last pass: {when} outcome={last.get('outcome') or '?'}, "
            f"ledger={last.get('ledger_day') or 'none'}{stale_tag}, "
            f"created={int(cnt.get('created') or 0)}, sent={int(cnt.get('sent') or 0)}"
        )
    else:
        lines.append("Last pass: none")

    # 3. Top skip keys
    skip_counts = (last or {}).get("skip_counts") if isinstance(last, dict) else None
    if isinstance(skip_counts, dict) and skip_counts:
        top = sorted(skip_counts.items(), key=lambda kv: (-int(kv[1]), kv[0]))[:TOP_SKIPS_LIMIT]
        lines.append("Top skips: " + ", ".join(f"{k}={v}" for k, v in top))
    else:
        lines.append("Top skips: none")

    # 4. Held, needs_naming, failed with reasons
    stuck_items = [
        f"{r.get('symbol') or r.get('id')} ({r['state']}: {_clean_reason(r)})"
        for r in records
        if r.get("state") in STUCK_STATES
    ]
    lines.append("Stuck: " + (", ".join(stuck_items) if stuck_items else "none"))

    # 5. Requeued listed as queued
    requeued_items = sorted({str(r.get("symbol") or r.get("id")) for r in records if r.get("state") == "requeued"})
    lines.append("Queued (requeued): " + (", ".join(requeued_items) if requeued_items else "none"))

    # 6. Today's sweeps line
    sweeps = (record or {}).get("sweeps") if isinstance(record, dict) else None
    if isinstance(sweeps, dict) and sweeps.get("day") == today_bxl and sweeps.get("entries"):
        entries = sweeps["entries"]
        key_counts = Counter(str(e.get("key") or "unknown") for e in entries if isinstance(e, dict))
        top_key, top_n = sorted(key_counts.items(), key=lambda kv: (-kv[1], kv[0]))[0]
        lines.append(f"Sweeps today: {len(entries)} (top: {top_key}={top_n})")
    else:
        lines.append("Sweeps today: no sweep outcomes today")

    # 7. Venue health
    lines.append(_render_venues(venue_summary, now))

    # 8. Ledger counts
    coins = (ledger or {}).get("coins") if isinstance(ledger, dict) else None
    m = w = i = 0
    if isinstance(coins, dict):
        for entry in coins.values():
            if not isinstance(entry, dict):
                continue
            s = entry.get("state")
            if s == "member":
                m += 1
            elif s == "watching":
                w += 1
            elif s == "inactive":
                i += 1
    lines.append(f"Ledger: member={m}, watching={w}, inactive={i}")

    # 9. Today's LLM calls and neurons
    calls = int(budget.get("calls") or 0)
    neurons = round(float(budget.get("neurons") or 0))
    lines.append(f"LLM today: calls {calls}/{call_budget}, neurons {neurons}/{neuron_cap}")

    # 10. Enforce-readiness gates (AC-B14, before MAX_CHARS trim)
    if gates:
        gate_parts = [
            f"{g.name}={'PASS' if g.passed else 'OPEN'} ({g.evidence})"
            for g in gates
        ]
        lines.append("Gates: " + "; ".join(gate_parts))
    if would_leave is not None:
        if would_leave:
            wl = ", ".join(f"{sym} ({why})" for sym, why in would_leave)
            lines.append(f"Would leave under enforce: {wl}")
        else:
            lines.append("Would leave under enforce: none")

    text = "\n".join(lines)
    if len(text) > MAX_CHARS:
        return text[: MAX_CHARS - 3] + "..."
    return text


def _read_venue_summary() -> dict[str, Any] | None:
    try:
        from api.data.attention import venue_status
        return venue_status.read_status()
    except Exception:  # noqa: BLE001 - graceful degradation before WP6 or on unreadable file
        return None


def build_status_for_runner(runner, *, venue_summary: dict[str, Any] | None = None) -> str:
    """Read-only assembly of /status from current runner, stores, and clock."""
    now = runner.now()
    day_state = clk.read_day(ov.state_dir() / "bot_day.json")
    ledger, _ = onboarding_store.read_ledger()
    ledger_day = ledger.get("last_advanced_date") if isinstance(ledger, dict) else None
    record = rec_mod.read_record()
    records = st.all_records()
    budget = runner.d.client.budget.summary() if runner.d.client is not None else {}
    vs = venue_summary if venue_summary is not None else _read_venue_summary()
    gate_res = None
    leave_list = None
    try:
        from api.data.attention import llm_onboarding_gates as gates_mod

        today_bxl = now.astimezone(clk.BRUSSELS_TZ).date()
        gate_res = gates_mod.evaluate(ledger=ledger, today=today_bxl)
        leave_list = gates_mod.would_leave(today=today_bxl, ledger=ledger)
    except Exception:  # noqa: BLE001 - /status degrades gracefully if gate readers fail
        pass
    return render_status(
        mode=runner.s.mode,
        paused=st.paused(),
        now=now,
        fallback=runner.s.pass_fallback_time,
        record=record,
        day_state=day_state,
        ledger_day=ledger_day,
        records=records,
        ledger=ledger,
        budget=budget,
        call_budget=runner.s.daily_call_budget,
        neuron_cap=runner.s.daily_neuron_cap,
        venue_summary=vs,
        gates=gate_res,
        would_leave=leave_list,
    )
