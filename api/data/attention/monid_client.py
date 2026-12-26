"""One Monid free-social-API call for the narrative voice collectors (TikTok, Reddit).

Monid's REST API (https://monid.ai/docs/api/overview, read 20-12-26): every tool runs through
`POST https://api.monid.ai/v1/run` with `Authorization: Bearer <key>` and a JSON body
`{"provider": ..., "endpoint": ..., "input": {...}}`. A run answers at once (200) or is accepted (202) and read back
with `GET /v1/runs/<runId>`. The provider slug and each endpoint's input fields are confirmed with `POST /v1/inspect`
on the PC (it needs the owner's key); they are constants here so one edit fixes them.

The key is passed in by the caller, sent only in the header, and never logged or returned.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass

import httpx

BASE_URL = "https://api.monid.ai"
RUN_PATH = "/v1/run"
RUNS_PATH = "/v1/runs/"
PROVIDER = "sft"   # Monid's free social tools (/free/...), confirmed with /v1/discover and /v1/inspect on 21-12-26
USER_AGENT = "my-site-narrative-voices/1.0 (+https://github.com/jamiroV-code/psychic-train)"
REQUEST_TIMEOUT_S = 30.0
MAX_POLLS = 6
POLL_SLEEP_S = 5.0
# A 429 that names a short wait ("Rate limited. Retry after 65s", PC 26-12-26 after 33 calls in the hour, under our
# own 40/h) is waited out and the run asked once more; only a second refusal, or a longer or missing wait, halts.
MAX_RETRY_WAIT_S = 120.0
_RETRY_AFTER_RE = re.compile(r"retry\s+after\s+(\d+(?:\.\d+)?)\s*s", re.IGNORECASE)
DONE = frozenset({"SUCCEEDED", "SUCCESS", "COMPLETED", "DONE", "OK"})
FAILED = frozenset({"FAILED", "ERROR", "TIMED_OUT", "ABORTED", "CANCELLED", "CANCELED"})


@dataclass(frozen=True)
class RunResult:
    """kind: ok (output set), key (401: bad or missing key), halt (403/418/429/402: stop for the day), error."""
    kind: str
    output: object = None
    status: int | None = None
    reason: str = ""


def _headers(key: str) -> dict[str, str]:
    return {"User-Agent": USER_AGENT, "Authorization": f"Bearer {key}", "Content-Type": "application/json"}


def _not_found(resp: httpx.Response) -> RunResult | None:
    """Monid answers a finished run with no results as HTTP 404 "Nothing was found for this input" (status
    COMPLETED, cost 0; PC probe 22-12-26). That is an empty result, not an error."""
    if resp.status_code != 404:
        return None
    doc = _body(resp)
    if doc is None:
        return None
    state = str(doc.get("status") or "").upper()
    text = json.dumps(doc).lower()
    if state in DONE or "nothing was found" in text or "not_found" in text:
        return RunResult("ok", output=[], status=404, reason="not-found")
    return None


def _refusal_detail(resp: httpx.Response) -> str:
    parts = []
    for h in ("retry-after", "x-ratelimit-limit", "x-ratelimit-remaining", "x-ratelimit-reset"):
        v = resp.headers.get(h)
        if v:
            parts.append(f"{h}={' '.join(v.split())[:24]}")
    doc = _body(resp)
    detail = _error_detail(doc) if doc else ""
    return (":" + ",".join(parts) if parts else "") + detail


def retry_wait_s(resp: httpx.Response) -> float | None:
    """Seconds Monid asks us to wait on a 429 (Retry-After header in seconds, or "Retry after Ns" in its text)."""
    if resp.status_code != 429:
        return None
    raw = (resp.headers.get("retry-after") or "").strip()
    try:
        if raw:
            return max(0.0, float(raw))
    except ValueError:
        pass
    doc = _body(resp)
    m = _RETRY_AFTER_RE.search(json.dumps(doc) if doc else resp.text[:500])
    return float(m.group(1)) if m else None


def _classify(resp: httpx.Response) -> RunResult | None:
    empty = _not_found(resp)
    if empty is not None:
        return empty
    code = resp.status_code
    if code == 401:
        return RunResult("key", status=code, reason="http-401")
    if code in (402, 403, 418, 429):
        # Keep Monid's own words and limit headers in the run line, so a refusal under our own count can be traced
        # (PC night 24-12-26: 429 at 04:40 with 44 + 84 calls by our ledger).
        return RunResult("halt", status=code, reason=f"http-{code}{_refusal_detail(resp)}")
    if code not in (200, 202):
        return RunResult("error", status=code, reason=f"http-{code}")
    return None


def _body(resp: httpx.Response) -> dict | None:
    try:
        data = resp.json()
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def _error_detail(doc: dict) -> str:
    """Monid's own short error text for a failed run (kept in logs; never holds the key, which is header-only)."""
    for k in ("error", "errorMessage", "message", "statusMessage", "reason"):
        v = doc.get(k)
        if isinstance(v, dict):
            v = v.get("message") or v.get("code")
        if isinstance(v, str) and v.strip():
            return ":" + " ".join(v.split())[:120]
    return ""


