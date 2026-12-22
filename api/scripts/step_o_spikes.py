"""Step O phase O-0 spikes (spec r2.3 A10): read-only live probes, run by hand on the owner's PC only.

    uv run python -m api.scripts.step_o_spikes            # all automatic probes
    uv run python -m api.scripts.step_o_spikes S1 S3      # some of them
    uv run --no-project --with httpx python step_o_spikes.py SR S1 S5    # a copy outside the repo, no api package

S5 reads the universe snapshot from STEP_O_UNIVERSE_FILE (a copy of `<cache root>/attention/universe.json`) when it
is set, else through the api package.

Rules: read-only (no data, state or overlay file is written); at most one request per probe; keys only from the
environment and never printed; prints one Markdown summary to stdout. Never imported or run by tests or CI (live
provider calls are forbidden there), so importing this module under pytest raises.

Probes: SR reachability of Step R's second sources (Step R spec section i, S1), S1 venue candles + price parity, S2 Cloudflare models (strict JSON, neurons per call), S3 Groq limits per
model, S5 Wikidata hit rate, S7 Monid free route with maxCost 0. S4 (terms review), the AI Studio quota check and
S8 (exhaustion drill, an offline test) are owner or PLAN items and only listed. S6 is dropped (no SambaNova, r2.3 A1).
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

if "pytest" in sys.modules:  # live calls are never allowed in tests
    raise RuntimeError("step_o_spikes is a hand-run probe and must not be imported by tests")

import httpx

UA = "psychic-train-step-o-spikes/1.0 (+https://github.com/jamiroV-code/psychic-train)"
TIMEOUT = 25.0
LLM_TIMEOUT = 240.0   # same as request_timeout_seconds on main; gemma-4 passed 25 s on 22-12-26

# S1 candidates (spec r2.1 4.2, all [SPIKE S1]): (venue, CoinGecko id, url). {start}/{end} are filled at run time.
_OKX = "https://www.okx.com/api/v5/market/history-candles?bar=1H&limit=24&instId="
_KRAKEN = "https://api.kraken.com/0/public/OHLC?interval=60&pair="
_GATE = "https://api.gateio.ws/api/v4/spot/candlesticks?interval=1h&limit=24&currency_pair="
S1_PROBES = [
    ("okx", "pi-network", _OKX + "PI-USDT"),
    ("okx", "leo-token", _OKX + "LEO-USDT"),
    ("kraken", "whitebit", _KRAKEN + "WBTUSD"),
    ("kraken", "memecore", _KRAKEN + "MUSD"),
    ("coinbase", "pearl-2", "https://api.coinbase.com/api/v3/brokerage/market/products/PEARL-USD/candles"
                            "?granularity=ONE_HOUR&limit=24&start={start}&end={end}"),
    ("gate", "gatechain-token", _GATE + "GT_USDT"),
    ("gate", "rain", _GATE + "RAIN_USDT"),
    ("gate", "pi-network", _GATE + "PI_USDT"),
    ("gate", "beldex", _GATE + "BDX_USDT"),
    ("binance", "aptos", "https://api.binance.com/api/v3/klines?symbol=APTUSDT&interval=1h&limit=24"),
    ("bybit", "aptos", "https://api.bybit.com/v5/market/kline?category=spot&symbol=APTUSDT&interval=60&limit=24"),
]
# Step R spec, section (i) S1: the same six URLs, plus a check that the body holds data and not an error code.
SR_PROBES = [
    ("bybit", "https://api.bybit.com/v5/market/kline?category=linear&symbol=BTCUSDT&interval=60&limit=3"),
    ("okx", "https://www.okx.com/api/v5/market/candles?instId=BTC-USDT-SWAP&bar=1H&limit=3"),
    ("kraken", "https://api.kraken.com/0/public/OHLC?pair=XBTUSD&interval=60"),
    ("coinbase-exchange", "https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=3600"),
    ("treasury", "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/dts/"
                 "operating_cash_balance?page%5Bsize%5D=1&sort=-record_date"),
    ("nyfed", "https://markets.newyorkfed.org/api/rp/reverserepo/propositions/search.json?startDate=2026-12-01"),
]
CF_CHAT_MODEL = "@cf/google/gemma-4-26b-a4b-it"
CF_CLEF = "@cf/cloudflare/clef-2"   # decision model: /ai/run with typed questions, no chat endpoint, no JSON schema
# Neurons per million tokens (in, out), Workers AI pricing page read 22-12-26; used when the header is missing.
CF_RATES = {CF_CHAT_MODEL: (9_091, 27_273), CF_CLEF: (21_818, 0)}
MAX_TOKENS = 1500   # these models reason before they answer; a small cap cuts the JSON off
# With thinking on, gemma-4 used all 1,500 tokens on 22-12-26 and gave no usable JSON. Not tested live yet.
CF_NO_THINKING = {"chat_template_kwargs": {"enable_thinking": False}}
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


def _rows(venue: str, body: object) -> list:
    """The data rows of a venue answer, newest first or last as the venue sends them; [] when there are none."""
    try:
        if venue == "okx":
            rows = body["data"]
        elif venue == "kraken":
            rows = next(v for k, v in body["result"].items() if k != "last")
        elif venue == "coinbase":
            rows = body["candles"]
        elif venue == "bybit":
            rows = body["result"]["list"]
        elif venue == "treasury":
            rows = body["data"]
        elif venue == "nyfed":
            rows = body["repo"]["operations"]
        else:  # gate, binance, coinbase-exchange answer with a bare list
            rows = body
    except (KeyError, TypeError, AttributeError, StopIteration):
        return []
    return rows if isinstance(rows, list) else []


def _last_close(venue: str, rows: list) -> float | None:
    """Close of the last completed (or, where the venue is newest-first, the newest) candle."""
    try:
        if venue in ("okx", "bybit"):
            return float(rows[0][4])
        if venue in ("kraken", "binance"):
            return float(rows[-2][4])
        if venue == "coinbase":
            return float(rows[0]["close"])
        if venue == "gate":
            return float(rows[-2][2])
    except (KeyError, IndexError, TypeError, ValueError):
        return None
    return None


def _venue_note(body: object) -> str:
    """The venue's own error text (a 200 answer can still be a refusal or an unknown pair)."""
    if not isinstance(body, dict):
        return "-"
    for k in ("error", "msg", "retMsg", "message", "label"):
        if body.get(k) and str(body[k]).upper() != "OK":
            return str(body[k]).replace("|", "/").replace("\n", " ")[:80]
    return "-"


