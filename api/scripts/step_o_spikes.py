"""Step O phase O-0 spikes (spec r2.2 A10): read-only live probes, run by hand on the owner's PC only.

    uv run python -m api.scripts.step_o_spikes            # all automatic probes
    uv run python -m api.scripts.step_o_spikes S1 S3      # some of them

Rules: read-only (no data, state or overlay file is written); at most one request per probe; keys only from the
environment and never printed; prints one Markdown summary to stdout. Never imported or run by tests or CI (live
provider calls are forbidden there), so importing this module under pytest raises.

Probes: S1 venue candles + price parity, S2 Cloudflare models (strict JSON, neurons per call), S3 Groq limits per
model, S5 Wikidata hit rate, S7 Monid free route with maxCost 0. S4 (terms review), the AI Studio quota check and
S8 (exhaustion drill, an offline test) are owner or PLAN items and only listed. S6 is dropped (no SambaNova, r2.2 A1).
"""
from __future__ import annotations

import json
import os
import sys
import time

if "pytest" in sys.modules:  # live calls are never allowed in tests
    raise RuntimeError("step_o_spikes is a hand-run probe and must not be imported by tests")

import httpx

UA = "psychic-train-step-o-spikes/1.0 (+https://github.com/jamiroV-code/psychic-train)"
TIMEOUT = 25.0

# S1 candidates (spec r2.1 4.2, all [SPIKE S1]): (venue, coin_id, url)
S1_PROBES = [
    ("okx", "pi-network", "https://www.okx.com/api/v5/market/history-candles?instId=PI-USDT&bar=1H&limit=24"),
    ("okx", "leo-token", "https://www.okx.com/api/v5/market/history-candles?instId=LEO-USDT&bar=1H&limit=24"),
    ("kraken", "whitebit", "https://api.kraken.com/0/public/OHLC?pair=WBTUSD&interval=60"),
    ("coinbase", "pearl", "https://api.coinbase.com/api/v3/brokerage/market/products/PEARL-USD/candles"
                          "?granularity=ONE_HOUR&limit=24"),
    ("gate", "gatechain-token", "https://api.gateio.ws/api/v4/spot/candlesticks?currency_pair=GT_USDT&interval=1h&limit=24"),
    ("gate", "rain", "https://api.gateio.ws/api/v4/spot/candlesticks?currency_pair=RAIN_USDT&interval=1h&limit=24"),
    ("gate", "beldex", "https://api.gateio.ws/api/v4/spot/candlesticks?currency_pair=BDX_USDT&interval=1h&limit=24"),
]
CF_MODELS = ["@cf/google/gemma-4-26b-a4b-it", "@cf/cloudflare/clef-2"]
GROQ_MODELS = ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"]
CLASS_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["choice", "cited_evidence_ids"],
    "properties": {"choice": {"type": "string", "enum": ["stablecoin", "tokenized_fund", "investable", "abstain"]},
                   "cited_evidence_ids": {"type": "array", "items": {"type": "string"}}},
}
CLASS_PROMPT = ("Classify the coin using only the evidence. Answer with JSON matching the schema.\n"
                "E1: CoinGecko categories: Stablecoins, EUR Stablecoin, Fiat-backed Stablecoin.\n"
                "E2: Name: EURC. Issuer: Circle. 30-day daily return std: 0.2%.\n"
                "Candidates: stablecoin, tokenized_fund, investable, abstain.")


def _client() -> httpx.Client:
    return httpx.Client(timeout=TIMEOUT, headers={"User-Agent": UA}, follow_redirects=False)


def _last_close(venue: str, body: object) -> float | None:
    try:
        if venue == "okx":
            return float(body["data"][0][4])
        if venue == "kraken":
            res = body["result"]
            rows = next(v for k, v in res.items() if k != "last")
            return float(rows[-2][4])  # last completed candle
        if venue == "coinbase":
            return float(body["candles"][0]["close"])
        if venue == "gate":
            return float(body[-2][2])
    except (KeyError, IndexError, TypeError, ValueError, StopIteration):
        return None
    return None


