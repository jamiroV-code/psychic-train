"""LLM client with faked providers (AC-14, AC-15, AC-16 Python half, AC-19). No live call: httpx.MockTransport."""
from __future__ import annotations

import json
import logging
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from api.data.attention import llm_client as lc
from api.data.attention import llm_onboarding_overlay as ov
from api.data.attention import llm_onboarding_settings as ls
from api.data.telegram_notifier import redact_secrets
from api.tests.network_guard import deny_network

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["a"], "properties": {"a": {"type": "string"}}}
MSGS = [{"role": "user", "content": "pack"}]
TOKEN, ACCT = "tok_SECRET_abcdef123456", "acct0123456789abcdef"
ENV = {"CLOUDFLARE_AI_TOKEN": TOKEN, "CLOUDFLARE_ACCOUNT_ID": ACCT, "GROQ_API_KEY": "gsk_groqsecret999"}


class Clock:
    def __init__(self):
        self.t = datetime(2026, 12, 7, 9, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.t


@pytest.fixture(autouse=True)
def _iso(tmp_path, monkeypatch, isolated_cache):
    deny_network(monkeypatch)
    monkeypatch.setattr(ov, "ROOT_OVERRIDE", tmp_path / "llm")


def settings(**kw):
    st = ls.load()
    return replace(st, min_seconds_between_calls=0, **kw)


def ok(content='{"a": "x"}', neurons="625.26", finish="stop", usage=None):
    headers = {"cf-ai-neurons": neurons} if neurons is not None else {}
    body = {"choices": [{"message": {"content": content}, "finish_reason": finish}]}
    if usage:
        body["usage"] = usage
    return httpx.Response(200, json=body, headers=headers)


def client(handler, st=None, clock=None, env=ENV, sleeps=None):
    clock = clock or Clock()
    return lc.LlmClient(st or settings(), transport=httpx.MockTransport(handler), clock=clock,
                        sleep=(sleeps.append if sleeps is not None else (lambda s: None)), env=env)


def by_model(answers: dict):
    seen = []

    def h(req: httpx.Request):
        body = json.loads(req.content)
        seen.append(body)
        resp = answers[body["model"]]
        return resp.pop(0)(req) if isinstance(resp, list) else resp(req)
    return h, seen


QWEN, OSS = "@cf/qwen/qwen3.8-27b", "@cf/openai/gpt-oss-120b"


def test_main_answers_with_strict_schema_and_account_in_url():
    seen_urls = []

    def h(req):
        seen_urls.append(str(req.url))
        body = json.loads(req.content)
        assert body["response_format"]["json_schema"]["strict"] is True and body["max_tokens"] == 10000
        assert req.headers["authorization"] == f"Bearer {TOKEN}" and body["temperature"] == 0
        return ok()
    r = client(h).complete("coin", MSGS, SCHEMA, "coin:X")
    assert r.ok and r.data == {"a": "x"} and r.model == QWEN and r.neurons == pytest.approx(625.26)
    assert seen_urls == [f"https://api.cloudflare.com/client/v4/accounts/{ACCT}/ai/v1/chat/completions"]


@pytest.mark.parametrize("fail", [
    lambda r: httpx.Response(503),
    lambda r: httpx.Response(400),
    lambda r: httpx.Response(404),
    lambda r: (_ for _ in ()).throw(httpx.ReadTimeout("t", request=r)),
    lambda r: (_ for _ in ()).throw(httpx.ConnectError("c", request=r)),
    lambda r: ok(content="   "),
    lambda r: ok(content="", finish="length"),                     # PR-8
    lambda r: ok(content='{"a": "partial', finish="length"),
])
def test_fallback_to_gpt_oss(fail):
    h, seen = by_model({QWEN: fail, OSS: lambda r: ok(neurons="160")})
    r = client(h).complete("coin", MSGS, SCHEMA, "coin:X")
    assert r.ok and r.model == OSS and [b["model"] for b in seen] == [QWEN, OSS]


def test_withdrawn_410_5028_alerts_and_falls_back():
    h, _ = by_model({QWEN: lambda r: httpx.Response(410, json={"errors": [{"code": 5028}]}), OSS: lambda r: ok()})
    c = client(h)
    r = c.complete("coin", MSGS, SCHEMA, "coin:X")
    assert r.ok and r.model == OSS and any("withdrawn" in a for a in r.alerts)
    r2 = c.complete("coin", MSGS, SCHEMA, "coin:Y")
    assert [a.provider for a in r2.attempts] == ["cloudflare-gpt-oss"]    # withdrawn model skipped afterwards


def test_over_limit_4006_stops_the_day_and_alerts():
    h, seen = by_model({QWEN: [lambda r: httpx.Response(429, json={"errors": [{"code": 4006}]}), lambda r: ok()],
                        OSS: lambda r: ok()})
    clock = Clock()
    c = client(h, clock=clock)
    r = c.complete("coin", MSGS, SCHEMA, "coin:X")
    assert not r.ok and r.error == "over-limit" and any("neurons used up" in a for a in r.alerts)
    assert [b["model"] for b in seen] == [QWEN]                     # no fallback: shared account quota
    assert c.complete("definition", MSGS, SCHEMA, "def:x").error == "over-limit"
    assert len(seen) == 1 and c.budget.read()["neurons"] == 0          # refused request costs nothing
    clock.t += timedelta(days=1)
    assert c.complete("definition", MSGS, SCHEMA, "def:x").ok       # next UTC day


def test_all_providers_fail_alerts_and_no_result():
    h, _ = by_model({QWEN: lambda r: httpx.Response(502), OSS: lambda r: httpx.Response(500)})
    r = client(h).complete("coin", MSGS, SCHEMA, "coin:X")
    assert not r.ok and r.error == "all-failed" and r.alerts


def test_schema_retry_once_then_invalid():
    h, seen = by_model({QWEN: [lambda r: ok(content="not json"), lambda r: ok(content='{"a": 1}')],
                        OSS: lambda r: ok()})
    r = client(h).complete("coin", MSGS, SCHEMA, "coin:X")
    assert not r.ok and r.error == "invalid" and len(seen) == 2 and r.raw_sha256
    h, seen = by_model({QWEN: [lambda r: ok(content="```json\n{}\n```"), lambda r: ok()], OSS: lambda r: ok()})
    r = client(h).complete("coin", MSGS, SCHEMA, "coin:Z")
    assert r.ok and len(seen) == 2


def test_whitespace_stripped_but_fence_or_prose_fails_v1():
    assert lc.parse_answer('\n\n{"a": "x"}\n', SCHEMA) == ({"a": "x"}, "")
    assert lc.parse_answer('```json\n{"a": "x"}\n```', SCHEMA)[0] is None
    assert lc.parse_answer('Here: {"a": "x"}', SCHEMA)[0] is None
    assert lc.parse_answer('{"a": "x", "b": 1}', SCHEMA)[0] is None


def test_call_budget_shared_persisted_and_per_item_cap():
    h, _ = by_model({QWEN: lambda r: ok(neurons="10"), OSS: lambda r: ok()})
    st = settings(daily_call_budget=3, per_coin_call_cap=2)
    a = client(h, st=st)
    assert a.complete("coin", MSGS, SCHEMA, "coin:A").ok
    assert a.complete("coin", MSGS, SCHEMA, "coin:A").ok
    assert a.complete("coin", MSGS, SCHEMA, "coin:A").error == "item-cap"
    b = client(h, st=st)                                             # new instance, same persisted budget
    assert b.complete("definition", MSGS, SCHEMA, "def:x").ok
    r = b.complete("definition", MSGS, SCHEMA, "def:y")
    assert r.error == "budget-exhausted" and r.alerts


def test_neuron_guard_uses_header_reserve_and_cap():
    h, _ = by_model({QWEN: lambda r: ok(neurons="1300"), OSS: lambda r: ok(neurons="160")})
    c = client(h, st=settings(daily_neuron_cap=4000))
    budget = c.budget
    assert budget.reserve(QWEN) == lc.DEFAULT_RESERVE                # no history: 1600
    assert c.complete("coin", MSGS, SCHEMA, "coin:A").ok              # 0 + 1600 <= 4000
    assert budget.reserve(QWEN) == 1300.0
    assert c.complete("coin", MSGS, SCHEMA, "coin:B").ok              # 1300 + 1300 <= 4000
    assert budget.read()["neurons"] == pytest.approx(2600)
    r = c.complete("coin", MSGS, SCHEMA, "coin:C")                   # 2600 + 1300 <= 4000 -> ok
    assert r.ok
    assert c.complete("coin", MSGS, SCHEMA, "coin:D").error == "neuron-cap"   # 3900 + 1300 > 4000


def test_reserve_is_max_of_last_14_measured_costs():
    b = lc.Budget(clock=Clock())
    for cost in [2500] + [900] * 14:
        b.record_cost(QWEN, cost, measured=True)
    assert b.reserve(QWEN) == 900.0                                  # the 2500 fell out of the window
    b.record_cost(QWEN, 5000, measured=False)                        # estimates never feed the reserve
    assert b.reserve(QWEN) == 900.0


def test_cost_falls_back_to_usage_rates_per_model_then_bound():
    st = settings()
    qwen, oss = st.providers[0], st.providers[1]
    usage = {"prompt_tokens": 1000, "completion_tokens": 1000}
    resp = httpx.Response(200, json={})
    assert lc.call_cost(qwen, resp, {"usage": usage}, MSGS) == (pytest.approx(331.818), False)
    assert lc.call_cost(oss, resp, {"usage": usage}, MSGS) == (pytest.approx(100.0), False)
    bound, measured = lc.call_cost(qwen, None, None, MSGS)
    assert not measured and bound > 10000 * qwen.neurons_per_m_out / 1_000_000 - 1


def test_pacing_waits_min_seconds_between_calls():
    sleeps = []
    h, _ = by_model({QWEN: lambda r: ok(), OSS: lambda r: ok()})
    c = client(h, st=replace(ls.load(), min_seconds_between_calls=60), sleeps=sleeps)
    c.complete("coin", MSGS, SCHEMA, "coin:A")
    c.complete("coin", MSGS, SCHEMA, "coin:B")
    assert sleeps == [60.0]


def test_prompt_structured_mode_sends_no_response_format():
    st = settings()
    st = replace(st, providers=(replace(st.providers[0], structured="prompt"),))
    seen = []

    def h(req):
        seen.append(json.loads(req.content))
        return ok()
    assert client(h, st=st).complete("coin", MSGS, SCHEMA, "coin:A").ok
    assert "response_format" not in seen[0] and "JSON schema" in seen[0]["messages"][-1]["content"]


def test_missing_keys_mean_no_provider_call():
    calls = []
    r = client(lambda req: calls.append(1) or ok(), env={}).complete("coin", MSGS, SCHEMA, "coin:A")
    assert not r.ok and r.error == "all-failed" and calls == []


def test_check_available_uses_model_search_shape():
    def h(req):
        assert req.url.path == f"/client/v4/accounts/{ACCT}/ai/models/search"
        name = req.url.params["search"]
        items = [{"id": "x", "source": 1, "name": f"@cf/qwen/{name}", "description": "", "task": {},
                  "created_at": "", "tags": [], "properties": []}] if "qwen" in name else []
        return httpx.Response(200, json={"success": True, "result": items})
    c = client(h)
    st = c.settings
    assert c.check_available(st.providers[0]) == ("ok", "")
    assert c.check_available(st.providers[1])[0] == "missing"
    c2 = client(lambda r: httpx.Response(410, json={"errors": [{"code": 5028}]}))
    assert c2.check_available(st.providers[0])[0] == "withdrawn"
    assert client(lambda r: ok(), env={}).check_available(st.providers[0])[0] == "no-key"


def test_secrets_redacted_from_errors_logs_and_store(caplog, monkeypatch):
    for k, v in ENV.items():
        monkeypatch.setenv(k, v)
    caplog.set_level(logging.DEBUG)
    h, _ = by_model({QWEN: lambda r: httpx.Response(500, text=f"echo {r.url} {TOKEN}"),
                     OSS: lambda r: httpx.Response(500, text=TOKEN)})
    r = client(h).complete("coin", MSGS, SCHEMA, "coin:A")
    text = caplog.text + repr(r) + (ov.state_dir() / lc.BUDGET_FILE).read_text(encoding="utf-8")
    assert TOKEN not in text and ACCT not in text
    assert redact_secrets(f"x {TOKEN} {ACCT} y") == "x [REDACTED] [REDACTED] y"
    assert lc.redact(f"{TOKEN}/{ACCT}", ENV) == "[REDACTED]/[REDACTED]"


def test_utf8_round_trip_byte_exact():
    text = "Sui – the chain’s café layer"
    h, _ = by_model({QWEN: lambda r: httpx.Response(
        200, content=json.dumps({"choices": [{"message": {"content": json.dumps({"a": text}, ensure_ascii=False)},
                                              "finish_reason": "stop"}]}, ensure_ascii=False).encode("utf-8"),
        headers={"content-type": "application/json", "cf-ai-neurons": "1"}), OSS: lambda r: ok()})
    r = client(h).complete("coin", MSGS, SCHEMA, "coin:A")
    assert r.data["a"] == text
    blob = ov.encode({"q": r.data["a"]})
    assert text.encode("utf-8") in blob