def _get_json(c: httpx.Client, url: str) -> tuple[str, object]:
    """(HTTP status or error class, parsed body or None)."""
    try:
        r = c.get(url)
    except httpx.HTTPError as e:
        return type(e).__name__, None
    try:
        return str(r.status_code), r.json()
    except ValueError:
        return f"{r.status_code} (not JSON)", None


def sr(c: httpx.Client) -> list[str]:
    out = ["| Source | HTTP | Data rows | Source message |", "|---|---|---|---|"]
    for name, url in SR_PROBES:
        code, body = _get_json(c, url)
        out.append(f"| {name} | {code} | {len(_rows(name, body))} | {_venue_note(body)} |")
        time.sleep(0.5)
    return out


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
    now = int(time.time())
    out = ["| Venue | Coin | HTTP | Candles | Last close | CoinGecko USD | Deviation | Pass (<= 1.0 %) | Venue message |",
           "|---|---|---|---|---|---|---|---|---|"]
    for venue, coin, url in S1_PROBES:
        code, body = _get_json(c, url.replace("{start}", str(now - 86400)).replace("{end}", str(now)))
        rows = _rows(venue, body)
        close = _last_close(venue, rows)
        cg = (ref.get(coin) or {}).get("usd")
        dev = abs(close / cg - 1) * 100 if close and cg else None
        ok = "yes" if dev is not None and dev <= 1.0 else "no"
        out.append(f"| {venue} | {coin} | {code} | {len(rows)} | {close if close is not None else '-'} | {cg or '-'} | "
                   f"{f'{dev:.2f} %' if dev is not None else '-'} | {ok} | {_venue_note(body)} |")
        time.sleep(0.5)
    return out


