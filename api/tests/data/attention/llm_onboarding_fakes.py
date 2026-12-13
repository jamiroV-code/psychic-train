"""Shared fakes for the LLM narrative onboarding tests (no network, no provider, no Telegram)."""
from __future__ import annotations

import dataclasses
from datetime import datetime, timezone
from types import SimpleNamespace

from api.data.attention import llm_onboarding_overlay as ov
from api.data.attention import llm_onboarding_settings
from api.data.attention import llm_onboarding_store as st
from api.data.attention import onboarding_store
from api.data.attention.llm_client import LlmResult
from api.data.attention.llm_onboarding_run import Deps, Runner
from api.data.attention import llm_onboarding_telegram as tg

CHAT = "1001"
OWNER = "1001"
SYM, CID, NAME = "QQQX", "qqqx-protocol", "Qqqx Protocol"
# 12:00 UTC on a winter day = 13:00 Brussels: outside quiet hours.
NOON = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)


class Clock:
    def __init__(self, t: datetime = NOON):
        self.t = t

    def __call__(self) -> datetime:
        return self.t


class FakeApi:
    def __init__(self):
        self.sent: list[tuple] = []
        self.edits: list[tuple] = []
        self.answers: list[tuple] = []
        self.updates: list = []        # list of lists, or an exception to raise
        self.polls: list = []
        self.fail_send = False
        self._mid = 100

    def send_message(self, chat_id, text, reply_markup=None):
        if self.fail_send:
            raise RuntimeError("send failed")
        self._mid += 1
        self.sent.append((chat_id, text, reply_markup, self._mid))
        return self._mid

    def edit_message_text(self, chat_id, message_id, text, reply_markup=None):
        self.edits.append((chat_id, message_id, text, reply_markup))

    def edit_message_reply_markup(self, chat_id, message_id, reply_markup):
        self.edits.append((chat_id, message_id, None, reply_markup))

    def answer_callback_query(self, cq_id, text=None, show_alert=False):
        self.answers.append((cq_id, text, show_alert))

    def get_updates(self, offset, timeout=25):
        self.polls.append(offset)
        nxt = self.updates.pop(0) if self.updates else []
        if isinstance(nxt, Exception):
            raise nxt
        return nxt


class FakeClient:
    """Answers from a queue; fails the test if called with an empty queue (`forbid`)."""

    def __init__(self, answers=None, availability="ok"):
        self.answers = list(answers or [])
        self.calls: list[tuple] = []
        self.withdrawn: set[str] = set()
        self.availability = availability
        self.budget = SimpleNamespace(summary=lambda: {"calls": len(self.calls), "neurons": 0.0, "stopped": None})

    def check_available(self, provider):
        return self.availability, ""

    def complete(self, kind, messages, schema, item_key):
        self.calls.append((kind, item_key))
        if not self.answers:
            raise AssertionError("provider called but no answer queued")
        a = self.answers.pop(0)
        if isinstance(a, LlmResult):
            return a
        return LlmResult(ok=True, data=a, provider="cloudflare-qwen", model="@cf/qwen/qwen3.8-27b", raw_sha256="0" * 64)


def settings(mode: str = "live", **kw):
    base = llm_onboarding_settings.load()
    return dataclasses.replace(base, mode=mode, **kw)


def runner(mode: str = "live", client=None, api=None, clock=None, alerts=None, trends="use-term", **kw):
    alerts = alerts if alerts is not None else []
    deps = Deps(settings=settings(mode, **kw), client=client, api=api if api is not None else FakeApi(),
                chat_id=CHAT, alert=alerts.append, fetch_detail=lambda cid: None, fetch_wiki=lambda title: None,
                trends_verdict=lambda s, k, v: trends, clock=clock or Clock())
    return Runner(deps)


def ctx(r: Runner) -> tg.Ctx:
    return tg.Ctx(runner=r, api=r.d.api, chat_id=CHAT, owner_user_id=OWNER)


def approve_definitions(*ids: str) -> None:
    doc = ov.empty(ov.DEFINITIONS)
    doc["definitions"] = {i: {"text": f"Definition of {i} for tests only.", "proposal_id": "0" * 10,
                              "approved_at": "2026-12-01T00:00:00Z"} for i in ids}
    assert ov.apply_all({ov.DEFINITIONS: doc}).ok


