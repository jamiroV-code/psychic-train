"""The only module that talks to LLM providers (D-PLAN-7; provider-host invariant).

OpenAI-compatible `POST {base_url}/chat/completions` over `httpx` (sync, redirects off, httpx INFO logs suppressed).
Providers come from `llm_onboarding_settings` in order; `{account_id}` in a Cloudflare base URL is filled from the
`CLOUDFLARE_ACCOUNT_ID` env var at call time. Keys: `CLOUDFLARE_AI_TOKEN` (cloudflare), `GROQ_API_KEY` (openai kind).

- Strict `json_schema` response format when the provider says `structured: "json_schema"`; with `"prompt"` the
  schema goes into the prompt instead. Either way the answer is parsed locally: surrounding whitespace is stripped
  and nothing else is repaired (a code fence or prose fails V1). One retry, on a schema failure only.
- Fallback to the next provider on 429, 5xx, timeout, network error, 400, 404, an empty answer, a Cloudflare
  over-limit code (default 4006, PR-7: HTTP 429 "daily free allocation of 10,000 neurons"; any other 429 and any 4xx
  carrying a Cloudflare `errors[].code` count the same), and 410 / code 5028 (model withdrawn, also alerted).
- Budget (persisted in `state/budget.json`, UTC day): the call counter is incremented BEFORE each send; a per-item
  cap; at least `min_seconds_between_calls` between sends; a neuron guard refusing a send whose upper bound (prompt
  estimate + max_tokens at the provider's rates) would pass `daily_neuron_cap`. The estimate is settled to the
  answer's `usage` when present.
- Errors and logs carry fixed codes only: never a URL, key, account id or response text.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import httpx

from api.data import cache
from api.data.attention.llm_onboarding_settings import ProviderConfig, Settings

logger = logging.getLogger(__name__)

KEY_ENV = {"cloudflare": "CLOUDFLARE_AI_TOKEN", "openai": "GROQ_API_KEY"}
ACCOUNT_ENV = "CLOUDFLARE_ACCOUNT_ID"
PROVIDER_HOSTS = ("api.cloudflare.com", "api.groq.com")
CHARS_PER_TOKEN_BOUND = 3        # conservative: real tokenizers average ~4 chars per token
BUDGET_FILE = "budget.json"


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def secret_values(env=None) -> list[str]:
    env = os.environ if env is None else env
    vals = [env.get(k, "") for k in (*KEY_ENV.values(), ACCOUNT_ENV)]
    return [v.strip() for v in vals if isinstance(v, str) and len(v.strip()) >= 4]


def redact(text: str, env=None) -> str:
    out = str(text)
    for v in secret_values(env):
        out = out.replace(v, "[REDACTED]")
    return out


# --- local strict schema check (the subset our schemas use) ---------------------------------------------------

def schema_errors(value, schema: dict, where: str = "$") -> list[str]:
    t = schema.get("type")
    types = t if isinstance(t, list) else [t]
    ok_type = False
    for one in types:
        if (one == "object" and isinstance(value, dict)) or (one == "array" and isinstance(value, list)) \
                or (one == "string" and isinstance(value, str)) or (one == "null" and value is None) \
                or (one == "boolean" and isinstance(value, bool)) \
                or (one == "integer" and isinstance(value, int) and not isinstance(value, bool)):
            ok_type = True
    if not ok_type:
        return [f"{where}: wrong type"]
    if "enum" in schema and value not in schema["enum"]:
        return [f"{where}: not an allowed value"]
    errs: list[str] = []
    if isinstance(value, dict):
        props = schema.get("properties", {})
        missing = [k for k in schema.get("required", []) if k not in value]
        extra = [k for k in value if k not in props] if schema.get("additionalProperties") is False else []
        errs += [f"{where}.{k}: missing" for k in missing] + [f"{where}: unknown field" for _ in extra]
        for k, v in value.items():
            if k in props:
                errs += schema_errors(v, props[k], f"{where}.{k}")
    elif isinstance(value, list):
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errs.append(f"{where}: too many items")
        if "minItems" in schema and len(value) < schema["minItems"]:
            errs.append(f"{where}: too few items")
        for i, v in enumerate(value):
            errs += schema_errors(v, schema.get("items", {}), f"{where}[{i}]")
    elif isinstance(value, str) and "maxLength" in schema and len(value) > schema["maxLength"]:
        errs.append(f"{where}: too long")
    return errs


def parse_answer(content, schema: dict) -> tuple[dict | None, str]:
    """V1 parse: strip surrounding whitespace only, then strict JSON + schema. (doc, "") or (None, reason)."""
    if not isinstance(content, str) or not content.strip():
        return None, "empty answer"
    try:
        doc = json.loads(content.strip())
    except ValueError:
        return None, "not JSON"
    errs = schema_errors(doc, schema)
    return (doc, "") if not errs else (None, "schema: " + "; ".join(errs[:3]))


# --- budget ----------------------------------------------------------------------------------------------------

class Budget:
    """Daily (UTC) call counter, per-item counter, neuron total and last send time, persisted under `state/`."""

    def __init__(self, path: Path | None = None, clock: Callable[[], datetime] | None = None):
        from api.data.attention import llm_onboarding_overlay
        self.path = path or (llm_onboarding_overlay.state_dir() / BUDGET_FILE)
        self.clock = clock or _now_utc

    def _today(self) -> str:
        return self.clock().astimezone(timezone.utc).date().isoformat()

    def read(self) -> dict:
        try:
            doc = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            doc = None
        if not isinstance(doc, dict) or doc.get("day") != self._today():
            last = doc.get("last_send_at") if isinstance(doc, dict) else None
            doc = {"day": self._today(), "calls": 0, "neurons": 0.0, "per_item": {}, "last_send_at": last}
        return doc

    def _write(self, doc: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        cache._atomic_write_json(doc, self.path)

    def refusal(self, settings: Settings, item_key: str, neuron_bound: float) -> str | None:
        doc = self.read()
        if doc["calls"] >= settings.daily_call_budget:
            return "budget-exhausted"
        if doc["per_item"].get(item_key, 0) >= settings.per_coin_call_cap:
            return "item-cap"
        if doc["neurons"] + neuron_bound > settings.daily_neuron_cap:
            return "neuron-cap"
        return None

    def record_send(self, item_key: str, neuron_bound: float) -> None:
        doc = self.read()
        doc["calls"] += 1
        doc["per_item"][item_key] = doc["per_item"].get(item_key, 0) + 1
        doc["neurons"] = round(doc["neurons"] + neuron_bound, 3)
        doc["last_send_at"] = self.clock().astimezone(timezone.utc).isoformat()
        self._write(doc)

    def settle(self, bound: float, actual: float) -> None:
        doc = self.read()
        doc["neurons"] = round(max(0.0, doc["neurons"] - bound + actual), 3)
        self._write(doc)

    def seconds_since_last_send(self) -> float | None:
        last = self.read().get("last_send_at")
        try:
            return (self.clock() - datetime.fromisoformat(last)).total_seconds() if last else None
        except (TypeError, ValueError):
            return None


def neurons(provider: ProviderConfig, prompt_tokens: float, completion_tokens: float) -> float:
    return (prompt_tokens * provider.neurons_per_m_in + completion_tokens * provider.neurons_per_m_out) / 1_000_000


def neuron_bound(provider: ProviderConfig, messages: list[dict]) -> float:
    chars = len(json.dumps(messages, ensure_ascii=False))
    return neurons(provider, math.ceil(chars / CHARS_PER_TOKEN_BOUND), provider.max_tokens)


# --- client ----------------------------------------------------------------------------------------------------

@dataclass
class Attempt:
    provider: str
    model: str
    outcome: str          # ok | schema | http_429 | http_5xx | timeout | network | over_limit | withdrawn | ...


@dataclass
class LlmResult:
    ok: bool
    data: dict | None = None
    provider: str | None = None
    model: str | None = None
    raw_sha256: str | None = None
    usage: dict | None = None
    neurons: float = 0.0
    error: str | None = None             # all-failed | budget-exhausted | item-cap | neuron-cap | invalid | no-provider
    reason: str = ""
    attempts: list[Attempt] = field(default_factory=list)
    alerts: list[str] = field(default_factory=list)


class _Fail(Exception):
    def __init__(self, outcome: str, alert: str | None = None):
        super().__init__(outcome)
        self.outcome = outcome
        self.alert = alert


class LlmClient:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None,
                 clock: Callable[[], datetime] | None = None, sleep: Callable[[float], None] | None = None,
                 env=None, budget: Budget | None = None):
        from api.data.telegram_notifier import suppress_httpx_info_logs
        suppress_httpx_info_logs()
        self.settings = settings
        self.transport = transport
        self.clock = clock or _now_utc
        self.sleep = sleep or time.sleep
        self.env = os.environ if env is None else env
        self.budget = budget or Budget(clock=self.clock)
        self.withdrawn: set[str] = set()

    # -- plumbing --
    def _client(self) -> httpx.Client:
        kw: dict[str, Any] = {"follow_redirects": False, "timeout": float(self.settings.request_timeout_seconds)}
        if self.transport is not None:
            kw["transport"] = self.transport
        return httpx.Client(**kw)

    def _key(self, provider: ProviderConfig) -> str | None:
        v = self.env.get(KEY_ENV[provider.kind], "")
        return v.strip() or None

    def _base(self, provider: ProviderConfig) -> str | None:
        if "{account_id}" not in provider.base_url:
            return provider.base_url.rstrip("/")
        acct = (self.env.get(ACCOUNT_ENV) or "").strip()
        if not acct or not acct.replace("-", "").isalnum():
            return None
        return provider.base_url.replace("{account_id}", acct).rstrip("/")

    def _cf_codes(self, resp: httpx.Response) -> set[int]:
        try:
            body = resp.json()
        except ValueError:
            return set()
        errs = body.get("errors") if isinstance(body, dict) else None
        out = set()
        for e in errs if isinstance(errs, list) else []:
            if isinstance(e, dict) and isinstance(e.get("code"), int):
                out.add(e["code"])
        return out

    def _classify(self, provider: ProviderConfig, resp: httpx.Response) -> _Fail:
        codes = self._cf_codes(resp) if provider.kind == "cloudflare" else set()
        cf = self.settings.cloudflare
        if resp.status_code == 410 or codes & set(cf.withdrawn_codes):
            self.withdrawn.add(provider.name)
            return _Fail("withdrawn", f"model withdrawn: {provider.model} ({provider.name})")
        if codes & set(cf.over_limit_codes):
            return _Fail("over_limit", f"provider over its free daily limit: {provider.name}")
        if codes & set(cf.unavailable_codes):
            return _Fail("unavailable", f"model unavailable: {provider.model} ({provider.name})")
        if resp.status_code == 429:
            return _Fail("http_429")
        if resp.status_code >= 500:
            return _Fail("http_5xx")
        if 300 <= resp.status_code < 400:
            return _Fail("redirect_refused")
        if codes:
            # PR-7 fallback rule: an unknown 4xx carrying a Cloudflare errors[].code counts as over-limit.
            return _Fail("over_limit", f"provider refused the call: {provider.name}")
        return _Fail(f"http_{resp.status_code}")

    # -- availability (FR-3) --
    def check_available(self, provider: ProviderConfig) -> tuple[str, str]:
        """("ok" | "missing" | "withdrawn" | "no-key" | "unknown", detail). "unknown" means the check itself failed;
        the provider stays usable and a withdrawn model is still caught on the call (410 / 5028)."""
        key, base = self._key(provider), self._base(provider)
        if key is None or base is None:
            return "no-key", "key or account id not set"
        if provider.kind == "cloudflare":
            api_root = base.split("/accounts/")[0]
            acct = (self.env.get(ACCOUNT_ENV) or "").strip()
            url = api_root + self.settings.cloudflare.models_search_path.replace("{account_id}", acct)
            params = {"search": provider.model.rsplit("/", 1)[-1]}
        else:
            url, params = base + "/models", None
        try:
            with self._client() as c:
                resp = c.get(url, params=params, headers={"Authorization": f"Bearer {key}"})
        except httpx.HTTPError as exc:
            return "unknown", type(exc).__name__
        codes = self._cf_codes(resp) if provider.kind == "cloudflare" else set()
        if resp.status_code == 410 or codes & set(self.settings.cloudflare.withdrawn_codes):
            return "withdrawn", "410/5028"
        if resp.status_code != 200:
            return "unknown", f"http_{resp.status_code}"
        try:
            body = resp.json()
            items = body.get("result") if provider.kind == "cloudflare" else body.get("data")
            names = {(i.get("name") or i.get("id")) for i in items if isinstance(i, dict)}
        except (ValueError, AttributeError, TypeError):
            return "unknown", "unexpected shape"
        return ("ok", "") if provider.model in names else ("missing", "model not listed")

    # -- one call --
    def _send(self, provider: ProviderConfig, messages: list[dict], schema: dict, name: str) -> tuple[dict, str]:
        key, base = self._key(provider), self._base(provider)
        if key is None or base is None:
            raise _Fail("no_key")
        body: dict[str, Any] = {"model": provider.model, "messages": messages, "temperature": 0,
                                "max_tokens": provider.max_tokens}
        if provider.structured == "json_schema":
            body["response_format"] = {"type": "json_schema",
                                       "json_schema": {"name": name, "strict": True, "schema": schema}}
        try:
            with self._client() as c:
                resp = c.post(base + "/chat/completions", json=body, headers={"Authorization": f"Bearer {key}"})
        except httpx.TimeoutException:
            raise _Fail("timeout") from None
        except httpx.HTTPError:
            raise _Fail("network") from None
        if resp.status_code != 200:
            raise self._classify(provider, resp)
        try:
            doc = resp.json()     # UTF-8 decode
            content = doc["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError):
            raise _Fail("bad_shape") from None
        if not isinstance(content, str) or not content.strip():
            raise _Fail("empty")
        return doc, content

    def _pace(self) -> None:
        gap = self.budget.seconds_since_last_send()
        need = self.settings.min_seconds_between_calls
        if gap is not None and 0 <= gap < need:
            self.sleep(need - gap)

    def complete(self, kind: str, messages: list[dict], schema: dict, item_key: str) -> LlmResult:
        """Try each enabled provider in order. Returns the parsed answer of the first provider that answers."""
        result = LlmResult(ok=False)
        providers = [p for p in self.settings.enabled_providers if p.name not in self.withdrawn]
        if not providers:
            result.error = "no-provider"
            return result
        for provider in providers:
            if self._key(provider) is None or self._base(provider) is None:
                result.attempts.append(Attempt(provider.name, provider.model, "no_key"))
                continue
            msgs = list(messages)
            if provider.structured == "prompt":
                msgs = msgs + [{"role": "system", "content": "Answer with exactly one JSON object matching this "
                                "JSON schema, and nothing else: " + json.dumps(schema, separators=(",", ":"))}]
            tries = 0
            while tries < 2:
                bound = neuron_bound(provider, msgs)
                refusal = self.budget.refusal(self.settings, item_key, bound)
                if refusal:
                    result.error = refusal
                    if refusal == "budget-exhausted":
                        result.alerts.append("daily LLM call budget exhausted; the rest waits for tomorrow")
                    return result
                self._pace()
                self.budget.record_send(item_key, bound)
                tries += 1
                try:
                    doc, content = self._send(provider, msgs, schema, kind)
                except _Fail as f:
                    self.budget.settle(bound, 0.0 if f.outcome in ("no_key", "timeout", "network") else bound)
                    result.attempts.append(Attempt(provider.name, provider.model, f.outcome))
                    if f.alert:
                        result.alerts.append(f.alert)
                    logger.warning("llm provider %s failed: %s", provider.name, f.outcome)
                    break  # next provider
                usage = doc.get("usage") if isinstance(doc.get("usage"), dict) else None
                actual = bound
                if usage and isinstance(usage.get("prompt_tokens"), int) and isinstance(usage.get("completion_tokens"), int):
                    actual = neurons(provider, usage["prompt_tokens"], usage["completion_tokens"])
                self.budget.settle(bound, actual)
                result.neurons += actual
                parsed, why = parse_answer(content, schema)
                if parsed is None:
                    result.attempts.append(Attempt(provider.name, provider.model, "schema"))
                    result.reason = why
                    if tries < 2:
                        continue   # one retry, schema failure only
                    result.error = "invalid"
                    result.provider, result.model = provider.name, provider.model
                    result.raw_sha256 = hashlib.sha256(content.encode("utf-8")).hexdigest()
                    return result
                result.attempts.append(Attempt(provider.name, provider.model, "ok"))
                result.ok, result.data, result.usage = True, parsed, usage
                result.provider, result.model = provider.name, provider.model
                result.raw_sha256 = hashlib.sha256(content.encode("utf-8")).hexdigest()
                return result
        result.error = "all-failed"
        result.alerts.append("every LLM provider failed; no proposal made, retried next run")
        return result
