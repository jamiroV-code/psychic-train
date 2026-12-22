"""Step O phase O-0 spikes (spec r2.3 B9): read-only live probes, run by hand on the owner's PC only.

    uv run --no-project --with httpx python step_o_spikes.py            # all automatic probes, any folder
    uv run --no-project --with httpx python step_o_spikes.py S1 R1      # some of them

Needs only httpx, so a copy of this one file runs without the repo, its environment or the live checkout.

Rules: read-only (no data, state or overlay file is written); one request per URL or model, no retries; keys only from the
environment and never printed; prints one Markdown summary to stdout. Never imported or run by tests or CI (live
provider calls are forbidden there), so importing this module under pytest raises.

Probes: R1 Step R second sources (Step R spec section i, S1), S1 venue candles + price parity, S2 Cloudflare models (strict JSON, neurons per call), S3 Groq limits per
model, S5 Wikidata hit rate, S7 Monid free route with maxCost 0. S4 (terms review), the AI Studio quota check and
S8 (exhaustion drill, an offline test) are owner or PLAN items and only listed. S6 is dropped (no SambaNova, r2.2 A1).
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

# R1: the Step R probe list, URL for URL (step-R spec section (i) S1).
R1_PROBES = [
    ("bybit", "https://api.bybit.com/v5/market/kline?category=linear&symbol=BTCUSDT&interval=60&limit=3"),
    ("okx", "https://www.okx.com/api/v5/market/candles?instId=BTC-USDT-SWAP&bar=1H&limit=3"),
    ("kraken", "https://api.kraken.com/0/public/OHLC?pair=XBTUSD&interval=60"),
    ("coinbase-exchange", "https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=3600"),
    ("treasury", "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/dts/"
                 "operating_cash_balance?page%5Bsize%5D=1&sort=-record_date"),
    ("nyfed", "https://markets.newyorkfed.org/api/rp/reverserepo/propositions/search.json?startDate=2026-12-01"),
]
# S1 candidates (spec r2.1 4.2 and 9.1, all [SPIKE S1]): (venue, coin_id, url). The two bitcoin rows are controls.
S1_PROBES = [
    ("binance", "bitcoin", "https://api.binance.com/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=24"),
    ("bybit", "bitcoin", "https://api.bybit.com/v5/market/kline?category=spot&symbol=BTCUSDT&interval=60&limit=24"),
    ("okx", "pi-network", "https://www.okx.com/api/v5/market/history-candles?instId=PI-USDT&bar=1H&limit=24"),
    ("okx", "leo-token", "https://www.okx.com/api/v5/market/history-candles?instId=LEO-USDT&bar=1H&limit=24"),
    ("kraken", "whitebit", "https://api.kraken.com/0/public/OHLC?pair=WBTUSD&interval=60"),
    ("kraken", "memecore", "https://api.kraken.com/0/public/OHLC?pair=MUSD&interval=60"),
    ("coinbase", "pearl", "https://api.coinbase.com/api/v3/brokerage/market/products/PEARL-USD/candles"
                          "?granularity=ONE_HOUR&start={start}&end={end}"),
    ("gate", "gatechain-token", "https://api.gateio.ws/api/v4/spot/candlesticks?currency_pair=GT_USDT&interval=1h&limit=24"),
    ("gate", "rain", "https://api.gateio.ws/api/v4/spot/candlesticks?currency_pair=RAIN_USDT&interval=1h&limit=24"),
    ("gate", "pi-network", "https://api.gateio.ws/api/v4/spot/candlesticks?currency_pair=PI_USDT&interval=1h&limit=24"),
    ("gate", "beldex", "https://api.gateio.ws/api/v4/spot/candlesticks?currency_pair=BDX_USDT&interval=1h&limit=24"),
]
CF_CHAT_MODEL = "@cf/google/gemma-4-26b-a4b-it"
CF_CLEF = "@cf/cloudflare/clef-2"   # decision model: /ai/run with typed questions, no chat endpoint, no JSON schema
# Neurons per million tokens (in, out), Workers AI pricing page read 22-12-26; used when the header is missing.
CF_RATES = {CF_CHAT_MODEL: (9_091, 27_273), CF_CLEF: (21_818, 0)}
MAX_TOKENS = 1500   # these models reason before they answer; a small cap cuts the JSON off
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


def _candles(venue: str, body: object) -> list[tuple[float, float]]:
    """[(open time in seconds, close)], oldest first; [] when the body holds no candles (an error answer)."""
    try:
        if venue == "okx":
            rows = [(float(r[0]) / 1000, float(r[4])) for r in body["data"]]
        elif venue == "bybit":
            rows = [(float(r[0]) / 1000, float(r[4])) for r in body["result"]["list"]]
        elif venue == "binance":
            rows = [(float(r[0]) / 1000, float(r[4])) for r in body]
        elif venue == "kraken":
            rows = [(float(r[0]), float(r[4])) for r in next(v for k, v in body["result"].items() if k != "last")]
        elif venue == "coinbase":
            rows = [(float(r["start"]), float(r["close"])) for r in body["candles"]]
        elif venue == "coinbase-exchange":
            rows = [(float(r[0]), float(r[4])) for r in body]
        elif venue == "gate":
            rows = [(float(r[0]), float(r[2])) for r in body]
        else:
            return []
    except (KeyError, IndexError, TypeError, ValueError, StopIteration):
        return []
    return sorted(rows)


def _venue_error(body: object) -> str:
    """The venue's own short error text for an answer without candles (some send it with HTTP 200)."""
    if not isinstance(body, dict):
        return ""
    for k in ("retMsg", "msg", "message", "error", "label"):
        if body.get(k):
            return str(body[k]).replace("|", "/").replace("\n", " ")[:80]
    return ""