def ledger_entry(symbol: str, *, state: str = "member", cls: str = "normal", first_seen: str = "2026-11-01") -> dict:
    return {"symbol": symbol, "state": state, "first_seen": first_seen, "last_in_top100": "2026-12-07",
            "last_in_top120": "2026-12-07", "consecutive_top100": 20, "consecutive_outside120": 0, "class": cls,
            "class_evidence": {}, "class_source": "auto", "seeded": False, "updated": "2026-12-07"}


def write_ledger(entries: dict[str, dict]) -> None:
    onboarding_store.write_ledger({"coins": entries})


def coin_proposal(primary: str = "layer-1", secondaries=("defi",), trends_value: str = "qqqx crypto") -> dict:
    ev = [{"source": "coingecko", "quote": "Qqqx is a Layer 1 blockchain for apps"}]
    return {"schema": "llm-narrative-proposal-v1", "symbol": SYM, "coingecko_id": CID,
            "primary_narrative": {"id": primary, "evidence": ev},
            "secondary_narratives": [{"id": s, "evidence": ev} for s in secondaries],
            "coin_class": {"value": "normal", "evidence": ev},
            "google_trends": {"kind": "term", "value": trends_value, "ambiguous_name": False,
                              "qualifier_reason": None},
            "wikipedia_title": None, "subreddit": None, "confidence": "high", "new_narrative_suggestion": None}


def sent_coin(r: Runner, **proposal_kw) -> dict:
    """A coin proposal already delivered to Telegram (state `sent`)."""
    rec = st.create("coin", SYM, now=r.now(), mode=r.s.mode, coingecko_id=CID, name=NAME, provider="cloudflare-qwen",
                    model="@cf/qwen/qwen3.8-27b", prompt_version="v1", evidence_pack={"symbol": SYM},
                    evidence_sha256="1" * 64, raw_answer_sha256="2" * 64)
    st.update(rec, proposal=coin_proposal(**proposal_kw),
              validation={"passed": ["V1"], "flags": [], "dropped_parts": [], "trends_verdict": "use-term",
                          "trends_state": "confirmed"})
    assert r.deliver(rec)
    return st.load(rec["id"])


def press(r: Runner, rec: dict, action: str, arg=None, *, user: str = OWNER, chat: str = CHAT, cq_id: str = "cq") -> str:
    data = tg.callback_data(action, rec["id"], rec["telegram"]["nonce"], arg)
    upd = {"update_id": 1, "callback_query": {"id": cq_id, "data": data, "from": {"id": int(user)},
                                              "message": {"chat": {"id": int(chat)}, "message_id": 1}}}
    return tg.handle_update(upd, ctx(r))


def say(r: Runner, text: str, *, user: str = OWNER) -> str:
    return tg.handle_update({"update_id": 2, "message": {"chat": {"id": int(CHAT)}, "from": {"id": int(user)},
                                                         "text": text}}, ctx(r))


def legacy_record(
    state: str,
    *,
    symbol: str = SYM,
    coingecko_id: str = CID,
    name: str = NAME,
    pick: dict | None = None,
    message_id: int | None = None,
    created: datetime | None = None,
    proposal: dict | None = None,
    **fields,
) -> dict:
    """Create a legacy `held` or `needs_naming` record directly on disk, bypassing `TRANSITIONS`."""
    ts = created or NOON
    rec = st.create("coin", symbol, now=ts, mode="live", name=name, coingecko_id=coingecko_id)
    rec["state"] = state
    rec["held_since"] = st.now_iso(ts)
    rec["proposal"] = proposal if proposal is not None else coin_proposal()
    rec["validation"] = fields.pop("validation", {"passed": ["V1"], "flags": [], "dropped_parts": [],
                                                  "trends_verdict": "untested", "trends_state": "held"})
    if pick is not None:
        rec["decision"] = {"action": "pick", "at": st.now_iso(ts), "reason_code": "wrong-narrative",
                           "reason_text": None, "rejected_choice": None, "picked": pick}
    if message_id is not None:
        rec["telegram"] = {**rec["telegram"], "message_id": message_id}
    rec.update(fields)
    st.save(rec)
    return st.load(rec["id"])