def _chat_body(model: str) -> dict:
    body = {"model": model, "max_tokens": MAX_TOKENS, "messages": [{"role": "user", "content": CLASS_PROMPT}]}
    body["response_format"] = {"type": "json_schema", "json_schema": {"name": "cls", "strict": True, "schema": CLASS_SCHEMA}}
    return body


def _valid(text: object) -> str:
    try:
        doc = json.loads(text) if isinstance(text, str) else None
    except ValueError:
        return "invalid JSON"
    if not isinstance(doc, dict):
        return "no answer text"
    if set(doc) != {"choice", "cited_evidence_ids"} or doc["choice"] not in CLASS_SCHEMA["properties"]["choice"]["enum"]:
        return "schema mismatch"
    if not isinstance(doc["cited_evidence_ids"], list) or not set(map(str, doc["cited_evidence_ids"])) <= {"E1", "E2"}:
        return "invented evidence id"
    return f"valid ({doc['choice']})"


def s2(c: httpx.Client, models: tuple[str, ...] = (CF_CHAT_MODEL, CF_CLEF)) -> list[str]:
    token, acct = os.environ.get("CLOUDFLARE_AI_TOKEN", ""), os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
    if not token or not acct:
        return ["skipped: CLOUDFLARE_AI_TOKEN or CLOUDFLARE_ACCOUNT_ID not set"]
    base, auth = f"https://api.cloudflare.com/client/v4/accounts/{acct}/ai", {"Authorization": f"Bearer {token}"}
    clef = {"model": "clef-2", "state": CLASS_PROMPT.split("Candidates:")[0],
            "questions": {"class": {"type": "choice", "instructions": "Which class fits the coin?",
                                    "criteria": {"stablecoin": "Pegged to a currency", "tokenized_fund": "A share in a fund",
                                                 "investable": "A normal crypto asset"}}}}
    out = ["| Model | HTTP | Answer | Finish | Tokens in/out | Neurons |", "|---|---|---|---|---|---|"]
    for m, url, body in ((CF_CHAT_MODEL, f"{base}/v1/chat/completions", _chat_body(CF_CHAT_MODEL) | CF_NO_THINKING),
                         (CF_CLEF, f"{base}/run/{CF_CLEF}", clef)):
        if m not in models:
            continue
        try:
            r = c.post(url, json=body, headers=auth, timeout=LLM_TIMEOUT)
            doc = r.json()
        except (httpx.HTTPError, ValueError) as e:
            out.append(f"| {m} | {type(e).__name__} | - | - | - | - |")
            continue
        finish, ans = "-", "-"
        res = doc.get("result") if isinstance(doc.get("result"), dict) else doc
        if r.status_code != 200:
            ans = "error codes " + str([e.get("code") for e in doc.get("errors") or [] if isinstance(e, dict)])
        elif m == CF_CLEF:
            ans = json.dumps(res.get("answers"))[:200].replace("|", "/")
        else:
            finish, ans = _first_choice(res)
        out.append(f"| {m} | {r.status_code} | {ans} | {finish} | {_tokens(res)} | {_neurons(m, r, res)} |")
    out.append("One synthetic case per model; the 11-case gold-set replay runs at PLAN.")
    return out


def _first_choice(doc: dict) -> tuple[str, str]:
    try:
        ch = doc["choices"][0]
        return str(ch.get("finish_reason")), _valid(ch["message"].get("content"))
    except (KeyError, IndexError, TypeError, AttributeError):
        return "-", "unexpected shape"