def s1(c: httpx.Client) -> list[str]:
    ids = ",".join(sorted({p[1] for p in S1_PROBES}))
    ref: dict = {}
    headers = {}
    if os.environ.get("COINGECKO_DEMO_KEY"):
        headers["x-cg-demo-api-key"] = os.environ["COINGECKO_DEMO_KEY"]
    try:
        r = c.get(f"https://api.coingecko.com/api/v3/simple/price?ids={ids}&vs_currencies=usd", headers=headers)
        ref = r.json() if r.status_code == 200 else {}
    except httpx.HTTPError:
        ref = {}
    out = ["| Venue | Coin | HTTP | Last close | CoinGecko USD | Deviation | Pass (<= 1.0 %) |", "|---|---|---|---|---|---|---|"]
    for venue, coin, url in S1_PROBES:
        try:
            r = c.get(url)
            code = str(r.status_code)
            close = _last_close(venue, r.json()) if r.status_code == 200 else None
        except (httpx.HTTPError, ValueError) as e:
            code, close = type(e).__name__, None
        cg = (ref.get(coin) or {}).get("usd")
        dev = abs(close / cg - 1) * 100 if close and cg else None
        ok = "yes" if dev is not None and dev <= 1.0 else "no"
        out.append(f"| {venue} | {coin} | {code} | {close if close is not None else '-'} | {cg or '-'} | "
                   f"{f'{dev:.2f} %' if dev is not None else '-'} | {ok} |")
        time.sleep(0.5)
    return out


def _chat_body(model: str, schema_in_prompt: bool) -> dict:
    body = {"model": model, "max_tokens": 300, "messages": [{"role": "user", "content": CLASS_PROMPT}]}
    body["response_format"] = {"type": "json_schema", "json_schema": {"name": "cls", "strict": True, "schema": CLASS_SCHEMA}}
    return body


def _valid(text: str) -> str:
    try:
        doc = json.loads(text.strip())
    except ValueError:
        return "invalid JSON"
    if set(doc) != {"choice", "cited_evidence_ids"} or doc["choice"] not in CLASS_SCHEMA["properties"]["choice"]["enum"]:
        return "schema mismatch"
    if not set(doc["cited_evidence_ids"]) <= {"E1", "E2"}:
        return "invented evidence id"
    return f"valid ({doc['choice']})"


def s2(c: httpx.Client) -> list[str]:
    token, acct = os.environ.get("CLOUDFLARE_AI_TOKEN", ""), os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
    if not token or not acct:
        return ["skipped: CLOUDFLARE_AI_TOKEN or CLOUDFLARE_ACCOUNT_ID not set"]
    out = ["| Model | HTTP | Answer | Neurons (header) |", "|---|---|---|---|"]
    for m in CF_MODELS:
        url = f"https://api.cloudflare.com/client/v4/accounts/{acct}/ai/v1/chat/completions"
        try:
            r = c.post(url, json=_chat_body(m, False), headers={"Authorization": f"Bearer {token}"})
            ans = _valid(r.json()["choices"][0]["message"]["content"]) if r.status_code == 200 else "-"
            out.append(f"| {m} | {r.status_code} | {ans} | {r.headers.get('cf-ai-neurons', '-')} |")
        except (httpx.HTTPError, ValueError, KeyError, IndexError) as e:
            out.append(f"| {m} | {type(e).__name__} | - | - |")
    out.append("Full 11-case gold-set replay runs at PLAN with recorded outputs (one synthetic case here).")
    return out