def _output(doc: dict) -> RunResult | None:
    """A finished run's output, a failed run's error, or None while it still runs."""
    state = str(doc.get("status") or "").upper()
    if state in FAILED:
        return RunResult("error", reason=f"run-{state.lower()}{_error_detail(doc)}")
    if "output" in doc and (state in DONE or not state):
        return RunResult("ok", output=doc["output"])
    return None


def run(client: httpx.Client, key: str, endpoint: str, payload: dict, *,
        sleep: Callable[[float], None] = time.sleep, provider: str = PROVIDER) -> RunResult:
    """One run of `endpoint` with `payload` as its input; polls an accepted (202) run up to MAX_POLLS times."""
    body = {"provider": provider, "endpoint": endpoint, "input": payload, "maxCost": 0}
    try:
        resp = client.post(f"{BASE_URL}{RUN_PATH}", headers=_headers(key), timeout=REQUEST_TIMEOUT_S, json=body)
        wait = retry_wait_s(resp)
        if wait is not None and wait <= MAX_RETRY_WAIT_S:
            sleep(wait + 1.0)
            resp = client.post(f"{BASE_URL}{RUN_PATH}", headers=_headers(key), timeout=REQUEST_TIMEOUT_S, json=body)
    except httpx.HTTPError as exc:
        return RunResult("error", reason=type(exc).__name__)
    bad = _classify(resp)
    if bad is not None:
        return bad
    doc = _body(resp)
    if doc is None:
        return RunResult("error", status=resp.status_code, reason="invalid-json")
    done = _output(doc)
    if done is not None:
        return done
    run_id = doc.get("runId") or doc.get("run_id") or doc.get("id")
    if not isinstance(run_id, str) or not run_id.strip():
        return RunResult("error", status=resp.status_code, reason="no-run-id")
    for _ in range(MAX_POLLS):
        sleep(POLL_SLEEP_S)
        try:
            poll = client.get(f"{BASE_URL}{RUNS_PATH}{run_id.strip()}", headers=_headers(key),
                              timeout=REQUEST_TIMEOUT_S)
        except httpx.HTTPError as exc:
            return RunResult("error", reason=type(exc).__name__)
        bad = _classify(poll)
        if bad is not None:
            return bad
        doc = _body(poll)
        if doc is None:
            return RunResult("error", status=poll.status_code, reason="invalid-json")
        done = _output(doc)
        if done is not None:
            return done
    return RunResult("error", reason="run-not-finished")


def items(output: object) -> list:
    """The list of records in a run's output: the output itself, or its first list under a usual key.

    Raises ValueError("invalid-monid-shape") when no list is found (a 200 with the wrong shape is a failure)."""
    if isinstance(output, list):
        return output
    if isinstance(output, dict):
        for key in ("items", "posts", "videos", "results", "data", "children"):
            val = output.get(key)
            if isinstance(val, list):
                return val
            if isinstance(val, dict):
                inner = val.get("children") or val.get("items") or val.get("posts")
                if isinstance(inner, list):
                    return inner
    raise ValueError("invalid-monid-shape")