def _get_json(c: httpx.Client, url: str) -> tuple[str, object]:
    try:
        r = c.get(url)
    except httpx.HTTPError as e:
        return type(e).__name__, None
    try:
        return str(r.status_code), r.json()
    except ValueError:
        return str(r.status_code), None


def r1(c: httpx.Client) -> list[str]:
    out = ["| Source | HTTP | Rows | Newest | Note | Pass |", "|---|---|---|---|---|---|"]
    for name, url in R1_PROBES:
        code, body = _get_json(c, url)
        if name == "treasury":
            rows = body.get("data") or [] if isinstance(body, dict) else []
            newest = str(rows[0].get("record_date", "-")) if rows else "-"
        elif name == "nyfed":
            rows = (body.get("repo") or {}).get("operations") or [] if isinstance(body, dict) else []
            newest = max((str(o.get("operationDate", "")) for o in rows), default="-")
        else:
            rows = _candles(name, body)
            newest = time.strftime("%Y-%m-%d %H:%MZ", time.gmtime(rows[-1][0])) if rows else "-"
        out.append(f"| {name} | {code} | {len(rows)} | {newest} | {_venue_error(body) if not rows else ''} | "
                   f"{'yes' if code == '200' and rows else 'no'} |")
        time.sleep(0.5)
    return out