def s3(c: httpx.Client) -> list[str]:
    key = os.environ.get("GROQ_API_KEY", "")
    if not key:
        return ["skipped: GROQ_API_KEY not set"]
    out = ["| Model | HTTP | Answer | Limit req/day | Limit tokens/min | Prompt+completion tokens |", "|---|---|---|---|---|---|"]
    for m in GROQ_MODELS:
        body = _chat_body(m, False)
        body["reasoning_effort"] = "low"
        try:
            r = c.post("https://api.groq.com/openai/v1/chat/completions", json=body,
                       headers={"Authorization": f"Bearer {key}"})
            doc = r.json()
            ans = _valid(doc["choices"][0]["message"]["content"]) if r.status_code == 200 else "-"
            u = doc.get("usage") or {}
            out.append(f"| {m} | {r.status_code} | {ans} | {r.headers.get('x-ratelimit-limit-requests', '-')} | "
                       f"{r.headers.get('x-ratelimit-limit-tokens', '-')} | {u.get('total_tokens', '-')} |")
        except (httpx.HTTPError, ValueError, KeyError, IndexError) as e:
            out.append(f"| {m} | {type(e).__name__} | - | - | - | - |")
        time.sleep(7)  # stays under 10 requests/minute
    out.append("Check in the Groq console: daily token limit per model, zero-data-retention toggle, cached-token rule.")
    return out


def s5(c: httpx.Client) -> list[str]:
    try:
        from api.data.attention import universe_store
        latest = universe_store.read_latest() or {}
    except Exception:  # noqa: BLE001 - a probe never stops on a missing local file
        latest = {}
    coins = [x for x in latest.get("coins", []) if isinstance(x, dict)]
    if not coins:
        return ["skipped: no local universe snapshot"]
    q = ("SELECT ?item ?itemLabel ?article WHERE { ?item wdt:P31/wdt:P279* wd:Q13479982 . "
         "?article schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> . "
         "SERVICE wikibase:label { bd:serviceParam wikibase:language \"en\". } }")
    try:
        r = c.get("https://query.wikidata.org/sparql", params={"query": q, "format": "json"},
                  headers={"Accept": "application/sparql-results+json"})
        rows = r.json()["results"]["bindings"] if r.status_code == 200 else []
    except (httpx.HTTPError, ValueError, KeyError):
        return ["Wikidata query failed (network or format)"]
    labels = {b["itemLabel"]["value"].lower() for b in rows if "itemLabel" in b}
    hits = [x for x in coins if str(x.get("name", "")).lower() in labels]
    return [f"HTTP {r.status_code}; {len(rows)} crypto items with an English article; "
            f"name match for {len(hits)} of {len(coins)} snapshot coins. "
            "Exact-name match only: false positives are checked by hand on the list at PLAN."]


def s7(c: httpx.Client) -> list[str]:
    key = os.environ.get("NARRATIVE_MONID_KEY", "")
    if not key:
        return ["skipped: NARRATIVE_MONID_KEY not set"]
    body = {"provider": "sft", "endpoint": "/free/tiktok/search", "input": {"query": "bitcoin crypto", "limit": 1},
            "maxCost": 0}
    try:
        r = c.post("https://api.monid.ai/v1/run", json=body, headers={"Authorization": f"Bearer {key}"})
        doc = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    except (httpx.HTTPError, ValueError) as e:
        return [f"{type(e).__name__}"]
    cost = {k: doc.get(k) for k in ("cost", "spend", "charged", "status") if k in doc}
    return [f"HTTP {r.status_code}; fields: {cost or 'none reported'}. Paid-route refusal is not probed (it could spend)."]


PROBES = {"S1": s1, "S2": s2, "S3": s3, "S5": s5, "S7": s7}
MANUAL = ["S4: owner reads CoinGecko api_terms (caching/retention) and Gate Spot API v4 terms in the browser.",
          "AI Studio: owner reads the Gemini free quota for Step R (decision 19-12-26).",
          "S8: provider-exhaustion drill is an offline test at PLAN, not a live probe."]


def main(argv: list[str]) -> int:
    wanted = [a.upper() for a in argv] or list(PROBES)
    print("# Step O phase O-0 spikes\n")
    with _client() as c:
        for name in wanted:
            fn = PROBES.get(name)
            print(f"## {name}\n")
            print("\n".join(fn(c) if fn else [f"unknown probe {name}"]) + "\n")
    print("## Owner and PLAN items\n\n" + "\n".join(f"- {m}" for m in MANUAL))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