def _tokens(doc: dict) -> str:
    u = doc.get("usage") if isinstance(doc.get("usage"), dict) else {}
    return f"{u.get('prompt_tokens', u.get('input_tokens', '-'))}/{u.get('completion_tokens', u.get('output_tokens', '-'))}"


def _neurons(model: str, r: httpx.Response, doc: dict) -> str:
    if r.headers.get("cf-ai-neurons"):
        return f"{r.headers['cf-ai-neurons']} (header)"
    try:
        tin, tout = (float(x) for x in _tokens(doc).replace("/-", "/0").split("/"))
    except ValueError:
        return "-"
    return f"{(tin * CF_RATES[model][0] + tout * CF_RATES[model][1]) / 1e6:.1f} (from rates)"


def s3(c: httpx.Client) -> list[str]:
    key = os.environ.get("GROQ_API_KEY", "")
    if not key:
        return ["skipped: GROQ_API_KEY not set"]
    out = ["| Model | HTTP | Answer | Finish | Limit req/day | Limit tokens/min | Tokens in/out |", "|---|---|---|---|---|---|---|"]
    for m in GROQ_MODELS:
        body = _chat_body(m) | {"reasoning_effort": "low"}
        try:
            r = c.post("https://api.groq.com/openai/v1/chat/completions", json=body,
                       headers={"Authorization": f"Bearer {key}"}, timeout=LLM_TIMEOUT)
            doc = r.json()
        except (httpx.HTTPError, ValueError) as e:
            out.append(f"| {m} | {type(e).__name__} | - | - | - | - | - |")
            continue
        err = doc.get("error") if isinstance(doc.get("error"), dict) else {}
        finish, ans = _first_choice(doc) if r.status_code == 200 else ("-", f"error {err.get('code') or err.get('type')}")
        out.append(f"| {m} | {r.status_code} | {ans} | {finish} | {r.headers.get('x-ratelimit-limit-requests', '-')} | "
                   f"{r.headers.get('x-ratelimit-limit-tokens', '-')} | {_tokens(doc)} |")
        time.sleep(7)  # stays under 10 requests/minute
    out.append("Check in the Groq console: daily token limit per model, zero-data-retention toggle, cached-token rule.")
    return out


def s5(c: httpx.Client) -> list[str]:
    try:
        if os.environ.get("STEP_O_UNIVERSE_FILE"):
            snaps = json.loads(Path(os.environ["STEP_O_UNIVERSE_FILE"]).read_text(encoding="utf-8"))["snapshots"]
            latest = max(snaps, key=lambda s: s["date"])
        else:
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


PROBES = {"SR": sr, "S1": s1, "S2": s2, "S2G": lambda c: s2(c, (CF_CHAT_MODEL,)), "S3": s3, "S5": s5, "S7": s7}
MANUAL = ["S4: owner reads CoinGecko api_terms (caching/retention) and Gate Spot API v4 terms in the browser.",
          "AI Studio: owner reads the Gemini free quota for Step R (decision 19-12-26).",
          "S8: provider-exhaustion drill is an offline test at PLAN, not a live probe."]


def main(argv: list[str]) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # Windows consoles default to cp1252; coin symbols are not all ASCII
    wanted = [a.upper() for a in argv] or [p for p in PROBES if p != "S2G"]   # S2G = S2 for Gemma only
    print("# Step O phase O-0 spikes\n")
    with _client() as c:
        for name in wanted:
            fn = PROBES.get(name)
            print(f"## {name}\n")
            try:
                lines = fn(c) if fn else [f"unknown probe {name}"]
            except Exception as e:  # noqa: BLE001 - one probe never stops the rest; class only, never the message
                lines = [f"probe failed: {type(e).__name__}"]
            print("\n".join(lines) + "\n")
    print("## Owner and PLAN items\n\n" + "\n".join(f"- {m}" for m in MANUAL))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