def s1(c: httpx.Client) -> list[str]:
    ids = ",".join(sorted({p[1] for p in S1_PROBES}))
    code, ref = _get_json(c, f"https://api.coingecko.com/api/v3/simple/price?ids={ids}&vs_currencies=usd")
    ref = ref if code == "200" and isinstance(ref, dict) else {}
    out = [f"CoinGecko reference: HTTP {code}, {len(ref)} prices.", "",
           "| Venue | Coin | HTTP | Candles | Age of newest (h) | Last close | CoinGecko USD | Deviation | Note | Pass (<= 1.0 %) |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    now = int(time.time())
    for venue, coin, url in S1_PROBES:
        code, body = _get_json(c, url.replace("{start}", str(now - 86_400)).replace("{end}", str(now)))
        rows = _candles(venue, body)[-24:]
        close = rows[-1][1] if rows else None      # the newest candle may still be open: closest to the live price
        age = (time.time() - rows[-1][0]) / 3600 if rows else None
        cg = (ref.get(coin) or {}).get("usd")
        dev = abs(close / cg - 1) * 100 if close and cg else None
        ok = dev is not None and dev <= 1.0 and age is not None and age <= 3 and len(rows) >= 20
        out.append(f"| {venue} | {coin} | {code} | {len(rows)} | {f'{age:.1f}' if age is not None else '-'} | "
                   f"{close if close is not None else '-'} | {cg or '-'} | {f'{dev:.2f} %' if dev is not None else '-'} | "
                   f"{'' if rows else _venue_error(body)} | {'yes' if ok else 'no'} |")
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


def s2(c: httpx.Client) -> list[str]:
    token, acct = os.environ.get("CLOUDFLARE_AI_TOKEN", ""), os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
    if not token or not acct:
        return ["skipped: CLOUDFLARE_AI_TOKEN or CLOUDFLARE_ACCOUNT_ID not set"]
    base, auth = f"https://api.cloudflare.com/client/v4/accounts/{acct}/ai", {"Authorization": f"Bearer {token}"}
    clef = {"model": "clef-2", "state": CLASS_PROMPT.split("Candidates:")[0],
            "questions": {"class": {"type": "choice", "instructions": "Which class fits the coin?",
                                    "criteria": {"stablecoin": "Pegged to a currency", "tokenized_fund": "A share in a fund",
                                                 "investable": "A normal crypto asset"}}}}
    out = ["| Model | HTTP | Answer | Finish | Tokens in/out | Neurons |", "|---|---|---|---|---|---|"]
    for m, url, body in ((CF_CHAT_MODEL, f"{base}/v1/chat/completions", _chat_body(CF_CHAT_MODEL)),
                         (CF_CLEF, f"{base}/run/{CF_CLEF}", clef)):
        try:
            r = c.post(url, json=body, headers=auth)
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
                       headers={"Authorization": f"Bearer {key}"})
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
    root = os.environ.get("SCREENER_CACHE_ROOT", "")
    if not root:
        return ["skipped: SCREENER_CACHE_ROOT not set"]
    try:   # read directly: no app import, nothing opened for writing
        snaps = json.loads((Path(root) / "attention" / "universe.json").read_text(encoding="utf-8"))["snapshots"]
        coins = [x for x in max(snaps, key=lambda s: s["date"])["coins"] if isinstance(x, dict)]
    except (OSError, ValueError, KeyError, TypeError):
        coins = []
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
    labels = {b["itemLabel"]["value"].lower(): b["article"]["value"].rsplit("/", 1)[-1]
              for b in rows if "itemLabel" in b and "article" in b}
    hits = [x for x in coins if str(x.get("name", "")).lower() in labels]
    snap_fields = sorted({k for x in coins for k in x})
    return [f"Snapshot: {len(snaps)} days stored, {len(coins)} coins, fields {', '.join(snap_fields)}.",
            "Matches (symbol=article): " + ", ".join(f"{x.get('symbol')}={labels[str(x['name']).lower()]}" for x in hits),
            f"HTTP {r.status_code}; {len(rows)} crypto items with an English article; "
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


PROBES = {"R1": r1, "S1": s1, "S2": s2, "S3": s3, "S5": s5, "S7": s7}
MANUAL = ["S4: owner reads CoinGecko api_terms (caching/retention) and Gate Spot API v4 terms in the browser.",
          "AI Studio: owner reads the Gemini free quota for Step R (decision 19-12-26).",
          "S8: provider-exhaustion drill is an offline test at PLAN, not a live probe."]


def main(argv: list[str]) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # Windows consoles default to cp1252; coin symbols are not all ASCII
    wanted = [a.upper() for a in argv] or list(PROBES)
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
